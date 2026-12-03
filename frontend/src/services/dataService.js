/**
 * 双模式统一数据服务层：
 * - Serverless 模式：按省懒加载受卡密鉴权的 R2 分片 JSON，并在浏览器内存缓存 + 本地毫秒级三态匹配
 * - FastAPI 模式：直连本地/自建 FastAPI 后端
 */
import { apiFetch, IS_SERVERLESS } from '../api/client'
import { evaluatePositionLocal } from '../utils/matcher'
import { isUnlimitedMajorForEducation } from '../utils/majors'

let manifestCache = null
let announcementsCache = null
const regionDataCache = new Map()
const regionPendingCache = new Map()

const STATUS_ORDER = { matched: 0, review: 1, all: 2, unmatched: 3 }

export function clearDataCache() {
  manifestCache = null
  announcementsCache = null
  regionDataCache.clear()
  regionPendingCache.clear()
}

export async function loadBoardBootstrap() {
  if (IS_SERVERLESS) {
    const [manifest, annRes] = await Promise.all([
      manifestCache ? Promise.resolve(manifestCache) : apiFetch('/api/data/manifest.json'),
      announcementsCache ? Promise.resolve(announcementsCache) : apiFetch('/api/data/announcements.json'),
    ])
    manifestCache = manifest
    announcementsCache = annRes
    return {
      regions: manifest.regions || [],
      announcements: annRes.items || [],
      majors: manifest.majors || [],
      availableYears: manifest.available_years || [2027],
      defaultYear: manifest.default_year || 2027,
    }
  }

  const [regRes, annRes, majRes] = await Promise.all([
    apiFetch('/api/regions'),
    apiFetch('/api/announcements'),
    apiFetch('/api/majors/suggestions'),
  ])
  return {
    regions: regRes.regions || [],
    announcements: annRes.items || [],
    majors: majRes.majors || [],
    availableYears: regRes.available_years || [2027],
    defaultYear: regRes.default_year || 2027,
  }
}

async function fetchRegionPositions(regionCode) {
  if (regionDataCache.has(regionCode)) {
    return regionDataCache.get(regionCode)
  }
  if (regionPendingCache.has(regionCode)) {
    return regionPendingCache.get(regionCode)
  }

  const req = apiFetch(`/api/data/regions/${encodeURIComponent(regionCode)}.json`)
    .then((res) => {
      const items = res.items || []
      regionDataCache.set(regionCode, items)
      regionPendingCache.delete(regionCode)
      return items
    })
    .catch((err) => {
      regionPendingCache.delete(regionCode)
      throw err
    })

  regionPendingCache.set(regionCode, req)
  return req
}

export async function queryPositions(params, signal) {
  const {
    examYear = null,
    regions = [],
    cities = [],
    examCategory = '',
    minRecruit = 1,
    allRegionCodes = [],
    keyword = '',
    matchFilter = 'all',
    onlyUnlimitedMajor = false,
    sortBy = 'recruit_desc',
    page = 1,
    pageSize = 30,
    exportAll = false,
    profile = {},
  } = params

  if (!IS_SERVERLESS) {
    return apiFetch('/api/positions/search', {
      method: 'POST',
      signal,
      body: {
        exam_year: examYear,
        regions,
        cities,
        exam_category: examCategory,
        min_recruit: minRecruit,
        keyword,
        match_filter: matchFilter,
        only_unlimited_major: onlyUnlimitedMajor,
        sort_by: sortBy,
        page,
        page_size: pageSize,
        export_all: exportAll,
        profile,
      },
    })
  }

  // Serverless 模式：只加载选中的省份分片（全部时加载所有有数据的省份）
  const targetCodes = regions.length > 0 ? regions : allRegionCodes
  if (targetCodes.length === 0) {
    return {
      summary: { total: 0, matched: 0, review: 0, unmatched: 0 },
      filtered_total: 0,
      page: 1,
      page_size: pageSize,
      items: [],
    }
  }
  const chunks = await Promise.all(targetCodes.map((code) => fetchRegionPositions(code)))
  if (signal?.aborted) {
    const err = new Error('Aborted')
    err.name = 'AbortError'
    throw err
  }
  let rawRows = chunks.flat()

  if (examYear !== null && examYear !== undefined) {
    rawRows = rawRows.filter((r) => Number(r.exam_year) === Number(examYear))
  }

  if (cities.length > 0) {
    const citySet = new Set(cities)
    rawRows = rawRows.filter((r) => {
      const c = (r.city || '').trim() || '省直/未注明'
      return citySet.has(c)
    })
  }

  if (examCategory) {
    rawRows = rawRows.filter((r) => (r.exam_category || '').trim() === examCategory)
  }

  if (minRecruit > 1) {
    rawRows = rawRows.filter((r) => Number(r.recruit_count || 0) >= minRecruit)
  }

  const kw = keyword.trim().toLowerCase()
  if (kw) {
    rawRows = rawRows.filter((r) => {
      const hay = `${r.department || ''} ${r.position_name || ''} ${r.city || ''} ${r.major_raw || ''} ${r.remark || ''} ${r.position_code || ''} ${r.area_code || ''} ${r.exam_category || ''}`.toLowerCase()
      return hay.includes(kw)
    })
  }

  if (onlyUnlimitedMajor) {
    rawRows = rawRows.filter((r) => isUnlimitedMajorForEducation(r.major_raw, profile?.education || ''))
  }

  const evaluated = rawRows.map((r) => evaluatePositionLocal(r, profile))
  const summary = {
    total: evaluated.length,
    matched: 0,
    review: 0,
    unmatched: 0,
  }
  for (const item of evaluated) {
    if (item.match_status === 'matched') summary.matched++
    else if (item.match_status === 'review') summary.review++
    else if (item.match_status === 'unmatched') summary.unmatched++
  }

  const filtered =
    matchFilter === 'matched' || matchFilter === 'review' || matchFilter === 'unmatched'
      ? evaluated.filter((x) => x.match_status === matchFilter)
      : evaluated

  filtered.sort((a, b) => {
    const orderDiff = (STATUS_ORDER[a.match_status] ?? 2) - (STATUS_ORDER[b.match_status] ?? 2)
    if (orderDiff !== 0) return orderDiff
    if (sortBy === 'recruit_desc') return (Number(b.recruit_count) || 0) - (Number(a.recruit_count) || 0)
    return (a.id || 0) - (b.id || 0)
  })

  if (exportAll) {
    return {
      summary,
      filtered_total: filtered.length,
      page: 1,
      page_size: filtered.length,
      items: filtered.slice(0, 5000),
    }
  }

  const safePage = Math.max(1, page)
  const start = (safePage - 1) * pageSize
  return {
    summary,
    filtered_total: filtered.length,
    page: safePage,
    page_size: pageSize,
    items: filtered.slice(start, start + pageSize),
  }
}
