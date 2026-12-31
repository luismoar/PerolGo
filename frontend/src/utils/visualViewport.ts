/**
 * Keeps CSS custom properties in sync with window.visualViewport so fixed
 * bottom-sheet modals resize and reposition cleanly above the iOS Safari /
 * mobile virtual keyboard, and ensures the focused input stays visible.
 */
export function initVisualViewportSync(): void {
  if (typeof window === 'undefined' || typeof document === 'undefined') {
    return
  }

  const root = document.documentElement
  const vv = window.visualViewport

  let rafId = 0
  let focusTimer: number | undefined
  let lastInnerHeight = window.innerHeight

  const isEditable = (el: EventTarget | null): el is HTMLElement => {
    if (!(el instanceof HTMLElement)) return false
    const tag = el.tagName
    return tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || el.isContentEditable
  }

  const scrollFocusedIntoView = (el: HTMLElement) => {
    const panel = el.closest('.modal-panel')
    if (!panel) return
    el.scrollIntoView({ block: 'center', behavior: 'smooth' })
  }

  const apply = () => {
    rafId = 0
    if (vv) {
      const height = Math.round(vv.height)
      const offsetTop = Math.round(vv.offsetTop)
      root.style.setProperty('--vvh', `${height}px`)
      root.style.setProperty('--vv-top', `${offsetTop}px`)

      // Track keyboard state (layout height minus visual viewport height)
      const baseline = Math.max(window.innerHeight, lastInnerHeight)
      const keyboardOpen = baseline - height > 120 && isEditable(document.activeElement)
      root.classList.toggle('keyboard-open', keyboardOpen)

      if (keyboardOpen && isEditable(document.activeElement)) {
        scrollFocusedIntoView(document.activeElement)
      }
    } else {
      root.style.setProperty('--vvh', `${window.innerHeight}px`)
      root.style.setProperty('--vv-top', '0px')
      root.classList.remove('keyboard-open')
    }
  }

  const scheduleApply = () => {
    if (rafId) return
    rafId = window.requestAnimationFrame(apply)
  }

  apply()

  if (vv) {
    vv.addEventListener('resize', scheduleApply)
    vv.addEventListener('scroll', scheduleApply)
  }

  window.addEventListener('resize', () => {
    if (!isEditable(document.activeElement)) {
      lastInnerHeight = window.innerHeight
    }
    scheduleApply()
  })

  window.addEventListener('orientationchange', () => {
    window.setTimeout(() => {
      lastInnerHeight = window.innerHeight
      scheduleApply()
    }, 250)
  })

  document.addEventListener('focusin', (event) => {
    const target = event.target
    if (!isEditable(target)) return
    scheduleApply()
    if (focusTimer) window.clearTimeout(focusTimer)
    // Wait briefly for the iOS keyboard animation to finish
    focusTimer = window.setTimeout(() => {
      scheduleApply()
      scrollFocusedIntoView(target)
    }, 220)
  })

  document.addEventListener('focusout', () => {
    if (focusTimer) window.clearTimeout(focusTimer)
    window.setTimeout(() => {
      if (!isEditable(document.activeElement)) {
        root.classList.remove('keyboard-open')
        scheduleApply()
      }
    }, 100)
  })
}
