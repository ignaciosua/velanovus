(async () => {
  const q = new URLSearchParams(location.hash.slice(1)), u = q.get("u") || "", en = q.get("l") === "en";
  const T = en ? { c: "Loading the 3D model", p: "Preparing the 3D view", e: "Could not load the 3D model", a: "Drag to rotate · pinch or scroll to zoom" }
    : { c: "Cargando el modelo 3D", p: "Preparando la vista 3D", e: "No se pudo cargar el modelo 3D", a: "Arrastra para girar · pellizca o usa la rueda para acercar" };
  const $ = id => document.getElementById(id), carga = $("carga");
  const pon = (f, s) => { $("b").style.width = (f * 100).toFixed(1) + "%"; $("t").textContent = s; carga.setAttribute("aria-valuenow", Math.round(f * 100)); };
  const falla = () => { $("barra").remove(); $("t").textContent = T.e; };
  if (!/^\/(c\/[\w-]+\/f\/|v1\/archivos\/)[^?#]+\.glb$/i.test(u) || u.includes("..")) return falla();
  pon(0, T.c);
  let buf;
  try {
    const r = await fetch(u, { credentials: "same-origin" }); if (!r.ok) throw r.status;
    const n = +r.headers.get("content-length") || 0, rd = r.body.getReader(), partes = []; let k = 0;
    for (;;) {
      const { done, value } = await rd.read(); if (done) break;
      partes.push(value); k += value.length;
      pon(n ? 0.9 * k / n : Math.min(0.9, 0.9 * k / 6e6), `${T.c} · ${n ? Math.round(100 * k / n) + " %" : (k / 1e6).toFixed(1) + " MB"}`);
    }
    buf = await new Blob(partes).arrayBuffer();
  } catch (e) { return falla(); }
  pon(0.95, T.p);
  const X = THREE, r = new X.WebGLRenderer({ antialias: true }); r.setPixelRatio(Math.min(devicePixelRatio, 2)); r.outputColorSpace = X.SRGBColorSpace; document.body.prepend(r.domElement);
  const s = new X.Scene(); s.background = new X.Color(0xf4f4f4); const c = new X.PerspectiveCamera(35, 1, 0.01, 100);
  s.add(new X.HemisphereLight(0xffffff, 0x888888, 1.6)); const d = new X.DirectionalLight(0xffffff, 1.6); d.position.set(2, 4, 3); s.add(d);
  const o = new X.OrbitControls(c, r.domElement); o.enableDamping = true; o.autoRotate = true; o.autoRotateSpeed = 1.5; o.addEventListener("start", () => { o.autoRotate = false; $("ayuda").style.opacity = 0; });
  const z = () => { c.aspect = innerWidth / Math.max(1, innerHeight); c.updateProjectionMatrix(); r.setSize(innerWidth, innerHeight, false); }; addEventListener("resize", z); z();
  new X.GLTFLoader().parse(buf, "", g => {
    const m = g.scene, x = new X.Box3().setFromObject(m), R = x.getSize(new X.Vector3()).length() / 2 / Math.sin(17.5 * Math.PI / 180) * 1.08;   // la esfera que lo envuelve cabe entera
    m.position.sub(x.getCenter(new X.Vector3())); s.add(m); c.near = R / 100; c.far = R * 20; c.updateProjectionMatrix(); c.position.set(0, 0.16, 1).normalize().multiplyScalar(R); o.update();
    carga.remove(); $("ayuda").textContent = T.a; setTimeout(() => $("ayuda").style.opacity = 0, 5000); window.listo = 1;
    (function f() { requestAnimationFrame(f); o.update(); r.render(s, c); })();
  }, falla);
})();
