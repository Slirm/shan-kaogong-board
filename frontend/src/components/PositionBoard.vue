<template>
  <section class="board-wrap">
    <!-- 年份 + 省份 + 对应市区三级联动筛选栏 -->
    <div class="region-bar card">
      <!-- 招考年份独立选择框（严格隔离当前考季与往年参考） -->
      <div class="filter-row year-row">
        <span class="filter-label">招考年份</span>
        <div class="year-control-wrap">
          <select
            v-model.number="selectedYear"
            class="select year-select"
            aria-label="选择招考年份"
            @change="onYearChanged"
          >
            <option v-for="y in sortedYears" :key="y" :value="y">
              {{ y === defaultYear ? `${y}年（当前考季）` : `${y}年（往年参考）` }}
            </option>
          </select>
          <span v-if="selectedYear < defaultYear" class="badge badge-review year-badge">
            往年参考数据，报考请以 {{ defaultYear }} 年最新公告为准
          </span>
        </div>
      </div>

      <div class="filter-row province-row">
        <span class="filter-label">招考省份</span>
        <div class="region-pills" role="group" aria-label="选择招考省份">
          <button
            v-if="visibleRegions.length > 1"
            type="button"
            class="pill"
            :class="{ active: selectedRegions.length === 0 }"
            @click="clearRegions"
          >
            全部大省
          </button>
          <button
            v-for="r in visibleRegions"
            :key="r.code"
            type="button"
            class="pill"
            :class="{ active: selectedRegions.includes(r.code) }"
            @click="toggleRegion(r.code)"
          >
            {{ r.short }}
            <span class="pill-count">{{ r.position_count }}</span>
          </button>
        </div>
      </div>

      <!-- 市区选择（带「不限市区」选项，根据已选省份自动联动） -->
      <div class="filter-row city-row">
        <span class="filter-label">对应市区</span>
        <div v-if="availableCities.length > 0" class="region-pills" role="group" aria-label="选择招考市区">
          <button
            type="button"
            class="pill pill-city"
            :class="{ active: selectedCities.length === 0 }"
            @click="clearCities"
          >
            不限市区
          </button>
          <button
            v-for="c in availableCities"
            :key="c.key"
            type="button"
            class="pill pill-city"
            :class="{ active: selectedCities.includes(c.name) }"
            @click="toggleCity(c.name)"
          >
            {{ c.label }}
            <span class="pill-count">{{ c.position_count }}</span>
          </button>
        </div>
        <span v-else class="city-placeholder">
          {{ selectedRegions.length === 0 ? '先在上方点选任意省份，即可按对应市区/考区精细筛选（默认不限市区）' : '该地区暂无细分市区数据（默认不限）' }}
        </span>
      </div>
    </div>

    <!-- 三态筛选摘要 + 搜索与导出工具栏 -->
    <div class="toolbar card">
      <div class="status-tabs" role="tablist" aria-label="匹配状态筛选">
        <button
          type="button"
          class="stat-tab"
          :class="{ active: matchFilter === 'all' }"
          @click="matchFilter = 'all'"
        >
          <span>全部岗位</span>
          <strong>{{ summary.total }}</strong>
        </button>
        <button
          type="button"
          class="stat-tab stat-matched"
          :class="{ active: matchFilter === 'matched' }"
          @click="matchFilter = 'matched'"
        >
          <span>完全符合</span>
          <strong>{{ summary.matched }}</strong>
        </button>
        <button
          type="button"
          class="stat-tab stat-review"
          :class="{ active: matchFilter === 'review' }"
          @click="matchFilter = 'review'"
        >
          <span>存疑待核对</span>
          <strong>{{ summary.review }}</strong>
        </button>
        <button
          type="button"
          class="stat-tab stat-unmatched"
          :class="{ active: matchFilter === 'unmatched' }"
          @click="matchFilter = 'unmatched'"
        >
          <span>暂不符合</span>
          <strong>{{ summary.unmatched }}</strong>
        </button>
      </div>

      <div class="search-row">
        <input
          v-model="keyword"
          class="input search-input"
          type="search"
          placeholder="搜单位、岗位、城市、类别或代码..."
          aria-label="搜索岗位关键词"
        />
        <select
          v-model="selectedCategory"
          class="select category-select"
          aria-label="按考试类别筛选"
        >
          <option value="">不限考试类别</option>
          <option v-for="c in availableCategories" :key="c.name" :value="c.name">
            {{ c.name }} ({{ c.position_count }})
          </option>
        </select>
        <label class="checkbox-inline">
          <input v-model="onlyMultiRecruit" type="checkbox" />
          仅看招2人及以上
        </label>
        <label class="checkbox-inline">
          <input v-model="onlyUnlimitedMajor" type="checkbox" />
          只看不限专业
        </label>
        <div class="toolbar-actions">
          <button
            type="button"
            class="btn btn-sm btn-export"
            :disabled="exporting || filteredTotal === 0"
            @click="handleExportExcel"
          >
            {{ exporting ? '正在生成 Excel...' : `导出 Excel (${filteredTotal})` }}
          </button>
          <button type="button" class="btn btn-sm" @click="$emit('open-compare')">
            收藏对比 ({{ favoriteCount }})
          </button>
        </div>
      </div>

      <p v-if="exportNotice" class="export-notice" role="status" aria-live="polite">
        {{ exportNotice }}
      </p>
    </div>

    <!-- Modern Web Guidance: Responsive Table with container-type: inline-size & keyboard scrollable wrapper -->
    <div
      ref="tableAnchorRef"
      tabindex="0"
      role="region"
      aria-labelledby="positions-table-caption"
      class="table-wrapper"
    >
      <table class="positions-table">
        <caption id="positions-table-caption">
          {{ selectedYear }}年 · 共筛选出 {{ filteredTotal }} 个岗位（当前第 {{ page }} 页）
          <span v-if="selectedCities.length"> · 市区：{{ selectedCities.join('、') }}</span>
          <span v-if="selectedCategory"> · 类别：{{ selectedCategory }}</span>
          <span v-if="onlyMultiRecruit"> · 招录≥2人</span>
          <span v-if="loading"> · 正在更新...</span>
        </caption>
        <colgroup>
          <col class="col-dept" />
          <col class="col-region" />
          <col class="col-recruit" />
          <col class="col-major" />
          <col class="col-edu" />
          <col class="col-match" />
          <col class="col-ops" />
        </colgroup>
        <thead>
          <tr>
            <th scope="col">招录机关 / 职位名称</th>
            <th scope="col">地区与考试类别</th>
            <th scope="col">人数</th>
            <th scope="col">专业要求</th>
            <th scope="col">学历与硬条件</th>
            <th scope="col">匹配结果与备注提示</th>
            <th scope="col">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!loading && items.length === 0">
            <td colspan="7" class="empty-cell">
              没有找到符合当前筛选条件的岗位，试试放宽地区/市区或清空关键词。
            </td>
          </tr>
          <tr v-for="pos in items" :key="pos.id">
            <th scope="row">
              <div class="pos-title" :title="pos.position_name">{{ pos.position_name }}</div>
              <div class="pos-dept" :title="pos.department">{{ pos.department }}</div>
              <div
                v-if="pos.position_code || pos.area_code"
                class="pos-code"
                :title="[pos.position_code ? `职位代码：${pos.position_code}` : '', pos.area_code ? `地区代码：${pos.area_code}` : ''].filter(Boolean).join(' · ')"
              >
                <span v-if="pos.position_code" class="code-item">职位代码：{{ pos.position_code }}</span>
                <span v-if="pos.area_code" class="code-item">地区代码：{{ pos.area_code }}</span>
              </div>
            </th>
            <td>
              <div class="region-meta-badges">
                <span class="badge badge-primary">{{ pos.region_name }}</span>
                <span v-if="pos.exam_category" class="badge badge-category">{{ pos.exam_category }}</span>
              </div>
              <div class="cell-sub">{{ pos.city || '省直/通用' }} · {{ pos.exam_year }}{{ pos.exam_type }}</div>
            </td>
            <td>
              <span class="recruit-pill">
                <strong class="recruit-num">{{ pos.recruit_count }}</strong>
                <span class="recruit-unit">人</span>
              </span>
            </td>
            <td class="major-cell">
              <span v-if="isUnlimitedMajor(pos.major_raw)" class="badge badge-matched">
                不限专业
              </span>
              <div v-else class="major-tiers">
                <div v-for="(seg, idx) in splitMajorTiers(pos.major_raw)" :key="idx" class="major-tier-row">
                  <span v-if="seg.label" class="major-tier-label">{{ seg.label }}</span>
                  <span class="major-text">{{ seg.content }}</span>
                </div>
              </div>
            </td>
            <td class="edu-cell">
              <div class="edu-main">{{ pos.education }}</div>
              <div v-if="getExtraConds(pos).length" class="edu-chips">
                <span v-for="(cond, i) in getExtraConds(pos)" :key="i" class="edu-chip">{{ cond }}</span>
              </div>
            </td>
            <td class="match-cell">
              <div class="match-badges">
                <span v-if="pos.match_status === 'matched'" class="badge badge-matched">完全符合</span>
                <span v-else-if="pos.match_status === 'review'" class="badge badge-review">存疑待核对</span>
                <span v-else-if="pos.match_status === 'unmatched'" class="badge badge-unmatched">不符合</span>
                <span v-else class="badge badge-neutral">未填档案</span>
                <span v-for="flag in (pos.extracted_flags || []).slice(0, 3)" :key="flag" class="badge badge-neutral">
                  {{ flag }}
                </span>
              </div>
              <ul class="reason-list">
                <li v-for="(r, i) in pos.match_reasons" :key="`m${i}`" class="reason-ok">✓ {{ r }}</li>
                <li v-for="(r, i) in pos.review_reasons" :key="`r${i}`" class="reason-warn">⚠ {{ r }}</li>
                <li v-for="(r, i) in pos.fail_reasons" :key="`f${i}`" class="reason-fail">✕ {{ r }}</li>
              </ul>
            </td>
            <td>
              <div class="row-actions">
                <button type="button" class="btn btn-sm btn-detail" @click="$emit('inspect', pos)">详情</button>
                <button
                  type="button"
                  class="btn btn-sm"
                  :class="isFavorited(pos.id) ? 'btn-primary' : 'btn-fav'"
                  @click="$emit('toggle-favorite', pos)"
                >
                  {{ isFavorited(pos.id) ? '★ 已收藏' : '☆ 收藏' }}
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 升级版分页栏：每页条数切换 + 数字页码 + 快捷跳页 -->
    <div v-if="filteredTotal > 0" class="pagination-bar card">
      <div class="page-size-wrap">
        <label for="page-size-select" class="page-meta-label">每页显示</label>
        <select
          id="page-size-select"
          v-model.number="pageSize"
          class="select page-size-select"
          @change="onPageSizeChange"
        >
          <option :value="20">20 条</option>
          <option :value="30">30 条</option>
          <option :value="50">50 条</option>
          <option :value="100">100 条</option>
        </select>
        <span class="page-meta-label">共 {{ filteredTotal.toLocaleString() }} 条</span>
      </div>

      <nav v-if="totalPages > 1" class="pagination" aria-label="职位列表分页">
        <button
          type="button"
          class="btn btn-sm"
          :disabled="page <= 1"
          @click="goToPage(page - 1)"
        >
          上一页
        </button>

        <div class="page-numbers">
          <template v-for="(item, idx) in paginationItems" :key="idx">
            <span v-if="item === '...'" class="page-ellipsis" aria-hidden="true">…</span>
            <button
              v-else
              type="button"
              class="btn btn-sm page-num-btn"
              :class="{ 'btn-primary': item === page }"
              :aria-current="item === page ? 'page' : undefined"
              @click="goToPage(item)"
            >
              {{ item }}
            </button>
          </template>
        </div>

        <button
          type="button"
          class="btn btn-sm"
          :disabled="page >= totalPages"
          @click="goToPage(page + 1)"
        >
          下一页
        </button>
      </nav>

      <form v-if="totalPages > 1" class="page-jump-form" @submit.prevent="submitJumpPage">
        <label for="jump-page-input" class="page-meta-label">跳至</label>
        <input
          id="jump-page-input"
          v-model="jumpPageInput"
          type="number"
          min="1"
          :max="totalPages"
          class="input page-jump-input"
          :placeholder="String(page)"
        />
        <span class="page-meta-label">页</span>
        <button type="submit" class="btn btn-sm">跳转</button>
      </form>
    </div>

    <!-- 轻量悬浮「回到顶部」按钮 -->
    <button
      v-show="showBackTop"
      type="button"
      class="back-top-btn"
      aria-label="回到页面顶部"
      @click="scrollToPageTop"
    >
      ↑ 顶部
    </button>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { queryPositions } from '../services/dataService'
import { exportPositionsToExcel } from '../utils/exportExcel'

const FILTER_STORAGE_KEY = 'kaogong_board_filters_v1'

const props = defineProps({
  regions: { type: Array, default: () => [] },
  availableYears: { type: Array, default: () => [2027] },
  defaultYear: { type: Number, default: 2027 },
  profile: { type: Object, required: true },
  initialJump: { type: Object, default: null },
  favoriteCount: { type: Number, default: 0 },
  isFavorited: { type: Function, required: true },
})

defineEmits(['inspect', 'toggle-favorite', 'open-compare'])

const loadSavedFilters = () => {
  try {
    const raw = localStorage.getItem(FILTER_STORAGE_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

const saveFilters = () => {
  try {
    localStorage.setItem(
      FILTER_STORAGE_KEY,
      JSON.stringify({
        year: selectedYear.value,
        regions: selectedRegions.value,
        cities: selectedCities.value,
        isAllRegions: selectedRegions.value.length === 0,
      })
    )
  } catch {
    // 忽略隐私模式下 localStorage 写入失败
  }
}

const savedInit = loadSavedFilters()

const selectedYear = ref(props.defaultYear || 2027)
const selectedRegions = ref([])
const selectedCities = ref([])
const selectedCategory = ref('')
const keyword = ref('')
const matchFilter = ref('all')
const onlyUnlimitedMajor = ref(false)
const onlyMultiRecruit = ref(false)
const page = ref(1)
const pageSize = ref(30)
const jumpPageInput = ref('')
const tableAnchorRef = ref(null)
const showBackTop = ref(false)
const hasInitialized = ref(false)

const loading = ref(false)
const exporting = ref(false)
const exportNotice = ref('')
const items = ref([])
const filteredTotal = ref(0)
const summary = ref({ total: 0, matched: 0, review: 0, unmatched: 0 })

// 判断是否为“不限专业”（含「研究生：不限；本科：不限」等纯不限写法）
const isUnlimitedMajor = (raw) => {
  const s = (raw || '').trim()
  if (!s || s === '不限' || s === '不限专业') return true
  const stripped = s.replace(/(研究生|硕士|博士|本科|大专|专科|普通高校|全日制)[：:]/g, '').replace(/[；;、,，\s]/g, '')
  return /^(不限)+$/.test(stripped)
}

// 按「研究生：/本科：/大专：」等学历分段拆分专业要求，不折叠也清晰易读
const splitMajorTiers = (raw) => {
  const s = (raw || '').trim()
  if (!s) return []
  const parts = s.split(/[；;]+/).map((p) => p.trim()).filter(Boolean)
  return parts.map((p) => {
    const m = p.match(/^((?:研究生|硕士研究生|硕士|博士|本科|大专|专科)[^：:]{0,4})[：:]\s*(.*)$/)
    if (m) return { label: m[1], content: m[2] || '不限' }
    return { label: '', content: p }
  })
}

const getExtraConds = (pos) => {
  const out = []
  if (pos.fresh_grad_req && pos.fresh_grad_req !== '不限') out.push(pos.fresh_grad_req)
  if (pos.political_status && pos.political_status !== '不限') out.push(pos.political_status)
  if (pos.hukou_req && pos.hukou_req !== '不限') out.push(pos.hukou_req)
  return out
}

const sortedYears = computed(() => {
  const list = Array.isArray(props.availableYears) && props.availableYears.length > 0
    ? [...props.availableYears]
    : [props.defaultYear || 2027]
  return list.sort((a, b) => b - a)
})

const totalPages = computed(() => Math.max(1, Math.ceil(filteredTotal.value / pageSize.value)))

// 生成带省略号的页码序列，如 [1, '...', 3, 4, 5, '...', 37]
const paginationItems = computed(() => {
  const total = totalPages.value
  const cur = page.value
  if (total <= 7) {
    return Array.from({ length: total }, (_, i) => i + 1)
  }
  const items = [1]
  if (cur > 3) items.push('...')
  const start = Math.max(2, cur - 1)
  const end = Math.min(total - 1, cur + 1)
  for (let i = start; i <= end; i++) items.push(i)
  if (cur < total - 2) items.push('...')
  items.push(total)
  return items
})

const scrollToTableTop = () => {
  const el = tableAnchorRef.value
  if (!el) return
  const rect = el.getBoundingClientRect()
  const targetTop = Math.max(0, window.scrollY + rect.top - 72)
  window.scrollTo({ top: targetTop, behavior: 'smooth' })
}

const scrollToPageTop = () => {
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

const goToPage = (target) => {
  const next = Math.min(totalPages.value, Math.max(1, Number(target) || 1))
  if (next === page.value) return
  page.value = next
  scrollToTableTop()
}

const onPageSizeChange = () => {
  page.value = 1
  scrollToTableTop()
}

const submitJumpPage = () => {
  if (!jumpPageInput.value) return
  goToPage(jumpPageInput.value)
  jumpPageInput.value = ''
}

const onWindowScroll = () => {
  showBackTop.value = window.scrollY > 420
}

// 严格按当前选中的招考年份过滤并计算各省数据（该年份无数据的省份自动隐藏，绝不混入往年）
const visibleRegions = computed(() => {
  const yk = String(selectedYear.value)
  const out = []
  for (const r of props.regions) {
    const ym = r.years_meta?.[yk]
    if (ym && (ym.position_count || 0) > 0) {
      out.push({
        ...r,
        position_count: ym.position_count,
        recruit_total: ym.recruit_total || 0,
        cities: ym.cities || [],
        exam_categories: ym.exam_categories || [],
        scope_note: ym.scope_note || '全省',
      })
    }
  }
  return out
})

const allRegionCodes = computed(() => visibleRegions.value.map((r) => r.code))

// 根据所选省份动态计算对应市区列表
const availableCities = computed(() => {
  if (selectedRegions.value.length === 0) return []
  const multi = selectedRegions.value.length > 1
  const out = []
  for (const reg of visibleRegions.value) {
    if (!selectedRegions.value.includes(reg.code)) continue
    for (const c of reg.cities || []) {
      out.push({
        key: `${reg.code}:${c.name}`,
        name: c.name,
        label: multi ? `${reg.short}·${c.name}` : c.name,
        position_count: c.position_count,
      })
    }
  }
  return out
})

// 根据所选省份动态聚合考试类别下拉选项
const availableCategories = computed(() => {
  const targetRegs =
    selectedRegions.value.length > 0
      ? visibleRegions.value.filter((r) => selectedRegions.value.includes(r.code))
      : visibleRegions.value
  const counts = new Map()
  for (const reg of targetRegs) {
    for (const cat of reg.exam_categories || []) {
      counts.set(cat.name, (counts.get(cat.name) || 0) + (cat.position_count || 0))
    }
  }
  return Array.from(counts.entries())
    .map(([name, position_count]) => ({ name, position_count }))
    .sort((a, b) => b.position_count - a.position_count || a.name.localeCompare(b.name, 'zh-CN'))
})

const FILTER_LABELS = {
  all: '全部岗位',
  matched: '完全符合',
  review: '存疑待核对',
  unmatched: '暂不符合',
}

let debounceTimer = null
let noticeTimer = null
let activeController = null

const applyJumpTarget = (target) => {
  if (!target?.code) return false
  if (target.year && sortedYears.value.includes(Number(target.year))) {
    selectedYear.value = Number(target.year)
  } else {
    const reg = props.regions.find((r) => r.code === target.code)
    const years = Object.keys(reg?.years_meta || {})
      .map(Number)
      .filter((y) => (reg.years_meta[String(y)]?.position_count || 0) > 0)
      .sort((a, b) => b - a)
    if (years.length > 0) selectedYear.value = years[0]
  }
  selectedRegions.value = [target.code]
  selectedCities.value = []
  selectedCategory.value = ''
  page.value = 1
  hasInitialized.value = true
  saveFilters()
  return true
}

// 初始化默认年份与首屏默认单省（优先响应公告跳转，其次恢复 localStorage 记忆，首次访问默认选第 1 个省份防手机卡顿）
const applyInitialSelection = () => {
  if (hasInitialized.value || props.regions.length === 0) return

  if (applyJumpTarget(props.initialJump)) return

  const validYears = sortedYears.value
  if (savedInit?.year && validYears.includes(Number(savedInit.year))) {
    selectedYear.value = Number(savedInit.year)
  } else {
    selectedYear.value = props.defaultYear || validYears[0] || 2027
  }

  const vis = visibleRegions.value
  const visSet = new Set(vis.map((r) => r.code))

  if (savedInit?.isAllRegions && vis.length > 1) {
    selectedRegions.value = []
    selectedCities.value = []
  } else if (Array.isArray(savedInit?.regions) && savedInit.regions.length > 0) {
    const validSaved = savedInit.regions.filter((c) => visSet.has(c))
    if (validSaved.length > 0) {
      selectedRegions.value = validSaved
      const validCitySet = new Set(availableCities.value.map((c) => c.name))
      selectedCities.value = (savedInit.cities || []).filter((c) => validCitySet.has(c))
    } else if (vis.length > 0) {
      selectedRegions.value = [vis[0].code]
      selectedCities.value = []
    }
  } else if (vis.length > 0) {
    // 首次访问默认只加载第 1 个省，首屏响应更快
    selectedRegions.value = [vis[0].code]
    selectedCities.value = []
  }

  hasInitialized.value = true
  saveFilters()
}

watch(
  () => [props.regions, props.defaultYear],
  () => {
    applyInitialSelection()
  },
  { immediate: true }
)

watch(
  () => props.initialJump,
  (target) => {
    applyJumpTarget(target)
  }
)

const onYearChanged = () => {
  const vis = visibleRegions.value
  const visSet = new Set(vis.map((r) => r.code))
  const kept = selectedRegions.value.filter((c) => visSet.has(c))
  if (kept.length > 0) {
    selectedRegions.value = kept
  } else if (vis.length > 0) {
    selectedRegions.value = [vis[0].code]
  } else {
    selectedRegions.value = []
  }
  selectedCities.value = []
  selectedCategory.value = ''
  page.value = 1
  saveFilters()
}

// 当所选省份变化时，自动剔除不属于当前省份的市区选择
watch(availableCities, (list) => {
  const valid = new Set(list.map((c) => c.name))
  const kept = selectedCities.value.filter((c) => valid.has(c))
  if (kept.length !== selectedCities.value.length) {
    selectedCities.value = kept
  }
})

// 当所选省份/年份变化时，自动重置已失效的考试类别
watch(availableCategories, (list) => {
  if (!selectedCategory.value) return
  if (!list.some((c) => c.name === selectedCategory.value)) {
    selectedCategory.value = ''
  }
})

const toggleRegion = (code) => {
  const idx = selectedRegions.value.indexOf(code)
  if (idx >= 0) {
    // 若仅剩 1 个省份时取消勾选：多省考季下切为全部大省，单省考季下保持选中
    if (selectedRegions.value.length === 1 && visibleRegions.value.length <= 1) return
    selectedRegions.value.splice(idx, 1)
  } else {
    selectedRegions.value.push(code)
  }
  page.value = 1
  saveFilters()
}

const clearRegions = () => {
  selectedRegions.value = []
  selectedCities.value = []
  page.value = 1
  saveFilters()
}

const toggleCity = (cityName) => {
  const idx = selectedCities.value.indexOf(cityName)
  if (idx >= 0) selectedCities.value.splice(idx, 1)
  else selectedCities.value.push(cityName)
  page.value = 1
  saveFilters()
}

const clearCities = () => {
  selectedCities.value = []
  page.value = 1
  saveFilters()
}

const buildQueryParams = (extra = {}) => ({
  examYear: selectedYear.value,
  regions: selectedRegions.value,
  cities: selectedCities.value,
  examCategory: selectedCategory.value,
  minRecruit: onlyMultiRecruit.value ? 2 : 1,
  allRegionCodes: allRegionCodes.value,
  keyword: keyword.value,
  matchFilter: matchFilter.value,
  onlyUnlimitedMajor: onlyUnlimitedMajor.value,
  page: page.value,
  pageSize: pageSize.value,
  profile: { ...props.profile },
  ...extra,
})

const fetchPositions = async () => {
  if (!hasInitialized.value && props.regions.length > 0) {
    applyInitialSelection()
  }
  if (visibleRegions.value.length === 0) {
    items.value = []
    filteredTotal.value = 0
    summary.value = { total: 0, matched: 0, review: 0, unmatched: 0 }
    return
  }

  if (activeController) activeController.abort()
  activeController = new AbortController()
  loading.value = true

  try {
    const res = await queryPositions(buildQueryParams(), activeController.signal)
    items.value = res.items || []
    filteredTotal.value = res.filtered_total || 0
    summary.value = res.summary || { total: 0, matched: 0, review: 0, unmatched: 0 }
  } catch (err) {
    if (err.name !== 'AbortError') {
      console.error(err)
    }
  } finally {
    loading.value = false
  }
}

const scheduleFetch = () => {
  clearTimeout(debounceTimer)
  debounceTimer = setTimeout(fetchPositions, 200)
}

const handleExportExcel = async () => {
  if (exporting.value || filteredTotal.value === 0) return
  exporting.value = true
  exportNotice.value = ''
  clearTimeout(noticeTimer)
  try {
    const res = await queryPositions(buildQueryParams({ exportAll: true }))
    const rows = res.items || []
    const label = FILTER_LABELS[matchFilter.value] || '筛选结果'
    const regionTag =
      selectedRegions.value.length > 0
        ? visibleRegions.value
            .filter((r) => selectedRegions.value.includes(r.code))
            .map((r) => r.short)
            .join('_')
        : '全地区'
    const cityTag = selectedCities.value.length > 0 ? `_${selectedCities.value.slice(0, 2).join('_')}` : ''
    const { fileName, count } = await exportPositionsToExcel(
      rows,
      `考公选岗_${selectedYear.value}_${regionTag}${cityTag}_${label}`
    )
    exportNotice.value = `已导出 ${count} 条岗位到「${fileName}」（职位代码、地区代码已保留文本格式防乱码）`
    noticeTimer = setTimeout(() => {
      exportNotice.value = ''
    }, 5000)
  } catch (err) {
    exportNotice.value = `导出失败：${err.message || '请稍后重试'}`
  } finally {
    exporting.value = false
  }
}

watch(
  [selectedYear, selectedRegions, selectedCities, selectedCategory, matchFilter, onlyUnlimitedMajor, onlyMultiRecruit, page, pageSize, allRegionCodes],
  () => fetchPositions(),
  { deep: true }
)

watch(
  [selectedCategory, onlyMultiRecruit, onlyUnlimitedMajor],
  () => {
    page.value = 1
  }
)

watch(
  [keyword, () => ({ ...props.profile })],
  () => {
    page.value = 1
    scheduleFetch()
  },
  { deep: true, immediate: true }
)

onMounted(() => {
  window.addEventListener('scroll', onWindowScroll, { passive: true })
})

onBeforeUnmount(() => {
  window.removeEventListener('scroll', onWindowScroll)
  clearTimeout(debounceTimer)
  clearTimeout(noticeTimer)
  if (activeController) activeController.abort()
})

defineExpose({ refresh: fetchPositions })
</script>

<style scoped>
.board-wrap {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.region-bar {
  padding: 12px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.filter-row {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.year-row {
  align-items: center;
  padding-bottom: 10px;
  border-bottom: 1px dashed var(--border);
}

.year-row .filter-label {
  padding-top: 0;
}

.year-control-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
  flex: 1;
}

.year-select {
  width: auto;
  min-width: 215px;
  white-space: nowrap;
}

.year-badge {
  font-size: 0.78rem;
}

.city-row {
  padding-top: 10px;
  border-top: 1px dashed var(--border);
}

.filter-label {
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--text-muted);
  white-space: nowrap;
  padding-top: 6px;
  min-width: 56px;
}

.city-placeholder {
  font-size: 0.82rem;
  color: var(--text-muted);
  padding-top: 5px;
}

.region-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  flex: 1;
}

.pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border: 1px solid var(--border-strong);
  border-radius: 999px;
  background: var(--surface);
  color: var(--text);
  font-size: 0.85rem;
  cursor: pointer;
  transition: all 0.15s;
}

.pill-city {
  padding: 4px 11px;
  font-size: 0.8rem;
}

.pill.active {
  background: var(--primary);
  border-color: var(--primary);
  color: var(--primary-ink);
}

.pill-count {
  font-size: 0.74rem;
  opacity: 0.78;
}

@media (max-width: 640px) {
  .filter-row {
    flex-direction: column;
    gap: 6px;
  }
  .filter-label {
    padding-top: 0;
  }
}

.toolbar {
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.status-tabs {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

@media (max-width: 640px) {
  .status-tabs {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.stat-tab {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 16px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: var(--surface-muted);
  color: var(--text-secondary);
  cursor: pointer;
  font-size: 0.85rem;
  font-weight: 500;
  transition: border-color 0.15s, background-color 0.15s, transform 0.15s, box-shadow 0.15s;
}

.stat-tab:hover {
  border-color: var(--border-strong);
  transform: translateY(-1px);
}

.stat-tab strong {
  font-size: 1.2rem;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  color: var(--text);
}

.stat-tab.active {
  border-color: color-mix(in srgb, var(--primary) 60%, transparent);
  background: var(--primary-soft);
  color: var(--primary);
  box-shadow: 0 2px 10px color-mix(in srgb, var(--primary) 16%, transparent);
}

.stat-tab.active strong {
  color: inherit;
}

.stat-matched.active {
  border-color: color-mix(in srgb, var(--success) 55%, transparent);
  background: var(--success-bg);
  color: var(--success);
  box-shadow: 0 2px 10px color-mix(in srgb, var(--success) 14%, transparent);
}

.stat-review.active {
  border-color: color-mix(in srgb, var(--warning) 55%, transparent);
  background: var(--warning-bg);
  color: var(--warning);
  box-shadow: 0 2px 10px color-mix(in srgb, var(--warning) 14%, transparent);
}

.stat-unmatched.active {
  border-color: color-mix(in srgb, var(--danger) 55%, transparent);
  background: var(--danger-bg);
  color: var(--danger);
  box-shadow: 0 2px 10px color-mix(in srgb, var(--danger) 14%, transparent);
}

.search-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.search-input {
  flex: 1;
  min-width: 180px;
}

.category-select {
  width: 180px;
  min-width: 150px;
}

@media (max-width: 640px) {
  .search-input,
  .category-select,
  .year-select {
    flex-basis: 100%;
    width: 100%;
    min-width: 0;
  }
}

.checkbox-inline {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 0.86rem;
  cursor: pointer;
  user-select: none;
  white-space: nowrap;
}

.toolbar-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.btn-export {
  border-color: color-mix(in srgb, var(--success) 40%, transparent);
  background: var(--success-bg);
  color: var(--success);
}

.btn-export:hover:not(:disabled) {
  border-color: var(--success);
  filter: brightness(0.96);
}

.export-notice {
  margin: 0;
  padding: 8px 12px;
  border-radius: var(--radius-sm);
  background: var(--success-bg);
  color: var(--success);
  font-size: 0.82rem;
}

.pos-title {
  color: var(--text);
  font-size: 0.92rem;
  line-height: 1.42;
  word-break: break-word;
}

.pos-dept {
  font-weight: 400;
  color: var(--text-secondary);
  font-size: 0.82rem;
  line-height: 1.42;
  margin-top: 3px;
  word-break: break-word;
}

.pos-code {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 10px;
  font-weight: 400;
  color: var(--text-muted);
  font-size: 0.75rem;
  line-height: 1.45;
  margin-top: 5px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}

.code-item {
  white-space: nowrap;
}

.region-meta-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  align-items: center;
}

.cell-sub {
  font-size: 0.78rem;
  color: var(--text-muted);
  margin-top: 4px;
}

.recruit-pill {
  display: inline-flex;
  align-items: baseline;
  justify-content: center;
  gap: 2px;
  min-width: 46px;
  padding: 3px 9px;
  border-radius: 999px;
  background: var(--primary-soft);
  border: 1px solid color-mix(in srgb, var(--primary) 24%, transparent);
  font-variant-numeric: tabular-nums;
}

.recruit-num {
  font-size: 0.96rem;
  font-weight: 700;
  color: var(--primary);
  line-height: 1.2;
}

.recruit-unit {
  font-size: 0.72rem;
  color: var(--text-muted);
}

.major-cell {
  min-width: 0;
}

.major-tiers {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.major-tier-row {
  display: flex;
  align-items: baseline;
  gap: 6px;
  line-height: 1.5;
}

.major-tier-label {
  flex-shrink: 0;
  padding: 1px 6px;
  border-radius: 5px;
  background: var(--surface-muted);
  border: 1px solid var(--border);
  font-size: 0.72rem;
  font-weight: 600;
  color: var(--text-muted);
}

.major-text {
  font-size: 0.84rem;
  line-height: 1.5;
  color: var(--text-secondary);
  word-break: break-word;
  white-space: normal;
}

.edu-cell {
  min-width: 0;
}

.edu-main {
  font-weight: 500;
  color: var(--text);
  font-size: 0.85rem;
}

.edu-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 6px;
}

.edu-chip {
  display: inline-block;
  padding: 2px 7px;
  border-radius: 6px;
  background: var(--surface-muted);
  border: 1px solid var(--border);
  font-size: 0.73rem;
  color: var(--text-muted);
  line-height: 1.35;
}

.match-cell {
  min-width: 0;
}

.match-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.reason-list {
  margin: 6px 0 0;
  padding: 0;
  list-style: none;
  font-size: 0.78rem;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.reason-ok { color: var(--success); }
.reason-warn { color: var(--warning); }
.reason-fail { color: var(--danger); }

.row-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: nowrap;
}

.btn-detail,
.btn-fav {
  white-space: nowrap;
  padding: 5px 9px;
}

.empty-cell {
  text-align: center;
  padding: 36px 16px !important;
  color: var(--text-muted);
}

.pagination-bar {
  padding: 12px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.page-size-wrap,
.page-jump-form {
  display: flex;
  align-items: center;
  gap: 8px;
}

.page-meta-label {
  font-size: 0.82rem;
  color: var(--text-muted);
  white-space: nowrap;
}

.page-size-select {
  width: auto;
  min-width: 96px;
  padding: 5px 10px;
  font-size: 0.82rem;
}

.pagination {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.page-numbers {
  display: flex;
  align-items: center;
  gap: 4px;
}

.page-num-btn {
  min-width: 34px;
  padding: 5px 8px;
  justify-content: center;
  font-variant-numeric: tabular-nums;
}

.page-ellipsis {
  padding: 0 4px;
  color: var(--text-muted);
  font-size: 0.85rem;
}

.page-jump-input {
  width: 64px;
  padding: 5px 8px;
  text-align: center;
  font-size: 0.82rem;
  font-variant-numeric: tabular-nums;
}

.back-top-btn {
  position: fixed;
  right: 24px;
  bottom: 28px;
  z-index: 20;
  padding: 9px 14px;
  border-radius: 999px;
  border: 1px solid var(--border-strong);
  background: var(--topbar-bg);
  backdrop-filter: blur(8px);
  color: var(--text);
  font-size: 0.82rem;
  font-weight: 600;
  cursor: pointer;
  box-shadow: var(--shadow-md);
  transition: transform 0.15s, border-color 0.15s, color 0.15s;
}

.back-top-btn:hover {
  transform: translateY(-2px);
  border-color: var(--primary);
  color: var(--primary);
}

@media (max-width: 760px) {
  .pagination-bar {
    justify-content: center;
  }
  .back-top-btn {
    right: 14px;
    bottom: 18px;
    padding: 8px 12px;
  }
}
</style>
