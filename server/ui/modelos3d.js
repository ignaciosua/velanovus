(() => {
  const T = window.THREE; if (!T || !T.GLTFLoader) return;
  const L = new T.GLTFLoader(), cargas = {}, mezcladores = [];
  const bytes = b => { const s = atob(b), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u.buffer; };
  const carga = id => cargas[id] ??= new Promise((ok, no) => { const b = (window.MODELOS || {})[id]; if (!b) return no(new Error("modelo sin cargar: " + id)); L.parse(bytes(b), "", ok, no); });
  const creados = [], controles = [];   // en orden de creacion (encuadra: el protagonista) y los OrbitControls de la escena
  window.modelo = id => {
    const g = new T.Group(); g.name = String(id); g.userData.modelo = id; creados.push(g);
    carga(id).then(gl => {
      const o = T.SkeletonUtils.clone(gl.scene); o.traverse(m => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
      g.add(o); g.userData.clips = gl.animations || []; window.anima(g, g.userData.quiere || "Idle");   // sin pose T: quietos respiran
      if (window.REALISMO !== 0 && !sin("contacto")) { sombraContacto(g, o); if (!sin("base")) ocluyeBase(g); }
    }).catch(e => {
      const m = new T.Mesh(new T.BoxGeometry(1, 1, 1), new T.MeshStandardMaterial({ color: 0xff00ff })); m.position.y = 0.5; g.add(m); g.userData.falta = true; console.warn(e.message);
    });
    return g;
  };
  let manchaTex = null;
  const sombraContacto = (g, o) => {
    manchaTex ??= (() => { const c = document.createElement("canvas"); c.width = c.height = 128; const q = c.getContext("2d"), r = q.createRadialGradient(64, 64, 8, 64, 64, 64);
      r.addColorStop(0, "rgba(0,0,0,0.62)"); r.addColorStop(0.45, "rgba(0,0,0,0.3)"); r.addColorStop(1, "rgba(0,0,0,0)"); q.fillStyle = r; q.fillRect(0, 0, 128, 128); return new T.CanvasTexture(c); })();
    g.updateMatrixWorld(true); const B = new T.Box3().setFromObject(o); if (B.isEmpty()) return;
    B.applyMatrix4(new T.Matrix4().copy(g.matrixWorld).invert()); const w = B.max.x - B.min.x, d = B.max.z - B.min.z, alto = B.max.y - B.min.y;
    if (!(w > 0.05 && d > 0.05)) return;
    const m = new T.Mesh(new T.PlaneGeometry(1, 1), new T.MeshBasicMaterial({ map: manchaTex, transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, fog: true }));
    m.rotation.x = -Math.PI / 2; m.scale.set(w * 1.3, d * 1.3, 1); m.position.set((B.min.x + B.max.x) / 2, B.min.y + 0.02, (B.min.z + B.max.z) / 2);
    m.material.opacity = Math.min(1, 8 / Math.max(w, d, 8) + 0.35);   // en huellas grandes (la montana rusa) una mancha negra enorme se veia falsa
    m.name = "sombra-contacto"; m.renderOrder = 1; m.raycast = () => {}; g.add(m); g.userData.mancha = { m, y0: B.min.y, alto, base: m.material.opacity };
  };
  const VB = new T.Vector3();
  const ocluyeBase = g => { const u = g.userData.mancha; if (!u) return;
    g.traverse(o => { if (!o.isMesh || o.name === "sombra-contacto") return;
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) { if (!m || m.userData.baseOc || !(m.isMeshStandardMaterial || m.isMeshPhongMaterial || m.isMeshLambertMaterial)) continue;
        const U = m.userData.baseOc = { base: { value: -1e9 }, alto: { value: 1 } }, antes = m.onBeforeCompile;
        m.onBeforeCompile = (sh, r) => { if (antes) antes.call(m, sh, r); sh.uniforms.baseOc = U.base; sh.uniforms.altoOc = U.alto;
          sh.vertexShader = "varying float vYOc;\n" + sh.vertexShader.replace("#include <project_vertex>", "#include <project_vertex>\nvYOc = (modelMatrix * vec4(transformed, 1.0)).y;");
          sh.fragmentShader = "uniform float baseOc, altoOc; varying float vYOc;\n" + sh.fragmentShader.replace("#include <map_fragment>", "#include <map_fragment>\ndiffuseColor.rgb *= mix(0.5, 1.0, smoothstep(0.0, altoOc, vYOc - baseOc));"); };
        const k = m.customProgramCacheKey.bind(m); m.customProgramCacheKey = () => k() + "|ocluye"; m.needsUpdate = true; }
      o.onBeforeRender = (r, e, c, geo, mat) => { const U = mat && mat.userData.baseOc; if (!U) return;
        U.base.value = VB.set(0, u.y0, 0).applyMatrix4(g.matrixWorld).y; U.alto.value = Math.min(1.2, Math.max(0.15, u.alto * 0.12 * g.matrixWorld.getMaxScaleOnAxis())); mat.uniformsNeedUpdate = true; }; }); };
  // Bonsai a veces usa new THREE.GLTFLoader().load("id" o ".../id.glb"): si es un modelo de la lista sale de la copia local (no hay red)
  const cargaOrig = T.GLTFLoader.prototype.load;
  T.GLTFLoader.prototype.load = function (url, ok, progreso, error) {
    const id = String(url).replace(/^.*\//, "").replace(/\.glb.*$/, "");
    if (!(window.MODELOS || {})[id]) return cargaOrig.call(this, url, ok, progreso, error);
    carga(id).then(gl => ok && ok({ ...gl, scene: T.SkeletonUtils.clone(gl.scene) }), e => error && error(e));
  };
  window.anima = (g, nombre = "Walk") => {
    const cs = g && g.userData && g.userData.clips; if (!cs) { if (g && g.userData) g.userData.quiere = nombre; return null; }
    const n = String(nombre).toLowerCase(), c = cs.find(x => x.name.toLowerCase() === n) || cs.find(x => x.name.toLowerCase().includes(n)); if (!c) return null;
    let m = g.userData.mezclador; if (!m) { m = new T.AnimationMixer(g); g.userData.mezclador = m; mezcladores.push(m); }
    if (g.userData.anim === c.name) return m; m.stopAllAction(); m.clipAction(c).play(); g.userData.anim = c.name; return m;
  };
  if (T.OrbitControls) { const OC = T.OrbitControls; T.OrbitControls = class extends OC { constructor(c, d) {
    super(c, d instanceof Element ? d : d && d.domElement instanceof Element ? d.domElement : document.querySelector("canvas") || document.body); controles.push(this); boton(); }
    update(...a) { return P.on ? false : super.update(...a); } }; }   // caminando, el update() del juego no regresa la camara a la orbita
  const P = { on: false, yaw: 0, pitch: 0, teclas: {}, antes: null };
  const piso = (x, z) => TER ? Math.max(TER.h(x, z), TER.agua) : 0;
  const boton = () => { if (P.b || window.CINE) return; const en = window.LANG_UI === "en";
    const pon = () => { if (P.b || !document.body) return;
      const b = P.b = document.createElement("button"); b.dataset.v3 = "1"; b.textContent = "🚶"; b.setAttribute("aria-pressed", "false");
      const t = () => { b.title = P.on ? (en ? "Fly (free camera)" : "Volar (cámara libre)") : (en ? "Walk around (WASD or arrows, drag to look)" : "Caminar (WASD o flechas, arrastra para mirar)"); b.setAttribute("aria-label", b.title); };
      b.style.cssText = "position:fixed;top:8px;left:8px;z-index:2147483641;width:40px;height:40px;border-radius:20px;border:2px solid #fff;background:#000;color:#fff;font:20px sans-serif;cursor:pointer;padding:0";
      b.onclick = e => { e.stopPropagation(); camina(!P.on); b.style.background = P.on ? "#fff" : "#000"; b.setAttribute("aria-pressed", String(P.on)); t(); b.blur(); }; t();
      document.body.appendChild(b); };
    document.body ? pon() : addEventListener("DOMContentLoaded", pon); };
  const camina = on => { const oc = controles[0], c = oc && oc.object; if (!c) return; P.on = on;
    if (on) { P.antes = { p: c.position.clone(), q: c.quaternion.clone(), t: oc.target.clone() };
      const r = TER ? TER.tam * 0.45 : 200, x = Math.max(-r, Math.min(r, c.position.x)), z = Math.max(-r, Math.min(r, c.position.z));   // baja donde volaba
      P.yaw = Math.atan2(-(oc.target.x - x), -(oc.target.z - z)); P.pitch = 0; c.position.set(x, piso(x, z) + 1.7, z);   // mirando al centro (en el centro quedaba pegado al protagonista)
      controles.forEach(o => o.enabled = false); }
    else { c.position.copy(P.antes.p); c.quaternion.copy(P.antes.q); oc.target.copy(P.antes.t); P.teclas = {}; controles.forEach(o => o.enabled = true); }
    if (P.pad) P.pad.style.display = on ? "grid" : "none"; else if (on && matchMedia("(pointer: coarse)").matches) cruceta(); };
  const cruceta = () => { const d = P.pad = document.createElement("div"); d.dataset.v3 = "1";
    d.style.cssText = "position:fixed;left:12px;bottom:12px;z-index:2147483641;display:grid;grid-template-columns:repeat(3,48px);grid-template-rows:repeat(3,48px);gap:4px;touch-action:none";
    for (const [k, txt, col, fil] of [["w", "▲", 2, 1], ["a", "◀", 1, 2], ["d", "▶", 3, 2], ["s", "▼", 2, 3]]) { const b = document.createElement("button"); b.textContent = txt;
      b.style.cssText = `grid-column:${col};grid-row:${fil};border-radius:10px;border:2px solid #fff;background:rgba(0,0,0,.55);color:#fff;font:20px sans-serif;touch-action:none`;
      b.onpointerdown = e => { e.preventDefault(); P.teclas[k] = true; }; b.onpointerup = b.onpointerleave = b.onpointercancel = () => { P.teclas[k] = false; }; d.appendChild(b); }
    document.body.appendChild(d); };
  const TECLA = { arrowup: "w", arrowdown: "s", arrowleft: "a", arrowright: "d", w: "w", a: "a", s: "s", d: "d", shift: "shift" };
  addEventListener("keydown", e => { const k = TECLA[e.key.toLowerCase()]; if (P.on && k) { P.teclas[k] = true; e.preventDefault(); e.stopImmediatePropagation(); } }, true);
  addEventListener("keyup", e => { const k = TECLA[e.key.toLowerCase()]; if (k) P.teclas[k] = false; }, true);
  let arrastre = null;   // mirar: arrastrar sobre la escena (sin pointer lock: no lo deja el iframe con sandbox)
  addEventListener("pointerdown", e => { if (P.on && e.target.tagName === "CANVAS") arrastre = { x: e.clientX, y: e.clientY }; });
  addEventListener("pointermove", e => { if (!P.on || !arrastre) return; P.yaw -= (e.clientX - arrastre.x) * 0.005; P.pitch = Math.max(-1.3, Math.min(1.3, P.pitch - (e.clientY - arrastre.y) * 0.005)); arrastre = { x: e.clientX, y: e.clientY }; });
  addEventListener("pointerup", () => { arrastre = null; });
  const paso = (c, d) => { const k = P.teclas, v = (k.shift ? 8 : 3.5) * d, f = (k.w ? 1 : 0) - (k.s ? 1 : 0), l = (k.d ? 1 : 0) - (k.a ? 1 : 0), sy = Math.sin(P.yaw), cy = Math.cos(P.yaw);
    let x = c.position.x + (-sy * f + cy * l) * v, z = c.position.z + (-cy * f - sy * l) * v; const r = TER ? TER.tam * 0.48 : 200; x = Math.max(-r, Math.min(r, x)); z = Math.max(-r, Math.min(r, z));
    c.position.set(x, piso(x, z) + 1.7, z); c.rotation.set(P.pitch, P.yaw, 0, "YXZ"); };
  window.__camina3d = camina;   // pruebas
  const disco = (() => { const c = document.createElement("canvas"); c.width = c.height = 64; const g = c.getContext("2d"), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
    r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.35, "rgba(255,255,255,.7)"); r.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = r; g.fillRect(0, 0, 64, 64); return new T.CanvasTexture(c); })();
  const TIPOS = {
    humo: { n: 140, vida: [3, 5], sube: [0.8, 1.6], abre: 0.35, tam: 2.4, color: [0x9a9a9a, 0x3c3c3c], alfa: 0.45, radio: 0.3 },
    fuego: { n: 160, vida: [0.5, 1.1], sube: [1.5, 3], abre: 0.45, tam: 1.1, color: [0xffc030, 0xe02000], alfa: 0.8, radio: 0.35 },   // sin suma: sobre cielo claro se volvia blanco
    chispas: { n: 90, vida: [0.5, 1.2], sube: [2, 5], abre: 2.2, tam: 0.22, color: [0xfff1a0, 0xff7700], alfa: 1, radio: 0.2, g: -9, suma: true },
    lluvia: { n: 1600, area: 40, alto: 25, sube: [-18, -14], abre: 0, tam: 0.25, color: [0x5a6f90, 0x5a6f90], alfa: 0.65 },
    nieve: { n: 1200, area: 40, alto: 25, sube: [-1.6, -0.8], abre: 0.4, tam: 0.35, color: [0xffffff, 0xffffff], alfa: 0.9 },
    polvo: { n: 70, vida: [1, 2.2], sube: [0.2, 0.7], abre: 0.7, tam: 1.3, color: [0xc2a57e, 0x8f7556], alfa: 0.35, radio: 0.6 },
    burbujas: { n: 60, vida: [2, 4], sube: [0.7, 1.4], abre: 0.25, tam: 0.5, color: [0xffffff, 0x7cc8f0], alfa: 0.9, radio: 0.5 },
    magia: { n: 110, vida: [0.8, 1.6], sube: [0.4, 1.4], abre: 1, tam: 0.45, color: [0x30d0ff, 0xd020ff], alfa: 0.7, radio: 0.4, suma: true },
    explosion: { n: 220, vida: [0.5, 1.3], sube: [-1, 4], abre: 6, tam: 0.9, color: [0xffd040, 0xd01800], alfa: 0.9, radio: 0.2, g: -4, unaVez: true },
    fuente: { n: 320, vida: [1, 1.6], sube: [5, 7], abre: 0.8, tam: 0.25, color: [0xcfe8ff, 0x5aa0ff], alfa: 0.8, radio: 0.15, g: -9.8 },
  };
  const SINONIMOS = { smoke: "humo", fire: "fuego", fogata: "fuego", llamas: "fuego", sparks: "chispas", rain: "lluvia", snow: "nieve", dust: "polvo", bubbles: "burbujas",
    magic: "magia", brillos: "magia", explosión: "explosion", fountain: "fuente", agua: "fuente", vapor: "humo", niebla: "humo" };
  const efectos = [], azar = (a, b) => a + Math.random() * (b - a);
  window.efecto = (tipo, o = {}) => {
    const k = String(tipo || "").toLowerCase(), p = { ...(TIPOS[k] || TIPOS[SINONIMOS[k]] || TIPOS.humo), ...o }, n = Math.max(1, Math.min(4000, p.n | 0));
    const pos = new Float32Array(n * 3), col = new Float32Array(n * 4), vel = new Float32Array(n * 3), vida = new Float32Array(n), dura = new Float32Array(n);
    const geo = new T.BufferGeometry(); geo.setAttribute("position", new T.BufferAttribute(pos, 3)); geo.setAttribute("color", new T.BufferAttribute(col, 4));
    const pts = new T.Points(geo, new T.PointsMaterial({ size: p.tam * (p.escala || 1), map: disco, vertexColors: true, transparent: true, depthWrite: false,
      blending: p.suma ? T.AdditiveBlending : T.NormalBlending }));
    pts.frustumCulled = false; pts.name = "efecto:" + k; pts.userData.efecto = k; pts.position.set(+p.x || 0, +p.y || 0, +p.z || 0);
    const c0 = new T.Color(p.color[0]), c1 = new T.Color(p.color[1]), cc = new T.Color(), area = p.area ? p.area * (p.escala || 1) : 0;
    const nace = (i, primera) => {
      const a = Math.random() * Math.PI * 2, r = area ? Math.sqrt(Math.random()) * area / 2 : Math.random() * (p.radio || 0);
      pos[i * 3] = Math.cos(a) * r; pos[i * 3 + 2] = Math.sin(a) * r; pos[i * 3 + 1] = area ? (primera ? Math.random() : 1) * (p.alto || 20) : 0;
      const b = Math.random() * Math.PI * 2, h = Math.random() * p.abre;
      vel[i * 3] = Math.cos(b) * h; vel[i * 3 + 2] = Math.sin(b) * h; vel[i * 3 + 1] = azar(p.sube[0], p.sube[1]);
      dura[i] = area ? 1e9 : azar(p.vida[0], p.vida[1]); vida[i] = primera && !p.unaVez && !area ? Math.random() * dura[i] : 0;
    };
    for (let i = 0; i < n; i++) nace(i, true);
    const e = { pts, paso(d) {
      for (let i = 0; i < n; i++) {
        vida[i] += d;
        if (area ? pos[i * 3 + 1] < 0 : vida[i] > dura[i]) { if (p.unaVez) { col[i * 4 + 3] = 0; continue; } nace(i, false); }
        vel[i * 3 + 1] += (p.g || 0) * d;
        for (let j = 0; j < 3; j++) pos[i * 3 + j] += vel[i * 3 + j] * d;
        const t = area ? 0.5 : vida[i] / dura[i]; cc.copy(c0).lerp(c1, t);
        col[i * 4] = cc.r; col[i * 4 + 1] = cc.g; col[i * 4 + 2] = cc.b; col[i * 4 + 3] = area ? p.alfa : p.alfa * Math.min(1, t * 6) * (1 - t);
      }
      geo.attributes.position.needsUpdate = geo.attributes.color.needsUpdate = true;
    } };
    pts.update = () => {};   // ya se mueve solo (Bonsai llamaba rain.update(t))
    e.paso(0); efectos.push(e); return pts;
  };
  window.effect = window.efecto;   // Bonsai a veces lo escribe en ingles
  // textura("pasto", {repite: 20}): textura dibujada en un canvas (sin archivos ni red) que se repite; para suelos, paredes, techos y caminos
  const lienzos = {};
  const dibuja = k => {
    const c = document.createElement("canvas"); c.width = c.height = 256; const g = c.getContext("2d");
    const fondo = (col) => { g.fillStyle = col; g.fillRect(0, 0, 256, 256); };
    const motas = (n, cols, t0, t1, alfa = 1) => { g.globalAlpha = alfa; for (let i = 0; i < n; i++) { g.fillStyle = cols[i % cols.length]; const t = azar(t0, t1); g.fillRect(Math.random() * 256, Math.random() * 256, t, t); } g.globalAlpha = 1; };
    const filas = (alto, ancho, junta, cols, desfase) => { fondo(junta); for (let y = 0, f = 0; y < 256; y += alto, f++) for (let x = (f % 2) * desfase - ancho; x < 256; x += ancho) {
      g.fillStyle = cols[(Math.random() * cols.length) | 0]; g.fillRect(x + 2, y + 2, ancho - 4, alto - 4); } };
    switch (k) {
      case "pasto": fondo("#4c8a35"); motas(2600, ["#5ea343", "#3f7a2b", "#6bb34c", "#356b25"], 1, 3); break;
      case "tierra": fondo("#7a5535"); motas(2000, ["#6a482b", "#8b6440", "#5c3d22"], 1, 4); break;
      case "arena": fondo("#dcc48e"); motas(3000, ["#cfb47c", "#e8d4a2", "#c4a76c"], 1, 2); break;
      case "piedra": fondo("#8a8a86"); motas(600, ["#9b9b96", "#77776f", "#6a6a64", "#a6a6a0"], 6, 22, 0.6); break;
      case "ladrillo": filas(32, 64, "#cfc6b8", ["#a4442f", "#97402c", "#b04d35", "#8d3a28"], 32); motas(800, ["#00000022"], 1, 3); break;
      case "madera": fondo("#9a6a3c"); for (let x = 0; x < 256; x += 2) { g.fillStyle = `rgba(60,35,15,${azar(0.05, 0.3)})`; g.fillRect(x, 0, 1, 256); } g.fillStyle = "#6e4826"; for (let x = 0; x < 256; x += 64) g.fillRect(x, 0, 2, 256); break;
      case "agua": fondo("#2e6fae"); g.strokeStyle = "rgba(190,225,255,.35)"; g.lineWidth = 2; for (let i = 0; i < 40; i++) { const x = Math.random() * 256, y = Math.random() * 256; g.beginPath(); g.arc(x, y, azar(8, 20), 0.2, 2.6); g.stroke(); } break;
      case "nieve": fondo("#f3f7fc"); motas(1500, ["#e2eaf4", "#ffffff", "#d6e1ee"], 1, 3); break;
      case "asfalto": fondo("#3d3d3f"); motas(3500, ["#4a4a4d", "#2f2f31", "#56565a"], 1, 2); break;
      case "tejas": filas(24, 32, "#5a2a1c", ["#b5482d", "#a63f27", "#c25534"], 16); break;
      default: fondo("#9a9a9a"); motas(1500, ["#888", "#aaa"], 1, 3);
    }
    return c;
  };
  const SIN_TEX = { grass: "pasto", cesped: "pasto", césped: "pasto", dirt: "tierra", sand: "arena", stone: "piedra", roca: "piedra", brick: "ladrillo", ladrillos: "ladrillo",
    wood: "madera", water: "agua", snow: "nieve", road: "asfalto", calle: "asfalto", carretera: "asfalto", roof: "tejas", techo: "tejas", teja: "tejas" };
  const relieves = {};
  const relieve = (c, fuerza = 2.5) => { const n = c.width, d = c.getContext("2d").getImageData(0, 0, n, n).data, o = document.createElement("canvas"); o.width = o.height = n;
    const g = o.getContext("2d"), im = g.createImageData(n, n), L = (x, y) => { const i = (((y + n) % n) * n + ((x + n) % n)) * 4; return (d[i] + d[i + 1] + d[i + 2]) / 765; };
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const dx = (L(x + 1, y) - L(x - 1, y)) * fuerza, dy = (L(x, y + 1) - L(x, y - 1)) * fuerza, l = Math.hypot(dx, dy, 1), i = (y * n + x) * 4;
      im.data[i] = (-dx / l * 0.5 + 0.5) * 255; im.data[i + 1] = (dy / l * 0.5 + 0.5) * 255; im.data[i + 2] = (1 / l * 0.5 + 0.5) * 255; im.data[i + 3] = 255; }
    g.putImageData(im, 0, 0); return o; };
  const texDe = (c, r, color) => { const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(r, r); if (color) t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; return t; };
  // fotos del suelo (window.SUELOS3D = {pasto: {c, n}}, data: de la API): se cargan una vez; metros que cubre cada repeticion
  const FOTOS = {}, foto = (k, n) => { const d = window.SUELOS3D && window.SUELOS3D[k]; if (!d) return null;
    return FOTOS[k + n] ??= (() => { const t = new T.TextureLoader().load(n ? d.n : d.c); t.wrapS = t.wrapT = T.RepeatWrapping; if (!n) t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; return t; })(); };
  const METROS = { pasto: 2.5, tierra: 4, roca: 8, arenisca: 10, arena: 7, playa: 4, nieve: 6 };
  // 4 capas por pesos de vertice; cada foto se lee dos veces (girada y a otra escala) para que no se note la repeticion
  const matSuelo = (G, capas, W, TN, calida) => { G.setAttribute("capa", new T.BufferAttribute(W, 4)); G.setAttribute("tono", new T.BufferAttribute(TN, 1));
    const c = capas.map(k => foto(k, 0)), n = capas.map(k => foto(k, 1)), m = new T.MeshStandardMaterial({ roughness: 0.92, map: c[0], normalMap: n[0], normalScale: new T.Vector2(1, 1) });
    m.onBeforeCompile = sh => { Object.assign(sh.uniforms, { t1: { value: c[1] }, t2: { value: c[2] }, t3: { value: c[3] }, n1: { value: n[1] }, n2: { value: n[2] }, n3: { value: n[3] },
        esc: { value: new T.Vector4(...capas.map(k => 1 / (METROS[k] || 4))) }, tinteRoca: { value: new T.Vector3(...(calida ? [1.32, 1.06, 0.78] : [1, 1, 1])) } });   // arenisca del desierto: la foto es gris parda
      sh.vertexShader = "attribute vec4 capa; attribute float tono; varying vec4 vCapa; varying float vTono; varying vec2 vXZ;\n" + sh.vertexShader.replace("#include <begin_vertex>", "#include <begin_vertex>\nvCapa = capa; vTono = tono; vXZ = (modelMatrix * vec4(position, 1.0)).xz;");
      const fn = "uniform sampler2D t1, t2, t3, n1, n2, n3; uniform vec4 esc; uniform vec3 tinteRoca; varying vec4 vCapa; varying float vTono; varying vec2 vXZ;\n" +
        "vec4 dosVeces(sampler2D t, float e){ vec2 a = vXZ * e, b = mat2(0.8, -0.6, 0.6, 0.8) * vXZ * e * 0.29 + 0.37; float k = 0.5 + 0.5 * sin(vXZ.x * 0.041 + 2.0 * sin(vXZ.y * 0.029)); return mix(texture2D(t, a), texture2D(t, b), 0.2 + 0.3 * k); }\n" +
        "vec3 normalSuelo(){ vec3 q = (texture2D(normalMap, vXZ * esc.x).xyz * vCapa.x + texture2D(n1, vXZ * esc.y).xyz * vCapa.y + texture2D(n2, vXZ * esc.z).xyz * vCapa.z + texture2D(n3, vXZ * esc.w).xyz * vCapa.w) * 2.0 - 1.0; q.y = -q.y; return q; }\n";   // despues de los uniformes de three (map, normalMap)
      sh.fragmentShader = sh.fragmentShader.replace("void main() {", fn + "void main() {").replace("#include <map_fragment>", "vec4 cS = dosVeces(map, esc.x) * vCapa.x + dosVeces(t1, esc.y) * vCapa.y + dosVeces(t2, esc.z) * vec4(tinteRoca, 1.0) * vCapa.z + dosVeces(t3, esc.w) * vCapa.w; diffuseColor.rgb *= cS.rgb * vTono;")
          .replace("#include <normal_fragment_maps>", T.ShaderChunk.normal_fragment_maps.replace("vec3 mapN = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;", "vec3 mapN = normalSuelo();")); };
    return m; };
  window.textura = (tipo, o = {}) => {
    const k0 = String(tipo || "").toLowerCase(), k = SIN_TEX[k0] || k0, r = +o.repite || 1, kf = { piedra: "roca", tierra: "playa" }[k] || k;   // tierra para caminos: la foto de tierra arenosa (la de "tierra" trae pasto)
    if (!sin("suelo") && window.REALISMO !== 0 && foto(kf, 0)) { const t = foto(kf, 0).clone(), q = foto(kf, 1).clone(); t.repeat.set(r, r); q.repeat.set(r, r); t.userData.relieve = q; t.userData.suelo = kf; return t; }   // la foto, si la escena la trae
    const c = lienzos[k] ??= dibuja(k);
    const t = texDe(c, r, true); t.userData.relieve = texDe(relieves[k] ??= relieve(c), r, false); return t;   // el realismo lo pone como normalMap
  };
  window.texture = window.textura;
  const ruido = (sem => { const p = new Uint8Array(512); let a = sem >>> 0; const r = () => ((a = (a + 0x6D2B79F5) >>> 0, Math.imul(a ^ a >>> 15, 1 | a) >>> 0) / 4294967296);
    for (let i = 0; i < 256; i++) p[i] = i; for (let i = 255; i > 0; i--) { const j = (r() * (i + 1)) | 0; [p[i], p[j]] = [p[j], p[i]]; } for (let i = 0; i < 256; i++) p[i + 256] = p[i];
    const f = t => t * t * t * (t * (t * 6 - 15) + 10), g = (h, x, y) => ((h & 1) ? -x : x) + ((h & 2) ? -y : y);
    return (x, y) => { const X = Math.floor(x) & 255, Y = Math.floor(y) & 255; x -= Math.floor(x); y -= Math.floor(y); const u = f(x), v = f(y), A = p[X] + Y, B = p[X + 1] + Y;
      const l = (a, b, t) => a + t * (b - a); return l(l(g(p[A], x, y), g(p[B], x - 1, y), u), l(g(p[A + 1], x, y - 1), g(p[B + 1], x - 1, y - 1), u), v); }; })(7);
  const fbm = (x, z) => { let s = 0, a = 1, f = 1 / 40; for (let i = 0; i < 5; i++) { s += a * ruido(x * f, z * f); a *= 0.5; f *= 2; } return s; };
  window.cuarto = window.room = (o = {}) => {
    const cueva = !!(o.cueva || o.cave), a = +(o.ancho || o.width) || (cueva ? 24 : 12), l = +(o.largo || o.depth) || (cueva ? 24 : 12), h = +(o.alto || o.height) || (cueva ? 8 : 3.2), g = new T.Group();
    g.name = "cuarto"; g.userData.cuarto = { a, l, cueva };
    const mat = (v, def, r, lado = T.FrontSide) => { v = String(v || def); const c = /^(#|0x)[0-9a-f]{6}$/i.test(v);
      return new T.MeshStandardMaterial({ color: c ? new T.Color(v.replace(/^0x/i, "#")) : 0xffffff, map: c ? null : window.textura(v, { repite: r }), roughness: 0.92, side: lado }); };
    const plano = (w, d, m, x, y, z, rx, ry) => { const p = new T.Mesh(new T.PlaneGeometry(w, d), m); p.position.set(x, y, z); p.rotation.set(rx, ry, 0); p.receiveShadow = true; g.add(p); return p; };
    if (cueva) {
      const piso = new T.Mesh(new T.CircleGeometry(1, 64), mat(o.piso || o.floor, "piedra", Math.max(a, l) / 4)); piso.scale.set(a / 2, l / 2, 1); piso.rotation.x = -Math.PI / 2; piso.receiveShadow = true; g.add(piso);
      const G = new T.SphereGeometry(1, 72, 36, 0, Math.PI * 2, 0, Math.PI / 2), P = G.attributes.position;
      for (let i = 0; i < P.count; i++) { const x = P.getX(i), y = P.getY(i), z = P.getZ(i), k = 1 + 0.22 * Math.abs(ruido(x * 2.5 + 7, z * 2.5 + y * 3)) + 0.08 * Math.abs(ruido(x * 8 - 3, z * 8 + y * 6));
        P.setXYZ(i, x * a / 2 * k, y * h * k * (1 - 0.15 * Math.abs(ruido(x * 4, z * 4))), z * l / 2 * k); }
      G.computeVertexNormals(); const d = new T.Mesh(G, mat(o.paredes || o.walls, "piedra", 6, T.BackSide)); d.receiveShadow = true; d.name = "cueva"; g.add(d);
    } else {
      const piso = plano(a, l, mat(o.piso || o.floor, "madera", Math.max(a, l) / 3), 0, 0, 0, -Math.PI / 2, 0), pa = mat(o.paredes || o.walls, "#e9e1d3", Math.max(a, l) / 4);
      plano(a, h, pa, 0, h / 2, -l / 2, 0, 0); plano(a, h, pa, 0, h / 2, l / 2, 0, Math.PI); plano(l, h, pa, -a / 2, h / 2, 0, 0, Math.PI / 2); plano(l, h, pa, a / 2, h / 2, 0, 0, -Math.PI / 2);
      if (o.techo !== false && o.ceiling !== false) plano(a, l, mat(o.techo || o.ceiling, "#f2eee6", Math.max(a, l) / 4), 0, h, 0, Math.PI / 2, 0);
    }
    return g; };
  const penascos = (g, h, agua, cen, tam, base, kroca) => {
    const rnd = azarS(4321), lim = tam * 0.48, n = innerWidth < 700 ? 110 : 240, formas = [0, 1, 2].map(k => { const G = new T.IcosahedronGeometry(1, 3), P = G.attributes.position, v = new T.Vector3();
      for (let i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i); const d = 1 + 0.32 * ruido(v.x * 1.7 + k * 9, v.z * 1.7 + v.y * 1.3) + 0.12 * ruido(v.x * 5 + v.y * 3, v.z * 5 - k * 4); v.multiplyScalar(d); if (v.y < -0.2) v.y *= 0.5; P.setXYZ(i, v.x, v.y, v.z); }
      G.computeVertexNormals(); return G; });
    const tex = kroca && foto(kroca, 0), mat = new T.MeshStandardMaterial({ roughness: 0.93, color: base === "arena" ? 0xf0d2a8 : 0xffffff });
    if (tex) { mat.map = tex.clone(); mat.map.repeat.set(2, 2); mat.normalMap = foto(kroca, 1).clone(); mat.normalMap.repeat.set(2, 2); } else { mat.map = window.textura("piedra", { repite: 2 }); mat.normalMap = mat.map.userData.relieve; }
    const pos = [[], [], []]; for (let t = 0; t < n * 10 && pos[0].length + pos[1].length + pos[2].length < n; t++) {
      const x = (rnd() * 2 - 1) * lim, z = (rnd() * 2 - 1) * lim, rr = Math.hypot(x, z), y = h(x, z); if (rr < cen * 1.6 || y < agua + 0.8) continue;
      const e = 1.2, pend = Math.hypot(h(x + e, z) - h(x - e, z), h(x, z + e) - h(x, z - e)) / (2 * e);
      if (rnd() < (pend > 0.55 ? 0.85 : y > 12 ? 0.5 : 0.03)) pos[(rnd() * 3) | 0].push([x, y, z, pend]); }
    const M = new T.Matrix4(), Q = new T.Quaternion(), E = new T.Euler(), S = new T.Vector3(), V = new T.Vector3();
    pos.forEach((ps, k) => { if (!ps.length) return; const m = new T.InstancedMesh(formas[k], mat, ps.length); m.name = "penascos"; m.castShadow = m.receiveShadow = true;
      ps.forEach(([x, y, z], i) => { const s = 1.2 + 4.5 * rnd() ** 2; S.set(s * (0.85 + 0.4 * rnd()), s * (0.7 + 0.4 * rnd()), s * (0.85 + 0.4 * rnd()));
        const r = Math.max(S.x, S.z) * 0.7, bajo = Math.min(y, ...[[r, 0], [-r, 0], [0, r], [0, -r]].map(([u, w]) => h(x + u, z + w))), gx = (h(x + 1, z) - h(x - 1, z)) / 2, gz = (h(x, z + 1) - h(x, z - 1)) / 2;
        E.set(Math.atan(gz) * 0.6, rnd() * 6.3, -Math.atan(gx) * 0.6, "ZYX"); m.setMatrixAt(i, M.compose(V.set(x, bajo - S.y * 0.3, z), Q.setFromEuler(E), S)); });
      g.add(m); }); };
  const tiempoAgua = { value: 0 };
  const orillaViva = (mat, h, tam, agua) => { const N = 256, A = new Uint8Array(N * N);
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) A[j * N + i] = Math.max(0, Math.min(255, Math.round((agua - h((i + 0.5) / N * tam - tam / 2, (j + 0.5) / N * tam - tam / 2) + 4) / 8 * 255)));
    const tex = new T.DataTexture(A, N, N, T.RedFormat, T.UnsignedByteType); tex.magFilter = tex.minFilter = T.LinearFilter; tex.needsUpdate = true;
    mat.onBeforeCompile = sh => { Object.assign(sh.uniforms, { hondo: { value: tex }, tamA: { value: tam }, tiempo: tiempoAgua });
      sh.vertexShader = "varying vec2 vXZa;\n" + sh.vertexShader.replace("#include <begin_vertex>", "#include <begin_vertex>\nvXZa = (modelMatrix * vec4(position, 1.0)).xz;");
      sh.fragmentShader = "uniform sampler2D hondo; uniform float tamA, tiempo; varying vec2 vXZa;\nfloat rA(vec2 p){ return fract(sin(dot(floor(p), vec2(12.9898, 78.233))) * 43758.5453); }\n" +
        "float nA(vec2 p){ vec2 f = fract(p), u = f * f * (3.0 - 2.0 * f); return mix(mix(rA(p), rA(p + vec2(1, 0)), u.x), mix(rA(p + vec2(0, 1)), rA(p + vec2(1, 1)), u.x), u.y); }\n" +
        sh.fragmentShader.replace("#include <color_fragment>", "#include <color_fragment>\n" +
          "vec2 uvA = vXZa / tamA + 0.5; float prof = (uvA.x < 0.0 || uvA.x > 1.0 || uvA.y < 0.0 || uvA.y > 1.0) ? 4.0 : texture2D(hondo, uvA).r * 8.0 - 4.0;" +
          " float ir = nA(vXZa * 0.9) * 0.25 + nA(vXZa * 3.1 + tiempo * 0.3) * 0.1;" +   // borde irregular
          " diffuseColor.rgb = mix(vec3(0.24, 0.52, 0.5), diffuseColor.rgb, smoothstep(0.2, 2.8, prof));" +   // turquesa poco honda, azul honda
          " float ola = 0.5 + 0.5 * sin(tiempo * 1.3 - prof * 9.0 + nA(vXZa * 0.35) * 6.0), espuma = (1.0 - smoothstep(0.0, 0.22 + 0.1 * ola, prof - ir * 0.4)) * smoothstep(0.35, 0.75, nA(vXZa * 2.3 + vec2(tiempo * 0.2, 0.0)) + 0.3 * ola);" +
          " diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.93, 0.96, 0.97), espuma * 0.8);" +
          " diffuseColor.a *= mix(smoothstep(-0.02, 0.45, prof - ir * 0.3), 1.0, espuma * 0.7);"); };   // transparente en la orilla (se ve la arena mojada)
    mat.customProgramCacheKey = () => "orilla"; mat.needsUpdate = true; };
  const bordeTex = (w, d, k = 1) => { const n = 256, c = document.createElement("canvas"); c.width = c.height = n; const q = c.getContext("2d"), im = q.createImageData(n, n), f = Math.min(1.2, Math.min(w, d) * 0.3) * k;
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { const u = (i + 0.5) / n, v = (j + 0.5) / n, x = u * w, z = v * d, b = Math.min(x, w - x, z, d - z) - 0.6 * f * (ruido(x * 0.5 + 3, z * 0.5) + 0.5 * ruido(x * 1.9, z * 1.9 - 8));
      const a = Math.max(0, Math.min(1, b / f)), k = (j * n + i) * 4; im.data[k] = im.data[k + 1] = im.data[k + 2] = Math.round(255 * a * a * (3 - 2 * a)); im.data[k + 3] = 255; }
    q.putImageData(im, 0, 0); return new T.CanvasTexture(c); };
  const naturaliza = escena => { if (!TER) return; const B = new T.Box3(), V = new T.Vector3(), cambia = [];
    escena.traverse(o => { if (!o.isMesh || o.isInstancedMesh || o.userData.natural || !o.geometry || !o.geometry.parameters) return;
      for (let p = o; p; p = p.parent) if (p.userData.modelo || p.userData.terreno || p.name === "cielo") return;
      const t = o.geometry.type, P = o.geometry.parameters; if (t !== "BoxGeometry" && t !== "PlaneGeometry") return;
      B.setFromObject(o); const w = B.max.x - B.min.x, d = B.max.z - B.min.z, alto = B.max.y - B.min.y; B.getCenter(V);
      if (alto > 0.45 || Math.max(w, d) < 3 || Math.max(w, d) > TER.tam * 0.8 || B.max.y > window.altura(V.x, V.z) + 0.8) return;   // delgado, sobre el suelo
      if (t === "PlaneGeometry" && Math.abs(Math.abs(new T.Vector3(0, 0, 1).applyQuaternion(o.getWorldQuaternion(new T.Quaternion())).y) - 1) > 0.05) return;   // plano acostado
      cambia.push(o); });
    for (const o of cambia) { const P = o.geometry.parameters, caja = o.geometry.type === "BoxGeometry", lw = P.width, ld = caja ? P.depth : P.height;
      const G = new T.PlaneGeometry(lw, ld, Math.max(2, Math.min(80, Math.round(lw / 1.2))), Math.max(2, Math.min(80, Math.round(ld / 1.2))));
      if (caja) G.rotateX(-Math.PI / 2);   // la caja: su cara de arriba; el plano ya venia acostado por su rotacion
      o.updateMatrixWorld(true); const M = o.matrixWorld, Mi = M.clone().invert(), Q = G.attributes.position;
      for (let i = 0; i < Q.count; i++) { V.fromBufferAttribute(Q, i).applyMatrix4(M); V.y = window.altura(V.x, V.z) + 0.06; V.applyMatrix4(Mi); Q.setXYZ(i, V.x, V.y, V.z); }   // sigue el relieve
      G.computeVertexNormals(); o.geometry.dispose(); o.geometry = G; o.userData.natural = true;
      const ms = Array.isArray(o.material) ? o.material : [o.material], m = (ms[0] || new T.MeshStandardMaterial()).clone(), sx = new T.Vector3().setFromMatrixScale(M);
      const c = m.color || new T.Color(1, 1, 1), hsl = c.getHSL({}), ks = m.map && m.map.userData.suelo, tierra = /playa|arena|pasto/.test(ks || "") || hsl.h > 0.03 && hsl.h < 0.17 && hsl.s > 0.15;
      if (ks) { const r = new T.Vector2(lw * Math.abs(sx.x) / (METROS[ks] || 4), ld * Math.abs(caja ? sx.z : sx.y) / (METROS[ks] || 4)); const ud = m.map.userData; m.map.userData = {}; const t2 = m.map.clone(); m.map.userData = ud; m.map = t2; m.map.repeat.copy(r); if (m.normalMap) { m.normalMap = m.normalMap.clone(); m.normalMap.repeat.copy(r); } }   // en metros, sin estirar
      m.alphaMap = bordeTex(lw * Math.abs(sx.x), ld * Math.abs(caja ? sx.z : sx.y), tierra ? 1 : 0.3); m.transparent = true; m.depthWrite = false; m.polygonOffset = true; m.polygonOffsetFactor = -1; m.side = T.DoubleSide;
      if (!m.map && tierra && foto("playa", 0)) {   // cafe: camino de tierra con la foto de tierra arenosa, teñida del cafe que eligio Bonsai
        m.map = foto("playa", 0).clone(); m.map.repeat.set(lw / 4, ld / 4); m.normalMap = foto("playa", 1).clone(); m.normalMap.repeat.copy(m.map.repeat); m.color = c.clone().multiplyScalar(1.9); }
      o.material = m; o.renderOrder = 1; o.receiveShadow = true; o.castShadow = false; } };
  // crestas: ruido "ridged" (1 - |ruido|)^2 en 3 escalas: filos agudos y barrancos donde el fbm solo daba lomas redondas
  const crestas = (x, z) => { let s = 0, a = 1, f = 1 / 22; for (let i = 0; i < 3; i++) { const v = 1 - Math.abs(ruido(x * f + 31 * i, z * f - 17 * i)); s += a * v * v; a *= 0.45; f *= 2.3; } return s / 1.65; };
  const suave = (a, b, t) => { t = Math.min(1, Math.max(0, (t - a) / (b - a))); return t * t * (3 - 2 * t); };
  let TER = null; window.altura = () => 0; window.rio = null;
  const azarS = sem => { let a = sem >>> 0; return () => { a = (a + 0x6D2B79F5) >>> 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = (t + Math.imul(t ^ t >>> 7, 61 | t)) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
  const une = partes => {
    const gs = partes.map(([g, c]) => { const q = g.index ? g.toNonIndexed() : g; q.computeVertexNormals(); return [q, c]; }), n = gs.reduce((k, [q]) => k + q.attributes.position.count, 0);
    const P = new Float32Array(n * 3), N = new Float32Array(n * 3), C = new Float32Array(n * 3), col = new T.Color(); let o = 0;
    for (const [q, c] of gs) { const qp = q.attributes.position; P.set(qp.array, o * 3); N.set(q.attributes.normal.array, o * 3);
      for (let i = 0; i < qp.count; i++) { if (typeof c === "function") col.copy(c(qp.getX(i), qp.getY(i), qp.getZ(i))); else col.set(c); C.set([col.r, col.g, col.b], (o + i) * 3); } o += qp.count; }
    const G = new T.BufferGeometry(); G.setAttribute("position", new T.BufferAttribute(P, 3)); G.setAttribute("normal", new T.BufferAttribute(N, 3)); G.setAttribute("color", new T.BufferAttribute(C, 3)); return G; };
  const bulto = (g, k, x = 0, y = 0, z = 0) => { const p = g.attributes.position, v = new T.Vector3();   // deforma con ruido (mismo vertice, mismo empuje)
    for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i); const d = 1 + k * ruido(v.x * 1.7 + v.y * 0.9 + 31, v.z * 1.7 - v.y * 0.6); p.setXYZ(i, v.x * d + x, v.y * d + y, v.z * d + z); } return g; };
  const en = (g, x, y, z, rx = 0, rz = 0, ry = 0) => { g.rotateX(rx); g.rotateZ(rz); g.rotateY(ry); g.translate(x, y, z); return g; };
  const hojas = (y0, c0, c1) => (x, y) => new T.Color(c0).lerp(new T.Color(c1), Math.min(1, Math.max(0, (y - y0) / 2.5)));
  let especies = null;
  const hazEspecies = () => { const E = {};
    const tronco = 0x6b4a2f, gris = 0x8a8782;
    E.pino = une([[en(new T.CylinderGeometry(0.16, 0.24, 1.8, 6), 0, 0.9, 0), tronco], [en(new T.ConeGeometry(1.7, 2.6, 7), 0, 2.5, 0), 0x2f5a2c], [en(new T.ConeGeometry(1.3, 2.3, 7), 0, 3.8, 0), 0x356530], [en(new T.ConeGeometry(0.85, 1.9, 7), 0, 4.95, 0), 0x3c6e35]]);
    E.pinoNieve = une([[en(new T.CylinderGeometry(0.16, 0.24, 1.8, 6), 0, 0.9, 0), tronco], [en(new T.ConeGeometry(1.7, 2.6, 7), 0, 2.5, 0), 0x2c4f33], [en(new T.ConeGeometry(1.3, 2.3, 7), 0, 3.8, 0), 0x6f8f86], [en(new T.ConeGeometry(0.85, 1.9, 7), 0, 4.95, 0), 0xe8eef2]]);
    E.frondoso = une([[en(new T.CylinderGeometry(0.18, 0.3, 2.4, 6), 0, 1.2, 0), tronco], [bulto(new T.IcosahedronGeometry(1.5, 1), 0.25, 0, 3.4, 0), hojas(2, 0x3d6b2a, 0x6b9a3c)],
      [bulto(new T.IcosahedronGeometry(1.1, 1), 0.25, 1, 2.8, 0.3), hojas(2, 0x3d6b2a, 0x6b9a3c)], [bulto(new T.IcosahedronGeometry(1.15, 1), 0.25, -0.9, 3, -0.4), hojas(2, 0x3d6b2a, 0x6b9a3c)]]);
    E.selva = une([[en(new T.CylinderGeometry(0.3, 0.55, 7, 7), 0, 3.5, 0), 0x5a4330], [bulto(new T.IcosahedronGeometry(2.4, 1), 0.3, 0, 8, 0), hojas(6.5, 0x1f4a1f, 0x3f7a2a)],
      [bulto(new T.IcosahedronGeometry(1.9, 1), 0.3, 1.8, 7.2, 0.6), hojas(6.5, 0x1f4a1f, 0x3f7a2a)], [bulto(new T.IcosahedronGeometry(1.9, 1), 0.3, -1.6, 7.4, -0.8), hojas(6.5, 0x1f4a1f, 0x3f7a2a)]]);
    const palma = [[en(new T.CylinderGeometry(0.17, 0.2, 2.2, 6), 0, 1.1, 0), 0x8a6a45], [en(new T.CylinderGeometry(0.15, 0.17, 2.2, 6), 0.18, 3.2, 0, 0, -0.08), 0x8a6a45], [en(new T.CylinderGeometry(0.13, 0.15, 2.0, 6), 0.45, 5.2, 0, 0, -0.16), 0x7d6040]];
    for (let i = 0; i < 7; i++) palma.push([en(new T.ConeGeometry(0.32, 3.2, 3).scale(1, 1, 0.25), 0, 0, 0, 0, -1.95, i * 0.9).translate(0.55, 6.2, 0), 0x3f7f2e]);
    E.palmera = une(palma);
    E.acacia = une([[en(new T.CylinderGeometry(0.14, 0.24, 3.2, 5), 0.2, 1.6, 0, 0, -0.12), 0x5e4630], [bulto(new T.CylinderGeometry(2.9, 2.2, 0.7, 9), 0.18, 0.4, 3.4, 0), 0x6f8a3a]]);
    E.arbusto = une([[bulto(new T.IcosahedronGeometry(0.75, 1).scale(1, 0.7, 1), 0.3, 0, 0.42, 0), hojas(0, 0x3b6428, 0x5f8c38)]]);
    const seco = []; for (let i = 0; i < 8; i++) seco.push([en(new T.ConeGeometry(0.05, 0.9, 3), 0, 0.42, 0, 0.5, 0, i * 0.8), 0x9c8456]); E.seco = une(seco);
    const cactus = [[en(new T.CylinderGeometry(0.26, 0.3, 3.2, 8), 0, 1.6, 0), 0x4a7a3a], [en(new T.SphereGeometry(0.26, 8, 4, 0, 6.3, 0, 1.6), 0, 3.2, 0), 0x4a7a3a],
      [en(new T.CylinderGeometry(0.16, 0.16, 0.7, 6), 0.45, 1.3, 0, 0, 1.57), 0x477536], [en(new T.CylinderGeometry(0.16, 0.16, 1.1, 6), 0.78, 1.82, 0), 0x477536],
      [en(new T.CylinderGeometry(0.15, 0.15, 0.6, 6), -0.42, 1.8, 0, 0, 1.57), 0x477536], [en(new T.CylinderGeometry(0.15, 0.15, 0.8, 6), -0.7, 2.18, 0), 0x477536]];
    E.cactus = une(cactus);
    E.roca = une([[bulto(new T.IcosahedronGeometry(0.9, 0).scale(1, 0.6, 0.85), 0.35, 0, 0.25, 0), gris]]);
    const pasto = []; for (let i = 0; i < 6; i++) { const g = new T.BufferGeometry(), a = i * 1.05, h = 0.45 + (i % 3) * 0.12, c = Math.cos(a), sn = Math.sin(a), r = 0.09;
      g.setAttribute("position", new T.BufferAttribute(new Float32Array([c * r - sn * 0.035, 0, sn * r + c * 0.035, c * r + sn * 0.035, 0, sn * r - c * 0.035, c * (r + 0.12), h, sn * (r + 0.12)]), 3));
      pasto.push([g, (x, y) => new T.Color(0x2f5a1f).lerp(new T.Color(0x8fbf55), y / 0.7)]); }
    E.pasto = une(pasto);
    const helecho = []; for (let i = 0; i < 7; i++) helecho.push([en(new T.ConeGeometry(0.22, 1.4, 3).scale(1, 1, 0.2), 0, 0, 0, 0, -0.9, i * 0.9).translate(0, 0.45, 0), 0x2f6a2a]); E.helecho = une(helecho);
    E.tallo = une([[en(new T.CylinderGeometry(0.012, 0.012, 0.36, 3), 0, 0.18, 0), 0x3f6a2a]]);
    E.flor = une([[en(new T.OctahedronGeometry(0.075), 0, 0.38, 0), 0xffffff]]);
    return E; };
  const MAT = {};
  const viento = { value: 0 };
  const matVeg = k => MAT[k] ??= (() => { const m = new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.9, flatShading: k !== "pasto", side: k === "pasto" ? T.DoubleSide : T.FrontSide });
    if (k === "pasto") m.onBeforeCompile = sh => { sh.uniforms.viento = viento; sh.vertexShader = "uniform float viento;\n" + sh.vertexShader.replace("#include <begin_vertex>",
      "#include <begin_vertex>\nfloat fase = instanceMatrix[3].x * 0.31 + instanceMatrix[3].z * 0.23; float k = position.y * position.y * 2.5; transformed.x += sin(viento * 1.9 + fase) * 0.09 * k; transformed.z += cos(viento * 1.4 + fase) * 0.05 * k;"); };
    return m; })();
  const BIOMAS = {
    bosque: [["pino", 650, 0.8, 1.5, "arbol"], ["frondoso", 550, 0.8, 1.4, "arbol"], ["arbusto", 900, 0.7, 1.5, "arbusto"], ["roca", 260, 0.4, 1.6, "roca"], ["pasto", 15000, 0.8, 1.7, "pasto"], ["flor", 1400, 0.8, 1.3, "flor"], ["pasto", 900, 1.6, 2.4, "orilla"]],
    pradera: [["frondoso", 160, 0.9, 1.5, "arbolRalo"], ["pino", 120, 0.9, 1.4, "monte"], ["arbusto", 700, 0.7, 1.4, "arbusto"], ["roca", 160, 0.4, 1.4, "roca"], ["pasto", 18000, 0.9, 1.9, "pasto"], ["flor", 3000, 0.8, 1.3, "flor"], ["pasto", 900, 1.6, 2.4, "orilla"]],
    selva: [["selva", 700, 0.8, 1.4, "arbol"], ["palmera", 260, 0.8, 1.3, "arbolRalo"], ["helecho", 2200, 0.8, 1.6, "arbusto"], ["arbusto", 1200, 0.9, 1.8, "arbusto"], ["roca", 120, 0.5, 1.4, "roca"], ["pasto", 11000, 1, 1.9, "pasto"], ["flor", 600, 0.9, 1.4, "flor"]],
    sahara: [["palmera", 90, 0.85, 1.3, "oasis"], ["seco", 420, 0.6, 1.3, "ralo"], ["roca", 320, 0.4, 2.0, "roca"], ["palmera", 40, 0.9, 1.2, "orilla"]],
    desierto: [["cactus", 160, 0.7, 1.4, "ralo"], ["seco", 700, 0.7, 1.5, "ralo"], ["roca", 420, 0.4, 2.2, "roca"], ["palmera", 30, 0.9, 1.2, "orilla"]],
    playa: [["palmera", 240, 0.8, 1.3, "costa"], ["seco", 300, 0.6, 1.2, "ralo"], ["roca", 200, 0.4, 1.6, "roca"], ["pasto", 1500, 1, 1.8, "costa"]],
    nieve: [["pinoNieve", 800, 0.8, 1.6, "arbol"], ["roca", 300, 0.5, 1.8, "roca"], ["seco", 300, 0.5, 1, "ralo"]],
    sabana: [["acacia", 140, 0.8, 1.3, "arbolRalo"], ["seco", 1400, 0.7, 1.6, "ralo"], ["arbusto", 300, 0.6, 1.2, "arbusto"], ["roca", 160, 0.4, 1.6, "roca"], ["pasto", 10000, 1, 1.9, "pastoSeco"]],
  };
  const TINTES = { pasto: [0xffffff, 0xe6f2c8, 0xf4eab4, 0xd2e6be], pastoSeco: [0xe0c68a, 0xd6b878, 0xeed6a0], flor: [0xf2d43a, 0xffffff, 0xb07ad6, 0xe0483d, 0xf08ab0, 0x6a8ff0],
    arbol: [0xffffff, 0xe2ecc8, 0xd4e0b8, 0xf0e6b0], roca: [0xffffff, 0xd8d2c8, 0xb8b4ac], otro: [0xffffff, 0xe8e8d8] };
  const vegeta = (g, h, agua, cen, tam, bioma, dens, hayAgua) => {
    const capas = BIOMAS[bioma]; if (!capas) return [];
    especies ??= hazEspecies(); const rnd = azarS(1234), lim = tam * 0.47, k = dens * (innerWidth < 700 ? 0.5 : 1), mallas = [], col = new T.Color(), M = new T.Matrix4(), Q = new T.Quaternion(), V = new T.Vector3(), S = new T.Vector3();
    for (const [esp, n0, e0, e1, donde] of capas) {
      const n = Math.round(n0 * k), chico = /pasto|flor|orilla|costa/.test(donde) && esp !== "palmera", rmax = chico ? Math.min(lim, 95) : lim, pos = [];
      for (let t = 0; t < n * 8 && pos.length < n; t++) {
        const a = rnd() * Math.PI * 2, r = chico ? rnd() ** 0.7 * rmax : 0,   // mas cerca del centro (donde mira la camara)
           x = chico ? Math.cos(a) * r : (rnd() * 2 - 1) * lim, z = chico ? Math.sin(a) * r : (rnd() * 2 - 1) * lim;
        const y = h(x, z), e = 0.7, pend = Math.hypot(h(x + e, z) - h(x - e, z), h(x, z + e) - h(x, z - e)) / (2 * e), rr = Math.hypot(x, z), bos = ruido(x / 38 + 300, z / 38 - 120);
        const seco = y > agua + 0.35, cerca = d => [[d, 0], [-d, 0], [0, d], [0, -d], [d * 0.7, d * 0.7], [-d * 0.7, -d * 0.7]].some(([u, w]) => h(x + u, z + w) < agua); let p = 0;   // hay agua a d metros
        switch (donde) {
          case "arbol": p = seco && pend < 0.75 && y < 19 && rr > cen * 0.95 ? (bos > 0.05 ? 0.9 : 0.12) : 0; break;
          case "arbolRalo": p = seco && pend < 0.6 && y < 17 && rr > cen * 0.95 ? (bos > 0.2 ? 0.6 : 0.15) : 0; break;
          case "monte": p = seco && pend < 0.8 && y > 4 && y < 19 ? 0.8 : 0; break;
          case "arbusto": p = seco && pend < 0.9 && y < 20 && rr > cen * 0.5 ? (bos > -0.05 ? 0.8 : 0.3) : 0; break;
          case "roca": p = seco && rr > cen * 0.6 ? (pend > 0.4 || y > 12 ? 0.9 : 0.25) : 0; break;
          case "ralo": p = seco && pend < 0.8 && y < 22 && rr > cen * 0.6 ? 0.7 : 0; break;
          case "pasto": case "pastoSeco": p = seco && pend < 0.7 && y < 14 ? (bos > -0.25 ? 0.9 : 0.5) : 0; break;
          case "flor": p = seco && pend < 0.5 && y < 10 ? (ruido(x / 9 + 70, z / 9) > 0.1 ? 0.95 : 0.08) : 0; break;
          case "oasis": p = seco && pend < 0.5 && rr > cen * 0.7 ? (ruido(x / 26 + 40, z / 26 - 17) > 0.42 ? 0.7 : 0.01) : 0; break;   // manchones
          case "orilla": p = hayAgua && y > agua + 0.1 && pend < 1 && cerca(2.5) ? 0.9 : 0; break;   // juncos: junto al agua de verdad (en el llano tambien y ~ 0)
          case "costa": p = !seco || pend > 0.7 || rr < cen * 0.8 ? 0 : hayAgua ? (cerca(10) ? 0.85 : 0.04) : 0.35; break;   // playa sin rio ni lago: palmeras repartidas
        }
        if (rnd() < p) pos.push(x, y, z);
      }
      const cnt = pos.length / 3; if (!cnt) continue;
      const kmat = esp === "pasto" ? "pasto" : "solido", tin = TINTES[donde === "pastoSeco" ? "pastoSeco" : esp === "flor" ? "flor" : esp === "pasto" ? "pasto" : esp === "roca" ? "roca" : /pino|frondoso|selva|palmera|acacia|arbusto|helecho/.test(esp) ? "arbol" : "otro"];
      const partes = esp === "flor" ? [["tallo", false], ["flor", true]] : [[esp, true]];
      const esc = new Float32Array(cnt), rot = new Float32Array(cnt);
      for (let i = 0; i < cnt; i++) { esc[i] = e0 + (e1 - e0) * rnd() ** 1.5; rot[i] = rnd() * Math.PI * 2; }
      for (const [geo, tinte] of partes) {
        const m = new T.InstancedMesh(especies[geo], matVeg(kmat), cnt); m.name = "veg-" + geo; m.userData.vegetacion = true;
        for (let i = 0; i < cnt; i++) { V.set(pos[i * 3], pos[i * 3 + 1] - 0.06 * esc[i], pos[i * 3 + 2]); Q.setFromAxisAngle(new T.Vector3(0, 1, 0), rot[i]); S.setScalar(esc[i]); m.setMatrixAt(i, M.compose(V, Q, S));
          col.set(tinte ? tin[(i * 7 + (i >> 3)) % tin.length] : 0xffffff); m.setColorAt(i, col); }
        m.userData.pos = pos; m.userData.esc = esc; m.userData.rot = rot; m.userData.margen = /pasto|flor|tallo|helecho|seco/.test(geo) ? 0.2 : /arbusto|roca/.test(geo) ? 0.6 : 1.4;
        m.castShadow = !/pasto|flor|tallo/.test(geo); m.receiveShadow = true; m.frustumCulled = false; g.add(m); mallas.push(m);
      }
    }
    return mallas; };
  // despeja: quita la vegetacion que cae sobre lo que puso Bonsai (cajas en x/z de cada objeto de la escena, menos el suelo grande escondido y el
  // cielo); se repite unos cuadros despues porque los GLB llegan despues
  const despeja = (escena, camara) => {
    if (!TER || !TER.veg || !TER.veg.length) return; const cajas = [], B = new T.Box3();
    const c = camara && camara.position, rc = c ? Math.hypot(c.x, c.z) + 8 : 0, baja = c && c.y < 30;
    if (c) cajas.push([c.x - 10, c.z - 10, c.x + 10, c.z + 10]);
    for (const o of escena.children) { if (o === TER.g || o.name === "cielo" || o.isLight || o.isCamera || o.isPoints || o.visible === false) continue;
      B.setFromObject(o); if (B.isEmpty()) continue; const dx = B.max.x - B.min.x, dz = B.max.z - B.min.z; if (dx > 120 || dz > 120) continue;
      cajas.push([B.min.x, B.min.z, B.max.x, B.max.z]); }
    const M = new T.Matrix4(), Q = new T.Quaternion(), V = new T.Vector3(), cero = new T.Matrix4().makeScale(0, 0, 0);
    for (const m of TER.veg) { const p = m.userData.pos, mg = m.userData.margen, alto = /pino|frondoso|selva|palmera|acacia/.test(m.name); let cambio = false;
      for (let i = 0; i < m.count; i++) { const x = p[i * 3], z = p[i * 3 + 2], fuera = cajas.some(c => x > c[0] - mg && x < c[2] + mg && z > c[1] - mg && z < c[3] + mg);
        if (fuera || (baja && alto && Math.hypot(x, z) < rc)) { m.setMatrixAt(i, cero); cambio = true; } }
      if (cambio) m.instanceMatrix.needsUpdate = true; } };
  const EGIPTO = /egip|egypt|pir[aá]mide|pyramid|esfinge|sphinx|fara[oó]n|pharaoh|nilo|\bnile\b|sahara|oasis/i;
  const textoEscena = () => [document.title, document.body ? document.body.innerText : "", ...[...document.scripts].map(x => x.text).filter(t => t.length < 200000 && !t.includes("window.terreno = window.terrain") && !/^\s*window\.(MODELOS|CIELO3D|SUELOS3D|CREDITOS3D)\s*=/.test(t))].join(" ");
  window.terreno = window.terrain = (o = {}) => {
    const tam = +o.tamano || +o.size || 300, cen = +o.centro || 22, mont = o.montanas === false ? 0 : o.montanas === undefined ? 1 : +o.montanas || 1;
    const mar = o.mar ?? o.sea ?? o.ocean ?? o.oceano ?? false, rio = o.rio ?? o.river ?? false, lago = o.lago ?? o.lake ?? false, base = SIN_TEX[o.base] || o.base || { desierto: "arena", desert: "arena", sahara: "arena", dunas: "arena", dunes: "arena", egipto: "arena", egypt: "arena", nieve: "nieve", snow: "nieve" }[String(o.bioma ?? o.biome ?? o.vegetacion ?? "").toLowerCase()] || "pasto";
    const BIO = { bosque: "bosque", forest: "bosque", pradera: "pradera", meadow: "pradera", campo: "pradera", selva: "selva", jungle: "selva", desierto: "desierto", desert: "desierto", sahara: "sahara", oasis: "sahara", egipto: "sahara", egypt: "sahara", arabia: "sahara", dunas: "sahara", dunes: "sahara",
      playa: "playa", beach: "playa", nieve: "nieve", snow: "nieve", taiga: "nieve", sabana: "sabana", savanna: "sabana" };
    const vg = o.vegetacion ?? o.vegetation ?? o.bioma ?? o.biome, bioma0 = vg === false || vg === "ninguna" || vg === "none" ? null : BIO[String(vg || "").toLowerCase()] || { pasto: "bosque", arena: "desierto", nieve: "nieve", tierra: "sabana" }[base] || "bosque", bioma = bioma0 === "desierto" && EGIPTO.test(textoEscena()) ? "sahara" : bioma0;
    const rz0 = cen * 0.75, anchoR = 5, lx = -cen * 1.9, lz = -cen * 0.6, rl = 14, agua = -0.7;
    const ond = x => 0.5 * Math.sin(x / 23 + 0.7) + 0.4 * Math.sin(x / 9.5 + 2.1) + 0.9 * ruido(x / 37, 3.7);
    const rioZ = x => rz0 + (3 + 15 * suave(cen * 0.4, cen * 2, Math.abs(x))) * ond(x) - 3 * ond(0);
    const anchoEn = x => anchoR * (1 + 0.45 * (ruido(x / 41, 8.3) - ruido(0, 8.3)) * suave(cen * 0.5, cen * 2, Math.abs(x)));
    const orilla = (x, z) => { const dx = x - lx, dz = z - lz, c = Math.cos(0.5), s = Math.sin(0.5), u = (dx * c - dz * s) / 1.45, v = dx * s + dz * c, t = Math.atan2(v, u);
      return Math.hypot(u, v) / (rl * (1 + 0.32 * ruido(Math.cos(t) * 1.4 + 11, Math.sin(t) * 1.4) + 0.14 * ruido(Math.cos(t) * 3.3 + 5, Math.sin(t) * 3.3))); };   // < 1: dentro
    const marZ = x => -cen * 0.75 + 6 * Math.sin(x / 41 + 1.3) + 5 * ruido(x / 33, 9.1);
    const h = (x, z) => { const r = Math.hypot(x, z), sm = mar ? suave(marZ(x) - 4, marZ(x) + 26, z) : 1;
      const ym = mont * sm * Math.max(0, fbm(x * 0.6 + 99, z * 0.6) + 0.35) * 38 * suave(cen * 2.2, cen * 4.5, r);   // montanas al fondo (no en el mar)
      let y = (fbm(x, z) * 0.5 + 0.5) * 3 * suave(cen * 0.8, cen * 1.6, r) + ym   // lomas alrededor del centro plano
        + (ym > 1 ? crestas(x, z) * 9 * suave(1, 14, ym) : 0);
      let yr = y, yl = y;   // cada cauce sobre el mismo suelo y se queda lo mas hondo: donde se tocan, el rio entra al lago (antes uno levantaba al otro)
      if (rio) { const e = 0.5, zc = rioZ(x), dz = (rioZ(x + e) - rioZ(x - e)) / (2 * e), d = Math.abs(z - zc) / Math.sqrt(1 + dz * dz), w = anchoEn(x);   // distancia perpendicular al cauce
        yr = y * suave(w * 0.5, w * 2.5 + y * 0.9, d) + (agua - 0.5 - 1.2 * (1 - suave(0, w * 0.5, d))) * (1 - suave(w * 0.35, w * 0.75, d)); }   // valle mas ancho donde el monte es alto; mas hondo al centro
      if (lago) { const q = orilla(x, z); yl = y * suave(0.85, 1.7, q) + (agua - 0.4 - 1.6 * (1 - suave(0, 0.7, q))) * (1 - suave(0.6, 1, q)); }
      let y2 = Math.min(yr, yl);
      if (mar) { const d = marZ(x) - z; if (d > -9) y2 = Math.min(y2 * suave(-9, -2, -d) + (1 - suave(-9, -2, -d)) * 0.25 * suave(-9, 0, -d), agua + 0.6 - Math.max(0, d) * 0.45 - (d > -9 ? 0.6 * (1 - suave(-9, 0, -d)) : 0)); }   // playa que baja al agua y fondo que se hunde
      return Math.max(y2, mar ? agua - 9 : -1e9); };
    const col = new T.Color();
    const roca = new T.Color({ arena: 0xa8835a, nieve: 0x8b9099, tierra: 0x86684a }[base] || 0x7f7a72);
    const arenaPlaya = mar; const tonos = { pasto: [0x4c8a35, 0x3f7a2b], arena: [0xdcc48e, 0xc9ad74], nieve: [0xf0f4fa, 0xdfe7f2], tierra: [0x7a5535, 0x6a482b] }[base] || [0x4c8a35, 0x3f7a2b];
    const CAPAS = ({ arena: ["arena", "playa", "arenisca", "arena"], nieve: ["nieve", "tierra", "roca", "nieve"], tierra: ["tierra", "pasto", "roca", "nieve"] }[base] || ["pasto", "tierra", "roca", "nieve"]).slice();
    if (mar) CAPAS[3] = "playa";
    const fotos = !sin("suelo") && window.REALISMO !== 0 && window.SUELOS3D && CAPAS.every(k => window.SUELOS3D[k]) ? CAPAS : null;
    const hayAguaT = !!(rio || lago || mar);
    const malla = (lado, n, baja) => { const G = new T.PlaneGeometry(lado, lado, n, n); G.rotateX(-Math.PI / 2); const P = G.attributes.position, C = new Float32Array(P.count * 3);
    const W = new Float32Array(P.count * 4), TN = new Float32Array(P.count), w = [0, 0, 0, 0], hacia = (k, t) => { t = Math.min(1, Math.max(0, t)); for (let j = 0; j < 4; j++) w[j] = w[j] * (1 - t) + (j === k ? t : 0); };
    for (let i = 0; i < P.count; i++) { const x = P.getX(i), z = P.getZ(i), y = h(x, z); P.setY(i, y - baja);
      const e = 0.8, pend = Math.hypot(h(x + e, z) - h(x - e, z), h(x, z + e) - h(x, z - e)) / (2 * e), m = ruido(x * 0.3, z * 0.3) * 0.5 + 0.5;
      col.setHex(tonos[0]).lerp(col.clone().setHex(tonos[1]), m);
      if (y < agua + 0.6) col.lerp(new T.Color(0x8a7550), 0.8);   // orilla de tierra
      if (arenaPlaya && z < marZ(x) + 9 && y < 1.2) col.lerp(new T.Color(0xdcc48e), 0.85);   // la playa del mar
      if (pend > 0.7 || y > 14) { const rc = roca.clone().multiplyScalar(0.86 + 0.16 * ruido(x * 0.21 + 7, z * 0.21) + (base === "arena" ? 0.07 * Math.sin(y * 1.3 + 2.2 * ruido(x / 30, z / 30)) : 0));   // estratos en la arenisca
        col.lerp(rc, Math.min(1, Math.max(pend - 0.7, (y - 14) / 6))); }   // roca en lo empinado y lo alto, del color del bioma
      const cota = 26 + 8 * ruido(x * 0.025 + 5, z * 0.025 - 9) + 3 * ruido(x * 0.11, z * 0.11 + 4), nv = Math.min(1, Math.max(0, (y - cota) / 4)) * (1 - suave(0.9, 1.7, pend));
      if (base !== "arena") col.lerp(new T.Color(0xf4f7fb), nv);   // nieve en las cimas
      C.set([col.r, col.g, col.b], i * 3);
      if (fotos) { w[0] = 1; w[1] = w[2] = w[3] = 0;
        hacia(1, 0.75 * suave(0.15, 0.55, ruido(x * 0.045 + 11, z * 0.045 - 5)) * (1 - suave(cen * 0.3, cen * 0.7, Math.hypot(x, z)) * 0.5));   // manchas de tierra (menos en la plaza)
        if (y < agua + 0.6) hacia(1, 0.8);
        if (arenaPlaya && z < marZ(x) + 9 && y < 1.2) hacia(3, 0.9);
        if (pend > 0.6 || y > 14) hacia(2, Math.max((pend - 0.6) * 2.5, (y - 14) / 6));
        if (base !== "arena" && !mar) hacia(3, nv);
        W.set(w, i * 4); TN[i] = (0.82 + 0.3 * m + 0.08 * ruido(x * 0.011 - 3, z * 0.011)) * (hayAguaT ? 1 - 0.3 * (1 - suave(agua, agua + 0.7 + 0.3 * ruido(x * 0.2, z * 0.2), y)) : 1); } }   // orilla mojada, mas oscura
    G.setAttribute("color", new T.BufferAttribute(C, 3)); G.computeVertexNormals(); return { G, W, TN, lado }; };
    const LEJOS = 6, cerca = malla(tam, 220, 0), lejos = malla(tam * LEJOS, 150, 0.35);
    const g = new T.Group(); g.name = "terreno"; g.userData.terreno = true;
    const det = document.createElement("canvas"); det.width = det.height = 256; { const q = det.getContext("2d"), im = q.createImageData(256, 256);
      for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) { const v = 215 + 40 * (ruido(x / 9 + 50, y / 9) * 0.6 + ruido(x / 3.1, y / 3.1 + 70) * 0.4), i = (y * 256 + x) * 4; im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255; }
      q.putImageData(im, 0, 0); }
    const hazSuelo = ({ G, W, TN, lado }) => new T.Mesh(G, fotos ? matSuelo(G, fotos, W, TN, base === "arena") : new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.95, map: texDe(det, lado / 4, true), normalMap: texDe(relieve(det, 4), lado / 4, false), normalScale: new T.Vector2(0.8, 0.8) }));
    const suelo = hazSuelo(cerca); suelo.receiveShadow = true; g.add(suelo);
    const horizonte = hazSuelo(lejos); horizonte.name = "horizonte"; horizonte.userData.lejos = true; g.add(horizonte);
    let olas = null;
    if (rio || lago || mar) { const oc = document.createElement("canvas"); oc.width = oc.height = 256; { const q = oc.getContext("2d"), im = q.createImageData(256, 256);   // olas: ruido periodico (se repite sin costura)
        for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) { const a = x / 256 * 2 * Math.PI, b = y / 256 * 2 * Math.PI, v = 128 + 120 * ruido(Math.cos(a) * 3 + Math.sin(b) * 1.5 + 20, Math.sin(a) * 3 + Math.cos(b) * 1.5), i = (y * 256 + x) * 4;
          im.data[i] = im.data[i + 1] = im.data[i + 2] = v; im.data[i + 3] = 255; } q.putImageData(im, 0, 0); }
      olas = texDe(relieve(oc, 6), tam * LEJOS / 12, false);
      const w = new T.Mesh(new T.PlaneGeometry(tam * LEJOS, tam * LEJOS), new T.MeshStandardMaterial({ color: 0x2f6f8f, transparent: true, opacity: 0.88, roughness: 0.06, metalness: 0.1, normalMap: olas, normalScale: new T.Vector2(0.35, 0.35) }));
      w.rotation.x = -Math.PI / 2; w.position.y = agua; g.add(w);
      if (!sin("orilla") && window.REALISMO !== 0) orillaViva(w.material, h, tam, agua); }   // el agua llena lo que quedo bajo su nivel: rio y lago; refleja el cielo (realismo)
    if (!sin("penascos") && window.REALISMO !== 0 && mont) penascos(g, h, agua, cen, tam, base, fotos ? fotos[2] : null);
    const veg = bioma ? vegeta(g, h, agua, cen, tam, bioma, Math.max(0, Math.min(2, +(o.densidad ?? o.density ?? 1) || 1)), !!(rio || lago || mar)) : [];
    TER = { g, h, agua, olas, veg, cuadro: 0, tam, base }; window.altura = (x, z) => h(+x || 0, +z || 0);
    window.rio = rio ? { z: rioZ, ancho: anchoR, anchoEn, agua } : null; window.lago = lago ? { x: lx, z: lz, radio: rl, agua } : null; window.mar = mar ? { z: marZ, agua } : null;
    return g;
  };
  // en cada cuadro: los modelos (hijos directos de la escena) se apoyan en el relieve conservando la altura que les dio el juego; el plano plano
  // que Bonsai ponga ademas se esconde (taparia el rio) y la camara nunca queda dentro de una loma
  const apoya = (escena, camara) => {
    if (!TER || !TER.g.parent) return;
    if (!TER.revisado) { TER.revisado = true; escena.traverse(m => { const pg = m.isMesh && m.geometry && m.geometry.parameters;
      if (pg && m !== TER.g.children[0] && !TER.g.children.includes(m) && m.geometry.type === "PlaneGeometry" && pg.width >= 60 && pg.height >= 60 && Math.abs(m.rotation.x + Math.PI / 2) < 0.01) m.visible = false; }); }
    for (const o of escena.children) { if (!(o.userData && o.userData.modelo)) continue; const u = o.userData;
      if (u.ySuelo === undefined || Math.abs(o.position.y - u.yPuesta) > 1e-6) u.ySuelo = o.position.y;   // el juego la cambio: esa es su altura sobre el suelo
      o.position.y = u.yPuesta = u.ySuelo + Math.max(TER.h(o.position.x, o.position.z), TER.agua);
      if (u.mancha) { const sy = o.scale.y || 1, sobre = Math.max(0, u.ySuelo + u.mancha.y0 * sy);   // altura del modelo sobre el suelo
        u.mancha.m.position.y = u.mancha.y0 + 0.02 / sy - sobre / sy; u.mancha.m.material.opacity = u.mancha.base * Math.max(0, 1 - sobre / Math.max(1.5, u.mancha.alto * sy * 1.5)); } }
    if (camara && camara.position) { const s = TER.h(camara.position.x, camara.position.z) + 1.5; if (camara.position.y < s) camara.position.y = s; }
    if (TER.olas) { TER.olas.offset.x += 0.0004; TER.olas.offset.y += 0.0002; }
    tiempoAgua.value = performance.now() / 1000;
    viento.value = performance.now() / 1000; TER.cuadro++; if (TER.cuadro === 2 || TER.cuadro === 45 || TER.cuadro === 180) { despeja(escena, camara); if (!sin("caminos") && window.REALISMO !== 0) naturaliza(escena); }
  };
  const REAL = { dentro: false }, sin = k => (window.REALISMO_SIN || []).includes(k);
  const fotoCielo = (() => { if (!window.CIELO3D) return null; const im = new Image(), F = { im, listo: false };
    im.onload = () => { const c = document.createElement("canvas"); c.width = 64; c.height = 28; const q = c.getContext("2d"); q.drawImage(im, 0, 0, 64, 28);
      const d = q.getImageData(0, 0, 64, 28).data, prom = (y0, y1) => { const a = [0, 0, 0]; let n = 0; for (let y = y0; y < y1; y++) for (let x = 0; x < 64; x++, n++) for (let k = 0; k < 3; k++) a[k] += d[(y * 64 + x) * 4 + k]; return a.map(v => v / n / 255); };
      const cielo = (y0, y1) => { const a = [0, 0, 0]; let n = 0; for (let y = y0; y < y1; y++) for (let x = 0; x < 64; x++) { const i = (y * 64 + x) * 4; if (d[i + 2] - d[i] > 20) { n++; for (let k = 0; k < 3; k++) a[k] += d[i + k]; } } return n > 20 ? a.map(v => v / n / 255) : null; };
      F.arriba = prom(0, 2); F.abajo = (cielo(22, 28) || prom(26, 28)).map(v => v * 0.8 + 0.2); F.tex = new T.Texture(im); F.tex.needsUpdate = true; F.tex.colorSpace = T.NoColorSpace; F.tex.wrapS = T.MirroredRepeatWrapping; F.listo = true; };
    im.onerror = () => { F.fallo = true; }; im.src = window.CIELO3D; return F; })();
  const domo = (base, sol, foto) => {
    const hor = base.clone().lerp(new T.Color(1, 1, 1), 0.45), cen = base.clone().multiplyScalar(0.72);
    if (foto) hor.setRGB(...foto.abajo, T.SRGBColorSpace);   // la niebla y el horizonte, del color de la foto
    const m = new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, depthTest: false, fog: false,
      uniforms: { hor: { value: hor }, cen: { value: cen }, sol: { value: sol.clone().normalize() }, foto: { value: foto ? foto.tex : null }, conFoto: { value: foto ? 1 : 0 },
        fArriba: { value: new T.Vector3(...(foto ? foto.arriba : [0, 0, 0])) }, fAbajo: { value: new T.Vector3(...(foto ? foto.abajo : [0, 0, 0])) } },
      vertexShader: "varying vec3 v; void main(){ v = normalize((modelMatrix * vec4(position, 0.0)).xyz); gl_Position = projectionMatrix * viewMatrix * vec4((modelMatrix * vec4(position, 1.0)).xyz, 1.0); }",
      fragmentShader: "uniform vec3 hor, cen, sol, fArriba, fAbajo; uniform sampler2D foto; uniform float conFoto; varying vec3 v; void main(){ vec3 d = normalize(v); float h = clamp(d.y, -0.2, 1.0); vec3 c = mix(hor, cen, pow(max(h, 0.0), 0.6));" +
        " float s = max(dot(d, sol), 0.0);" +
        " if (conFoto > 0.5) { float el = asin(clamp(d.y, -1.0, 1.0)) / 1.34, u = atan(d.x, d.z) / 3.14159265;" +   // u en -1..1: la foto y su espejo
        "   vec3 f = el <= 0.0 ? fAbajo : el >= 1.0 ? fArriba : texture2D(foto, vec2(abs(u), el)).rgb; c = mix(f, fArriba, smoothstep(0.85, 1.0, el)); c = mix(hor, c, smoothstep(0.0, 0.22, el)); c += vec3(1.0, 0.95, 0.85) * pow(s, 900.0) * 2.0; }" +
        " else c += vec3(1.0, 0.92, 0.75) * (pow(s, 600.0) * 3.0 + pow(s, 12.0) * 0.18); gl_FragColor = vec4(c, 1.0); }" });
    const d = new T.Mesh(new T.SphereGeometry(1, 48, 24), m); d.frustumCulled = false; d.renderOrder = -1e6; d.userData.hor = hor; return d; };
  const sueloSolo = escena => { if (TER && !TER.g.parent && !TER.agregado) { TER.agregado = true; escena.add(TER.g); } };
  const sueloRespaldo = escena => {
    if (TER || escena.userData.respaldo || escena.getObjectByName("cuarto")) return; escena.userData.respaldo = true;   // en un cuarto() no va pasto debajo
    const fondo = escena.background && escena.background.isColor ? escena.background : null; if (fondo && fondo.r + fondo.g + fondo.b < 0.6) return;
    let suelo = false, parados = 0; const B = new T.Box3();
    escena.traverse(o => { if (o.userData && o.userData.modelo && o.parent === escena && Math.abs(o.position.y) < 0.5) parados++;
      if (!suelo && o.isMesh && !o.isInstancedMesh) { B.setFromObject(o); if (!B.isEmpty() && B.max.x - B.min.x >= 20 && B.max.z - B.min.z >= 20 && B.max.y - B.min.y < 3 && B.max.y < 0.6) suelo = true; } });
    if (suelo || parados < 2) return;
    const m = new T.Mesh(new T.PlaneGeometry(600, 600), new T.MeshStandardMaterial({ map: window.textura("pasto", { repite: 120 }), roughness: 0.95 }));
    m.rotation.x = -Math.PI / 2; m.position.y = -0.03; m.receiveShadow = true; m.name = "suelo-respaldo"; escena.add(m); };
  const prepara = (R, escena, camara) => {
    sueloSolo(escena);
    if (escena.userData.real) return;
    if (fotoCielo && !fotoCielo.listo && !fotoCielo.fallo && (escena.userData.esperas = (escena.userData.esperas || 0) + 1) < 120) return;   // la foto del cielo aun se decodifica (unos cuadros)
    escena.userData.real = true; sueloRespaldo(escena);
    if (!sin("tono") && R.toneMapping === T.NoToneMapping) { R.toneMapping = T.ACESFilmicToneMapping; R.toneMappingExposure = 1.05; }
    let luz = null; escena.traverse(o => { if (o.isDirectionalLight && (!luz || o.intensity > luz.intensity)) luz = o;
      const ms = o.isMesh ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
      for (const m of ms) if (m && m.isMeshStandardMaterial && m.map && m.map.userData.relieve && !m.normalMap) { m.normalMap = m.map.userData.relieve; m.needsUpdate = true; } });
    const sol = luz ? luz.position.clone().sub(luz.target.position).normalize() : new T.Vector3(0.4, 0.8, 0.3);
    if (luz && !sin("sombra")) { R.shadowMap.enabled = true; R.shadowMap.type = T.PCFSoftShadowMap; luz.castShadow = true; const c = luz.shadow.camera;
      luz.shadow.mapSize.set(2048, 2048); luz.shadow.bias = -0.0004; luz.shadow.normalBias = 0.03;
      if (Math.abs(c.left) <= 10) { const r = TER ? 70 : 40; c.left = c.bottom = -r; c.right = c.top = r; c.far = Math.max(c.far, 400); c.updateProjectionMatrix(); } }
    const fondo = escena.background && escena.background.isColor ? escena.background : null;
    const deDia = fondo && fondo.b > fondo.r && fondo.b > 0.3, foto = !sin("foto") && deDia && TER && fotoCielo && fotoCielo.listo ? fotoCielo : null;   // de noche o al atardecer, el degradado
    const cielo = domo(fondo || new T.Color(0x87b8e0), sol.y > 0.05 ? sol : sol.clone().setY(0.3), foto);
    if (!sin("env") && !escena.environment) { const pm = new T.PMREMGenerator(R), sc = new T.Scene(); sc.add(cielo); REAL.dentro = true;
      try { escena.environment = pm.fromScene(sc, 0.04).texture; escena.environmentIntensity = 0.3; } finally { REAL.dentro = false; pm.dispose(); sc.remove(cielo); } }
    if (!sin("cielo") && fondo && TER && TER.g.parent === escena) {   // exteriores con terreno: el degradado de fondo y la niebla del color del horizonte
      cielo.onBeforeRender = (r, e, c) => { cielo.position.copy(c.position); cielo.scale.setScalar(c.far * 0.9); };
      cielo.name = "cielo"; escena.add(cielo); escena.background = null; if (escena.fog) escena.fog.color.copy(cielo.userData.hor);
      if (!sin("aire") && !(escena.fog && escena.fog.isFog && escena.fog.far < 250)) escena.fog = new T.FogExp2(cielo.userData.hor.clone(), 0.0055 * 300 / (TER.tam || 300));
      // gradacion de color por bioma (sin posproceso: filtro CSS del lienzo, gratis en la GPU)
      if (!sin("color") && R.domElement && !R.domElement.style.filter) R.domElement.style.filter = { arena: "sepia(0.1) saturate(1.12) contrast(1.06)", nieve: "saturate(0.96) contrast(1.05) brightness(1.02)" }[TER.base] || "saturate(1.1) contrast(1.05)"; }
    if (!sin("cielo") && !TER && fotoCielo && fotoCielo.listo && (!fondo || fondo.r + fondo.g + fondo.b < 0.6)) {
      const t = fotoCielo.tex.clone(); t.mapping = T.EquirectangularReflectionMapping; t.colorSpace = T.SRGBColorSpace; t.wrapS = T.RepeatWrapping; t.needsUpdate = true; escena.background = t; escena.userData.espacio = true;
      // la foto es de 1536 px para toda la vuelta (ampliada, sus estrellas se ven borrosas): encima, 2500 estrellas nitidas de 1-2 px que siguen a la camara
      const n = 2500, p = new Float32Array(n * 3), col = new Float32Array(n * 3); for (let i = 0; i < n; i++) { const u = Math.random() * 2 - 1, a = Math.random() * 6.2832, r = Math.sqrt(1 - u * u), b = 0.55 + Math.random() * 0.45;
        p.set([r * Math.cos(a), u, r * Math.sin(a)], i * 3); col.set([b * (0.85 + Math.random() * 0.15), b * 0.92, b], i * 3); }
      const g = new T.BufferGeometry(); g.setAttribute("position", new T.BufferAttribute(p, 3)); g.setAttribute("color", new T.BufferAttribute(col, 3));
      const st = new T.Points(g, new T.PointsMaterial({ size: 1.6, sizeAttenuation: false, vertexColors: true, depthWrite: false, fog: false })); st.frustumCulled = false; st.renderOrder = -1e5; st.name = "estrellas";
      st.onBeforeRender = (r, e, c) => { st.position.copy(c.position); st.scale.setScalar(c.far * 0.9); }; escena.add(st);
      // en el espacio no hay piso: el plano grande que pedia la regla vieja se esconde, y caminar no aplica
      escena.traverse(o => { if (o.isMesh && o.geometry && o.geometry.type === "PlaneGeometry" && Math.min(o.geometry.parameters.width, o.geometry.parameters.height) * Math.max(o.scale.x, o.scale.y) >= 100) o.visible = false; });
      document.querySelectorAll("[data-v3]").forEach(e => e.remove()); }
  };
  // r181: render es propio de cada instancia (no del prototipo): se envuelve al construir
  const reloj = new T.Clock(), Base = T.WebGLRenderer, renderers = [];
  T.WebGLRenderer = class extends Base {
    constructor(...a) {
      super(...a); const R = this.render; renderers.push(this);
      this.render = (escena, camara) => {
        if (REAL.dentro) return R.call(this, escena, camara);   // las pasadas del posproceso y el PMREM del cielo
        const d = Math.min(reloj.getDelta(), 0.1); for (const m of mezcladores) m.update(d); for (const e of efectos) { if (!e.pts.parent && !e.visto && escena && escena.isScene) escena.add(e.pts); if (e.pts.parent) { e.visto = true; e.paso(d); } }   // se agrega solo (si lo quitan, no vuelve)
        if (P.on && controles[0] && controles[0].object === camara) paso(camara, d);
        if (escena && escena.isScene) { sueloSolo(escena); apoya(escena, camara); }
        if (escena && escena.children && escena.children.length) { window.__pinta3d = true; window.__escena3d = escena; window.__camara3d = camara; }
        if (window.REALISMO !== 0 && escena && escena.isScene && escena.children.length) prepara(this, escena, camara);
        if (sin("desencima")) desencimado = -1; else if (escena && escena.isScene) desencima(escena);
        if (escena && escena.isScene && camara && camara.isPerspectiveCamera && !sin("encuadre")) encuadra(escena, camara);
        if (window.CINE && escena && escena.isScene && camara && camara.isPerspectiveCamera && (desencimado < 0 && encuadre < 0 || CN.t0 || (CN.espera = (CN.espera || 0) + 1) > 300)) return cine(this, R, escena, camara);   // sin protagonista: a los ~5 s
        return R.call(this, escena, camara);
      };
    }
  };
  const altoPantalla = (B, c) => { let a = 1, b = -1; const v = new T.Vector3();
    for (let i = 0; i < 8; i++) { v.set(i & 1 ? B.max.x : B.min.x, i & 2 ? B.max.y : B.min.y, i & 4 ? B.max.z : B.min.z).project(c); if (v.z < 1) { a = Math.min(a, v.y); b = Math.max(b, v.y); } }
    return b > a ? Math.round(Math.min(1, (Math.min(b, 1) - Math.max(a, -1)) / 2) * 1000) / 1000 : 0; };
  const tamPantalla = (B, c) => { let x0 = 1, x1 = -1, y0 = 1, y1 = -1; const v = new T.Vector3();
    for (let i = 0; i < 8; i++) { v.set(i & 1 ? B.max.x : B.min.x, i & 2 ? B.max.y : B.min.y, i & 4 ? B.max.z : B.min.z).project(c); if (v.z < 1) { x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y); } }
    return Math.max(0, (Math.min(x1, 1) - Math.max(x0, -1)) / 2, (Math.min(y1, 1) - Math.max(y0, -1)) / 2); };
  const COLGADO3 = /torch|sconce|painting|picture|frame|\bart\b|tapestry|banner|flag|chain|lamp|light|chandelier|lantern|stalactite|shelf|clock|mirror|window|curtain|sign|poster|plaque|bat\b|bird|cloud|balloon|plane|helicopter|drone|kite|butterfly/i;
  const PISO3 = /rug|carpet|floor|\bmat\b|road|street|path|tile|water|lake|river|pond|bridge|platform|terrain|ground|track/i, PLANTA3 = /tree|palm|bush|plant|flower|grass|fern|cactus|mushroom|arbol|árbol|arbusto|planta|flor|palmera|pino|hongo/i, BASE3 = /rock|stone|island|hill|mound|cliff|pot|planter|pedestal|roca|piedra|maceta|isla/i;
  let desencimado = 0;
  const desencima = escena => {
    if (desencimado < 0 || !escena.userData.real && window.REALISMO !== 0) return;
    const gs = creados.filter(g => g.parent && !g.userData.falta && !(g.parent.userData && g.parent.userData.modelo) && !COLGADO3.test(g.userData.modelo) && !PISO3.test(g.userData.modelo));
    if (creados.some(g => g.parent && !g.userData.falta && !g.children.length) && ++desencimado < 600) return;   // aun cargan
    if (++desencimado < 6) return; desencimado = -1;
    const cu = escena.getObjectByName("cuarto"), lim = cu && cu.userData.cuarto, cuP = cu ? cu.getWorldPosition(new T.Vector3()) : null;
    const caja = g => { g.updateMatrixWorld(true); const B = new T.Box3(); g.traverse(o => { if (o.isMesh && o.name !== "sombra-contacto") B.expandByObject(o); }); return B; };
    let movidos = 0;
    for (let pasada = 0; pasada < 4; pasada++) { let algo = false; const bs = gs.map(caja);
      for (let i = 0; i < gs.length; i++) for (let j = i + 1; j < gs.length; j++) { const A = bs[i], B = bs[j]; if (A.isEmpty() || B.isEmpty()) continue;
        const w = Math.min(A.max.x, B.max.x) - Math.max(A.min.x, B.min.x), d = Math.min(A.max.z, B.max.z) - Math.max(A.min.z, B.min.z), h = Math.min(A.max.y, B.max.y) - Math.max(A.min.y, B.min.y);
        const ar = (A.max.x - A.min.x) * (A.max.z - A.min.z), br = (B.max.x - B.min.x) * (B.max.z - B.min.z);
        if (w <= 0 || d <= 0 || h <= 0.2 * Math.min(A.max.y - A.min.y, B.max.y - B.min.y) || w * d < 0.4 * Math.min(ar, br)) continue;
        const ia = gs[i].userData.modelo, ib = gs[j].userData.modelo;
        if (Math.max(ar, br) > 6 * Math.max(1e-6, Math.min(ar, br)) || PLANTA3.test(ia) && (BASE3.test(ib) || PLANTA3.test(ib)) || PLANTA3.test(ib) && BASE3.test(ia)) continue;   // copas de un bosque se cruzan
        if (A.min.y >= B.max.y - 0.25 * (B.max.y - B.min.y) || B.min.y >= A.max.y - 0.25 * (A.max.y - A.min.y)) continue;   // uno sobre otro
        let k = ar <= br ? j : i, f = k === j ? i : j; if (gs[k].userData.principal && !gs[f].userData.principal) [k, f] = [f, k];   // se mueve el chico, no lo principal
        const K = bs[k], F = bs[f], ck = K.getCenter(new T.Vector3()), cf = F.getCenter(new T.Vector3());
        let ux = ck.x - cf.x, uz = ck.z - cf.z, n = Math.hypot(ux, uz); if (n < 0.05) { const t = (movidos + 1) * 2.39996; ux = Math.cos(t); uz = Math.sin(t); n = 1; } ux /= n; uz /= n;
        const e = (Bx, u) => (Bx.max.x - Bx.min.x) / 2 * Math.abs(u[0]) + (Bx.max.z - Bx.min.z) / 2 * Math.abs(u[1]);
        const prueba = u => { const r = e(F, u) + e(K, u) + 0.15; let x = cf.x + u[0] * r, z = cf.z + u[1] * r;
          if (lim && cuP) { const mx = lim.a / 2 - (K.max.x - K.min.x) / 2 - 0.1, mz = lim.l / 2 - (K.max.z - K.min.z) / 2 - 0.1; if (mx < 0 || mz < 0) return null;
            if (Math.abs(x - cuP.x) > mx || Math.abs(z - cuP.z) > mz) return null; }
          return [x - ck.x, z - ck.z]; };
        const mov = prueba([ux, uz]) || prueba([-uz, ux]) || prueba([uz, -ux]) || prueba([-ux, -uz]); if (!mov) continue;
        const g = gs[k], wp = g.getWorldPosition(new T.Vector3()); wp.x += mov[0]; wp.z += mov[1]; g.position.copy(g.parent.worldToLocal(wp));
        bs[k] = caja(g); movidos++; algo = true; }
      if (!algo) break; }
    escena.userData.desencima = movidos;
  };
  let encuadre = 0; const META = 0.5;
  const encuadra = (escena, c) => {
    if (encuadre < 0 || desencimado >= 0 || !escena.userData.real && window.REALISMO !== 0) return;   // despues de desencimar
    const n = {}; for (const g of creados) n[g.userData.modelo] = (n[g.userData.modelo] || 0) + 1;
    // el que Bonsai marco (g.userData.principal, la nota se lo pide); sin marca, el primero que se usa una vez, solo si es chico (< 4 m: la anaconda;
    // en el A/B sin ese tope la esfinge de Egipto le ganaba a las piramides repetidas y quedaba cortada)
    const marcado = creados.find(g => g.userData.principal && !g.userData.falta), p = marcado || creados.find(g => n[g.userData.modelo] === 1 && !g.userData.falta); if (!p) { if (++encuadre > 600) encuadre = -1; return; }   // la caja magenta (no llego) no cuenta
    if (!p.parent || !p.children.length) { if (++encuadre > 600) encuadre = -1; return; }   // aun no carga (unos segundos con modelos grandes)
    if (++encuadre < 8) return; encuadre = -1;   // unos cuadros: que el juego ya lo haya acomodado y apoya() lo asiente
    p.updateMatrixWorld(true); const B = new T.Box3(); p.traverse(o => { if (o.isMesh && o.name !== "sombra-contacto") B.expandByObject(o); }); if (B.isEmpty()) return;   // sin la sombra de contacto (1.3x la huella)
    c.updateMatrixWorld(); if (tamPantalla(B, c) >= 0.3 || !marcado && B.getSize(new T.Vector3()).length() > 4 * Math.SQRT2) return;
    const C = B.getCenter(new T.Vector3()), r = B.getSize(new T.Vector3()).length() / 2, ctl = controles.find(o => o.object === c), p0 = c.position.clone();
    const dir = p0.clone().sub(C); let lejos = dir.length(); if (lejos < 1e-3) return; dir.divideScalar(lejos);
    if (dir.y < 0.15) { dir.y = 0.15; dir.normalize(); }   // un poco desde arriba, no a ras de suelo
    let cerca = Math.max(r * 1.3, c.near * 4), d = lejos;
    const prueba = d => { c.position.copy(C).addScaledVector(dir, d); c.lookAt(C); c.updateMatrixWorld(); return tamPantalla(B, c); };
    for (let i = 0; i < 24; i++) { d = (cerca + lejos) / 2; if (prueba(d) < META) lejos = d; else cerca = d; }
    d = Math.max(cerca, r * 1.3); prueba(d);
    if (TER) { const s = TER.h(c.position.x, c.position.z); if (c.position.y < s + 1.2) { c.position.y = s + 1.2; c.lookAt(C); } }
    if (ctl) { if (ctl.minDistance > d * 0.9) ctl.minDistance = d * 0.8; ctl.target.copy(C); ctl.update(); }   // Bonsai suele poner minDistance 5: devolvia la camara
    escena.userData.encuadre = { antes: p0.toArray().map(v => +v.toFixed(2)), despues: c.position.toArray().map(v => +v.toFixed(2)), id: p.userData.modelo, centro: C.toArray() };
  };
  // modo cine: con window.CINE = {dur: 10} la camara da un arco lento de ±16 grados
  // acercandose 18 % a lo principal (o al centro de los controles), con mano de camarografo (senos lentos, ±4 cm), y la imagen pasa por un pase
  // final de cine: ACES, gradacion calida en altas y fria en sombras, curva S, viñeta, aberracion y grano. Valores de threejs-cinematic-skill
  // (MIT, Michael Heina, github.com/michaelheina/threejs-cinematic-skill-for-agents). Solo para grabar (servidor/graba3d.py): en el celular no
  const CINE_FS = `uniform sampler2D t; uniform float tiempo, expo; uniform vec2 res; varying vec2 v;
    vec3 aces(vec3 x) { x *= expo * 0.6; return clamp((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0.0, 1.0); }
    float h(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
    void main() { vec2 d = v - 0.5; float r2 = dot(d, d); vec2 uv = v - d * r2 * 0.06;
      vec3 c = vec3(texture2D(t, uv + d * 0.0034).r, texture2D(t, uv).g, texture2D(t, uv - d * 0.0034).b);
      c = pow(aces(c), vec3(1.0 / 2.2)); float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
      c *= mix(vec3(0.98, 1.0, 1.03), vec3(1.045, 1.0, 0.91), smoothstep(0.12, 0.70, l));
      c = mix(c, c * vec3(0.90, 0.985, 1.10), (1.0 - smoothstep(0.0, 0.38, l)) * 0.65);
      c = c * (1.0 - 0.012) + vec3(0.009, 0.010, 0.012); c = mix(c, c * c * (3.0 - 2.0 * c), 0.5); c = mix(vec3(l), c, 1.10);
      c *= 1.0 - 0.32 * smoothstep(0.10, 0.55, r2 * 2.0); c += (h(floor(v * res / 1.35) + fract(tiempo) * 91.0) - 0.5) * 0.05;
      gl_FragColor = vec4(c, 1.0); }`;
  const CN = { t0: 0 }, FONDO3 = /mountain|monta[nñ]|peak|volcan|cliff|acantilado|cordillera|sierra/i;   // el fondo no entra en la toma (el castillo se perdia entre los picos)
  const cine = (yo, R, escena, c) => {
    const W = yo.domElement.width, H = yo.domElement.height, dur = (window.CINE.dur || 10) * 1000;
    if (!CN.rt || CN.rt.width !== W || CN.rt.height !== H) { if (CN.rt) CN.rt.dispose(); CN.rt = new T.WebGLRenderTarget(W, H, { samples: 4, type: T.HalfFloatType }); }
    if (!CN.q) { CN.mat = new T.ShaderMaterial({ uniforms: { t: { value: null }, tiempo: { value: 0 }, expo: { value: 1 }, res: { value: new T.Vector2() } }, depthTest: false, depthWrite: false,
        vertexShader: "varying vec2 v; void main() { v = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }", fragmentShader: CINE_FS });
      CN.q = new T.Scene(); const m = new T.Mesh(new T.PlaneGeometry(2, 2), CN.mat); m.frustumCulled = false; CN.q.add(m); CN.oc = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1); }
    if (!CN.t0) { CN.t0 = performance.now(); const ctl = controles.find(o => o.object === c); if (ctl) ctl.enabled = false;
      const B = new T.Box3(), b = new T.Box3(); for (const g of creados) { if (!g.parent || g.userData.falta || !g.children.length || FONDO3.test(g.userData.modelo || "")) continue; b.setFromObject(g); if (!b.isEmpty() && b.getSize(new T.Vector3()).length() < 150) B.union(b); }
      CN.C = B.isEmpty() ? (ctl ? ctl.target.clone() : new T.Vector3()) : B.getCenter(new T.Vector3()); if (!B.isEmpty()) CN.C.y = B.min.y + (B.max.y - B.min.y) * 0.35;
      const d = c.position.clone().sub(CN.C); CN.a = Math.atan2(d.x, d.z);
      const S = B.isEmpty() ? null : B.getSize(new T.Vector3());
      const tv = Math.tan(T.MathUtils.degToRad(c.fov) / 2);
      CN.r = S ? Math.max(2, Math.max(Math.max(S.x, S.z) / 2 / (tv * Math.max(0.5, c.aspect)), S.y / 2 / (tv * 0.76)) * 1.1 + Math.hypot(S.x, S.z) / 2) : Math.max(0.5, Math.hypot(d.x, d.z));
      const F = escena.fog; if (F && F.isFog) { F.near = Math.max(F.near, CN.r * 0.9); F.far = Math.max(F.far, CN.r * 3.5); } else if (F && F.isFogExp2) F.density = Math.min(F.density, 0.6 / CN.r);   // la niebla era para la camara del juego
      CN.h = S ? Math.max(1.4, CN.r * 0.32) : d.y; window.__cine = { listo: true }; }
      if (TER) {   // sin lomas entre la camara y la escena: el angulo mas cercano al del juego (y si no, mas alto) con la linea de vista libre en todo el arco
        const libre = (a, h) => { for (let k = 1; k <= 24; k++) { const f = k / 24; if (TER.h(CN.C.x + Math.sin(a) * CN.r * f, CN.C.z + Math.cos(a) * CN.r * f) + 0.5 > CN.C.y + h * f) return false; } return true; };
        busca: for (const k of [1, 1.6, 2.5, 4]) for (let i = 0; i < 16; i++) { const a = CN.a + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * Math.PI / 8;
          if ([-0.14, 0, 0.14].every(e => libre(a + e, CN.h * k))) { CN.a = a; CN.h *= k; break busca; } } }
    const u = Math.min(1, (performance.now() - CN.t0) / dur), s = u * u * (3 - 2 * u), tt = (performance.now() - CN.t0) / 1000;
    const a = CN.a + 0.28 * (s - 0.5), r = CN.r * (1 - 0.18 * s), m = 0.04 * Math.min(4, CN.r / 4);
    c.position.set(CN.C.x + Math.sin(a) * r + m * Math.sin(tt * 0.9), CN.C.y + CN.h * (1 - 0.12 * s) + m * Math.sin(tt * 0.7 + 1), CN.C.z + Math.cos(a) * r + m * Math.sin(tt * 0.6 + 2));
    if (TER) { const sh = TER.h(c.position.x, c.position.z) + 1.2; if (c.position.y < sh) c.position.y = sh; }
    c.lookAt(CN.C.x + 0.004 * r * Math.sin(tt * 0.5), CN.C.y + 0.004 * r * Math.sin(tt * 0.43), CN.C.z); c.rotateZ(0.0035 * Math.sin(tt * 0.31));
    const tm = yo.toneMapping; yo.toneMapping = T.NoToneMapping; yo.setRenderTarget(CN.rt); R.call(yo, escena, c); yo.setRenderTarget(null);
    CN.mat.uniforms.t.value = CN.rt.texture; CN.mat.uniforms.tiempo.value = tt; CN.mat.uniforms.expo.value = (yo.toneMappingExposure || 1) * 1.05; CN.mat.uniforms.res.value.set(W, H);
    const r0 = R.call(yo, CN.q, CN.oc); yo.toneMapping = tm; window.__cine.u = u; return r0;
  };
  window.__cajas3d = () => {
    const e = window.__escena3d, c = window.__camara3d; if (!e) return null;
    const out = [], fr = new T.Frustum(), B = new T.Box3();
    if (c) { c.updateMatrixWorld(); fr.setFromProjectionMatrix(new T.Matrix4().multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse)); }
    e.traverse(o => { if (out.length < 80 && o.userData && o.userData.modelo && o.children.length) { B.setFromObject(o); if (B.isEmpty()) return;
      const s0 = TER ? Math.max(TER.h((B.min.x + B.max.x) / 2, (B.min.z + B.max.z) / 2), TER.agua) : 0;   // con terreno, alturas sobre el suelo de ese punto
      out.push({ id: String(o.userData.modelo), b: [B.min.x, B.min.y - s0, B.min.z, B.max.x, B.max.y - s0, B.max.z].map(v => Math.round(v * 100) / 100), ve: c ? fr.intersectsBox(B) : true, h: c ? altoPantalla(B, c) : null }); } });
    return out;
  };
  const real = () => document.documentElement.clientHeight; let barH = 0, barra = null;
  window.__paneles3d = () => [...document.body.querySelectorAll("*")].filter(e => {
    if (e.closest("[data-v3],#tactil") || e.querySelector("canvas") || /^(CANVAS|SCRIPT|STYLE)$/.test(e.tagName)) return false;
    const cs = getComputedStyle(e); if (!/fixed|absolute/.test(cs.position) || cs.display === "none" || cs.visibility === "hidden") return false;
    for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) if (/fixed|absolute/.test(getComputedStyle(a).position) && !a.querySelector("canvas")) return false;   // solo el de afuera
    const r = e.getBoundingClientRect(); if (r.width * r.height > 0.4 * innerWidth * real()) return false;
    return (e.innerText || "").trim().length > 0 || !!e.querySelector("button,input,select");
  });
  const ajusta = () => {
    const h = barra ? barra.offsetHeight : 0, viejo = barH; if (h === barH) return; barH = h;
    for (const r of renderers) { const q = r.domElement.getBoundingClientRect(); if (q.bottom >= real() - viejo - 2) r.setSize(q.width || innerWidth, Math.max(100, innerHeight - Math.max(0, q.top))); }   // solo el que llegaba hasta abajo
    const c = window.__camara3d; if (c && c.isPerspectiveCamera) { c.aspect = innerWidth / innerHeight; c.updateProjectionMatrix(); }
    dispatchEvent(new Event("resize"));
  };
  const muda = () => {
    const ps = window.__paneles3d(), cr = window.CREDITOS3D || []; if (!ps.length && (!cr.length || barra)) return;
    if (!barra) {
      barra = document.createElement("div"); barra.dataset.v3 = "1";
      barra.style.cssText = "position:fixed;left:0;right:0;bottom:0;z-index:2147483640;display:flex;flex-wrap:wrap;gap:6px;align-items:flex-start;max-height:28vh;overflow:auto;background:#111;color:#fff;padding:4px 6px;box-sizing:border-box;font:12px sans-serif";
      document.body.appendChild(barra); document.body.style.overflow = "hidden";
      Object.defineProperty(window, "innerHeight", { configurable: true, get: () => Math.max(100, real() - barH) });
      if (cr.length) {
        const l = document.createElement("div"); l.style.cssText = "flex-basis:100%;order:2;display:none;font:11px sans-serif;opacity:.85"; const en = window.LANG_UI === "en"; l.textContent = (en ? "3D models: " : "Modelos 3D: ") + cr.join(" · ");
        const b = document.createElement("button"); b.textContent = "ⓒ"; b.title = en ? "3D model credits (CC BY 4.0)" : "Créditos de los modelos 3D (CC BY 4.0)";
        b.style.cssText = "order:1;margin-left:auto;width:24px;height:24px;border-radius:12px;border:0;background:#333;color:#fff;cursor:pointer;padding:0";
        b.onclick = e => { e.stopPropagation(); l.style.display = l.style.display === "none" ? "block" : "none"; ajusta(); };
        barra.append(b, l);
      }
      new ResizeObserver(ajusta).observe(barra);
    }
    for (const e of ps) { Object.assign(e.style, { position: "static", top: "auto", left: "auto", right: "auto", bottom: "auto", transform: "none", margin: "0", maxWidth: "100%" }); barra.appendChild(e); }
    ajusta();
  };
  addEventListener("load", () => { setTimeout(muda, 300); setTimeout(muda, 1500); });
})();
