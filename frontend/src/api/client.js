const ACCESS_TOKEN_KEY = 'kg_access_token'
const DEVICE_ID_KEY = 'kg_device_id'
const ADMIN_TOKEN_KEY = 'kg_admin_token'

export const API_BASE = (import.meta.env.VITE_API_BASE || '').replace(/\/$/, '')
export const IS_SERVERLESS = import.meta.env.VITE_DATA_MODE === 'serverless'

export function getDeviceId() {
  let id = localStorage.getItem(DEVICE_ID_KEY)
  if (!id) {
    id = 'dev-' + Math.random().toString(36).slice(2) + Date.now().toString(36)
    localStorage.setItem(DEVICE_ID_KEY, id)
  }
  return id
}

export function getAccessToken() {
  return localStorage.getItem(ACCESS_TOKEN_KEY) || ''
}

export function setAccessToken(token) {
  if (token) localStorage.setItem(ACCESS_TOKEN_KEY, token)
  else localStorage.removeItem(ACCESS_TOKEN_KEY)
}

export function getAdminToken() {
  return sessionStorage.getItem(ADMIN_TOKEN_KEY) || ''
}

export function setAdminToken(token) {
  if (token) sessionStorage.setItem(ADMIN_TOKEN_KEY, token)
  else sessionStorage.removeItem(ADMIN_TOKEN_KEY)
}

export async function apiFetch(url, options = {}) {
  const { admin = false, headers = {}, body, signal, ...rest } = options
  const finalHeaders = { ...headers }

  if (admin) {
    const adminToken = getAdminToken()
    if (adminToken) finalHeaders['X-Admin-Token'] = adminToken
  } else {
    const token = getAccessToken()
    if (token) finalHeaders['X-Access-Token'] = token
  }

  let finalBody = body
  if (body && !(body instanceof FormData) && typeof body === 'object') {
    finalHeaders['Content-Type'] = 'application/json'
    finalBody = JSON.stringify(body)
  }

  const fullUrl = url.startsWith('http') ? url : `${API_BASE}${url}`
  const res = await fetch(fullUrl, {
    ...rest,
    headers: finalHeaders,
    body: finalBody,
    signal,
  })

  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const err = new Error(data.detail || `请求失败 (${res.status})`)
    err.status = res.status
    throw err
  }
  return data
}
