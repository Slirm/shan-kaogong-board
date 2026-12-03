/**
 * 按需动态加载 write-excel-file/browser (v4+)，将筛选结果或收藏夹导出为标准 .xlsx 表格。
 * - 零首屏包体积成本（仅点击「导出 Excel」时动态加载，并在 Web Worker 中压缩生成）
 * - 职位代码强制设为 String 类型，彻底杜绝 Excel 把长职位代码转成科学计数法（如 3.0011E+11）
 * - 自动冻结首行表头、设置自适应列宽并对匹配状态着色
 */

const STATUS_META = {
  matched: { label: '完全符合', bg: '#ECFDF5', color: '#047857' },
  review: { label: '存疑待核对', bg: '#FFFBEB', color: '#B45309' },
  unmatched: { label: '暂不符合', bg: '#FFF1F2', color: '#BE123C' },
  all: { label: '未填档案', bg: '#F1F5F9', color: '#475569' },
}

const COLUMNS = [
  { title: '匹配状态', width: 13 },
  { title: '招考地区', width: 12 },
  { title: '城市/考区', width: 12 },
  { title: '年份与类型', width: 12 },
  { title: '考试类别', width: 14 },
  { title: '招录机关', width: 28 },
  { title: '职位名称', width: 24 },
  { title: '地区代码', width: 12 },
  { title: '单位代码', width: 12 },
  { title: '职位代码', width: 18 },
  { title: '招考人数', width: 10 },
  { title: '学历要求', width: 14 },
  { title: '学位要求', width: 12 },
  { title: '专业要求', width: 32 },
  { title: '应届要求', width: 18 },
  { title: '政治面貌', width: 12 },
  { title: '基层经历', width: 16 },
  { title: '户籍要求', width: 16 },
  { title: '性别要求', width: 10 },
  { title: '智能匹配提示', width: 34 },
  { title: '原始备注', width: 38 },
]

function buildHintText(pos) {
  const parts = []
  if (pos.match_reasons?.length) parts.push(...pos.match_reasons.map((r) => `✓ ${r}`))
  if (pos.review_reasons?.length) parts.push(...pos.review_reasons.map((r) => `⚠ ${r}`))
  if (pos.fail_reasons?.length) parts.push(...pos.fail_reasons.map((r) => `✕ ${r}`))
  if (pos.extracted_flags?.length) parts.push(`标签：${pos.extracted_flags.join(' / ')}`)
  return parts.join('；') || '—'
}

export async function exportPositionsToExcel(positions, filenamePrefix = '考公选岗筛选结果') {
  if (!Array.isArray(positions) || positions.length === 0) {
    throw new Error('当前没有可导出的岗位数据')
  }

  const { default: writeExcelFile } = await import('write-excel-file/browser')

  const headerRow = COLUMNS.map((c) => ({
    value: c.title,
    type: String,
    fontWeight: 'bold',
    backgroundColor: '#E2E8F0',
    textColor: '#0F172A',
    alignVertical: 'center',
  }))

  const dataRows = positions.map((p) => {
    const st = STATUS_META[p.match_status] || STATUS_META.all
    return [
      { value: st.label, type: String, fontWeight: 'bold', backgroundColor: st.bg, textColor: st.color },
      { value: String(p.region_name || ''), type: String },
      { value: String(p.city || '省直/通用'), type: String },
      { value: `${p.exam_year || ''}${p.exam_type || ''}`, type: String },
      { value: String(p.exam_category || ''), type: String },
      { value: String(p.department || ''), type: String, wrap: true },
      { value: String(p.position_name || ''), type: String, wrap: true },
      { value: String(p.area_code || ''), type: String },
      { value: String(p.unit_code || ''), type: String },
      { value: String(p.position_code || ''), type: String },
      { value: Number(p.recruit_count || 1), type: Number },
      { value: String(p.education || ''), type: String },
      { value: String(p.degree || '不限'), type: String },
      { value: String(p.major_raw || '不限'), type: String, wrap: true },
      { value: String(p.fresh_grad_req || '不限'), type: String },
      { value: String(p.political_status || '不限'), type: String },
      { value: String(p.work_exp_req || '不限'), type: String },
      { value: String(p.hukou_req || '不限'), type: String },
      { value: String(p.gender_req || '不限'), type: String },
      { value: buildHintText(p), type: String, wrap: true },
      { value: String(p.remark || ''), type: String, wrap: true },
    ]
  })

  const sheetData = [headerRow, ...dataRows]
  const today = new Date().toISOString().slice(0, 10).replace(/-/g, '')
  const fileName = `${filenamePrefix}_${today}.xlsx`

  await writeExcelFile(sheetData, {
    columns: COLUMNS.map((c) => ({ width: c.width })),
    sheet: '考公选岗清单',
    stickyRowsCount: 1,
  }).toFile(fileName)

  return { fileName, count: positions.length }
}
