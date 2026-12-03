/**
 * 浏览器本地三态选岗匹配引擎（Serverless 模式下直接在前端毫秒级计算）
 */
import { matchMajor } from './majors.js'

const EDU_RANK = { 大专: 1, 本科: 2, 硕士: 3, 博士: 4 }

function checkEducation(userEdu, req) {
  if (!userEdu || !req || req.includes('不限')) return ['matched', '']
  const uRank = EDU_RANK[userEdu] || 2
  const clean = req.trim()

  if (clean.includes('仅限') || (clean.includes('限') && !clean.includes('及以上') && !clean.includes('以上'))) {
    for (const [k, r] of Object.entries(EDU_RANK)) {
      if (clean.includes(k)) {
        return uRank === r ? ['matched', ''] : ['unmatched', `学历要求为「${clean}」`]
      }
    }
  }

  let minRank = 1
  if (clean.includes('博士')) minRank = 4
  else if (clean.includes('硕士') || clean.includes('研究生')) minRank = 3
  else if (clean.includes('本科')) minRank = 2

  return uRank >= minRank ? ['matched', ''] : ['unmatched', `学历不足（要求：${clean}）`]
}

function checkPolitical(userPol, req) {
  if (!userPol || !req || req.includes('不限')) return ['matched', '']
  if (req.includes('党员')) {
    if (userPol.includes('党员')) return ['matched', '']
    if (req.includes('共青团员') && userPol.includes('团员')) return ['matched', '']
    return ['unmatched', `政治面貌不符（要求：${req}）`]
  }
  return ['matched', '']
}

function checkFreshGrad(isFresh, req) {
  if (!isFresh || !req || req.includes('不限')) return ['matched', '']
  if (req.includes('仅限应届') || (req.includes('应届') && !req.includes('非应届'))) {
    if (isFresh === '应届生' || isFresh === '择业期应届') return ['matched', '']
    return ['unmatched', `仅限应届生（岗位要求：${req}）`]
  }
  return ['matched', '']
}

function checkWorkExp(userExp, req) {
  if (!userExp || !req || req.includes('不限') || req.includes('无限制')) return ['matched', '']
  const m = req.match(/(\d+|二|两|三|五)年/)
  if (m) {
    const map = { 二: 2, 两: 2, 三: 3, 五: 5 }
    const needYears = /^\d+$/.test(m[1]) ? Number(m[1]) : map[m[1]] || 2
    let userYears = 0
    if (userExp.includes('5年以上')) userYears = 5
    else if (userExp.includes('3年以上')) userYears = 3
    else if (userExp.includes('2年以上') || userExp.includes('2年')) userYears = 2
    else if (userExp.includes('1年')) userYears = 1
    if (userYears < needYears) return ['unmatched', `基层工作经历不足（要求：${req}）`]
  }
  return ['matched', '']
}

function checkGender(userGender, genderReq, remark) {
  const combined = `${genderReq || ''} ${remark || ''}`
  const needMale = /限男性|仅限男|男性报考/.test(combined)
  const needFemale = /限女性|仅限女|女性报考/.test(combined)

  if (!userGender || userGender === '不限') {
    if (needMale) return ['review', '岗位限男性报考（你尚未填写性别，请核对）']
    if (needFemale) return ['review', '岗位限女性报考（你尚未填写性别，请核对）']
    return ['matched', '']
  }
  if (needMale && userGender !== '男') return ['unmatched', '岗位限男性报考']
  if (needFemale && userGender !== '女') return ['unmatched', '岗位限女性报考']
  if ((combined.includes('适宜男性') && userGender !== '男') || (combined.includes('适宜女性') && userGender !== '女')) {
    return ['review', '备注提及性别倾向（适宜特定性别），建议确认']
  }
  return ['matched', '']
}

function checkHukou(userHukou, hukouReq, regionName, city) {
  if (!hukouReq || hukouReq.includes('不限')) return ['matched', '']
  if (!userHukou) return ['review', `岗位有户籍/生源要求（${hukouReq}），你尚未填写个人户籍`]

  const cleanUser = userHukou.replace(/[省市]/g, '').trim()
  const cleanReq = hukouReq.replace(/[省市]/g, '').trim()
  const cleanRegion = String(regionName || '').replace(/[省市]/g, '')
  const cleanCity = String(city || '').replace(/市/g, '')

  if (cleanUser && (cleanReq.includes(cleanUser) || cleanUser.includes(cleanReq))) return ['matched', '']
  if (hukouReq.includes('本省') && cleanRegion && cleanUser.includes(cleanRegion)) return ['matched', '']
  if (hukouReq.includes('本市') && cleanCity && cleanUser.includes(cleanCity)) return ['matched', '']
  return ['review', `户籍/生源可能受限（要求：${hukouReq}，你的户籍：${userHukou}）`]
}

export function evaluatePositionLocal(position, profile = {}) {
  const hasProfile = ['education', 'major', 'political_status', 'fresh_grad', 'work_exp', 'hukou', 'gender'].some(
    (k) => String(profile[k] || '').trim().length > 0
  )

  const flags = Array.isArray(position.extracted_flags) ? position.extracted_flags : []
  if (!hasProfile) {
    return {
      ...position,
      extracted_flags: flags,
      match_status: 'all',
      match_reasons: [],
      review_reasons: [],
      fail_reasons: [],
    }
  }

  const match_reasons = []
  const review_reasons = []
  const fail_reasons = []

  const [mStatus, mMsg] = matchMajor(profile.major, position.major_raw, profile.education)
  if (mStatus === 'matched' && mMsg) match_reasons.push(mMsg)
  else if (mStatus === 'review') review_reasons.push(mMsg)
  else fail_reasons.push(mMsg)

  const [eStatus, eMsg] = checkEducation(profile.education, position.education)
  if (eStatus === 'unmatched') fail_reasons.push(eMsg)

  const [pStatus, pMsg] = checkPolitical(profile.political_status, position.political_status)
  if (pStatus === 'unmatched') fail_reasons.push(pMsg)

  const [fStatus, fMsg] = checkFreshGrad(profile.fresh_grad, position.fresh_grad_req)
  if (fStatus === 'unmatched') fail_reasons.push(fMsg)

  const [wStatus, wMsg] = checkWorkExp(profile.work_exp, position.work_exp_req)
  if (wStatus === 'unmatched') fail_reasons.push(wMsg)

  const [gStatus, gMsg] = checkGender(profile.gender, position.gender_req, position.remark)
  if (gStatus === 'unmatched') fail_reasons.push(gMsg)
  else if (gStatus === 'review') review_reasons.push(gMsg)

  const [hStatus, hMsg] = checkHukou(profile.hukou, position.hukou_req, position.region_name, position.city)
  if (hStatus === 'review') review_reasons.push(hMsg)

  const remark = position.remark || ''
  const certs = profile.certs || ''
  if ((remark.includes('法考') || remark.includes('法律职业资格')) && !certs.includes('法考')) {
    review_reasons.push('备注要求法律职业资格证，请核对')
  }
  if ((remark.includes('六级') || remark.toUpperCase().includes('CET-6')) && !certs.includes('六级')) {
    review_reasons.push('备注要求英语六级，请核对')
  }
  if ((remark.includes('注册会计师') || remark.toUpperCase().includes('CPA')) && !certs.toUpperCase().includes('CPA')) {
    review_reasons.push('备注要求注册会计师(CPA)，请核对')
  }

  let match_status = 'matched'
  if (fail_reasons.length) match_status = 'unmatched'
  else if (review_reasons.length) match_status = 'review'

  return {
    ...position,
    extracted_flags: flags,
    match_status,
    match_reasons,
    review_reasons,
    fail_reasons,
  }
}
