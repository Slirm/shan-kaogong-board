<template>
  <main class="gate-shell">
    <section class="gate-card card">
      <div class="gate-brand">
        <span class="brand-dot" aria-hidden="true">公</span>
        <div>
          <h1>考公省考智能选岗看板</h1>
          <p class="subtitle">覆盖核心考公大省官方职位表 · 专业大类智能展开 · 隐性门槛一眼提醒</p>
        </div>
      </div>

      <form ref="formRef" class="gate-form" @submit.prevent="handleSubmit" novalidate>
        <div class="field">
          <label for="access-code-input">请输入专属激活码</label>
          <span id="code-hint" class="hint">不区分大小写，单码支持绑定 2 台常用设备，一次验证长期免登</span>
          <input
            id="access-code-input"
            v-model="code"
            class="input code-input"
            type="text"
            required
            minlength="6"
            pattern="[A-Za-z0-9\-]{6,32}"
            autocomplete="off"
            placeholder="请输入激活码（如 VIP-XXXX-XXXX）"
            aria-describedby="code-hint"
            data-error="code-error"
            autofocus
          />
          <div id="code-error" class="error-msg">
            <span role="img" aria-label="错误">✕</span> 请输入 6 位以上字母、数字或连字符组成的有效激活码。
          </div>
        </div>

        <p v-if="serverError" class="server-error" role="alert">{{ serverError }}</p>

        <button type="submit" class="btn btn-primary gate-submit" :disabled="loading">
          {{ loading ? '正在验证并绑定设备...' : '验证激活码并进入看板' }}
        </button>
      </form>

      <div class="gate-contact">
        <div>还没有激活码？小红书搜索 <strong>@阿琛在努力</strong> 获取</div>
        <div class="contact-wx">
          <span>换设备解绑 / 售后微信：<code>knife9909</code></span>
          <button type="button" class="copy-wx-btn" @click="copyWechat">
            {{ copiedWx ? '已复制' : '复制微信号' }}
          </button>
        </div>
      </div>

      <div v-if="isDev" class="gate-footer">
        <span class="demo-tip">本地开发演示码：<code>KG-DEMO-2026</code></span>
      </div>
    </section>
  </main>
</template>

<script setup>
import { ref } from 'vue'
import { apiFetch, getDeviceId, setAccessToken } from '../api/client'
import { useFormAriaSync } from '../composables/useFormAria'

const emit = defineEmits(['unlocked'])
const isDev = import.meta.env.DEV

const formRef = ref(null)
const code = ref('')
const loading = ref(false)
const serverError = ref('')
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

useFormAriaSync(formRef)

const handleSubmit = async () => {
  serverError.value = ''
  if (!formRef.value?.reportValidity()) return

  loading.value = true
  try {
    const res = await apiFetch('/api/access/verify', {
      method: 'POST',
      body: { code: code.value.trim(), device_id: getDeviceId() },
    })
    setAccessToken(res.token)
    emit('unlocked', res)
  } catch (err) {
    serverError.value = err.message || '验证失败，请检查激活码'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.gate-shell {
  min-height: 100dvh;
  display: grid;
  place-items: center;
  padding: 20px;
  background: radial-gradient(circle at top right, var(--primary-soft) 0%, var(--bg) 55%, var(--surface-muted) 100%);
}

.gate-card {
  width: min(460px, 100%);
  padding: 28px;
  box-shadow: var(--shadow-md);
}

.gate-brand {
  display: flex;
  gap: 14px;
  align-items: center;
  margin-bottom: 22px;
}

.brand-dot {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: var(--primary);
  color: #fff;
  display: grid;
  place-items: center;
  font-weight: 700;
  font-size: 1.15rem;
  flex-shrink: 0;
}

.gate-brand h1 {
  margin: 0;
  font-size: 1.25rem;
}

.subtitle {
  margin: 4px 0 0;
  font-size: 0.82rem;
  color: var(--text-muted);
}

.gate-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.code-input {
  text-transform: uppercase;
  letter-spacing: 0.06em;
  font-weight: 600;
}

.server-error {
  margin: 0;
  padding: 10px 12px;
  border-radius: var(--radius-sm);
  background: var(--danger-bg);
  color: var(--danger);
  font-size: 0.85rem;
}

.gate-submit {
  width: 100%;
  min-height: 44px;
  font-size: 0.95rem;
}

.gate-contact {
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px dashed var(--border);
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 0.8rem;
  color: var(--text-muted);
  text-align: center;
}

.gate-contact strong {
  color: var(--text-secondary);
}

.contact-wx {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  flex-wrap: wrap;
}

.contact-wx code {
  background: var(--primary-soft);
  color: var(--primary);
  padding: 1px 6px;
  border-radius: 5px;
  font-weight: 600;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}

.copy-wx-btn {
  padding: 2px 8px;
  border: 1px solid var(--border-strong);
  border-radius: 999px;
  background: var(--surface);
  color: var(--text-secondary);
  font-size: 0.74rem;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s;
}

.copy-wx-btn:hover {
  border-color: var(--primary);
  color: var(--primary);
}

.gate-footer {
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.demo-tip {
  font-size: 0.8rem;
  color: var(--text-muted);
}

.demo-tip code {
  background: var(--primary-soft);
  color: var(--primary);
  padding: 2px 6px;
  border-radius: 6px;
  font-weight: 600;
}
</style>
