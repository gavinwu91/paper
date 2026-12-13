// Keep all content visible before enhancement. Observe each group once.
export function mountMotion(root) {
  const motion = matchMedia('(prefers-reduced-motion: no-preference)')
  const pointer = matchMedia('(hover: hover) and (pointer: fine)')
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue
      entry.target.classList.add('motion-entered')
      observer.unobserve(entry.target)
    }
  }, { threshold: .12 })
  root.querySelectorAll('[data-reveal]').forEach(element => observer.observe(element))

  let frame = 0
  let active = null

  function clearPointer() {
    cancelAnimationFrame(frame)
    frame = 0
    active?.classList.remove('pointer-active')
    active = null
  }

  function move(event) {
    if (!motion.matches || !pointer.matches || event.pointerType !== 'mouse') return
    const target = event.target.closest('[data-pointer-motion]')
    if (active !== target) clearPointer()
    if (!target) return
    active = target
    cancelAnimationFrame(frame)
    const { clientX, clientY } = event
    frame = requestAnimationFrame(() => {
      const bounds = target.getBoundingClientRect()
      const x = (clientX - bounds.left) / bounds.width
      const y = (clientY - bounds.top) / bounds.height
      target.style.setProperty('--pointer-x', x)
      target.style.setProperty('--pointer-y', y)
      target.classList.add('pointer-active')
    })
  }

  function revealFromEdge(event) {
    if (!motion.matches || !pointer.matches || event.pointerType !== 'mouse') return
    const tab = event.target.closest('.scene-tabs button')
    if (!tab || tab.contains(event.relatedTarget)) return
    const box = tab.getBoundingClientRect()
    const x = (event.clientX - box.left) / box.width - .5
    const y = (event.clientY - box.top) / box.height - .5
    const offset = Math.abs(x) > Math.abs(y)
      ? Math.sign(x) * 100 + '% 0'
      : '0 ' + Math.sign(y) * 100 + '%'
    tab.style.setProperty('--edge', offset)
  }

  root.addEventListener('pointerover', revealFromEdge)
  root.addEventListener('pointermove', move, { passive: true })
  root.addEventListener('pointerleave', clearPointer)
  window.addEventListener('scroll', clearPointer, { passive: true })
  motion.addEventListener('change', clearPointer)
  pointer.addEventListener('change', clearPointer)

  return () => {
    observer.disconnect()
    clearPointer()
    root.removeEventListener('pointerover', revealFromEdge)
    root.removeEventListener('pointermove', move)
    root.removeEventListener('pointerleave', clearPointer)
    window.removeEventListener('scroll', clearPointer)
    motion.removeEventListener('change', clearPointer)
    pointer.removeEventListener('change', clearPointer)
  }
}
