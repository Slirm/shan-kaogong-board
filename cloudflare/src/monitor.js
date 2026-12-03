/**
 * 考公官网公告免费定时巡检 + 飞书/微信推送哨兵（零 AI、纯规则、零成本）
 *
 * 工作原理：
 * 1. 由 Cloudflare Workers Cron 每天北京时间 09:30 / 17:30 自动触发
 * 2. 抓取各省官方招考网页中的 <a> 链接，按关键词过滤出真实“公务员招考公告/简章”
 * 3. 与 ACCESS_KV 中的 monitor:seen_urls 去重比对；首次运行仅初始化历史基线不刷屏
 * 4. 发现新公告后，自动推送到飞书群机器人（FEISHU_WEBHOOK）等已配置渠道
 */

export const MONITOR_SOURCES = [
  {
    region_code: 'hainan',
    region_name: '海南省',
    source_name: '海南省考试局公务员专栏',
    url: 'https://ea.hainan.gov.cn/ywdt/gwyks/',
  },
  {
    region_code: 'hainan',
    region_name: '海南省',
    source_name: '南海先锋网（省委组织部）',
    url: 'https://www.nanhaixf.gov.cn/',
  },
  {
    region_code: 'zhejiang',
    region_name: '浙江省',
    source_name: '浙江人事考试网',
    url: 'http://zjks.rlsbt.zj.gov.cn/',
  },
  {
    region_code: 'guangdong',
    region_name: '广东省',
    source_name: '广东组织工作网',
    url: 'https://www.gdzz.gov.cn/',
  },
  {
    region_code: 'jiangsu',
    region_name: '江苏省',
    source_name: '江苏省人事考试网',
    url: 'https://jshrss.jiangsu.gov.cn/col/col57253/',
  },
  {
    region_code: 'shanghai',
    region_name: '上海市',
    source_name: '上海市人社局',
    url: 'https://rsj.sh.gov.cn/',
  },
  {
    region_code: 'henan',
    region_name: '河南省',
    source_name: '河南省人事考试中心',
    url: 'http://www.hnrsks.com/',
  },
]

const SUBJECT_KEYWORDS = ['公务员', '选调生', '选调', '遴选', '参公']
const NOTICE_KEYWORDS = ['公告', '简章']
const EXCLUDE_KEYWORDS = [
  '隐私', '网站地图', '联系我们', '无障碍', '更多', '首页', '登录', '注册', '意见反馈',
  '温馨提醒', '温馨提示', '注意事项', '办理须知', '须知', '免缴', '减免', '违规违纪',
  '准考证', '成绩', '分数线', '体能', '体检', '考察', '拟录用', '公示', '递补', '调剂',
  '报名系统', '报名入口', '确认', '缴费', '考点', '考场', '违纪', '大纲', '问答', '电话',
  '面试', '资格复审', '资格审查', '延期', '疫情防控', '加分', '考前公告',
]

const SEEN_KV_KEY = 'monitor:seen_urls'
const LAST_RUN_KV_KEY = 'monitor:last_run'

function decodeHtmlEntities(str) {
  return String(str || '')
    .replace(/&nbsp;/gi, ' ')
    .replace(/&amp;/gi, '&')
    .replace(/&lt;/gi, '<')
    .replace(/&gt;/gi, '>')
    .replace(/&quot;/gi, '"')
    .replace(/&#39;/gi, "'")
}

function stripTags(html) {
  return decodeHtmlEntities(String(html || '').replace(/<[^>]+>/g, ' '))
    .replace(/\s+/g, ' ')
    .trim()
}

export function extractAnnouncementsFromHtml(html, baseUrl) {
  const results = []
  const seenTitles = new Set()
  const linkRe = /<a\b([^>]*?)href\s*=\s*["']([^"']+)["']([^>]*)>([\s\S]*?)<\/a>/gi

  let match
  while ((match = linkRe.exec(html)) !== null) {
    const attrs = `${match[1]} ${match[3]}`
    const href = String(match[2] || '').trim()
    if (!href || /^(javascript:|#|mailto:)/i.test(href)) continue

    const titleAttr = attrs.match(/\btitle\s*=\s*["']([^"']+)["']/i)
    const rawTitle = titleAttr ? decodeHtmlEntities(titleAttr[1]) : stripTags(match[4])
    const title = rawTitle.replace(/\s+/g, ' ').trim()

    if (title.length < 10 || title.length > 120) continue
    if (EXCLUDE_KEYWORDS.some((ex) => title.includes(ex))) continue
    if (!SUBJECT_KEYWORDS.some((kw) => title.includes(kw))) continue
    if (!NOTICE_KEYWORDS.some((kw) => title.includes(kw))) continue
    if (seenTitles.has(title)) continue
    seenTitles.add(title)

    let fullUrl = href
    try {
      fullUrl = new URL(href, baseUrl).href
    } catch {
      continue
    }

    results.push({ title, url: fullUrl })
  }
  return results
}

async function fetchSourceHtml(url, timeoutMs = 8000) {
  const controller = new AbortController()
  const timer = setTimeout(() => controller.abort(), timeoutMs)
  try {
    const resp = await fetch(url, {
      signal: controller.signal,
      redirect: 'follow',
      headers: {
        'User-Agent':
          'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
        'Accept-Language': 'zh-CN,zh;q=0.9',
      },
    })
    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status}`)
    }
    return await resp.text()
  } finally {
    clearTimeout(timer)
  }
}

async function signFeishu(secret, timestamp) {
  const stringToSign = `${timestamp}\n${secret}`
  const enc = new TextEncoder()
  const key = await crypto.subtle.importKey(
    'raw',
    enc.encode(stringToSign),
    { name: 'HMAC', hash: 'SHA-256' },
    false,
    ['sign']
  )
  const sig = await crypto.subtle.sign('HMAC', key, new Uint8Array(0))
  let bin = ''
  for (const b of new Uint8Array(sig)) bin += String.fromCharCode(b)
  return btoa(bin)
}

export async function sendNotification(env, title, items, extraNote = '') {
  const sent = []
  const errors = []

  const plainLines = items.map(
    (it, idx) => `${idx + 1}. 【${it.region_name}】${it.title}\n   来源：${it.source_name}\n   链接：${it.url}`
  )
  if (extraNote) plainLines.push(`\n${extraNote}`)
  const plainBody = plainLines.join('\n')

  // 1. 飞书自定义群机器人（推荐，免费不限量）
  if (env.FEISHU_WEBHOOK) {
    try {
      const mdLines = items.map(
        (it, idx) =>
          `**${idx + 1}.【${it.region_name}】** [${it.title}](${it.url})\n<font color='grey'>来源：${it.source_name}</font>`
      )
      if (extraNote) mdLines.push(`\n---\n${extraNote}`)

      const payload = {
        msg_type: 'interactive',
        card: {
          header: {
            title: { tag: 'plain_text', content: title },
            template: 'blue',
          },
          elements: [
            {
              tag: 'markdown',
              content: mdLines.length > 0 ? mdLines.join('\n\n') : extraNote || '巡检正常',
            },
          ],
        },
      }

      if (env.FEISHU_SECRET) {
        const ts = String(Math.floor(Date.now() / 1000))
        payload.timestamp = ts
        payload.sign = await signFeishu(env.FEISHU_SECRET, ts)
      }

      const res = await fetch(env.FEISHU_WEBHOOK, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: JSON.stringify(payload),
      })
      const json = await res.json().catch(() => ({}))
      if (!res.ok || (json.code !== undefined && json.code !== 0)) {
        throw new Error(json.msg || `HTTP ${res.status}`)
      }
      sent.push('feishu')
    } catch (err) {
      errors.push(`feishu: ${err.message || err}`)
    }
  }

  // 2. 企业微信群机器人（可选）
  if (env.WECOM_WEBHOOK) {
    try {
      const mdLines = items.map(
        (it, idx) => `${idx + 1}. **【${it.region_name}】** [${it.title}](${it.url})`
      )
      if (extraNote) mdLines.push(`\n> ${extraNote}`)
      const res = await fetch(env.WECOM_WEBHOOK, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: JSON.stringify({
          msgtype: 'markdown',
          markdown: { content: `### ${title}\n${mdLines.join('\n')}` },
        }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      sent.push('wecom')
    } catch (err) {
      errors.push(`wecom: ${err.message || err}`)
    }
  }

  // 3. PushPlus 微信推送（可选，免费 200 条/天）
  if (env.PUSHPLUS_TOKEN) {
    try {
      const res = await fetch('https://www.pushplus.plus/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json; charset=utf-8' },
        body: JSON.stringify({
          token: env.PUSHPLUS_TOKEN,
          title,
          content: plainBody.replace(/\n/g, '<br/>'),
          template: 'html',
        }),
      })
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      sent.push('pushplus')
    } catch (err) {
      errors.push(`pushplus: ${err.message || err}`)
    }
  }

  return { sent, errors }
}

export async function runAnnouncementMonitor(env, options = {}) {
  const { testPush = false } = options
  const nowStr = new Date(Date.now() + 8 * 3600 * 1000).toISOString().replace('T', ' ').slice(0, 19)

  const seenRaw = env.ACCESS_KV ? await env.ACCESS_KV.get(SEEN_KV_KEY) : null
  const isFirstRun = !seenRaw
  const seenList = seenRaw ? JSON.parse(seenRaw) : []
  const seenSet = new Set(seenList)

  const newItems = []
  const siteResults = []

  for (const src of MONITOR_SOURCES) {
    try {
      const html = await fetchSourceHtml(src.url)
      const found = extractAnnouncementsFromHtml(html, src.url)
      let added = 0
      for (const item of found) {
        if (!seenSet.has(item.url)) {
          seenSet.add(item.url)
          seenList.push(item.url)
          newItems.push({
            region_code: src.region_code,
            region_name: src.region_name,
            source_name: src.source_name,
            title: item.title,
            url: item.url,
          })
          added++
        }
      }
      siteResults.push({
        source: src.source_name,
        region: src.region_name,
        ok: true,
        found: found.length,
        added,
      })
    } catch (err) {
      siteResults.push({
        source: src.source_name,
        region: src.region_name,
        ok: false,
        error: err.name === 'AbortError' ? '请求超时(8s)' : String(err.message || err),
      })
    }
  }

  // 保存最近 500 条已巡检链接，控制 KV 体积
  if (env.ACCESS_KV) {
    await env.ACCESS_KV.put(SEEN_KV_KEY, JSON.stringify(seenList.slice(-500)))
  }

  let notifyResult = { sent: [], errors: [] }
  const okSites = siteResults.filter((s) => s.ok).length

  if (testPush) {
    notifyResult = await sendNotification(
      env,
      '✅ 考公官网公告哨兵测试成功',
      newItems.slice(0, 5),
      `巡检时间（北京时间）：${nowStr}\n本次成功巡检 ${okSites}/${MONITOR_SOURCES.length} 个官方入口，当前累计收录去重链接 ${seenSet.size} 条。后续只要有新省考公告发布，将第一时间推送到本群！`
    )
  } else if (!isFirstRun && newItems.length > 0) {
    notifyResult = await sendNotification(
      env,
      `📢 发现 ${newItems.length} 条最新公务员招考公告`,
      newItems.slice(0, 10),
      `巡检时间（北京时间）：${nowStr}\n请核对公告并下载官方职位表，在本地后台导入后执行 export_serverless_data.py 与 npm.cmd run upload:kv 即可 2 分钟全网同步。`
    )
  } else if (isFirstRun && seenSet.size > 0) {
    notifyResult = await sendNotification(
      env,
      '🛡️ 考公官网公告哨兵已启动（首次基线初始化）',
      [],
      `初始化时间（北京时间）：${nowStr}\n已成功巡检 ${okSites}/${MONITOR_SOURCES.length} 个官网并记录 ${seenSet.size} 条历史公告基线（首次不刷屏）。后续将在每年 10月~次年3月 每天早上 05:00 自动巡检，有新公告立即推送！`
    )
  }

  const summary = {
    ran_at: nowStr,
    is_first_run: isFirstRun,
    sources_total: MONITOR_SOURCES.length,
    sources_ok: okSites,
    new_count: newItems.length,
    new_items: newItems.slice(0, 20),
    notify: notifyResult,
    sites: siteResults,
  }

  if (env.ACCESS_KV) {
    await env.ACCESS_KV.put(LAST_RUN_KV_KEY, JSON.stringify(summary))
  }

  return summary
}

export async function getMonitorStatus(env) {
  const lastRaw = env.ACCESS_KV ? await env.ACCESS_KV.get(LAST_RUN_KV_KEY) : null
  return {
    channels: {
      feishu: Boolean(env.FEISHU_WEBHOOK),
      wecom: Boolean(env.WECOM_WEBHOOK),
      pushplus: Boolean(env.PUSHPLUS_TOKEN),
    },
    schedule: '每年 10月~次年3月 每天 05:00（北京时间）',
    sources_count: MONITOR_SOURCES.length,
    last_run: lastRaw ? JSON.parse(lastRaw) : null,
  }
}
