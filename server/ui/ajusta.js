function ajustaSim(f, tam, maxH) {
  if (tam) f._tam = tam; const t = f._tam; if (!t || !t[2]) return;
  const [w0, h0] = t, cont = f.parentElement.clientWidth, w = Math.max(w0, 200), h = Math.max(h0, 120);
  if (Math.abs((f._w || 0) - w) > 2 || Math.abs((f._h || 0) - h) > 2) { f._w = w; f._h = h; f.style.width = w + "px"; f.style.height = h + "px"; }
  const e = Math.min(1, cont / w, maxH / h);
  Object.assign(f.style, { transformOrigin: "0 0", transform: `scale(${e})`, marginLeft: (cont - w * e) / 2 + "px", marginBottom: h * e - h + "px", marginRight: w * e - w + "px" });
}
async function leeConAvance(r, fn) {
  const total = +r.headers.get("X-Tamano") || 0, rd = total && r.body && r.body.getReader();
  if (!rd) return r.text();
  const partes = []; let n = 0;
  for (;;) { const { done, value } = await rd.read(); if (done) break; partes.push(value); n += value.length; fn(Math.min(1, n / total)); }
  return new TextDecoder().decode(await new Blob(partes).arrayBuffer());
}
if (typeof document !== "undefined" && document.currentScript && "solo" in document.currentScript.dataset) {
  const alto = () => innerHeight * 0.85, todos = () => [...document.querySelectorAll("iframe")];
  addEventListener("message", e => { const f = todos().find(x => x.contentWindow === e.source); if (f && e.data && e.data.tam) ajustaSim(f, e.data.tam, alto()); });
  addEventListener("resize", () => todos().forEach(f => ajustaSim(f, null, alto())));
}
if (typeof module !== "undefined") module.exports = { ajustaSim };
