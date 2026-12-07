<template>
  <!-- 管理员工作台模式 -->
  <AdminPanel v-if="viewMode === 'admin'" @back="exitAdmin" />

  <!-- 自动校验本地缓存激活码中，避免闪现登录框 -->
  <div v-else-if="checkingAuth" class="auth-loading">
    正在恢复授权状态...
  </div>

  <!-- 未验码：纯卡密门禁 -->
  <AccessGate
    v-else-if="!accessInfo"
    @unlocked="onUnlocked"
  />

  <!-- 已验码：考生主看板 -->
  <div v-else class="app-shell">
    <header class="topbar">
      <div class="topbar-inner">
        <div class="brand">
          <span class="brand-badge" aria-hidden="true">公</span>
          <div>
            <strong>考公省考智能选岗看板</strong>
            <div class="access-meta">已授权：{{ accessInfo.code }}</div>
          </div>
        </div>

        <nav class="main-nav" aria-label="主导航">
          <button
            type="button"
            class="nav-btn"
            :class="{ active: activeTab === 'positions' }"
            @click="jumpTarget = null; activeTab = 'positions'"
          >
            智能选岗
          </button>
          <button
            type="button"
            class="nav-btn"
            :class="{ active: activeTab === 'announcements' }"
            @click="activeTab = 'announcements'"
          >
            招考公告
          </button>
          <button
            type="button"
            class="theme-btn"
            :title="theme === 'light' ? '切换到深色模式' : '切换到浅色模式'"
            @click="toggleTheme"
          >
            {{ theme === 'light' ? '🌙' : '☀️' }}
          </button>
        </nav>
      </div>
    </header>

    <main class="main-content">
      <template v-if="activeTab === 'positions'">
        <ProfileBar
          :profile="profile"
          :major-suggestions="majorSuggestions"
          @reset="resetProfile"
        />
        <PositionBoard
          :regions="regions"
          :available-years="availableYears"
          :default-year="defaultYear"
          :profile="profile"
          :initial-jump="jumpTarget"
          :favorite-count="favorites.length"
          :is-favorited="isFavorited"
          @inspect="openDetail"
          @toggle-favorite="toggleFavorite"
          @open-compare="openCompare"
        />
      </template>

      <AnnouncementTab
        v-else
        :announcements="announcements"
        :regions="regions"
        :default-year="defaultYear"
        @jump-region="handleJumpRegion"
      />
    </main>

    <footer class="site-footer">
      <p class="footer-disclaimer">数据源自各省官方公开招考公告附件，最终报考条件请以官网原文为准</p>
      <div class="footer-contact">
        <span>换设备解绑 / 售后咨询：小红书 <strong>@阿琛在努力</strong></span>
        <span class="footer-sep" aria-hidden="true">｜</span>
        <span>微信 <code>knife9909</code></span>
        <button type="button" class="footer-copy-btn" @click="copyWechat">
          {{ copiedWx ? '已复制' : '复制微信号' }}
        </button>
      </div>
    </footer>

    <PositionDialog
      ref="dialogCompRef"
      :mode="dialogMode"
      :position="activePosition"
      :compare-items="favorites"
      :is-favorited="activePosition ? isFavorited(activePosition.id) : false"
      @toggle-favorite="toggleFavorite"
      @remove-favorite="toggleFavorite"
    />
  </div>
</template>

<script setup>
import { defineAsyncComponent, onMounted, ref } from 'vue'
import { apiFetch, getAccessToken, setAccessToken } from './api/client'
import { clearDataCache, loadBoardBootstrap } from './services/dataService'
import { useProfile } from './composables/useProfile'
import AccessGate from './components/AccessGate.vue'
import ProfileBar from './components/ProfileBar.vue'
import PositionBoard from './components/PositionBoard.vue'
import AnnouncementTab from './components/AnnouncementTab.vue'
import PositionDialog from './components/PositionDialog.vue'

// 路由级代码分割：普通买家访问看板时不下载管理后台代码，减轻首屏体积
const AdminPanel = defineAsyncComponent(() => import('./components/AdminPanel.vue'))

const { profile, favorites, toggleFavorite, isFavorited, resetProfile } = useProfile()

const ADMIN_ENTRY_KEY = (import.meta.env.VITE_ADMIN_ENTRY || 'kaogong-admin').trim()
const hasAdminEntry = () => new URLSearchParams(window.location.search).get('ops') === ADMIN_ENTRY_KEY

const THEME_KEY = 'kg_theme'
const theme = ref(localStorage.getItem(THEME_KEY) === 'dark' ? 'dark' : 'light')
const applyTheme = (mode) => {
  theme.value = mode
  document.documentElement.setAttribute('data-theme', mode)
  const meta = document.querySelector('meta[name="color-scheme"]')
  if (meta) meta.setAttribute('content', mode === 'dark' ? 'dark' : 'only light')
  try {
    localStorage.setItem(THEME_KEY, mode)
  } catch {
    // 忽略隐私模式写入失败
  }
}
applyTheme(theme.value)
const toggleTheme = () => applyTheme(theme.value === 'light' ? 'dark' : 'light')

const viewMode = ref(hasAdminEntry() ? 'admin' : 'board')
const accessInfo = ref(null)
const checkingAuth = ref(Boolean(getAccessToken()) && !hasAdminEntry())
const activeTab = ref('positions')
const jumpTarget = ref(null)

const regions = ref([])
const availableYears = ref([2027])
const defaultYear = ref(2027)
const announcements = ref([])
const majorSuggestions = ref([])

const dialogCompRef = ref(null)
const dialogMode = ref('detail')
const activePosition = ref(null)
const copiedWx = ref(false)

const copyWechat = async () => {
  try {
    await navigator.clipboard.writeText('knife9909')
    copiedWx.value = true
    setTimeout(() => { copiedWx.value = false }, 2000)
  } catch {
    // 忽略无剪贴板权限时的错误
  }
}

const loadBaseData = async () => {
  const data = await loadBoardBootstrap()
  regions.value = data.regions
  availableYears.value = data.availableYears || [2027]
  defaultYear.value = data.defaultYear || 2027
  announcements.value = data.announcements
  majorSuggestions.value = data.majors
}

const onUnlocked = async (info) => {
  accessInfo.value = info
  await loadBaseData()
}

const exitAdmin = async () => {
  viewMode.value = 'board'
  if (hasAdminEntry()) {
    window.history.replaceState({}, '', window.location.pathname)
  }
  if (accessInfo.value) {
    clearDataCache()
    await loadBaseData()
  }
}

const openDetail = (pos) => {
  dialogMode.value = 'detail'
  activePosition.value = pos
  dialogCompRef.value?.open()
}

const openCompare = () => {
  dialogMode.value = 'compare'
  dialogCompRef.value?.open()
}

const handleJumpRegion = (payload) => {
  if (typeof payload === 'string') {
    jumpTarget.value = { code: payload, year: null, ts: Date.now() }
  } else if (payload?.code) {
    jumpTarget.value = { code: payload.code, year: payload.year || null, ts: Date.now() }
  }
  activeTab.value = 'positions'
}

onMounted(async () => {
  if (getAccessToken()) {
    try {
      const me = await apiFetch('/api/access/me')
      accessInfo.value = me
      await loadBaseData()
    } catch (err) {
      // 仅在服务端明确返回未授权/已失效（401/403）时清理缓存，避免弱网波动导致用户重输卡密
      if (err?.status === 401 || err?.status === 403) {
        setAccessToken('')
      }
    } finally {
      checkingAuth.value = false
    }
  } else {
    checkingAuth.value = false
  }
})
</script>

<style scoped>
.auth-loading {
  min-height: 100dvh;
  display: grid;
  place-items: center;
  color: var(--text-muted);
  font-size: 0.92rem;
}

.app-shell {
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 10;
  background: var(--topbar-bg);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--border);
}

.topbar-inner {
  max-width: 1280px;
  margin: 0 auto;
  padding: 10px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
}

.brand-badge {
  width: 36px;
  height: 36px;
  border-radius: 11px;
  background: linear-gradient(135deg, #0ea5e9, #2563eb);
  color: #fff;
  display: grid;
  place-items: center;
  font-weight: 700;
  font-size: 0.96rem;
  box-shadow: 0 4px 14px rgb(14 165 233 / 0.32);
}

.access-meta {
  font-size: 0.74rem;
  color: var(--text-muted);
}

.main-nav {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.nav-btn {
  padding: 6px 14px;
  border: 1px solid transparent;
  border-radius: var(--radius-sm);
  background: transparent;
  font-size: 0.88rem;
  font-weight: 600;
  color: var(--text-secondary);
  cursor: pointer;
}

.nav-btn.active {
  background: var(--primary-soft);
  color: var(--primary);
}

.theme-btn {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: var(--surface);
  cursor: pointer;
  font-size: 0.95rem;
  transition: border-color 0.15s, background-color 0.15s;
}

.theme-btn:hover {
  border-color: var(--border-strong);
  background: var(--surface-muted);
}

.main-content {
  width: 100%;
  max-width: 1280px;
  margin: 0 auto;
  padding: 16px 16px 28px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  flex: 1;
}

.site-footer {
  width: 100%;
  max-width: 1280px;
  margin: 0 auto;
  padding: 16px 16px 32px;
  border-top: 1px dashed var(--border);
  text-align: center;
  font-size: 0.78rem;
  color: var(--text-muted);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.footer-disclaimer {
  margin: 0;
}

.footer-contact {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex-wrap: wrap;
}

.footer-contact strong {
  color: var(--text-secondary);
}

.footer-contact code {
  background: var(--primary-soft);
  color: var(--primary);
  padding: 1px 6px;
  border-radius: 5px;
  font-weight: 600;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}

.footer-sep {
  opacity: 0.5;
}

.footer-copy-btn {
  padding: 1px 8px;
  border: 1px solid var(--border-strong);
  border-radius: 999px;
  background: var(--surface);
  color: var(--text-secondary);
  font-size: 0.73rem;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s;
}

.footer-copy-btn:hover {
  border-color: var(--primary);
  color: var(--primary);
}
</style>
