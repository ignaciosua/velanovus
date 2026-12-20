function iconoPara(q, I) {
  const ks = String(q || "").toLowerCase().replace(/^[a-z0-9-]+\//, "").replace(/-(line|fill|outline|solid)$/, "")
    .replace(/[^a-z0-9 -]/g, " ").split(/[\s-]+/).filter(Boolean);
  if (!ks.length) return null;
  if (I[ks.join("-")]) return ks.join("-");
  let mejor = null, pm = 0;
  for (const n in I) {
    const ns = n.split("-"), tg = " " + I[n][1] + " ";
    let p = 0;
    for (const k of ks) p += ns.includes(k) ? 3 : tg.includes(" " + k + " ") ? 1 : 0;
    if (p > pm || (p === pm && p && n.length < mejor.length)) mejor = n, pm = p;
  }
  return pm >= Math.min(2, ks.length) ? mejor : null;
}
const svgIcono = n => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${window.__ICONOS[n][0]}</svg>`;
const VERTICAL = [[/^list-(row|grid)-[\w-]+$/, "list-column-vertical-icon-arrow"], [/^sequence-(steps|snake-steps|ascending-steps|timeline|horizontal-zigzag|color-snake|roadmap-vertical)[\w-]*$/, "list-column-vertical-icon-arrow"]];
function vertical(sx, horizontal, ancho) {
  if (horizontal && ancho >= 600) return sx;
  return sx.replace(/^(\s*infographic\s+)([\w-]+)/, (m, a, t) => a + (VERTICAL.find(([re]) => re.test(t)) || [0, t])[1]);
}
if (typeof module !== "undefined") module.exports = { iconoPara, vertical };
else {
  const f0 = window.fetch;
  window.fetch = async (u, o) => {
    const url = u instanceof Request ? u.url : String(u);
    if (!/\/infographic\/icon\b/.test(url)) return f0(u, o);
    const n = iconoPara(new URL(url).searchParams.get("text"), window.__ICONOS);
    return new Response(JSON.stringify({ success: !!n, data: n ? [svgIcono(n)] : [] }), { headers: { "Content-Type": "application/json" } });
  };
  addEventListener("DOMContentLoaded", () => {
    const A = window.AntVInfographic; if (!A) return;
    ["Alibaba PuHuiTi", "Source Han Sans", "Source Han Serif", "LXGW WenKai", "851tegakizatsu"].forEach(n => A.registerFont({ fontFamily: n, name: n, baseUrl: "", fontWeight: {} }));
    A.setDefaultFont("system-ui, Segoe UI, Roboto, Helvetica, Arial, sans-serif");
    document.querySelectorAll("pre.infographic, script[type='text/infographic']").forEach(p => {
      const h = p.classList.contains("horizontal"), d = document.createElement("div"); d.className = "infografia";
      d.style.cssText = `width:100%;max-width:${h ? 1100 : 760}px;margin:0 auto`;
      p.replaceWith(d);
      new A.Infographic({ container: d, width: "100%" }).render(vertical(p.textContent.replace(/^\s*\n/, ""), h, d.clientWidth));
    });
  });
}
