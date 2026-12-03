/**
 * 教育部高频考公专业大类映射与匹配引擎（浏览器端版本，与后端 majors.py 规则保持 100% 一致）
 */
export const MAJOR_TAXONOMY = {
  计算机类: {
    discipline: '工学',
    majors: [
      '计算机科学与技术', '软件工程', '网络工程', '信息安全', '物联网工程',
      '数字媒体技术', '智能科学与技术', '数据科学与大数据技术', '人工智能',
      '网络空间安全', '区块链工程', '电子与计算机工程', '计算机应用技术',
    ],
  },
  电子信息类: {
    discipline: '工学',
    majors: [
      '电子信息工程', '电子科学与技术', '通信工程', '微电子科学与工程',
      '光电信息科学与工程', '信息工程', '人工智能', '集成电路设计与集成系统',
    ],
  },
  法学类: {
    discipline: '法学',
    majors: [
      '法学', '知识产权', '监狱学', '信用风险管理与法律防控', '国际经贸规则',
      '司法警察学', '社区矫正', '法律硕士', '民商法学', '刑法学', '宪法学与行政法学',
    ],
  },
  公安学类: {
    discipline: '法学',
    majors: ['治安学', '侦查学', '边防管理', '禁毒学', '警犬技术', '经济犯罪侦查', '公安管理学'],
  },
  经济学类: {
    discipline: '经济学',
    majors: [
      '经济学', '经济统计学', '国民经济管理', '资源与环境经济学', '商务经济学',
      '能源经济', '数字经济', '数量经济学', '西方经济学', '应用经济学',
    ],
  },
  财政学类: {
    discipline: '经济学',
    majors: ['财政学', '税收学', '国际税收'],
  },
  金融学类: {
    discipline: '经济学',
    majors: [
      '金融学', '金融工程', '保险学', '投资学', '金融数学', '信用管理',
      '经济与金融', '互联网金融', '金融科技',
    ],
  },
  经济与贸易类: {
    discipline: '经济学',
    majors: ['国际经济与贸易', '贸易经济'],
  },
  工商管理类: {
    discipline: '管理学',
    majors: [
      '工商管理', '市场营销', '会计学', '财务管理', '国际商务', '人力资源管理',
      '审计学', '资产评估', '物业管理', '文化产业管理', '劳动关系', '财务会计教育',
    ],
  },
  财会审计类: {
    discipline: '管理学',
    majors: ['会计学', '财务管理', '审计学', '资产评估', '税收学', '财政学'],
  },
  公共管理类: {
    discipline: '管理学',
    majors: [
      '公共事业管理', '行政管理', '劳动与社会保障', '土地资源管理',
      '城市管理', '海关管理', '交通管理', '海事管理', '公共关系学',
    ],
  },
  管理科学与工程类: {
    discipline: '管理学',
    majors: ['管理科学', '信息管理与信息系统', '工程管理', '房地产开发与管理', '工程造价', '大数据管理与应用'],
  },
  中国语言文学类: {
    discipline: '文学',
    majors: [
      '汉语言文学', '汉语言', '汉语国际教育', '中国少数民族语言文学',
      '古典文献学', '应用语言学', '秘书学',
    ],
  },
  新闻传播学类: {
    discipline: '文学',
    majors: [
      '新闻学', '广播电视学', '广告学', '传播学', '编辑出版学',
      '网络与新媒体', '数字出版', '时尚传播', '国际新闻与传播',
    ],
  },
  外国语言文学类: {
    discipline: '文学',
    majors: ['英语', '俄语', '德语', '法语', '西班牙语', '日语', '翻译', '商务英语'],
  },
  数学类: {
    discipline: '理学',
    majors: ['数学与应用数学', '信息与计算科学', '数理基础科学', '数据计算及应用'],
  },
  统计学类: {
    discipline: '理学',
    majors: ['统计学', '应用统计学', '经济统计学'],
  },
  土木类: {
    discipline: '工学',
    majors: ['土木工程', '建筑环境与能源应用工程', '给排水科学与工程', '建筑电气与智能化', '城市地下空间工程', '道路桥梁与渡河工程'],
  },
  机械类: {
    discipline: '工学',
    majors: ['机械工程', '机械设计制造及其自动化', '材料成型及控制工程', '机械电子工程', '工业设计', '过程装备与控制工程', '车辆工程'],
  },
  临床医学类: {
    discipline: '医学',
    majors: ['临床医学', '麻醉学', '医学影像学', '眼视光医学', '精神医学', '放射医学'],
  },
  公共卫生与预防医学类: {
    discipline: '医学',
    majors: ['预防医学', '食品卫生与营养学', '妇幼保健医学', '卫生监督'],
  },
  教育学类: {
    discipline: '教育学',
    majors: ['教育学', '科学教育', '人文教育', '教育技术学', '学前教育', '小学教育', '特殊教育'],
  },
  政治学类: {
    discipline: '法学',
    majors: ['政治学与行政学', '国际政治', '外交学', '国际事务与国际关系', '政治学、经济学与哲学'],
  },
  马克思主义理论类: {
    discipline: '法学',
    majors: ['科学社会主义', '中国共产党历史', '思想政治教育', '马克思主义理论'],
  },
}

const UNLIMITED_TOKENS = ['不限', '专业不限', '不限专业', '无限制', '不作要求', '无专业限制']
const BROAD_DISCIPLINES = new Set(['工学', '理学', '文学', '法学', '经济学', '管理学', '医学', '教育学'])

export function expandUserMajor(userMajor) {
  const m = String(userMajor || '').trim()
  if (!m) return []
  const terms = [m]
  for (const [category, info] of Object.entries(MAJOR_TAXONOMY)) {
    const matchedSub =
      m === category ||
      info.majors.includes(m) ||
      (m.length >= 2 && info.majors.some((sub) => sub.includes(m) || m.includes(sub)))
    if (matchedSub) {
      if (!terms.includes(category)) terms.push(category)
      const shortCat = category.endsWith('类') ? category.slice(0, -1) : category
      if (!terms.includes(shortCat)) terms.push(shortCat)
      if (!terms.includes(info.discipline)) terms.push(info.discipline)
    }
  }
  return terms
}

const TIER_PREFIX_RE = /(研究生|硕士研究生|硕士|博士|本科|大专|专科)[^：:；;\n]{0,4}[：:]/g

export function parseMajorTiers(majorRaw) {
  const raw = String(majorRaw || '').trim()
  if (!raw) return {}
  const matches = Array.from(raw.matchAll(TIER_PREFIX_RE))
  if (matches.length === 0) return {}
  const tiers = {}
  for (let i = 0; i < matches.length; i++) {
    const m = matches[i]
    const label = m[1]
    const start = m.index + m[0].length
    const end = i + 1 < matches.length ? matches[i + 1].index : raw.length
    const content = raw.slice(start, end).trim().replace(/^[；;、,，\s]+|[；;、,，\s]+$/g, '')
    let key = '大专'
    if (label === '研究生' || label === '硕士研究生' || label === '硕士' || label === '博士') {
      key = '研究生'
    } else if (label === '本科') {
      key = '本科'
    }
    tiers[key] = tiers[key] && content ? `${tiers[key]}；${content}` : content
  }
  return tiers
}

function tierIsUnlimited(text) {
  const t = String(text || '').trim()
  if (!t) return true
  return UNLIMITED_TOKENS.some((tok) => t.includes(tok))
}

export function extractMajorForEducation(positionMajorRaw, userEducation = '') {
  const raw = String(positionMajorRaw || '').trim()
  if (!raw) return ['', true]
  const tiers = parseMajorTiers(raw)
  const tierKeys = Object.keys(tiers)
  if (tierKeys.length === 0) {
    return [raw, tierIsUnlimited(raw)]
  }

  const edu = String(userEducation || '').trim()
  if (edu === '硕士' || edu === '博士' || edu === '研究生') {
    const target = tiers['研究生'] !== undefined ? tiers['研究生'] : (tiers['本科'] ?? raw)
    return [target, tierIsUnlimited(target)]
  }
  if (edu === '本科') {
    if (tiers['本科'] !== undefined) {
      return [tiers['本科'], tierIsUnlimited(tiers['本科'])]
    }
    return [raw, false]
  }
  if (edu === '大专' || edu === '专科') {
    if (tiers['大专'] !== undefined) {
      return [tiers['大专'], tierIsUnlimited(tiers['大专'])]
    }
    return [raw, false]
  }

  const allUnlimited = tierKeys.every((k) => tierIsUnlimited(tiers[k]))
  return [raw, allUnlimited]
}

export function isUnlimitedMajorForEducation(positionMajorRaw, userEducation = '') {
  const [, isUnlim] = extractMajorForEducation(positionMajorRaw, userEducation)
  return isUnlim
}

export function matchMajor(userMajor, positionMajorRaw, userEducation = '') {
  const [req, isUnlimited] = extractMajorForEducation(positionMajorRaw, userEducation)
  if (isUnlimited) {
    return ['matched', '不限专业']
  }

  const u = String(userMajor || '').trim()
  if (!u) {
    return ['review', '未填写个人专业，填完后自动判别对口情况']
  }

  const expanded = expandUserMajor(u)
  if (req.includes(u)) {
    return ['matched', `专业精确命中「${u}」`]
  }

  for (const term of expanded.slice(1)) {
    if (req.includes(term)) {
      if (BROAD_DISCIPLINES.has(term)) {
        if (
          req.includes(`${term}类`) ||
          req.includes(`${term}门类`) ||
          req === term ||
          req.includes(`、${term}`) ||
          req.includes(`${term}、`)
        ) {
          return ['matched', `命中大类「${term}」`]
        }
      } else {
        return ['matched', `命中专业大类「${term}」`]
      }
    }
  }

  if (req.includes('相关专业') || req.includes('相近专业')) {
    for (const term of expanded) {
      if (term.length >= 2 && req.includes(term.slice(0, 2))) {
        return ['review', '岗位含“相关/相近专业”模糊要求，建议电话确认']
      }
    }
  }

  return ['unmatched', '专业未命中（请核对专业要求）']
}
