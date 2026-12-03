import { onBeforeUnmount, onMounted } from 'vue'

/**
 * Modern Web Guidance: validate-input-after-interaction
 * Keeps aria-invalid and aria-describedby synchronized with :user-invalid,
 * and announces newly invalid fields via one polite live region.
 */
let sharedAnnouncer = null
function getAnnouncer() {
  if (!sharedAnnouncer) {
    sharedAnnouncer = document.createElement('div')
    sharedAnnouncer.setAttribute('aria-live', 'polite')
    sharedAnnouncer.className = 'visually-hidden'
    document.body.append(sharedAnnouncer)
  }
  return sharedAnnouncer
}

export function useFormAriaSync(formRef) {
  const flagged = new WeakSet()
  const announced = new WeakSet()
  let timer = null

  const linkError = (el, shown) => {
    const errorId = el.dataset.error
    if (!errorId) return
    const ids = (el.getAttribute('aria-describedby') || '')
      .split(/\s+/)
      .filter((id) => id && id !== errorId)
    if (shown) ids.push(errorId)
    if (ids.length) el.setAttribute('aria-describedby', ids.join(' '))
    else el.removeAttribute('aria-describedby')
  }

  const syncAria = (el, announce = false) => {
    if (!el || !el.matches?.('input, select, textarea')) return
    const supportsUserInvalid = CSS.supports('selector(:user-invalid)')
    const invalid = supportsUserInvalid ? el.matches(':user-invalid') : !el.validity.valid

    if (invalid) {
      if (announce && !announced.has(el)) {
        const errNode = el.dataset.error ? document.getElementById(el.dataset.error) : null
        if (errNode) {
          const announcer = getAnnouncer()
          clearTimeout(timer)
          announcer.textContent = ''
          timer = setTimeout(() => {
            announcer.textContent = errNode.textContent.trim()
          }, 400)
          announced.add(el)
        }
      }
      el.setAttribute('aria-invalid', 'true')
      linkError(el, true)
      flagged.add(el)
    } else if (flagged.has(el) || el.getAttribute('aria-invalid') !== 'true') {
      el.setAttribute('aria-invalid', 'false')
      linkError(el, false)
      flagged.delete(el)
      announced.delete(el)
    }
  }

  const onBlur = (e) => syncAria(e.target, true)
  const onInput = (e) => {
    if (e.target?.hasAttribute?.('aria-invalid')) syncAria(e.target)
  }
  const onChange = (e) => syncAria(e.target, true)
  const onInvalid = (e) => {
    announced.add(e.target)
    syncAria(e.target)
  }

  onMounted(() => {
    const root = formRef.value
    if (!root) return
    root.querySelectorAll('input, select, textarea').forEach((el) => {
      if (!el.hasAttribute('aria-invalid')) el.setAttribute('aria-invalid', 'false')
    })
    root.addEventListener('blur', onBlur, true)
    root.addEventListener('input', onInput)
    root.addEventListener('change', onChange, true)
    root.addEventListener('invalid', onInvalid, true)
  })

  onBeforeUnmount(() => {
    const root = formRef.value
    if (!root) return
    clearTimeout(timer)
    root.removeEventListener('blur', onBlur, true)
    root.removeEventListener('input', onInput)
    root.removeEventListener('change', onChange, true)
    root.removeEventListener('invalid', onInvalid, true)
  })
}
