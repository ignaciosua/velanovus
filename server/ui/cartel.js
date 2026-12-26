const TEMAS = {   // fondo, tintes de las tarjetas, color fuerte (titulo y resaltado)
  lila: ["#faf8ff", ["#efe8fd", "#e8f0fd", "#f3ecfb"], "#7c4ddb"], azul: ["#f6faff", ["#e3effd", "#e6f6f8", "#eceffd"], "#2563eb"],
  verde: ["#f7fcf8", ["#e3f5e8", "#eef8dd", "#e2f3f1"], "#16a34a"], durazno: ["#fffaf6", ["#fde9dc", "#fdf0d8", "#fbe6e8"], "#ea580c"],
  rosa: ["#fff8fb", ["#fbe4ee", "#f4e6fb", "#fdebe3"], "#db2777"], menta: ["#f5fdfb", ["#dcf5ee", "#e3f1fb", "#eef7df"], "#0d9488"],
};
const COLORES = ["#7c4ddb", "#2563eb", "#16a34a", "#ea580c", "#db2777", "#0d9488", "#ca8a04"];   // insignias de los iconos, rotando
const CSS = `
.cartel{--fondo:#faf8ff;--acento:#7c4ddb;font-family:Nunito,system-ui,sans-serif;color:#17161d;background:var(--fondo);max-width:980px;margin:0 auto;padding:30px 26px 36px;
  display:grid;grid-template-columns:1fr 1fr;gap:22px;box-sizing:border-box}
.cartel *{box-sizing:border-box}
.cartel>h1{grid-column:1/-1;text-align:center;font-weight:900;font-size:46px;line-height:1.1;margin:4px 0 0;letter-spacing:-.5px}
.cartel>h1 mark{color:inherit;padding:0 .08em;background:linear-gradient(transparent 64%,var(--resalta) 64%,var(--resalta) 94%,transparent 94%);-webkit-box-decoration-break:clone;box-decoration-break:clone}
.cartel>.sub{grid-column:1/-1;text-align:center;font-size:19px;color:#4b4a57;margin:-8px 0 4px}
.tarjeta{position:relative;border-radius:28px;padding:22px 24px;background:var(--tinte);box-shadow:0 2px 0 rgba(0,0,0,.04),0 8px 24px rgba(40,20,90,.07);font-size:18px;line-height:1.45}
.tarjeta.ancha,.tarjeta:has(.flujo),.tarjeta:has(pre.infographic),.tarjeta:has(.infografia){grid-column:1/-1}
.tarjeta.contorno{background:#fff;border:2.5px solid #1d1b26}
.tarjeta.resumen{border:2.5px solid var(--acento);background:linear-gradient(135deg,var(--tinte),#fff)}
.tarjeta>h2{display:flex;align-items:center;gap:12px;font-size:25px;font-weight:900;line-height:1.15;margin:0 0 12px}
.tarjeta p{margin:.3em 0}
.insignia{flex:none;width:50px;height:50px;border-radius:50%;display:grid;place-items:center;color:#fff}
.insignia svg{width:28px;height:28px}
.tarjeta.chispa::before{content:"";position:absolute;width:46px;height:46px;top:-18px;right:14px;background:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 46 46' fill='none' stroke='%237c4ddb' stroke-width='4' stroke-linecap='round'%3E%3Cpath d='M8 30 3 22M20 24l-2-14M32 28l8-10'/%3E%3C/svg%3E") no-repeat}
ul.checks,ol.pasos{list-style:none;padding:0;margin:6px 0}
ul.checks li,ol.pasos li{display:flex;gap:12px;align-items:flex-start;margin:10px 0}
ul.checks li::before{content:"";flex:none;width:30px;height:30px;border-radius:50%;background:#22a35a url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='3.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M6 12.5l4 4 8-9'/%3E%3C/svg%3E") center/20px no-repeat}
ol.pasos{counter-reset:p} ol.pasos li{counter-increment:p}
ol.pasos li::before{content:counter(p);flex:none;width:30px;height:30px;border-radius:50%;background:var(--acento);color:#fff;font-weight:900;display:grid;place-items:center;font-size:16px}
.datos{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:12px}
.datos>div{background:#fff;border-radius:18px;padding:12px;text-align:center}
.datos b{display:block;font-size:34px;font-weight:900;color:var(--acento);line-height:1.1}
.datos span{font-size:15px;color:#4b4a57}
.vs{display:grid;grid-template-columns:1fr auto 1fr;gap:10px;align-items:stretch}
.vs>div{background:#fff;border-radius:18px;padding:12px 14px}
.vs>i.vs-medio{align-self:center;font-style:normal;font-weight:900;color:#fff;background:var(--acento);border-radius:50%;width:46px;height:46px;display:grid;place-items:center}
.vs h3{margin:0 0 6px;font-size:19px;font-weight:900}
.flujo{display:flex;flex-direction:column;align-items:center}
.flujo>span,.ramas>span{display:flex;flex-direction:column;align-items:center;gap:6px;background:#fff;border:2.5px solid #1d1b26;border-radius:22px;padding:12px 16px;font-weight:700;text-align:center;min-width:150px;max-width:260px}
.flujo>span:nth-of-type(2){background:var(--tinte);font-size:22px;font-weight:900}
.flujo>span+span,.flujo>span+.ramas{margin-top:26px;position:relative}
.flujo>span+span::before,.flujo>span+.ramas::before{content:"";position:absolute;top:-28px;left:50%;height:26px;border-left:2.5px solid #1d1b26}
.ramas{display:flex;gap:14px;justify-content:center;flex-wrap:wrap;padding-top:18px;border-top:2.5px solid #1d1b26;border-radius:18px 18px 0 0}
.ramas>span{min-width:120px;font-size:16px}
.flujo span>svg{width:40px;height:40px;stroke:var(--c,#1d1b26)}
.chips{display:flex;flex-wrap:wrap;gap:8px}.chips>span{background:#fff;border-radius:99px;padding:5px 12px;font-weight:700;font-size:15px}
.tarjeta blockquote{margin:6px 0;padding:10px 16px;border-left:5px solid var(--acento);background:#fff;border-radius:12px;font-style:italic}
.tarjeta .infografia{background:#fff;border-radius:18px;overflow:hidden}
.grafica{background:#fff;border-radius:18px;padding:14px 16px}
.g-barras>div{display:grid;grid-template-columns:minmax(70px,32%) 1fr auto;gap:10px;align-items:center;margin:9px 0;font-size:15px}
.g-barras span{font-weight:700;line-height:1.2}.g-barras b{font-weight:900;min-width:44px;text-align:right}
.g-pista{background:#efedf5;border-radius:99px;height:16px;overflow:hidden}.g-pista>div{height:100%;border-radius:99px}
.g-svg{width:100%;height:auto;display:block}.g-svg text{font:700 14px Nunito,sans-serif;text-anchor:middle;fill:#4b4a57}.g-svg .g-v{font-weight:900;fill:#17161d;font-size:15px}
.g-pastel{display:flex;gap:18px;align-items:center;flex-wrap:wrap;justify-content:center}
.g-disco{width:170px;height:170px;border-radius:50%;flex:none}.g-disco.dona{-webkit-mask:radial-gradient(circle,transparent 42%,#000 43%);mask:radial-gradient(circle,transparent 42%,#000 43%)}
.g-ley{list-style:none;padding:0;margin:0;font-size:15px}.g-ley li{display:flex;align-items:center;gap:8px;margin:6px 0}.g-ley i{width:14px;height:14px;border-radius:4px;flex:none}.g-ley b{font-weight:900;margin-left:auto;padding-left:8px}
.cartel.horizontal{max-width:1500px;grid-template-columns:repeat(3,1fr)}
ul.precios{list-style:none;padding:0;margin:6px 0 0}
ul.precios li{display:flex;flex-wrap:wrap;align-items:baseline;gap:0 6px;padding:7px 0;border-bottom:1px dashed rgba(0,0,0,.14)}
ul.precios li:last-child{border:0}
ul.precios li>span:first-child{font-weight:800}
ul.precios li::after{content:"";order:1;flex:1;min-width:14px;border-bottom:2px dotted rgba(0,0,0,.25);margin:0 3px 5px}
ul.precios li>b{order:2;color:var(--acento);font-size:1.1em;font-weight:900;white-space:nowrap}
ul.precios li>small{order:3;flex-basis:100%;color:#5b5a66;font-size:.82em}
img.foto{display:block;width:100%;aspect-ratio:16/9;object-fit:cover;border-radius:18px;margin:2px 0 10px;background:var(--tinte,#eee)}
.cartel>img.foto{grid-column:1/-1;aspect-ratio:3/1;border-radius:24px}
img.foto:not([src]){display:none}
.espectacular{--k:1;--amarillo:#facc15;position:relative;box-sizing:border-box;aspect-ratio:3/1;width:100%;max-width:1600px;margin:0 auto;overflow:hidden;border-radius:6px;
  font-family:Nunito,system-ui,sans-serif;color:#fff;container-type:inline-size;background:#1f2937 linear-gradient(120deg,#111827,#374151) center/cover}
.espectacular::before{content:"";position:absolute;inset:0;background:linear-gradient(90deg,rgba(0,0,0,.8) 0,rgba(0,0,0,.5) 42%,rgba(0,0,0,0) 68%)}
.espectacular>*{position:relative;max-width:58%;margin:0 0 0 5cqw}
.espectacular>h1{font-size:calc(7cqw*var(--k));line-height:.98;font-weight:900;margin-top:calc(4cqw*var(--k));text-transform:uppercase;letter-spacing:-.02em}
.espectacular>h1 mark{background:none;color:var(--amarillo)}
.espectacular>p{font-size:calc(2.6cqw*var(--k));margin-top:1.2cqw;font-weight:700}
.espectacular>.oferta{display:inline-block;background:var(--amarillo);color:#111;font-weight:900;font-size:calc(3.3cqw*var(--k));padding:.4cqw 1.6cqw;border-radius:1cqw;margin-top:1.4cqw;transform:rotate(-2deg)}
.espectacular>.marca{position:absolute;right:3cqw;bottom:2.4cqw;margin:0;max-width:38%;font-size:2.7cqw;font-weight:900;background:rgba(0,0,0,.6);padding:.6cqw 1.6cqw;border-radius:1cqw;text-align:right}
.espectacular>.marca small{display:block;font-size:.62em;font-weight:700}
.hoja-trabajo{font-family:Nunito,system-ui,sans-serif;color:#111;background:#fff;max-width:816px;margin:0 auto;padding:40px 48px;box-sizing:border-box;font-size:17px;line-height:1.5}
.hoja-trabajo *{box-sizing:border-box}
.hoja-trabajo>h1{font-size:30px;font-weight:900;line-height:1.15;margin:0 0 4px;text-align:center}
.hoja-trabajo>.sub{text-align:center;color:#444;margin:0 0 10px}
.hoja-trabajo .alumno{display:grid;grid-template-columns:3fr 1fr 1.5fr;gap:16px;margin:12px 0 18px}
.hoja-trabajo .alumno>span{border-bottom:1.5px solid #111;padding-top:16px;font-weight:700;font-size:15px}
.hoja-trabajo .instrucciones{border:2px solid #111;border-radius:10px;padding:8px 14px;margin:0 0 14px}
.hoja-trabajo h2{font-size:20px;font-weight:900;border-bottom:2.5px solid #111;padding-bottom:3px;margin:22px 0 10px;break-after:avoid}
.hoja-trabajo ol.preguntas{padding-left:30px;margin:0}
.hoja-trabajo ol.preguntas>li{margin:0 0 16px;padding-left:4px;break-inside:avoid}
.hoja-trabajo ol.preguntas>li::marker{font-weight:900}
.hoja-trabajo ol.opciones{list-style:lower-alpha;display:grid;grid-template-columns:repeat(2,1fr);gap:4px 24px;margin:6px 0 0;padding-left:26px}
.hoja-trabajo .renglones{height:calc(var(--n,2)*34px);background:repeating-linear-gradient(transparent 0 33px,#888 33px 34px);margin-top:4px}
.hoja-trabajo .caja{border:1.5px solid #111;border-radius:8px;min-height:110px;margin-top:6px}
.hoja-trabajo .linea{display:inline-block;min-width:110px;border-bottom:1.5px solid #111;height:1em}
.hoja-trabajo .frac{display:inline-flex;flex-direction:column;vertical-align:middle;text-align:center;line-height:1.05;font-size:.9em;margin:0 2px}
.hoja-trabajo .frac>i{font-style:normal;padding:0 3px}.hoja-trabajo .frac>i:first-child{border-bottom:1.5px solid}
.hoja-trabajo img{max-width:100%}
.hoja-trabajo .clave{margin-top:36px;border-top:3px dashed #111;padding-top:6px;font-size:15px}
.hoja-trabajo .clave ol{columns:2;column-gap:32px;padding-left:26px}.hoja-trabajo .clave li{break-inside:avoid;margin:0 0 4px}
@media print{.hoja-trabajo{padding:0;max-width:none}.hoja-trabajo .clave{break-before:page;border-top:0;margin-top:0}}
@media (max-width:640px){.hoja-trabajo{padding:20px 16px;font-size:16px}.hoja-trabajo>h1{font-size:24px}.hoja-trabajo ol.opciones,.hoja-trabajo .alumno{grid-template-columns:1fr}.hoja-trabajo .clave ol{columns:1}}
@media (max-width:640px){.cartel,.cartel.horizontal{grid-template-columns:1fr;padding:20px 14px;gap:16px}.cartel>h1{font-size:32px}.tarjeta{font-size:17px;padding:18px}
  .tarjeta>h2{font-size:21px}.vs{grid-template-columns:1fr}.vs>i.vs-medio{justify-self:center}.ramas>span{min-width:0;flex:1 1 40%}}`;
function temaDe(c) {   // segun el titulo (variedad sin azar: la misma pagina se ve igual al recargar). Bonsai pedia siempre lila: su
  const t = c.dataset.color; if (TEMAS[t]) return t;
  const k = Object.keys(TEMAS), s = c.querySelector("h1")?.textContent || "";
  let h = 0; for (const ch of s) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return k[h % k.length];
}
function icono(nombre, color) {
  const n = typeof iconoPara === "function" && iconoPara(nombre, window.__ICONOS || {});
  if (!n) return null;
  const d = document.createElement("span"); d.innerHTML = svgIcono(n); const s = d.firstChild; if (color) s.style.stroke = color; return s;
}
function numero(v) { const n = parseFloat(String(v ?? "").replace(/[^\d.,-]/g, "").replace(/,(?=\d{3}\b)/g, "").replace(",", ".")); return isFinite(n) ? n : null; }
function datosGrafica(g) {
  return [...g.querySelectorAll(":scope>[data-valor]")].map(e => ({ et: e.textContent.trim(), v: numero(e.dataset.valor) })).filter(d => d.v !== null);
}
const fmt = (v, u) => { const n = Math.abs(v) >= 1000 ? v.toLocaleString("es-MX") : String(+v.toFixed(2)); return /^(\$|US\$|MX\$|€|£)$/.test(u) ? u + n : n + (u ? (u === "%" ? "%" : " " + u) : ""); };
function svgGrafica(tipo, ds, u) {
  const max = Math.max(...ds.map(d => d.v), 0) || 1, col = i => COLORES[i % COLORES.length], esc = t => t.replace(/[<&>"]/g, c => `&#${c.charCodeAt(0)};`);
  if (tipo === "pastel" || tipo === "dona") {
    const tot = ds.reduce((a, d) => a + Math.max(d.v, 0), 0) || 1; let a = 0;
    const g = ds.map((d, i) => { const b = a + Math.max(d.v, 0) / tot * 360, s = `${col(i)} ${a}deg ${b}deg`; a = b; return s; }).join(",");
    return `<div class="g-pastel"><div class="g-disco${tipo === "dona" ? " dona" : ""}" style="background:conic-gradient(${g})"></div><ul class="g-ley">` +
      ds.map((d, i) => `<li><i style="background:${col(i)}"></i>${esc(d.et)} <b>${fmt(d.v, u)}</b></li>`).join("") + "</ul></div>";
  }
  if (tipo === "lineas" || tipo === "columnas") {
    const W = 520, H = 230, L = 10, B = 34, T = 26, n = ds.length, paso = (W - 2 * L) / n, y = v => T + (H - T - B) * (1 - v / max);
    let h = `<svg class="g-svg" viewBox="0 0 ${W} ${H}" role="img">`;
    h += `<line x1="${L}" x2="${W - L}" y1="${H - B}" y2="${H - B}" stroke="#c9c6d6" stroke-width="2"/>`;
    if (tipo === "columnas") ds.forEach((d, i) => { const x = L + i * paso + paso * .18, w = paso * .64;
      h += `<rect x="${x}" y="${y(d.v)}" width="${w}" height="${H - B - y(d.v)}" rx="8" fill="${col(i)}"/><text x="${x + w / 2}" y="${y(d.v) - 7}" class="g-v">${esc(fmt(d.v, u))}</text>`; });
    else { const pts = ds.map((d, i) => [L + i * paso + paso / 2, y(d.v)]);
      h += `<polyline points="${pts.map(p => p.join(",")).join(" ")}" fill="none" stroke="var(--acento)" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>`;
      pts.forEach(([x, yy], i) => h += `<circle cx="${x}" cy="${yy}" r="6" fill="#fff" stroke="var(--acento)" stroke-width="3"/><text x="${x}" y="${yy - 12}" class="g-v">${esc(fmt(ds[i].v, u))}</text>`); }
    ds.forEach((d, i) => h += `<text x="${L + i * paso + paso / 2}" y="${H - 12}" class="g-e">${esc(d.et.length > 14 ? d.et.slice(0, 13) + "…" : d.et)}</text>`);
    return h + "</svg>";
  }
  return '<div class="g-barras">' + ds.map((d, i) => `<div><span>${esc(d.et)}</span><div class="g-pista"><div style="width:${Math.max(2, d.v / max * 100)}%;background:${col(i)}"></div></div><b>${esc(fmt(d.v, u))}</b></div>`).join("") + "</div>";
}
const RE_TEX = /\$\$([\s\S]+?)\$\$|\\\[([\s\S]+?)\\\]|\\\(([\s\S]+?)\\\)/g;
function conFormulas(raiz, katex) {
  if (!katex) return 0; let n = 0;
  const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT), ns = [];
  while (w.nextNode()) if (/\\[(\[]|\$\$/.test(w.currentNode.nodeValue)) ns.push(w.currentNode);
  for (const t of ns) {
    const s = document.createElement("span");
    s.innerHTML = t.nodeValue.replace(/[<&>]/g, c => `&#${c.charCodeAt(0)};`).replace(RE_TEX, (m, a, b, c) => { n++;
      try { return katex.renderToString((c !== undefined ? "\\displaystyle " : "") + (a ?? b ?? c).replace(/&#(\d+);/g, (_, k) => String.fromCharCode(k)), { displayMode: c === undefined, throwOnError: false, output: "mathml" }); } catch { return m; } });
    t.replaceWith(...s.childNodes);
  }
  return n;
}
if (typeof module !== "undefined") module.exports = { TEMAS, temaDe, numero, datosGrafica, svgGrafica, conFormulas, RE_TEX };
else addEventListener("DOMContentLoaded", () => {
  const cs = document.querySelectorAll(".cartel"), es = document.querySelectorAll(".espectacular"), hs = document.querySelectorAll(".hoja-trabajo");
  if (!cs.length && !es.length && !hs.length) return;
  document.head.appendChild(Object.assign(document.createElement("style"), { textContent: CSS }));
  document.body.style.margin = "0";
  if (hs.length) document.body.style.background = "#fff";
  [...cs, ...hs].forEach(h => conFormulas(h, window.katex));
  hs.forEach(h => { let n = 1; h.querySelectorAll("ol.preguntas").forEach(o => { o.start = n; n += o.querySelectorAll(":scope>li").length; }); });   // numeradas seguidas entre secciones: igual que la clave
  document.querySelectorAll(".hoja-trabajo .renglones[data-n]").forEach(r => r.style.setProperty("--n", Math.min(12, Math.max(1, parseInt(r.dataset.n) || 2))));
  document.querySelectorAll("[data-foto]").forEach(e => { const u = (window.__FOTOS || {})[e.dataset.foto]; if (!u) return;
    if (e.tagName === "IMG") e.src = u; else e.style.backgroundImage = `url("${u}")`; });
  const cabe = e => { let k = 1; e.style.setProperty("--k", k);   // el texto del espectacular se achica hasta caber (no se corta la oferta)
    while (k > .5 && [...e.children].some(h => getComputedStyle(h).position !== "absolute" && h.offsetTop + h.offsetHeight > e.clientHeight * .93)) e.style.setProperty("--k", k = +(k - .06).toFixed(2)); };
  es.forEach(cabe); (document.fonts?.ready || Promise.resolve()).then(() => es.forEach(cabe)); addEventListener("resize", () => es.forEach(cabe));
  let k = 0;
  cs.forEach(c => {
    const [fondo, tintes, acento] = TEMAS[temaDe(c)];
    c.style.setProperty("--fondo", fondo); c.style.setProperty("--acento", acento); c.style.setProperty("--resalta", acento + "59"); document.body.style.background = fondo;
    c.querySelectorAll(".tarjeta").forEach((t, i) => {
      t.style.setProperty("--tinte", tintes[i % tintes.length]);
      if (i === 0 || t.classList.contains("resumen")) t.classList.add("chispa");
      const h = t.querySelector(":scope>h2"), nom = t.dataset.icono || (t.classList.contains("resumen") ? "lightbulb" : "");
      const s = h && nom && icono(nom);
      if (s) { const b = document.createElement("span"); b.className = "insignia"; b.style.background = COLORES[k++ % COLORES.length]; b.appendChild(s); h.prepend(b); }
    });
    c.querySelectorAll(".flujo [data-icono]").forEach(n => { const s = icono(n.dataset.icono, COLORES[k++ % COLORES.length]); if (s) n.prepend(s); });
    for (let v = 0; v < 4; v++) {   // en 2 columnas, una tarjeta sola en su renglon ocupa todo el ancho (sin huecos y sin cambiar el orden)
      const ts = [...c.querySelectorAll(":scope>.tarjeta")], sola = ts.find(t => !t.classList.contains("ancha") && t.offsetWidth < c.clientWidth * .7 && !ts.some(o => o !== t && o.offsetTop === t.offsetTop));
      if (!sola) break; sola.classList.add("ancha");
    }
    c.querySelectorAll(".grafica").forEach(g => { const ds = datosGrafica(g); if (ds.length) g.innerHTML = svgGrafica(g.dataset.tipo || "barras", ds, g.dataset.unidad || ""); });
    c.querySelectorAll(".vs").forEach(v => { if (v.children.length === 2 && !v.querySelector(".vs-medio")) v.insertBefore(Object.assign(document.createElement("i"), { className: "vs-medio", textContent: "VS" }), v.children[1]); });
  });
});
