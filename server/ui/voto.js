const VOTO_CSP = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob:; worker-src blob:">`;
const reBloqueJSv = /```(?:javascript|js|jsx|ts|typescript|node)[ \t]*\n([\s\S]*?)```/g;

function codigoJSv(texto) { return [...String(texto || "").matchAll(reBloqueJSv)].map(m => m[1]).join("\n\n").replace(/^\s*export\s+(default\s+)?/gm, ""); }

function eligeVoto(salidas, descarta = []) {
  const puntos = i => {
    if (!salidas[i] || descarta[i]) return -1;
    let p = 0;
    salidas.forEach((s, j) => { if (j !== i && s && !descarta[j]) s.forEach((x, k) => { if (x === salidas[i][k] && !String(x).startsWith("EXC:")) p++; }); });
    return p;
  };
  let mejor = 0;
  for (let i = 1; i < salidas.length; i++) if (puntos(i) > puntos(mejor)) mejor = i;
  return mejor;
}

const VOTO_RUNNER = `<script>onmessage = e => { const { codigos, llamadas, id } = e.data; const out = new Array(codigos.length).fill(null); let faltan = codigos.length;
  const listo = () => { if (--faltan === 0) parent.postMessage({ voto: id, salidas: out }, "*"); };
  codigos.forEach((c, i) => {
    const src = c + "\\n;const __o=[];for(const __c of " + JSON.stringify(llamadas) + "){try{const v=eval(__c);__o.push(v===undefined?'undefined':typeof v==='function'?'function':JSON.stringify(v))}catch(e){__o.push('EXC:'+(e&&e.name))}}postMessage(__o)";
    let w; try { w = new Worker(URL.createObjectURL(new Blob([src], { type: "text/javascript" }))); } catch (x) { listo(); return; }
    const t = setTimeout(() => { w.terminate(); listo(); }, 2000);
    w.onmessage = m => { clearTimeout(t); out[i] = m.data; w.terminate(); listo(); };
    w.onerror = ev => { ev.preventDefault(); clearTimeout(t); w.terminate(); listo(); };
  }); };<\/script>`;

function votaJS(versiones, llamadas, descarta = []) {
  return new Promise(ok => {
    const f = document.createElement("iframe"), id = Math.random().toString(36).slice(2);
    f.setAttribute("sandbox", "allow-scripts"); f.style.display = "none"; f.srcdoc = VOTO_CSP + VOTO_RUNNER;
    const fin = k => { removeEventListener("message", oye); f.remove(); ok(k); }, corte = setTimeout(() => fin(0), 8000);
    const oye = e => { if (e.source === f.contentWindow && e.data && e.data.voto === id) { clearTimeout(corte); fin(eligeVoto(e.data.salidas, descarta)); } };
    addEventListener("message", oye);
    f.onload = () => f.contentWindow.postMessage({ codigos: versiones.map(codigoJSv), llamadas, id }, "*");
    document.body.appendChild(f);
  });
}
if (typeof module !== "undefined") module.exports = { codigoJSv, eligeVoto, votaJS };
