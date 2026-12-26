import { useEffect, useRef } from 'react'
import * as THREE from 'three'
import { buildStadium } from './stadiumGeometry'

const progressBetween = (value: number, from: number, to: number) =>
  THREE.MathUtils.smoothstep(value, from, Math.max(from + 1, to))

export default function Stadium() {
  const surface = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const element = surface.current
    if (!element) return
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
    const lowPower = window.matchMedia('(max-width: 750px), (pointer: coarse)').matches
    const canvas = document.createElement('canvas')
    let renderer: THREE.WebGLRenderer
    try {
      const attributes: WebGLContextAttributes = { alpha: true, antialias: !lowPower, powerPreference: 'low-power' }
      const context = canvas.getContext('webgl2', attributes)
      if (!(context instanceof WebGL2RenderingContext)) return
      renderer = new THREE.WebGLRenderer({ alpha: true, antialias: !lowPower, canvas, context })
    } catch {
      return
    }
    renderer.setClearColor(0x04060f, 0)
    renderer.outputColorSpace = THREE.SRGBColorSpace
    const camera = new THREE.PerspectiveCamera(40, 1, 1, 550)
    const scene = new THREE.Scene()
    scene.fog = new THREE.FogExp2(0x04060f, 0.0032)
    const stadium = buildStadium(scene, lowPower)
    canvas.setAttribute('aria-hidden', 'true')
    element.append(canvas)

    let frame = 0
    let lastDraw = 0
    let slowFrames = 0
    let lost = false
    let displayedScroll = 0
    let quality = Math.min(window.devicePixelRatio || 1, lowPower ? 1.1 : 1.65)
    let featuresAt = 0
    let analyticsAt = 0
    let discoveryAt = 0
    let width = 1

    function schedule() {
      if (!frame && !lost && !document.hidden) frame = requestAnimationFrame(draw)
    }

    function resize() {
      if (!element) return
      width = Math.max(1, element.clientWidth)
      const height = Math.max(1, element.clientHeight)
      camera.aspect = width / height
      camera.updateProjectionMatrix()
      renderer.setPixelRatio(quality)
      renderer.setSize(width, height, false)
      featuresAt = document.getElementById('features')?.offsetTop ?? height
      analyticsAt = document.getElementById('analytics')?.offsetTop ?? height * 2
      discoveryAt = document.getElementById('discovery')?.offsetTop ?? height * 3
      schedule()
    }

    function draw(now: number) {
      frame = 0
      if (lost || document.hidden) return
      const elapsed = now - lastDraw
      if (motion.matches || elapsed >= (lowPower ? 33 : 26)) {
        if (lastDraw && elapsed > 53) slowFrames++
        else slowFrames = Math.max(0, slowFrames - 1)
        if (slowFrames >= 24 && quality > 1) {
          quality = 1
          resize()
        }
        lastDraw = now
        displayedScroll = motion.matches ? 0 : THREE.MathUtils.lerp(displayedScroll, window.scrollY, 0.09)
        const shift = progressBetween(displayedScroll, 0, featuresAt)
        const overhead = progressBetween(displayedScroll, featuresAt, analyticsAt) *
          (1 - progressBetween(displayedScroll, analyticsAt, discoveryAt))
        const close = progressBetween(displayedScroll, analyticsAt, discoveryAt)
        const narrow = width < 720
        camera.position.set(74 - 55 * overhead, 61 + 85 * overhead + 12 * shift, (narrow ? 153 : 119) - 48 * overhead + 36 * shift - 24 * close)
        camera.lookAt((narrow ? 2 : -16) * shift * (1 - close), 20 - 10 * shift, -3)
        stadium.model.rotation.y = -0.05 + 0.20 * shift * (1 - close)
        stadium.model.position.y = motion.matches ? 0 : -10 * (1 - THREE.MathUtils.smoothstep(now, 0, 1300))
        stadium.tactics.visible = overhead > 0.08 || !motion.matches
        stadium.particles.rotation.y = motion.matches ? 0 : now * 0.000023
        for (const [index, pass] of stadium.passes.entries()) {
          pass.marker.position.lerpVectors(pass.start, pass.end, motion.matches ? 0 : (now / 3800 + index * 0.23) % 1)
        }
        renderer.render(scene, camera)
        element?.classList.add('stadium-rendered')
      }
      if (!motion.matches) schedule()
    }

    function changeVisibility() {
      if (document.hidden) {
        cancelAnimationFrame(frame)
        frame = 0
      } else {
        lastDraw = 0
        schedule()
      }
    }
    function contextLost(event: Event) {
      event.preventDefault()
      lost = true
      cancelAnimationFrame(frame)
      frame = 0
      element?.classList.remove('stadium-rendered')
    }
    function contextRestored() {
      lost = false
      resize()
    }

    const observer = new ResizeObserver(resize)
    observer.observe(element)
    const page = element.closest('.landing-page')
    if (page) observer.observe(page)
    document.addEventListener('visibilitychange', changeVisibility)
    motion.addEventListener('change', schedule)
    canvas.addEventListener('webglcontextlost', contextLost)
    canvas.addEventListener('webglcontextrestored', contextRestored)
    resize()

    return () => {
      lost = true
      cancelAnimationFrame(frame)
      observer.disconnect()
      document.removeEventListener('visibilitychange', changeVisibility)
      motion.removeEventListener('change', schedule)
      canvas.removeEventListener('webglcontextlost', contextLost)
      canvas.removeEventListener('webglcontextrestored', contextRestored)
      stadium.dispose()
      renderer.dispose()
      canvas.remove()
      element.classList.remove('stadium-rendered')
    }
  }, [])
  return <div className="landing-stadium" ref={surface} aria-hidden="true" />
}
