(()=>{
const teclasDe = c => {
  if (!/keydown|keyup|keypress/.test(c) || /touchstart|touchend|pointermove/.test(c)) return [];
  const q = "[\"'`]", out = [], usadas = new Set();
  for (const [d, t, f, l, kc, lkc] of [["arr", "▲", "Up", "w", 38, 87], ["izq", "◀", "Left", "a", 37, 65], ["der", "▶", "Right", "d", 39, 68], ["aba", "▼", "Down", "s", 40, 83]]) {
    if (new RegExp("Arrow" + f + "|\\b" + kc + "\\b").test(c)) out.push({ d, t, key: "Arrow" + f, code: "Arrow" + f, kc });
    else if (new RegExp(q + "(" + l + "|Key" + l.toUpperCase() + ")" + q, "i").test(c)) { out.push({ d, t, key: l, code: "Key" + l.toUpperCase(), kc: lkc }); usadas.add(l); }
  }
  if (new RegExp(q + " " + q + "|Space|\\b32\\b").test(c)) out.push({ t: "espacio", key: " ", code: "Space", kc: 32 });
  if (/Enter|\b13\b/.test(c)) out.push({ t: "⏎", key: "Enter", code: "Enter", kc: 13 });
  const letras = new Set([...c.matchAll(/(?:key\s*={2,3}\s*|case\s+|\[\s*)["'`]([a-z])["'`]/gi), ...c.matchAll(/["'`]Key([A-Z])["'`]/g)].map(m => m[1].toLowerCase()));
  for (const l of letras) if (!usadas.has(l) && out.filter(o => !o.d).length < 4) out.push({ t: l.toUpperCase(), key: l, code: "Key" + l.toUpperCase(), kc: l.toUpperCase().charCodeAt(0) });
  return out;
};
const manda = (tipo, o, repeat = false) => {
  const e = new KeyboardEvent(tipo, { key: o.key, code: o.code, repeat, bubbles: true, cancelable: true });
  for (const p of ["keyCode", "which"]) Object.defineProperty(e, p, { get: () => o.kc });
  (document.activeElement || document.body).dispatchEvent(e);
};
const pon = ts => {
  if (document.getElementById("tactil") || !ts.length) return;
  const caja = document.createElement("div"); caja.id = "tactil";
  caja.style.cssText = "position:fixed;inset:auto 0 0 0;display:flex;justify-content:space-between;align-items:flex-end;padding:3vmin;pointer-events:none;z-index:2147483647;touch-action:none;user-select:none;-webkit-user-select:none";
  const cruz = document.createElement("div"), acc = document.createElement("div");
  cruz.style.cssText = "display:grid;grid-template:repeat(3,20vmin)/repeat(3,20vmin);gap:1vmin";
  acc.style.cssText = "display:flex;gap:3vmin;align-items:flex-end";
  const celda = { arr: "1/2", izq: "2/1", der: "2/3", aba: "3/2" };
  for (const o of ts) {
    const b = document.createElement("button"); b.textContent = o.t; b.setAttribute("aria-label", ({ " ": ["Espacio", "Space"], ArrowUp: ["Arriba", "Up"], ArrowDown: ["Abajo", "Down"], ArrowLeft: ["Izquierda", "Left"], ArrowRight: ["Derecha", "Right"] }[o.key] || [o.key, o.key])[window.LANG_UI === "en" ? 1 : 0]);
    b.style.cssText = "pointer-events:auto;touch-action:none;border:2px solid rgba(255,255,255,.7);background:rgba(0,0,0,.45);color:#fff;font:bold " + (o.t.length > 2 ? 4 : 8) + "vmin system-ui,sans-serif;border-radius:" + (o.d ? "3vmin" : "50%") + ";padding:0;" + (o.d ? "grid-area:" + celda[o.d] : "width:23vmin;height:23vmin");
    let rep = null;
    const suelta = () => { if (rep === null) return; clearTimeout(rep); clearInterval(rep); rep = null; b.style.background = "rgba(0,0,0,.45)"; manda("keyup", o); };
    b.addEventListener("pointerdown", e => { e.preventDefault(); if (rep !== null) return; b.setPointerCapture?.(e.pointerId); b.style.background = "rgba(255,255,255,.35)"; manda("keydown", o);
      rep = setTimeout(() => { rep = setInterval(() => manda("keydown", o, true), 80); }, 300); });   // se repite como una tecla real mantenida
    for (const t of ["pointerup", "pointercancel", "lostpointercapture"]) b.addEventListener(t, suelta);
    b.addEventListener("contextmenu", e => e.preventDefault());
    (o.d ? cruz : acc).appendChild(b);
  }
  caja.append(cruz, acc); document.body.appendChild(caja);
};
if (typeof module !== "undefined") { module.exports = { teclasDe }; return; }
const codigo = () => [...document.scripts].map(s => s.textContent).filter(t => !t.includes("TACTIL_JS")).join("\n");
const ve = () => pon(teclasDe(codigo()));
addEventListener("load", () => { if (matchMedia("(pointer: coarse)").matches) ve(); });
addEventListener("touchstart", ve, { once: true, capture: true, passive: true });   // pantallas táctiles que no dicen "coarse"
})();
