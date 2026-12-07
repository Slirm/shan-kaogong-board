<template>
  <!-- Modern Web Guidance: native <dialog> with closedby="any", no role="dialog" or aria-modal -->
  <dialog ref="dialogRef" class="app-dialog" closedby="any" :aria-labelledby="titleId">
    <div class="dialog-header">
      <div>
        <h1 :id="titleId">
          {{ mode === 'compare' ? `收藏岗位对比（${compareItems.length} 个）` : position?.position_name || '岗位详情' }}
        </h1>
        <p v-if="mode === 'detail' && position" class="dialog-sub">
          {{ position.region_name }} · {{ position.city || '省直/未注明' }} · {{ position.department }}
        </p>
      </div>
      <button type="button" class="btn btn-ghost btn-sm" aria-label="关闭弹窗" @click="close">✕</button>
    </div>

    <div class="dialog-body">
      <template v-if="mode === 'detail' && position">
        <div class="status-banner" :class="`banner-${position.match_status}`">
          <strong>{{ statusText(position.match_status) }}</strong>
          <ul v-if="position.match_reasons?.length || position.review_reasons?.length || position.fail_reasons?.length">
            <li v-for="(r, idx) in position.match_reasons" :key="`m-${idx}`">✓ {{ r }}</li>
            <li v-for="(r, idx) in position.review_reasons" :key="`r-${idx}`">⚠ {{ r }}</li>
            <li v-for="(r, idx) in position.fail_reasons" :key="`f-${idx}`">✕ {{ r }}</li>
          </ul>
        </div>

        <dl class="detail-grid">
          <div><dt>考试类别</dt><dd><strong>{{ position.exam_category || '未注明' }}</strong></dd></div>
          <div><dt>招考人数</dt><dd><strong>{{ position.recruit_count }} 人</strong></dd></div>
          <div><dt>地区代码</dt><dd class="mono-val">{{ position.area_code || '—' }}</dd></div>
          <div><dt>单位代码</dt><dd class="mono-val">{{ position.unit_code || '—' }}</dd></div>
          <div><dt>职位代码</dt><dd class="mono-val">{{ position.position_code || '—' }}</dd></div>
          <div><dt>招考年度与类型</dt><dd>{{ position.exam_year }}年 {{ position.exam_type }}</dd></div>
          <div><dt>学历 / 学位</dt><dd>{{ position.education }} / {{ position.degree }}</dd></div>
          <div><dt>政治面貌</dt><dd>{{ position.political_status }}</dd></div>
          <div><dt>应届要求</dt><dd>{{ position.fresh_grad_req }}</dd></div>
          <div><dt>基层工作经历</dt><dd>{{ position.work_exp_req }}</dd></div>
          <div><dt>户籍 / 性别</dt><dd>{{ position.hukou_req }} / {{ position.gender_req }}</dd></div>
          <div v-if="parsedRemarkInfo.jobIntro" class="detail-span-full">
            <dt>职位简介</dt>
            <dd class="intro-val">{{ parsedRemarkInfo.jobIntro }}</dd>
          </div>
        </dl>

        <div class="detail-block">
          <h3>专业要求</h3>
          <div class="major-group-list">
            <div v-for="(seg, idx) in parsedMajorSegments" :key="idx" class="major-group-item">
              <span v-if="seg.tag" class="badge badge-primary">{{ seg.tag }}</span>
              <span class="major-group-text">{{ seg.text }}</span>
            </div>
          </div>
        </div>

        <div class="detail-block">
          <h3>备注与其他隐性条件</h3>
          <div v-if="position.extracted_flags?.length" class="flag-row">
            <span v-for="flag in position.extracted_flags" :key="flag" class="badge badge-review">{{ flag }}</span>
          </div>
          <p class="remark-text">{{ parsedRemarkInfo.cleanRemark || '无特殊附加备注' }}</p>
        </div>
      </template>

      <template v-else-if="mode === 'compare'">
        <p v-if="!compareItems.length" class="empty-tip">你还没有收藏任何岗位，点击列表中的「收藏」即可加入对比。</p>
        <div v-else class="compare-list">
          <article v-for="item in compareItems" :key="item.id" class="compare-card">
            <div class="compare-top">
              <div>
                <strong>{{ item.department }}</strong>
                <div class="compare-pos">{{ item.position_name }}（{{ item.recruit_count }}人）</div>
              </div>
              <button type="button" class="btn btn-ghost btn-sm" @click="$emit('remove-favorite', item)">移除</button>
            </div>
            <div class="compare-meta">
              <span><b>地区与类别：</b>{{ item.region_name }} {{ item.city }} {{ item.exam_category ? `· ${item.exam_category}` : '' }}</span>
              <span><b>代码信息：</b>职位代码 {{ item.position_code || '—' }} {{ item.area_code ? ` / 地区代码 ${item.area_code}` : '' }}</span>
              <span><b>学历：</b>{{ item.education }}</span>
              <span><b>专业：</b>{{ item.major_raw }}</span>
              <span><b>户籍：</b>{{ item.hukou_req }}</span>
              <span><b>备注：</b>{{ item.remark || '无' }}</span>
            </div>
          </article>
        </div>
      </template>
    </div>

    <div class="dialog-footer">
      <button
        v-if="mode === 'detail' && position"
        type="button"
        class="btn"
        @click="$emit('toggle-favorite', position)"
      >
        {{ isFavorited ? '已收藏（取消）' : '加入收藏对比' }}
      </button>
      <button
        v-if="mode === 'compare' && compareItems.length"
        type="button"
        class="btn"
        :disabled="exportingCompare"
        @click="exportCompare"
      >
        {{ exportingCompare ? '正在导出...' : `导出收藏 Excel (${compareItems.length})` }}
      </button>
      <form method="dialog">
        <button type="submit" class="btn btn-primary" autofocus>关闭</button>
      </form>
    </div>
  </dialog>
</template>

<script setup>
import { computed, ref, useId } from 'vue'
import { useDialogLightDismiss } from '../composables/useDialog'
import { exportPositionsToExcel } from '../utils/exportExcel'

const props = defineProps({
  mode: { type: String, default: 'detail' }, // detail | compare
  position: { type: Object, default: null },
  compareItems: { type: Array, default: () => [] },
  isFavorited: { type: Boolean, default: false },
})

const emit = defineEmits(['toggle-favorite', 'remove-favorite', 'closed'])

const dialogRef = ref(null)
const titleId = useId()
const exportingCompare = ref(false)

const parsedRemarkInfo = computed(() => {
  const raw = String(props.position?.remark || '').trim()
  if (!raw) return { jobIntro: '', cleanRemark: '' }

  const introParts = []
  const remarkLines = []
  const lines = raw.split(/\n+/)
  for (const line of lines) {
    const t = line.trim()
    if (!t) continue
    const m = t.match(/^(?:【(?:职位简介|岗位简介|职位介绍|岗位介绍|工作内容|岗位职责)】|(?:职位简介|岗位简介|职位介绍|岗位介绍|工作内容|岗位职责)[：:])\s*(.*)$/)
    if (m) {
      if (m[1].trim()) introParts.push(m[1].trim())
    } else {
      // 也兼容同一行中间拼接的【职位简介】
      const inlineIdx = t.search(/【(?:职位简介|岗位简介|职位介绍|岗位介绍)】/)
      if (inlineIdx >= 0) {
        const before = t.slice(0, inlineIdx).trim().replace(/[；;。\s]+$/, '')
        const after = t.slice(inlineIdx).replace(/^【(?:职位简介|岗位简介|职位介绍|岗位介绍)】\s*/, '').trim()
        if (before) remarkLines.push(before)
        if (after) introParts.push(after)
      } else {
        remarkLines.push(t)
      }
    }
  }
  return {
    jobIntro: introParts.join('；'),
    cleanRemark: remarkLines.join('\n'),
  }
})

const parsedMajorSegments = computed(() => {
  const raw = String(props.position?.major_raw || '不限').trim()
  const parts = raw.split(/[；;\n]+/).map((s) => s.trim()).filter(Boolean)
  if (!parts.length) return [{ tag: '', text: '不限' }]
  return parts.map((p) => {
    const m = p.match(/^(研究生|本科|大专|专科)(?:所学专业要求为)?[：:]\s*(.+)$/)
    if (m) return { tag: m[1], text: m[2] }
    return { tag: '', text: p }
  })
})

useDialogLightDismiss(dialogRef, () => emit('closed'))

const exportCompare = async () => {
  if (!props.compareItems.length || exportingCompare.value) return
  exportingCompare.value = true
  try {
    await exportPositionsToExcel(props.compareItems, '考公我的收藏岗位对比')
  } finally {
    exportingCompare.value = false
  }
}

const open = () => {
  if (dialogRef.value && !dialogRef.value.open) {
    dialogRef.value.showModal()
  }
}

const close = () => {
  if (dialogRef.value?.open) dialogRef.value.close()
}

const statusText = (s) => {
  if (s === 'matched') return '完全符合当前个人档案'
  if (s === 'review') return '硬条件基本通过，但存在待核对项'
  if (s === 'unmatched') return '与当前个人档案存在不符项'
  return '填写个人档案后可自动评估匹配度'
}

defineExpose({ open, close })
</script>

<style scoped>
.dialog-sub {
  margin: 4px 0 0;
  font-size: 0.85rem;
  color: var(--text-muted);
}

.status-banner {
  padding: 12px 14px;
  border-radius: var(--radius-sm);
  margin-bottom: 16px;
  font-size: 0.88rem;
}

.status-banner ul {
  margin: 6px 0 0;
  padding-left: 18px;
}

.banner-matched { background: var(--success-bg); color: var(--success); }
.banner-review { background: var(--warning-bg); color: var(--warning); }
.banner-unmatched { background: var(--danger-bg); color: var(--danger); }
.banner-all { background: var(--primary-soft); color: var(--primary); }

.detail-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
  gap: 10px 14px;
  margin: 0 0 16px;
  padding: 14px;
  background: var(--surface-muted);
  border-radius: var(--radius-sm);
}

.detail-grid dt {
  font-size: 0.78rem;
  color: var(--text-muted);
}

.detail-grid dd {
  margin: 2px 0 0;
  font-size: 0.9rem;
}

.detail-span-full {
  grid-column: 1 / -1;
  padding-top: 8px;
  border-top: 1px dashed var(--border);
}

.intro-val {
  line-height: 1.55;
  color: var(--text-secondary);
}

.detail-block {
  margin-bottom: 14px;
}

.detail-block h3 {
  margin: 0 0 6px;
  font-size: 0.9rem;
}

.detail-block p {
  margin: 0;
  font-size: 0.9rem;
  color: var(--text-secondary);
}

.flag-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
}

.remark-text {
  padding: 10px 12px;
  background: var(--warning-bg);
  border: 1px solid var(--warning-border);
  border-radius: var(--radius-sm);
  color: var(--warning) !important;
  white-space: pre-wrap;
}

.mono-val {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}

.major-group-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.major-group-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 9px 12px;
  border-radius: var(--radius-sm);
  background: var(--surface-muted);
  border: 1px solid var(--border);
  font-size: 0.88rem;
  line-height: 1.5;
}

.major-group-text {
  color: var(--text-secondary);
  word-break: break-word;
}

.compare-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.compare-card {
  padding: 14px;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface-muted);
}

.compare-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}

.compare-pos {
  font-size: 0.88rem;
  color: var(--primary);
  margin-top: 2px;
}

.compare-meta {
  margin-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 0.84rem;
  color: var(--text-secondary);
}

.empty-tip {
  color: var(--text-muted);
  text-align: center;
  padding: 24px 0;
}
</style>
