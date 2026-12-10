function machine3D(box, onTap) {
  const none = { spin() {} };
  if (typeof THREE === 'undefined' || !box) {
    if (box) box.textContent = 'Trình duyệt không hỗ trợ 3D, hãy dùng nút bên dưới.';
    return none;
  }
  let r;
  try {
    r = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  } catch (e) {
    box.textContent = 'Trình duyệt không hỗ trợ 3D, hãy dùng nút bên dưới.';
    return none;
  }
  r.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  const oldCanvas = box.querySelector('canvas');
  if (oldCanvas) oldCanvas.remove();
  box.prepend(r.domElement);

  const scene = new THREE.Scene();
  const cam = new THREE.PerspectiveCamera(32, 1, 0.1, 50);
  cam.position.set(0, 1.6, 10);
  cam.lookAt(0, 0, 0);
  scene.add(new THREE.HemisphereLight(0xffffff, 0x33251c, 0.85));
  const sun = new THREE.DirectionalLight(0xffffff, 0.65);
  sun.position.set(3, 5, 4);
  scene.add(sun);

  const all = new THREE.Group();
  scene.add(all);

  // 3-step cel-shaded toon ramp
  const ramp = new THREE.DataTexture(new Uint8Array([170, 170, 170, 225, 225, 225, 255, 255, 255]), 3, 1, THREE.RGBFormat);
  ramp.minFilter = ramp.magFilter = THREE.NearestFilter;
  ramp.needsUpdate = true;

  const mat = (c, o) => new THREE.MeshToonMaterial(Object.assign({ color: c, gradientMap: ramp }, o));
  const ink = new THREE.MeshBasicMaterial({ color: 0x2b2420, side: THREE.BackSide });
  const pen = new THREE.LineBasicMaterial({ color: 0x2b2420 });
  const strokes = [];
  let seed = 0;

  const jitter = (g, a) => {
    const n = g.clone();
    const v = n.attributes.position;
    for (let k = 0; k < v.count; k++) {
      const x = v.getX(k);
      const y = v.getY(k);
      const z = v.getZ(k);
      const h = (m) => Math.sin(x * 37 + y * 91 + z * 53 + m) * a;
      v.setXYZ(k, x + h(1 + seed), y + h(2 + seed), z + h(3 + seed));
    }
    return n;
  };

  // 3 alternating ink-outline frames for a living hand-drawn feel
  const sketch = (o, g) => {
    g.computeBoundingBox();
    const d = g.boundingBox.getSize(new THREE.Vector3());
    const w = 0.07;
    const frames = [0, 2, 4].map((k) => {
      seed = k;
      const f = new THREE.Group();
      const hull = new THREE.Mesh(jitter(g, 0.014), ink);
      hull.scale.set(1 + w / Math.max(0.01, d.x), 1 + w / Math.max(0.01, d.y), 1 + w / Math.max(0.01, d.z));
      f.add(hull, new THREE.LineSegments(jitter(new THREE.EdgesGeometry(g, 30), 0.022), pen));
      o.add(f);
      return f;
    });
    strokes.push(frames);
  };

  const add = (g, m, x, y, z, to = all, line = true) => {
    const o = new THREE.Mesh(g, m);
    o.position.set(x, y, z);
    to.add(o);
    if (line) sketch(o, g);
    return o;
  };

  const orange = mat(0xff7a2b);
  const dark = mat(0x292c34);
  const cream = mat(0xf1ede6);

  // Machine body
  add(new THREE.CylinderGeometry(1.15, 1.35, 1.5, 40), orange, 0, -1.25, 0);
  add(new THREE.CylinderGeometry(1.45, 1.5, 0.22, 40), dark, 0, -2.08, 0);
  add(new THREE.CylinderGeometry(1.2, 1.2, 0.18, 40), dark, 0, -0.45, 0);
  add(new THREE.BoxGeometry(0.7, 0.5, 0.3), dark, 0, -1.65, 1.18);

  // Turn knob
  const knob = new THREE.Group();
  knob.position.set(0, -1.02, 1.3);
  all.add(knob);
  add(new THREE.CylinderGeometry(0.33, 0.33, 0.18, 32), cream, 0, 0, 0, knob).rotation.x = Math.PI / 2;
  add(new THREE.BoxGeometry(0.5, 0.12, 0.14), dark, 0, 0, 0.13, knob);

  // Glass globe and lid
  add(new THREE.SphereGeometry(1.42, 48, 32), mat(0x9cc7e8, { transparent: true, opacity: 0.16, depthWrite: false }), 0, 0.78, 0, all, false).renderOrder = 2;
  const rim = new THREE.Group();
  rim.position.set(0, 0.78, 0);
  scene.add(rim);
  const rings = [0, 2, 4].map((k) => {
    seed = k;
    const t = jitter(new THREE.TorusGeometry(1.43, 0.022, 6, 80), 0.016);
    const m = new THREE.Mesh(t, new THREE.MeshBasicMaterial({ color: 0x2b2420 }));
    rim.add(m);
    return m;
  });
  rim.lookAt(cam.position);
  strokes.push(rings);

  const shine = new THREE.Mesh(new THREE.TorusGeometry(1.15, 0.035, 6, 30, 0.8), new THREE.MeshBasicMaterial({ color: 0xffffff }));
  shine.rotation.z = 2;
  shine.position.z = 0.9;
  rim.add(shine);
  add(new THREE.CylinderGeometry(0.45, 0.6, 0.28, 32), orange, 0, 2.18, 0);
  add(new THREE.SphereGeometry(0.16, 20, 16), cream, 0, 2.42, 0);

  // Blind bags inside globe
  const colors = [0xff7a2b, 0x6fbfa8, 0xf2a0b0, 0xffc94d];
  const balls = [];
  const outline = new THREE.Shape();
  outline.moveTo(-0.19, -0.27);
  for (let k = 1; k <= 8; k++) outline.lineTo(-0.19 + k * 0.0475, k % 2 ? -0.32 : -0.27);
  outline.lineTo(0.19, 0.27);
  for (let k = 1; k <= 8; k++) outline.lineTo(0.19 - k * 0.0475, k % 2 ? 0.32 : 0.27);
  const bag = new THREE.ExtrudeGeometry(outline, { depth: 0.09, bevelEnabled: false });
  bag.translate(0, 0, -0.045);

  const c = document.createElement('canvas');
  c.width = c.height = 64;
  const x = c.getContext('2d');
  x.font = '800 54px Nunito,sans-serif';
  x.textAlign = 'center';
  x.textBaseline = 'middle';
  x.fillStyle = '#2b2420';
  x.fillText('?', 32, 35);
  const mark = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false });

  const layers = [[-0.1, 0.72, 8], [-0.02, 0.22, 3], [0.34, 0.92, 9], [0.8, 0.68, 6]];
  let idx = 0;
  for (const [y, rad, n] of layers) {
    for (let k = 0; k < n; k++, idx++) {
      const g = new THREE.Group();
      const a = (k / n) * Math.PI * 2 + y * 3;
      add(bag, mat(colors[idx % 4]), 0, 0, 0, g);
      add(new THREE.PlaneGeometry(0.26, 0.26), mark, 0, 0, 0.05, g, false);
      add(new THREE.PlaneGeometry(0.26, 0.26), mark, 0, 0, -0.05, g, false).rotation.y = Math.PI;
      g.position.set(Math.cos(a) * rad, y + 0.05, Math.sin(a) * rad);
      g.rotation.set((Math.random() - 0.5) * 0.7, Math.PI / 2 - a + (Math.random() - 0.5), (Math.random() - 0.5) * 1.6);
      g.userData = { p: g.position.clone(), r: g.rotation.clone(), s: Math.random() * 6 };
      all.add(g);
      balls.push(g);
    }
  }

  const calm = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let start = -1e9;
  let drag = null;
  let moved = 0;
  let yaw = -0.25;
  const el = r.domElement;

  el.onpointerdown = (e) => {
    drag = e.clientX;
    moved = 0;
    try { el.setPointerCapture(e.pointerId); } catch (_) {}
  };
  el.onpointermove = (e) => {
    if (drag === null) return;
    const d = e.clientX - drag;
    drag = e.clientX;
    moved += Math.abs(d);
    yaw += d * 0.01;
  };
  el.onpointerup = () => {
    if (drag !== null && moved < 5 && typeof onTap === 'function') onTap();
    drag = null;
  };
  el.onpointercancel = () => { drag = null; };

  const size = () => {
    const w = Math.max(1, box.clientWidth || 280);
    const h = Math.max(1, box.clientHeight || 300);
    r.setSize(w, h);
    cam.aspect = w / h;
    cam.updateProjectionMatrix();
  };
  if (typeof ResizeObserver !== 'undefined') new ResizeObserver(size).observe(box);
  size();

  r.setAnimationLoop((now) => {
    if (!box.isConnected) {
      r.setAnimationLoop(null);
      return;
    }
    const t = (now - start) / 1400;
    const on = !calm && t >= 0 && t < 1;
    const f = on ? Math.sin(t * Math.PI) : 0;
    for (const b of balls) {
      const { p, r: q, s } = b.userData;
      b.position.set(
        p.x + Math.sin(now * 0.021 + s) * 0.18 * f,
        p.y + Math.abs(Math.sin(now * 0.014 + s)) * 0.7 * f,
        p.z + Math.cos(now * 0.018 + s) * 0.18 * f
      );
      b.rotation.set(
        q.x + f * Math.sin(now * 0.01 + s) * 3,
        q.y,
        q.z + f * Math.cos(now * 0.012 + s) * 3
      );
    }
    knob.rotation.z = on ? -t * Math.PI * 4 : 0;
    all.rotation.y = yaw;
    const frame = calm ? 0 : Math.floor(now / 160) % 3;
    for (const set of strokes) set.forEach((fm, k) => { fm.visible = k === frame; });
    all.rotation.z = f * Math.sin(now * 0.05) * 0.03;
    r.render(scene, cam);
  });

  return {
    spin() {
      start = performance.now();
    }
  };
}
