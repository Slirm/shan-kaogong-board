<template>
  <section class="ann-wrap">
    <div class="ann-header">
      <div>
        <h2>考公大省招考公告与官网入口</h2>
        <p class="ann-sub">
          每个省份精选当季主招考公告原文（直达正文核对报考细则），并附官方招考大厅兜底入口
        </p>
      </div>
      <div class="ann-filters">
        <select
          v-model="selectedRegion"
          class="select region-filter"
          aria-label="按地区筛选公告"
        >
          <option value="">全部已发布地区</option>
          <option v-for="r in publishedRegions" :key="r.code" :value="r.code">
            {{ r.short }}（{{ r.name }}）
          </option>
        </select>
      </div>
    </div>

    <!-- 已发布当季主公告卡片 -->
    <div v-if="filteredCards.length > 0" class="ann-grid">
      <article v-for="card in filteredCards" :key="`${card.region_code}-${card.exam_year}`" class="card ann-card">
        <div class="ann-top">
          <span class="badge badge-primary">
            {{ card.region_name }} · {{ card.exam_year }}{{ card.exam_type }}
          </span>
          <span class="badge" :class="statusBadge(card.status)">{{ card.status }}</span>
        </div>

        <h3>{{ card.title }}</h3>

        <dl class="ann-meta">
          <div>
            <dt>报名时间</dt>
            <dd>{{ card.apply_start && card.apply_end ? `${card.apply_start} ~ ${card.apply_end}` : '详见公告原文' }}</dd>
          </div>
          <div>
            <dt>笔试日期</dt>
            <dd>{{ card.exam_date || '详见公告原文' }}</dd>
          </div>
          <div>
            <dt>计划招录</dt>
            <dd>
              {{ card.displayRecruit ? `${card.displayRecruit.toLocaleString()} 人` : '详见公告原文' }}
              <span v-if="card.positionCount > 0" class="meta-sub">（{{ card.positionCount.toLocaleString() }} 岗）</span>
            </dd>
          </div>
        </dl>

        <div class="ann-actions">
          <div class="ann-btn-group">
            <button
              v-if="card.positionCount > 0"
              type="button"
              class="btn btn-primary btn-sm"
              @click="$emit('jump-region', { code: card.region_code, year: card.exam_year })"
            >
              筛选该省岗位
            </button>
            <a
              v-if="card.source_url"
              :href="card.source_url"
              target="_blank"
              rel="noopener noreferrer"
              class="btn btn-sm"
            >
              公告原文 ↗
            </a>
          </div>
          <a
            v-if="card.portal_url"
            :href="card.portal_url"
            target="_blank"
            rel="noopener noreferrer"
            class="portal-link"
          >
            官网大厅 ↗
          </a>
        </div>
      </article>
    </div>

    <div v-else class="card empty-ann">
      当前筛选条件下暂无已收录公告。
    </div>

    <!-- 当前考季尚未发布/暂未收录的省份：提供官网大厅直达 -->
    <section v-if="!selectedRegion && pendingRegions.length > 0" class="pending-section">
      <div class="pending-header">
        <h3>{{ currentYear }}年暂未发布或待补充地区 · 官网大厅直达</h3>
        <p>以下地区暂未发布 {{ currentYear }} 年省考职位表或需官网核查，可直接前往官方招考大厅关注最新通知</p>
      </div>
      <div class="pending-grid">
        <article v-for="reg in pendingRegions" :key="reg.code" class="card pending-card">
          <div class="pending-top">
            <strong>{{ reg.name }}</strong>
            <span class="badge badge-neutral">
              {{ reg.code === 'guokao' ? '官网查公告' : `${currentYear}暂未发布` }}
            </span>
          </div>
          <p class="pending-hint">{{ reg.hint }}</p>
          <div class="pending-actions">
            <a
              v-if="reg.portal_url"
              :href="reg.portal_url"
              target="_blank"
              rel="noopener noreferrer"
              class="btn btn-sm"
            >
              进入官网大厅 ↗
            </a>
          </div>
        </article>
      </div>
    </section>
  </section>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const props = defineProps({
  announcements: { type: Array, default: () => [] },
  regions: { type: Array, default: () => [] },
  defaultYear: { type: Number, default: 2027 },
})

defineEmits(['jump-region'])

const selectedRegion = ref('')
const currentYear = computed(() => Number(props.defaultYear || 2027))

// 为每个省份在当前考季精选 1 条核心主招考公告（优先「考试录用公务员」，排除遴选/选调刷屏）
const coreCardsForYear = computed(() => {
  const y = currentYear.value
  const grouped = new Map()
  for (const a of props.announcements) {
    if (Number(a.exam_year) !== y) continue
    const list = grouped.get(a.region_code) || []
    list.push(a)
    grouped.set(a.region_code, list)
  }

  const scoreTitle = (item) => {
    const t = item.title || ''
    let score = 0
    if (t.includes('考试录用公务员')) score += 100
    if (t.includes('招考') || t.includes('公告')) score += 20
    if (t.includes('选调') || t.includes('遴选')) score -= 80
    if (item.apply_start) score += 10
    if (item.total_recruit > 0) score += 10
    return score
  }

  const cards = []
  for (const reg of props.regions) {
    const list = grouped.get(reg.code)
    if (!list || list.length === 0) continue
    const best = [...list].sort((a, b) => scoreTitle(b) - scoreTitle(a) || (b.id || 0) - (a.id || 0))[0]
    const ym = reg.years_meta?.[String(y)]
    const positionCount = ym?.position_count || 0
    const displayRecruit = best.total_recruit > 0 ? best.total_recruit : (ym?.recruit_total || 0)
    cards.push({
      ...best,
      portal_url: reg.portal_url || '',
      positionCount,
      displayRecruit,
    })
  }
  return cards
})

const publishedRegions = computed(() => {
  const codes = new Set(coreCardsForYear.value.map((c) => c.region_code))
  return props.regions.filter((r) => codes.has(r.code))
})

watch(publishedRegions, (list) => {
  if (selectedRegion.value && !list.some((r) => r.code === selectedRegion.value)) {
    selectedRegion.value = ''
  }
})

const filteredCards = computed(() => {
  if (!selectedRegion.value) return coreCardsForYear.value
  return coreCardsForYear.value.filter((c) => c.region_code === selectedRegion.value)
})

const pendingRegions = computed(() => {
  const publishedSet = new Set(coreCardsForYear.value.map((c) => c.region_code))
  const curY = currentYear.value
  return props.regions
    .filter((r) => !publishedSet.has(r.code))
    .map((r) => {
      let hint = `往年多在春季联考窗口发布，可进入官方大厅关注 ${curY} 年最新招考公告。`
      if (r.code === 'hainan') {
        hint = `海南省考历年多在次年 1 月中旬发布，可进入官方招考大厅关注 ${curY} 年最新动态。`
      } else if (r.code === 'henan') {
        hint = `河南省考历年多在次年 1 月发布，可进入河南人事考试网大厅关注最新动态。`
      } else if (r.code === 'guokao') {
        hint = `国家公务员局专题页可查看最新国考公告、招考简章及官方报名入口。`
      }
      return {
        ...r,
        hint,
      }
    })
})

const statusBadge = (s) => {
  if (s === '报名中') return 'badge-matched'
  if (s === '即将开始' || s === '即将发布') return 'badge-review'
  return 'badge-neutral'
}
</script>

<style scoped>
.ann-wrap {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.ann-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.ann-header h2 {
  margin: 0;
  font-size: 1.1rem;
}

.ann-sub {
  margin: 4px 0 0;
  font-size: 0.84rem;
  color: var(--text-muted);
}

.ann-filters {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.year-filter {
  width: 185px;
}

.region-filter {
  width: 185px;
}

.ann-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 14px;
}

.ann-card {
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.ann-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.ann-card h3 {
  margin: 0;
  font-size: 0.98rem;
  line-height: 1.45;
}

.ann-meta {
  margin: 0;
  padding: 10px 12px;
  background: var(--surface-muted);
  border-radius: var(--radius-sm);
  display: grid;
  gap: 6px;
  font-size: 0.84rem;
}

.ann-meta > div {
  display: flex;
  justify-content: space-between;
  gap: 8px;
}

.ann-meta dt {
  color: var(--text-muted);
}

.ann-meta dd {
  margin: 0;
  font-weight: 500;
  text-align: right;
}

.meta-sub {
  font-weight: 400;
  font-size: 0.78rem;
  color: var(--text-muted);
}

.ann-actions {
  margin-top: auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding-top: 6px;
  flex-wrap: wrap;
}

.ann-btn-group {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.portal-link,
.portal-link-btn {
  font-size: 0.8rem;
  color: var(--text-muted);
  text-decoration: none;
  background: transparent;
  border: none;
  padding: 2px 4px;
  cursor: pointer;
  transition: color 0.15s;
}

.portal-link:hover,
.portal-link-btn:hover {
  color: var(--primary);
  text-decoration: underline;
}

.empty-ann {
  padding: 36px 16px;
  text-align: center;
  color: var(--text-muted);
  font-size: 0.9rem;
}

.pending-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-top: 4px;
  border-top: 1px dashed var(--border);
}

.pending-header h3 {
  margin: 0;
  font-size: 0.96rem;
}

.pending-header p {
  margin: 4px 0 0;
  font-size: 0.82rem;
  color: var(--text-muted);
}

.pending-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 12px;
}

.pending-card {
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.pending-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.pending-hint {
  margin: 0;
  font-size: 0.8rem;
  line-height: 1.5;
  color: var(--text-secondary);
}

.pending-actions {
  margin-top: auto;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  padding-top: 4px;
}

@media (max-width: 640px) {
  .ann-filters {
    width: 100%;
  }
  .year-filter,
  .region-filter {
    flex: 1;
    width: auto;
    min-width: 140px;
  }
}
</style>
