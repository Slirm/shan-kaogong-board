import { reactive, ref, watch } from 'vue'

const PROFILE_KEY = 'kg_user_profile_v1'
const FAVORITES_KEY = 'kg_favorites_v1'

const DEFAULT_PROFILE = {
  education: '本科',
  major: '',
  political_status: '群众/团员',
  fresh_grad: '应届生',
  work_exp: '无',
  hukou: '',
  gender: '不限',
  certs: '',
}

function loadJson(key, fallback) {
  try {
    const raw = localStorage.getItem(key)
    return raw ? JSON.parse(raw) : fallback
  } catch {
    return fallback
  }
}

export function useProfile() {
  const profile = reactive({
    ...DEFAULT_PROFILE,
    ...loadJson(PROFILE_KEY, {}),
  })

  const favorites = ref(loadJson(FAVORITES_KEY, []))

  watch(
    profile,
    (val) => {
      localStorage.setItem(PROFILE_KEY, JSON.stringify({ ...val }))
    },
    { deep: true }
  )

  watch(
    favorites,
    (val) => {
      localStorage.setItem(FAVORITES_KEY, JSON.stringify(val))
    },
    { deep: true }
  )

  const toggleFavorite = (position) => {
    const idx = favorites.value.findIndex((p) => p.id === position.id)
    if (idx >= 0) {
      favorites.value.splice(idx, 1)
    } else {
      favorites.value.unshift({
        id: position.id,
        region_name: position.region_name,
        city: position.city,
        exam_year: position.exam_year,
        exam_type: position.exam_type,
        department: position.department,
        position_name: position.position_name,
        position_code: position.position_code,
        area_code: position.area_code || '',
        unit_code: position.unit_code || '',
        exam_category: position.exam_category || '',
        recruit_count: position.recruit_count,
        education: position.education,
        degree: position.degree,
        major_raw: position.major_raw,
        political_status: position.political_status,
        fresh_grad_req: position.fresh_grad_req,
        work_exp_req: position.work_exp_req,
        hukou_req: position.hukou_req,
        gender_req: position.gender_req,
        remark: position.remark,
        extracted_flags: position.extracted_flags || [],
        match_status: position.match_status,
        match_reasons: position.match_reasons || [],
        review_reasons: position.review_reasons || [],
        fail_reasons: position.fail_reasons || [],
      })
    }
  }

  const isFavorited = (id) => favorites.value.some((p) => p.id === id)

  const resetProfile = () => {
    Object.assign(profile, DEFAULT_PROFILE)
  }

  return { profile, favorites, toggleFavorite, isFavorited, resetProfile }
}
