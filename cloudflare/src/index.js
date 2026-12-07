/**
 * 考公跨省智能选岗看板 - Cloudflare Workers 极简零成本 Serverless 后端
 *
 * 职责：
 * 1. 私域卡密校验 + 单码设备上限绑定（Cloudflare KV）
 * 2. 鉴权后按省吐出 R2 中的私有职位表 JSON（彻底防止未买卡密者直接扒静态 JSON）
 * 3. 管理后台批量发码、停用、解绑设备
 */

import { getMonitorStatus, runAnnouncementMonitor } from './monitor.js'

const JSON_HEADERS = { 'Content-Type': 'application/json; charset=utf-8' }

function corsHeaders(env, request) {
  const reqOrigin = request.headers.get('Origin') || '*'
  const allowed = env.CORS_ORIGIN === '*' ? reqOrigin : env.CORS_ORIGIN
  return {
    'Access-Control-Allow-Origin': allowed || '*',
    'Access-Control-Allow-Methods': 'GET, POST, PATCH, DELETE, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type, X-Access-Token, X-Admin-Token',
    'Vary': 'Origin',
  }
}

function jsonResp(data, status = 200, env = {}, request = null, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      ...JSON_HEADERS,
      ...(request ? corsHeaders(env, request) : {}),
      ...extraHeaders,
    },
  })
}

async function hmacSign(secret, message) {
  const enc = new TextEncoder()
  const key = await crypto.subtle.importKey(
    'raw',
    enc.encode(secret),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign']
  )
  const sig = await crypto.subtle.sign('HMAC', key, enc.encode(message))
  return Array.from(new Uint8Array(sig))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('')
}

function toBase64Url(str) {
  const bytes = new TextEncoder().encode(str)
  let bin = ''
  for (const b of bytes) bin += String.fromCharCode(b)
  return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '')
}

function fromBase64Url(b64) {
  const padded = b64.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((b64.length + 3) % 4)
  const bin = atob(padded)
  const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0))
  return new TextDecoder().decode(bytes)
}

async function createToken(secret, payload) {
  const payloadB64 = toBase64Url(JSON.stringify(payload))
  const sig = await hmacSign(secret, payloadB64)
  return `${payloadB64}.${sig}`
}

function timingSafeEqualStr(a, b) {
  if (typeof a !== 'string' || typeof b !== 'string' || a.length !== b.length) return false
  let diff = 0
  for (let i = 0; i < a.length; i++) {
    diff |= a.charCodeAt(i) ^ b.charCodeAt(i)
  }
  return diff === 0
}

async function verifyToken(secret, token) {
  if (!token || !token.includes('.')) return null
  const [payloadB64, sig] = token.split('.', 2)
  const expected = await hmacSign(secret, payloadB64)
  if (!timingSafeEqualStr(sig, expected)) return null
  try {
    return JSON.parse(fromBase64Url(payloadB64))
  } catch {
    return null
  }
}

function randomCode(prefix = 'KG') {
  const chars = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
  const pick = (n) => {
    const arr = new Uint8Array(n)
    crypto.getRandomValues(arr)
    return Array.from(arr, (x) => chars[x % chars.length]).join('')
  }
  return `${prefix}-${pick(4)}-${pick(4)}`
}

async function requireAccess(request, env) {
  const token = request.headers.get('X-Access-Token') || ''
  const secret = env.SECRET_KEY || 'kaogong-dev-secret-key'
  const payload = await verifyToken(secret, token)
  if (!payload?.code || !payload?.device_id) {
    return { error: jsonResp({ detail: '请先输入有效激活码' }, 401, env, request) }
  }
  const raw = await env.ACCESS_KV.get(`code:${payload.code}`)
  if (!raw) {
    return { error: jsonResp({ detail: '激活码不存在或已失效' }, 401, env, request) }
  }
  const record = JSON.parse(raw)
  if (!record.is_active) {
    return { error: jsonResp({ detail: '该激活码已被停用' }, 403, env, request) }
  }
  if (!record.never_expires && Date.now() > Date.parse(record.expires_at)) {
    return { error: jsonResp({ detail: '激活码已过期，请联系续费' }, 403, env, request) }
  }
  if (!Array.isArray(record.devices) || !record.devices.includes(payload.device_id)) {
    return { error: jsonResp({ detail: '当前设备授权已移除，请重新验证' }, 401, env, request) }
  }
  return { payload, record }
}

const MAX_ADMIN_FAILS = 5
const ADMIN_LOCK_SECONDS = 15 * 60

async function requireAdmin(request, env) {
  const ip = request.headers.get('CF-Connecting-IP') || request.headers.get('X-Forwarded-For') || 'unknown'
  const lockKey = `admin_fail:${ip}`
  const currentFails = Number((await env.ACCESS_KV.get(lockKey)) || '0')
  if (currentFails >= MAX_ADMIN_FAILS) {
    return jsonResp({ detail: '口令连续输错次数过多，已暂时锁定 15 分钟，请稍后再试' }, 429, env, request)
  }

  const expected = env.ADMIN_TOKEN || 'kaogong-admin-2026'
  const provided = request.headers.get('X-Admin-Token') || ''
  if (!provided || !timingSafeEqualStr(provided, expected)) {
    const nextFails = currentFails + 1
    await env.ACCESS_KV.put(lockKey, String(nextFails), { expirationTtl: ADMIN_LOCK_SECONDS })
    const remain = MAX_ADMIN_FAILS - nextFails
    const msg = remain > 0
      ? `管理员口令错误（还可尝试 ${remain} 次）`
      : '口令连续输错 5 次，已锁定 15 分钟'
    return jsonResp({ detail: msg }, remain > 0 ? 401 : 429, env, request)
  }

  if (currentFails > 0) {
    await env.ACCESS_KV.delete(lockKey)
  }
  return null
}

async function serveDataJson(env, request, key, cacheSeconds = 300) {
  let body = null
  if (env.DATA_BUCKET) {
    const obj = await env.DATA_BUCKET.get(key)
    if (obj) body = obj.body
  }
  if (body === null && env.ACCESS_KV) {
    body = await env.ACCESS_KV.get(`data:${key}`)
  }
  if (body === null) {
    return jsonResp({ detail: `数据分片 ${key} 尚未上传` }, 404, env, request)
  }
  return new Response(body, {
    status: 200,
    headers: {
      ...JSON_HEADERS,
      ...corsHeaders(env, request),
      'Cache-Control': `private, max-age=${cacheSeconds}`,
    },
  })
}

export default {
  async fetch(request, env) {
    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: corsHeaders(env, request) })
    }

    const url = new URL(request.url)
    const path = url.pathname

    if (path === '/api/health') {
      return jsonResp({ status: 'ok', mode: 'cloudflare-workers' }, 200, env, request)
    }

    // 1. 买家卡密验证 & 绑定设备
    if (path === '/api/access/verify' && request.method === 'POST') {
      const body = await request.json().catch(() => ({}))
      const cleanCode = String(body.code || '').trim().toUpperCase()
      const deviceId = String(body.device_id || '').trim()
      if (!cleanCode || !deviceId) {
        return jsonResp({ detail: '请输入有效激活码' }, 400, env, request)
      }

      const raw = await env.ACCESS_KV.get(`code:${cleanCode}`)
      if (!raw) {
        return jsonResp({ detail: '激活码不存在，请核对后重试' }, 401, env, request)
      }
      const record = JSON.parse(raw)
      if (!record.is_active) {
        return jsonResp({ detail: '该激活码已被停用' }, 403, env, request)
      }
      if (!record.never_expires && Date.now() > Date.parse(record.expires_at)) {
        return jsonResp({ detail: `该激活码已于 ${record.expires_at.slice(0, 10)} 过期` }, 403, env, request)
      }

      const devices = Array.isArray(record.devices) ? record.devices : []
      if (!devices.includes(deviceId)) {
        if (devices.length >= (record.max_devices || 2)) {
          return jsonResp(
            { detail: `该激活码已达到最大绑定设备数（${record.max_devices || 2}台），如需换设备请联系管理员` },
            403,
            env,
            request
          )
        }
        devices.push(deviceId)
        record.devices = devices
        if (!record.is_issued) {
          record.is_issued = true
          record.issued_at = new Date(Date.now() + 8 * 3600 * 1000).toISOString().replace('T', ' ').slice(0, 19)
        }
        await env.ACCESS_KV.put(`code:${cleanCode}`, JSON.stringify(record))
      }

      const secret = env.SECRET_KEY || 'kaogong-dev-secret-key'
      const token = await createToken(secret, {
        code: cleanCode,
        device_id: deviceId,
        expires_at: record.expires_at,
      })
      return jsonResp(
        {
          token,
          code: cleanCode,
          expires_at: record.expires_at,
          max_devices: record.max_devices || 2,
          devices_used: devices.length,
          note: record.note || '',
        },
        200,
        env,
        request
      )
    }

    if (path === '/api/access/me' && request.method === 'GET') {
      const auth = await requireAccess(request, env)
      if (auth.error) return auth.error
      return jsonResp(
        {
          valid: true,
          code: auth.record.code,
          note: auth.record.note || '',
          max_devices: auth.record.max_devices || 2,
          devices_used: (auth.record.devices || []).length,
          expires_at: auth.record.expires_at,
        },
        200,
        env,
        request
      )
    }

    // 2. 受卡密鉴权保护的分片 JSON 数据接口（优先读 R2，未绑 R2 时自动回退到免费 KV，免绑信用卡）
    if (path === '/api/data/manifest.json' && request.method === 'GET') {
      const auth = await requireAccess(request, env)
      if (auth.error) return auth.error
      return serveDataJson(env, request, 'manifest.json', 300)
    }

    if (path === '/api/data/announcements.json' && request.method === 'GET') {
      const auth = await requireAccess(request, env)
      if (auth.error) return auth.error
      return serveDataJson(env, request, 'announcements.json', 300)
    }

    const regionMatch = path.match(/^\/api\/data\/regions\/([a-z0-9_-]+)\.json$/)
    if (regionMatch && request.method === 'GET') {
      const auth = await requireAccess(request, env)
      if (auth.error) return auth.error
      return serveDataJson(env, request, `regions/${regionMatch[1]}.json`, 600)
    }

    // 3. 管理员卡密管理接口
    if (path === '/api/admin/login' && request.method === 'POST') {
      const err = await requireAdmin(request, env)
      if (err) return err
      return jsonResp({ ok: true }, 200, env, request)
    }

    if (path === '/api/admin/codes' && request.method === 'GET') {
      const err = await requireAdmin(request, env)
      if (err) return err
      const listed = await env.ACCESS_KV.list({ prefix: 'code:' })
      const raws = await Promise.all(listed.keys.map((k) => env.ACCESS_KV.get(k.name)))
      const items = raws
        .filter(Boolean)
        .map((raw) => {
          const rec = JSON.parse(raw)
          return {
            id: rec.code,
            code: rec.code,
            note: rec.note || '',
            max_devices: rec.max_devices || 2,
            devices_used: (rec.devices || []).length,
            expires_at: rec.expires_at,
            is_active: rec.is_active ? 1 : 0,
            is_issued: (rec.is_issued || (rec.devices || []).length > 0) ? 1 : 0,
            issued_at: rec.issued_at || '',
            created_at: rec.created_at || '',
          }
        })
      items.sort((a, b) => (b.created_at || '').localeCompare(a.created_at || ''))
      return jsonResp({ items }, 200, env, request)
    }

    if (path === '/api/admin/codes/batch' && request.method === 'POST') {
      const err = await requireAdmin(request, env)
      if (err) return err
      const body = await request.json().catch(() => ({}))
      const count = Math.min(100, Math.max(1, Number(body.count || 5)))
      const prefix = String(body.prefix || 'KG').trim().toUpperCase().slice(0, 8) || 'KG'
      const validDays = Math.min(1095, Math.max(1, Number(body.valid_days || 180)))
      const maxDevices = Math.min(20, Math.max(1, Number(body.max_devices || 2)))
      const note = String(body.note || '').trim()
      const expiresAt = new Date(Date.now() + validDays * 86400 * 1000).toISOString().replace('T', ' ').slice(0, 19)
      const createdAt = new Date().toISOString().replace('T', ' ').slice(0, 19)

      const created = []
      for (let i = 0; i < count; i++) {
        const code = randomCode(prefix)
        const record = {
          code,
          note,
          max_devices: maxDevices,
          expires_at: expiresAt,
          is_active: true,
          is_issued: false,
          issued_at: '',
          devices: [],
          created_at: createdAt,
        }
        await env.ACCESS_KV.put(`code:${code}`, JSON.stringify(record))
        created.push(code)
      }
      return jsonResp({ created, expires_at: expiresAt }, 200, env, request)
    }

    const toggleMatch = path.match(/^\/api\/admin\/codes\/([^/]+)\/toggle$/)
    if (toggleMatch && request.method === 'PATCH') {
      const err = await requireAdmin(request, env)
      if (err) return err
      const code = decodeURIComponent(toggleMatch[1]).toUpperCase()
      const raw = await env.ACCESS_KV.get(`code:${code}`)
      if (!raw) return jsonResp({ detail: '卡密不存在' }, 404, env, request)
      const rec = JSON.parse(raw)
      rec.is_active = !rec.is_active
      await env.ACCESS_KV.put(`code:${code}`, JSON.stringify(rec))
      return jsonResp({ id: code, is_active: rec.is_active ? 1 : 0 }, 200, env, request)
    }

    const issueMatch = path.match(/^\/api\/admin\/codes\/([^/]+)\/issue$/)
    if (issueMatch && request.method === 'PATCH') {
      const err = await requireAdmin(request, env)
      if (err) return err
      const code = decodeURIComponent(issueMatch[1]).toUpperCase()
      const raw = await env.ACCESS_KV.get(`code:${code}`)
      if (!raw) return jsonResp({ detail: '卡密不存在' }, 404, env, request)
      const body = await request.json().catch(() => ({}))
      const rec = JSON.parse(raw)
      const nextIssued = typeof body.issued === 'boolean' ? body.issued : !rec.is_issued
      rec.is_issued = nextIssued
      rec.issued_at = nextIssued
        ? new Date(Date.now() + 8 * 3600 * 1000).toISOString().replace('T', ' ').slice(0, 19)
        : ''
      await env.ACCESS_KV.put(`code:${code}`, JSON.stringify(rec))
      return jsonResp(
        { id: code, is_issued: rec.is_issued ? 1 : 0, issued_at: rec.issued_at },
        200,
        env,
        request
      )
    }

    const clearDevMatch = path.match(/^\/api\/admin\/codes\/([^/]+)\/devices$/)
    if (clearDevMatch && request.method === 'DELETE') {
      const err = await requireAdmin(request, env)
      if (err) return err
      const code = decodeURIComponent(clearDevMatch[1]).toUpperCase()
      const raw = await env.ACCESS_KV.get(`code:${code}`)
      if (!raw) return jsonResp({ detail: '卡密不存在' }, 404, env, request)
      const rec = JSON.parse(raw)
      rec.devices = []
      await env.ACCESS_KV.put(`code:${code}`, JSON.stringify(rec))
      return jsonResp({ ok: true }, 200, env, request)
    }

    // 4. 官网公告自动巡检哨兵状态 & 手动触发测试（管理员鉴权）
    if (path === '/api/admin/monitor/status' && request.method === 'GET') {
      const err = await requireAdmin(request, env)
      if (err) return err
      const status = await getMonitorStatus(env)
      return jsonResp(status, 200, env, request)
    }

    if (path === '/api/admin/monitor/run' && request.method === 'POST') {
      const err = await requireAdmin(request, env)
      if (err) return err
      const body = await request.json().catch(() => ({}))
      const summary = await runAnnouncementMonitor(env, { testPush: Boolean(body.test_push) })
      return jsonResp(summary, 200, env, request)
    }

    return jsonResp({ detail: 'Not Found' }, 404, env, request)
  },

  async scheduled(_event, env, ctx) {
    ctx.waitUntil(runAnnouncementMonitor(env))
  },
}
