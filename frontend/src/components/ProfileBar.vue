<template>
  <section class="profile-panel card">
    <div class="profile-header">
      <div class="profile-title-wrap">
        <h2>我的条件档案</h2>
      </div>
      <div class="profile-actions">
        <button type="button" class="btn btn-ghost btn-sm" @click="$emit('reset')">重置</button>
        <button type="button" class="btn btn-sm" @click="collapsed = !collapsed">
          {{ collapsed ? '展开修改' : '收起面板' }}
        </button>
      </div>
    </div>

    <div v-show="!collapsed" class="profile-grid">
      <!-- 自定义可搜索专业下拉框：与旁边 <select> 的圆角、背景、阴影、悬停与深浅色 100% 统一，彻底取代丑陋的原生 datalist 气泡 -->
      <div ref="comboRef" class="field combo-field">
        <label for="prof-major">所学专业</label>
        <div class="combo-control">
          <input
            id="prof-major"
            v-model="profile.major"
            class="input combo-input"
            type="text"
            role="combobox"
            autocomplete="off"
            :aria-expanded="String(dropdownOpen)"
            aria-controls="major-listbox"
            aria-autocomplete="list"
            placeholder="输入或选择专业（自动扩匹配大类）"
            @focus="openDropdown"
            @input="onMajorInput"
            @keydown.down.prevent="moveActive(1)"
            @keydown.up.prevent="moveActive(-1)"
            @keydown.enter.prevent="confirmActive"
            @keydown.escape="dropdownOpen = false"
          />
          <button
            v-if="profile.major"
            type="button"
            class="combo-clear"
            aria-label="清空所学专业"
            @click="clearMajor"
          >
            ✕
          </button>
          <button
            type="button"
            class="combo-toggle"
            :class="{ open: dropdownOpen }"
            aria-label="展开或收起专业列表"
            tabindex="-1"
            @click="toggleDropdown"
          >
            <svg width="14" height="14" viewBox="0 0 16 16" fill="none" aria-hidden="true">
              <path d="M4 6l4 4 4-4" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" />
            </svg>
          </button>
        </div>

        <ul
          v-if="dropdownOpen"
          id="major-listbox"
          role="listbox"
          class="combo-panel"
          aria-label="可选专业与大类"
        >
          <li
            role="option"
            class="combo-option"
            :class="{ active: activeIdx === -1 && !profile.major, selected: !profile.major }"
            @mousedown.prevent="selectMajor('')"
          >
            <span>不限 / 暂不填写专业</span>
            <span v-if="!profile.major" class="combo-check" aria-hidden="true">✓</span>
          </li>
          <li
            v-for="(m, idx) in filteredMajors"
            :key="m"
            role="option"
            class="combo-option"
            :class="{ active: idx === activeIdx, selected: profile.major === m }"
            :aria-selected="String(profile.major === m)"
            @mousedown.prevent="selectMajor(m)"
            @mouseenter="activeIdx = idx"
          >
            <span>{{ m }}</span>
            <span v-if="profile.major === m" class="combo-check" aria-hidden="true">✓</span>
          </li>
          <li v-if="filteredMajors.length === 0" class="combo-empty">
            未在内置词典中找到，可直接保留当前输入「{{ profile.major }}」按关键词匹配
          </li>
        </ul>
      </div>

      <div class="field">
        <label for="prof-edu">最高学历</label>
        <select id="prof-edu" v-model="profile.education" name="education" class="select">
          <option value="大专">大专</option>
          <option value="本科">本科</option>
          <option value="硕士">硕士</option>
          <option value="博士">博士</option>
        </select>
      </div>

      <div class="field">
        <label for="prof-fresh">应届身份</label>
        <select id="prof-fresh" v-model="profile.fresh_grad" name="fresh_grad" class="select">
          <option value="应届生">应届毕业生</option>
          <option value="择业期应届">择业期内高校毕业生</option>
          <option value="往届/社会人员">往届/社会在职</option>
        </select>
      </div>

      <div class="field">
        <label for="prof-pol">政治面貌</label>
        <select id="prof-pol" v-model="profile.political_status" name="political_status" class="select">
          <option value="群众/团员">群众 / 共青团员</option>
          <option value="中共党员">中共党员（含预备）</option>
        </select>
      </div>

      <div class="field">
        <label for="prof-exp">基层工作经历</label>
        <select id="prof-exp" v-model="profile.work_exp" name="work_exp" class="select">
          <option value="无">无</option>
          <option value="1年">1 年</option>
          <option value="2年以上">2 年及以上</option>
          <option value="3年以上">3 年及以上</option>
          <option value="5年以上">5 年及以上</option>
        </select>
      </div>

      <div class="field">
        <label for="prof-hukou">户籍 / 生源地</label>
        <input id="prof-hukou" v-model="profile.hukou" class="input" type="text" placeholder="如：浙江杭州、广东" />
      </div>

      <div class="field">
        <label for="prof-gender">性别</label>
        <select id="prof-gender" v-model="profile.gender" name="gender" class="select">
          <option value="不限">不限/保密</option>
          <option value="男">男</option>
          <option value="女">女</option>
        </select>
      </div>

      <div class="field">
        <label for="prof-certs">已有证书（可选）</label>
        <input id="prof-certs" v-model="profile.certs" class="input" type="text" placeholder="如：六级、法考A证" />
      </div>
    </div>
  </section>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'

const props = defineProps({
  profile: { type: Object, required: true },
  majorSuggestions: { type: Array, default: () => [] },
})

defineEmits(['reset'])

const collapsed = ref(false)
const comboRef = ref(null)
const dropdownOpen = ref(false)
const activeIdx = ref(-1)

const filteredMajors = computed(() => {
  const kw = (props.profile.major || '').trim().toLowerCase()
  const list = props.majorSuggestions || []
  if (!kw) return list.slice(0, 40)
  return list.filter((m) => m.toLowerCase().includes(kw)).slice(0, 40)
})

const openDropdown = () => {
  dropdownOpen.value = true
  activeIdx.value = -1
}

const toggleDropdown = () => {
  dropdownOpen.value = !dropdownOpen.value
  activeIdx.value = -1
}

const onMajorInput = () => {
  dropdownOpen.value = true
  activeIdx.value = 0
}

const selectMajor = (val) => {
  props.profile.major = val
  dropdownOpen.value = false
  activeIdx.value = -1
}

const clearMajor = () => {
  props.profile.major = ''
  activeIdx.value = -1
}

const moveActive = (delta) => {
  if (!dropdownOpen.value) {
    dropdownOpen.value = true
    activeIdx.value = 0
    return
  }
  const len = filteredMajors.value.length
  if (!len) return
  activeIdx.value = (activeIdx.value + delta + len) % len
}

const confirmActive = () => {
  if (dropdownOpen.value && activeIdx.value >= 0 && filteredMajors.value[activeIdx.value]) {
    selectMajor(filteredMajors.value[activeIdx.value])
  } else {
    dropdownOpen.value = false
  }
}

const onDocPointerDown = (e) => {
  if (comboRef.value && !comboRef.value.contains(e.target)) {
    dropdownOpen.value = false
  }
}

onMounted(() => document.addEventListener('pointerdown', onDocPointerDown))
onBeforeUnmount(() => document.removeEventListener('pointerdown', onDocPointerDown))
</script>

<style scoped>
.profile-panel {
  padding: 16px 18px;
}

.profile-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.profile-title-wrap {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}

.profile-title-wrap h2 {
  margin: 0;
  font-size: 1rem;
}

.profile-actions {
  display: flex;
  gap: 6px;
}

.profile-grid {
  margin-top: 14px;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(185px, 1fr));
  gap: 12px;
}

/* 与 .select::picker(select) 100% 统一视觉的下拉组合框 */
.combo-field {
  position: relative;
}

.combo-control {
  position: relative;
  display: flex;
  align-items: center;
}

.combo-input {
  padding-right: 52px;
}

.combo-clear,
.combo-toggle {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  border: none;
  background: transparent;
  color: var(--text-muted);
  width: 24px;
  height: 24px;
  display: grid;
  place-items: center;
  border-radius: 6px;
  cursor: pointer;
  padding: 0;
}

.combo-clear {
  right: 28px;
  font-size: 0.72rem;
}

.combo-toggle {
  right: 6px;
  transition: transform 0.15s ease;
}

.combo-toggle.open {
  transform: translateY(-50%) rotate(180deg);
}

.combo-clear:hover,
.combo-toggle:hover {
  background: var(--surface-hover);
  color: var(--text);
}

.combo-panel {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  right: 0;
  z-index: 30;
  margin: 0;
  padding: 4px;
  list-style: none;
  max-height: 260px;
  overflow-y: auto;
  background: var(--surface);
  color: var(--text);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius-sm);
  box-shadow: var(--shadow-md);
}

.combo-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  font-size: 0.875rem;
  cursor: pointer;
}

.combo-option:hover,
.combo-option.active {
  background: var(--primary-soft);
  color: var(--primary);
}

.combo-option.selected {
  background: var(--surface-hover);
  font-weight: 600;
}

.combo-check {
  color: var(--primary);
  font-weight: 700;
}

.combo-empty {
  padding: 10px;
  font-size: 0.8rem;
  color: var(--text-muted);
}
</style>
