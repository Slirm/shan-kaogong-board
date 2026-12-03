import { onBeforeUnmount, onMounted } from 'vue'

/**
 * Modern Web Guidance: light-dismiss-a-dialog + dialog fallback
 * Uses native <dialog closedby="any"> + showModal(), and adds pointerdown/pointerup
 * outside-rect fallback ONLY when HTMLDialogElement.prototype lacks closedBy (e.g. Safari).
 */
export function useDialogLightDismiss(dialogRef, onCloseCallback) {
  let pressedOutside = false

  const isOutside = (e, dialog) => {
    const r = dialog.getBoundingClientRect()
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom
  }

  const onPointerDown = (e) => {
    const dialog = dialogRef.value
    if (!dialog) return
    pressedOutside = isOutside(e, dialog)
  }

  const onPointerUp = (e) => {
    const dialog = dialogRef.value
    if (!dialog) return
    if (pressedOutside && isOutside(e, dialog)) {
      dialog.close()
    }
    pressedOutside = false
  }

  const onNativeClose = () => {
    const dialog = dialogRef.value
    if (!dialog) return
    const val = dialog.returnValue
    dialog.returnValue = ''
    if (onCloseCallback) onCloseCallback(val)
  }

  onMounted(() => {
    const dialog = dialogRef.value
    if (!dialog) return
    dialog.addEventListener('close', onNativeClose)
    if (!('closedBy' in HTMLDialogElement.prototype)) {
      dialog.addEventListener('pointerdown', onPointerDown)
      dialog.addEventListener('pointerup', onPointerUp)
    }
  })

  onBeforeUnmount(() => {
    const dialog = dialogRef.value
    if (!dialog) return
    dialog.removeEventListener('close', onNativeClose)
    dialog.removeEventListener('pointerdown', onPointerDown)
    dialog.removeEventListener('pointerup', onPointerUp)
  })
}
