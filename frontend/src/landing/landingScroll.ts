const scrollKeys = new Set(['ArrowUp', 'ArrowDown', 'PageUp', 'PageDown', 'Home', 'End', ' '])

export function scrollToLandingSection(hash: string, animate: boolean) {
  const target = hash ? document.getElementById(hash.slice(1)) : null
  if (hash && !target) return

  const start = window.scrollY
  const inset = target ? Number.parseFloat(getComputedStyle(target).scrollMarginTop) || 0 : 0
  const destination = Math.max(0, Math.min(
    target ? target.getBoundingClientRect().top + start - inset : 0,
    document.documentElement.scrollHeight - document.documentElement.clientHeight,
  ))
  const distance = destination - start
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
  const move = (top: number) => window.scrollTo({ top, behavior: 'instant' })
  if (!animate || motion.matches || Math.abs(distance) < 2) {
    move(destination)
    return
  }

  const duration = Math.min(1200, 800 + Math.abs(distance) / 5)
  const listeners = new AbortController()
  let frame = 0
  let lastPosition = start
  const started = performance.now()
  const cancel = () => {
    cancelAnimationFrame(frame)
    listeners.abort()
    motion.removeEventListener('change', reduce)
  }
  const reduce = () => {
    if (!motion.matches) return
    cancel()
    move(destination)
  }
  const tick = (now: number) => {
    // Scrollbar dragging and browser-driven scrolls can occur without a wheel or touch event.
    if (Math.abs(window.scrollY - lastPosition) > 2) {
      cancel()
      return
    }
    const progress = Math.max(0, Math.min(1, (now - started) / duration))
    const eased = (1 - Math.cos(Math.PI * progress)) / 2
    move(start + distance * eased)
    lastPosition = window.scrollY
    if (progress < 1) frame = requestAnimationFrame(tick)
    else cancel()
  }
  const options = { passive: true, signal: listeners.signal }
  window.addEventListener('wheel', cancel, options)
  window.addEventListener('touchstart', cancel, options)
  window.addEventListener('keydown', event => {
    if (scrollKeys.has(event.key) && !event.defaultPrevented) cancel()
  }, options)
  motion.addEventListener('change', reduce)
  frame = requestAnimationFrame(tick)
  return cancel
}
