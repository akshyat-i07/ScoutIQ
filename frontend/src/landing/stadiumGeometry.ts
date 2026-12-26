import * as THREE from 'three'

export function buildStadium(scene: THREE.Scene, lowPower: boolean) {
  const model = new THREE.Group()
  const tactics = new THREE.Group()
  const geometries = new Set<THREE.BufferGeometry>()
  const materials = new Set<THREE.Material>()
  const geometry = <T extends THREE.BufferGeometry>(value: T) => { geometries.add(value); return value }
  const material = <T extends THREE.Material>(value: T) => { materials.add(value); return value }
  const shaded = (color: number, roughness = 0.86) => material(new THREE.MeshStandardMaterial({ color, roughness }))
  const box = geometry(new THREE.BoxGeometry(1, 1, 1))
  const concrete = shaded(0x142439)
  const dark = shaded(0x0b1424)
  const trim = shaded(0x264352, 0.58)
  const turf = [shaded(0x11372f), shaded(0x164438)]
  const mint = material(new THREE.MeshBasicMaterial({ color: 0x68efb0 }))
  const cool = material(new THREE.MeshBasicMaterial({ color: 0x93aeda }))
  const paint = material(new THREE.LineBasicMaterial({ color: 0x6cfabe, transparent: true, opacity: 0.93 }))
  const orbit = material(new THREE.LineDashedMaterial({ color: 0x78ddb8, dashSize: 1.25, gapSize: 1.1, transparent: true, opacity: 0.68 }))
  scene.add(model, new THREE.HemisphereLight(0xb3dbf7, 0x172230, 2.0))
  const key = new THREE.DirectionalLight(0xbdeaff, 2.4)
  key.position.set(-24, 50, 13)
  scene.add(key)
  model.add(tactics)

  function block(x: number, y: number, z: number, w: number, h: number, d: number, surface: THREE.Material) {
    const mesh = new THREE.Mesh(box, surface)
    mesh.position.set(x, y, z)
    mesh.scale.set(w, h, d)
    model.add(mesh)
    return mesh
  }
  function line(points: THREE.Vector3[], surface: THREE.LineBasicMaterial | THREE.LineDashedMaterial, target = model) {
    const track = new THREE.Line(geometry(new THREE.BufferGeometry().setFromPoints(points)), surface)
    track.computeLineDistances()
    target.add(track)
  }
  const v = (x: number, z: number, y = 0.27) => new THREE.Vector3(x, y, z)
  function outline(x0: number, z0: number, x1: number, z1: number, height?: number) {
    line([v(x0,z0,height),v(x1,z0,height),v(x1,z1,height),v(x0,z1,height),v(x0,z0,height)], paint)
  }
  function arc(x: number, radius: number, start: number, end: number) {
    line(Array.from({ length: 41 }, (_, index) => {
      const theta = start + (end - start) * index / 40
      return v(x + radius * Math.cos(theta), radius * Math.sin(theta))
    }), paint)
  }

  block(0,-2.5,0,139,2,100,dark)
  block(0,-1.45,0,135,0.4,96,trim)
  block(0,-0.8,0,132,1,94,concrete)
  block(0,-0.22,0,112,0.6,77,turf[0])
  for (let i = 0; i < 12; i++) block(-48.125 + i * 8.75,0.075,0,8.75,0.18,68,turf[i % 2])
  outline(-52.5,-34,52.5,34)
  line([v(0,-34),v(0,34)],paint)
  arc(0,9.15,0,Math.PI*2)
  for (const side of [-1,1]) {
    const end = side * 52.5
    outline(end,-20.16,end - side * 16.5,20.16)
    outline(end,-9.16,end - side * 5.5,9.16)
    arc(side * 41.5,9.15,side === 1 ? 2.22 : -0.92,side === 1 ? 4.06 : 0.92)
    for (const z of [-3.66,3.66]) block(end,1.14,z,.14,2.28,.14,cool)
    block(end,2.28,0,.14,.14,7.45,cool)
  }

  const seatLayouts: [number, number, number, number][] = []
  const rows = lowPower ? 4 : 6
  for (const side of [-1,1]) {
    for (let tier = 0; tier < rows; tier++) {
      const y = 0.38 + tier * 0.37
      const z = side * (38.5 + tier * 1.06)
      const x = side * (57 + tier * 1.06)
      block(0,y-0.16,z,112,0.33,1.12,concrete)
      block(x,y-0.16,0,1.12,0.33,71,concrete)
      for (let step = -52; step <= 52; step += lowPower ? 2.5 : 1.55)
        if (Math.abs(step % 14) > 1.9) seatLayouts.push([step,y+0.14,z,0])
      for (let step = -33; step <= 33; step += lowPower ? 2.5 : 1.55)
        if (Math.abs(step % 11) > 1.4) seatLayouts.push([x,y+0.14,step,Math.PI / 2])
    }

    const roofHeight = rows * 0.37 + 1.7
    block(0,roofHeight,side * 46.2,115,0.34,2.5,trim)
    block(side * 65.2,roofHeight,0,2.5,0.34,74,trim)
    block(0,roofHeight - .22,side * 45.0,114,.10,.10,mint)
    for (const x of [-49,-25,0,25,49]) block(x,roofHeight/2,side*46.8,.23,roofHeight,.25,trim)
    for (const z of [-45,45]) {
      block(side*61,5.1,z,.37,10.2,.37,trim)
      block(side*61,10.2,z,3.2,.52,1.1,cool)
    }
  }
  const chairs = new THREE.InstancedMesh(box, shaded(0xffffff), seatLayouts.length)
  const chair = new THREE.Object3D()
  seatLayouts.forEach(([x,y,z,angle], index) => {
    chair.position.set(x,y,z)
    chair.rotation.y = angle
    chair.scale.set(.72,.36,.48)
    chair.updateMatrix()
    chairs.setMatrixAt(index, chair.matrix)
    chairs.setColorAt(index, new THREE.Color(index % 11 < 3 ? 0x345b63 : 0x183542))
  })
  model.add(chairs)

  // Procedural halos approximate soft bloom without a full-screen postprocessing pass.
  const glowCanvas = document.createElement('canvas')
  glowCanvas.width = glowCanvas.height = 48
  const context = glowCanvas.getContext('2d')
  const gradient = context?.createRadialGradient(24,24,0,24,24,24)
  if (context && gradient) {
    gradient.addColorStop(0,'rgba(183,245,255,.82)')
    gradient.addColorStop(.24,'rgba(95,192,237,.25)')
    gradient.addColorStop(1,'rgba(32,80,124,0)')
    context.fillStyle = gradient
    context.fillRect(0,0,48,48)
  }
  const glow = new THREE.CanvasTexture(glowCanvas)
  const haloSurface = material(new THREE.SpriteMaterial({ map: glow, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, opacity: 0.67 }))
  for (const x of [-61,61]) for (const z of [-45,45]) {
    const halo = new THREE.Sprite(haloSurface)
    halo.position.set(x,10.25,z)
    halo.scale.set(14,14,1)
    model.add(halo)
  }

  const markerGeometry = geometry(new THREE.SphereGeometry(0.72, 10, 7))
  const positions = [[-41,0],[-23,-17],[-22,17],[-8,-6],[0,15],[15,-15],[30,0],[18,22]]
  const markers = positions.map(([x,z]) => {
    const marker = new THREE.Mesh(markerGeometry,mint)
    marker.position.copy(v(x,z,0.73))
    tactics.add(marker)
    return marker.position
  })
  const passes = [[1,3],[3,5],[5,6],[2,4],[4,7]].map(([a,b]) => {
    line([markers[a],markers[b]],orbit,tactics)
    const marker = new THREE.Mesh(markerGeometry,cool)
    marker.scale.setScalar(.4)
    tactics.add(marker)
    return { start: markers[a], end: markers[b], marker }
  })

  const dots = Float32Array.from(Array.from({length: lowPower ? 42 : 118}, (_, i) =>
    [Math.sin(i * 12.37) * 112, 4 + (i % 17) * 1.8, Math.cos(i * 6.35) * 87]).flat())
  const particleGeometry = geometry(new THREE.BufferGeometry())
  particleGeometry.setAttribute('position', new THREE.BufferAttribute(dots, 3))
  const particles = new THREE.Points(particleGeometry, material(new THREE.PointsMaterial({
    color: 0x8bd6bc, size: .38, transparent: true, opacity: .43, depthWrite: false,
  })))
  scene.add(particles)

  return { model, tactics, particles, passes, dispose() {
    scene.clear()
    geometries.forEach(item => item.dispose())
    materials.forEach(item => item.dispose())
    glow.dispose()
  } }
}
