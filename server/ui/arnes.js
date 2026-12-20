
function literalFin(s, i) {   // fin del literal JS que empieza en s[i] (cadena, numero, [..], {..}, true/false/null) o -1
  while (s[i] === " ") i++;
  if (i >= s.length) return -1;
  const c = s[i];
  if ("'\"`".includes(c)) { const j = s.indexOf(c, i + 1); return j > 0 ? j + 1 : -1; }
  if (c === "[" || c === "{") {
    let d = 0, q = null;
    for (let j = i; j < s.length; j++) {
      const x = s[j];
      if (q) { if (x === q) q = null; }
      else if (x === "'" || x === '"') q = x;
      else if ("[{(".includes(x)) d++;
      else if ("]})".includes(x) && --d === 0) return j + 1;
    }
    return -1;
  }
  const m = /^(-?\d+(\.\d+)?(e-?\d+)?|true\b|false\b|null\b|NaN\b|Infinity\b)/.exec(s.slice(i));
  return m ? i + m[0].length : -1;
}

function anclas(p) {
  const out = [], firmas = new Map();
  for (const m of p.matchAll(/\b([A-Za-z_$][\w$]{2,})\(/g)) {
    let d = 1, j = m.index + m[0].length;
    while (j < p.length && d) { d += p[j] === "(" ? 1 : p[j] === ")" ? -1 : 0; j++; }
    const args = p.slice(m.index + m[0].length, j - 1);
    if (!firmas.has(m[1])) firmas.set(m[1], args);
    const f = /^\s*(->|→|=>|==?|devuelve|regresa|da)\s*/.exec(p.slice(j));
    const e = f ? literalFin(p, j + f[0].length) : -1;
    if (e > 0 && literalFin(args, 0) > 0) out.push([p.slice(m.index, j), p.slice(j + f[0].length, e).trim()]);
  }
  const unos = [...firmas].filter(([, a]) => a.trim() && !a.includes(",") && literalFin(a, 0) < 0).map(([n]) => n);   // formatoMoneda(n)
  if (unos.length === 1) {
    for (const m of p.matchAll(/(?:^|[:,;(]\s*)(['"`]|-?\d)/g)) {
      const i = m.index + m[0].length - m[1].length, a = literalFin(p, i);
      if (a < 0) continue;
      const f = /^\s*(->|→)\s*/.exec(p.slice(a)), e = f ? literalFin(p, a + f[0].length) : -1;
      if (e > 0) out.push([`${unos[0]}(${p.slice(i, a)})`, p.slice(a + f[0].length, e).trim()]);
    }
  }
  const vistos = new Set();
  return out.filter(([c, x]) => !vistos.has(c + "\0" + x) && vistos.add(c + "\0" + x));
}

function sondas(p) {   // llamadas SIN esperado: funciones de texto de un parametro con '' y espacios de mas
  const out = [];
  for (const m of p.matchAll(/\b([A-Za-z_$][\w$]{2,})\(([^()]*)\)/g))
    if (/^\s*(texto|nombre|cadena|frase|titulo|str|s|t)\s*$/i.test(m[2])) out.push(`${m[1]}('')`, `${m[1]}('  hola   mundo  ')`);
  return [...new Set(out)];
}

const reBloqueArnes = /```(?:javascript|js|jsx|node)[ \t]*\n([\s\S]*?)```/g;
function codigoArnes(texto) { return [...String(texto || "").matchAll(reBloqueArnes)].map(m => m[1]).join("\n\n").replace(/^\s*export\s+(default\s+)?/gm, ""); }

const nativoArnes = n => [globalThis, Object.prototype, Function.prototype, String.prototype, Array.prototype, Number.prototype, Math, JSON, Date.prototype, Promise.prototype, Object, Array, Number, String].some(o => n in o);
function faltanArnes(p, codigo) {
  return [...new Set([...p.matchAll(/(?<![.\w$])([A-Za-z_$][\w$]{2,})\(/g)].map(m => m[1]))].filter(n => !nativoArnes(n)).filter(n => !new RegExp(`(^|[^\\w$])${n.replace(/\$/g, "\\$")}([^\\w$]|$)`).test(codigo));
}

// pruebaArnes: lo que se pega despues del codigo; al final llama __fin(lista de fallas)
function pruebaArnes(p) {
  return `\n;(()=>{const __f=[];for(const [c,x] of ${JSON.stringify(anclas(p))}){let e;try{e=eval('('+x+')')}catch(_){continue}
try{const g=eval(c);if(JSON.stringify(g)!==JSON.stringify(e)&&!(Number.isNaN(g)&&Number.isNaN(e)))__f.push(c+' dio '+JSON.stringify(g)+' y el pedido dice '+x)}
catch(err){__f.push(c+' lanzó '+err.name+': '+String(err.message).slice(0,120))}}
for(const c of ${JSON.stringify(sondas(p))}){try{eval(c)}catch(err){if(/Cannot read properties of|is not a function|is not defined|is not iterable/.test(err.message))__f.push(c+' truena: '+err.name+': '+String(err.message).slice(0,120))}}
__fin(__f)})();`;
}

const reCargaArnes = /\b(SyntaxError|ReferenceError|TypeError)\b/;   // un ejemplo que lanza Error a proposito no cuenta
function mensajeArnes(fallas, errCarga, ciclo) {
  if (ciclo) return "se cicla: no termina en 2 s";
  if (errCarga) return reCargaArnes.test(errCarga) ? "al cargar el código: " + String(errCarga).slice(0, 200) : "";
  return (fallas || []).slice(0, 4).join("; ");
}

function previoArnes(texto, pedido) {
  const codigo = codigoArnes(texto), falta = codigo.trim() ? faltanArnes(pedido, codigo) : [];
  return { codigo, error: falta.length ? `no existe ${falta.join(", ")}: el pedido la llama así, usa ese nombre exacto` : "" };
}

function revisaArnes(texto, pedido) {
  const { codigo, error } = previoArnes(texto, pedido);
  if (!codigo.trim() || error) return Promise.resolve(error);
  const src = "const __fin=f=>postMessage(f);\n" + codigo + pruebaArnes(pedido);
  return new Promise(ok => {
    const f = document.createElement("iframe"), id = Math.random().toString(36).slice(2);
    f.setAttribute("sandbox", "allow-scripts"); f.style.display = "none";
    f.srcdoc = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval' blob:; worker-src blob:"><script>onmessage=e=>{const {src,id}=e.data;let w;
      const fin=(fallas,err,ciclo)=>{try{w&&w.terminate()}catch(_){}parent.postMessage({arnes:id,fallas,err,ciclo},"*")};
      try{w=new Worker(URL.createObjectURL(new Blob([src],{type:"text/javascript"})))}catch(x){fin(null,String(x));return}
      const t=setTimeout(()=>fin(null,"",true),2000);w.onmessage=m=>{clearTimeout(t);fin(m.data,"")};w.onerror=ev=>{ev.preventDefault();clearTimeout(t);fin(null,ev.message||"error")}}<\/script>`;
    const corte = setTimeout(() => fin(""), 8000);
    const fin = r => { clearTimeout(corte); removeEventListener("message", oye); f.remove(); ok(r); };
    const oye = e => { if (e.source === f.contentWindow && e.data && e.data.arnes === id) fin(mensajeArnes(e.data.fallas, e.data.err, e.data.ciclo)); };
    addEventListener("message", oye);
    f.onload = () => f.contentWindow.postMessage({ src, id }, "*");
    document.body.appendChild(f);
  });
}

if (typeof module !== "undefined") {
  module.exports = { literalFin, anclas, sondas, codigoArnes, faltanArnes, pruebaArnes, mensajeArnes, previoArnes };
  if (require.main === module) {
    const { texto, pedido } = JSON.parse(require("fs").readFileSync(0, "utf8")), { codigo, error } = previoArnes(texto, pedido);
    let r = error;
    if (codigo.trim() && !error) {
      let fallas = null, err = "", ciclo = false;
      try { require("vm").runInNewContext(codigo + pruebaArnes(pedido), { __fin: f => { fallas = f; } }, { timeout: 2000 }); }
      catch (e) { if (/timed out/.test(e.message)) ciclo = true; else err = `${e.name}: ${e.message}`; }
      r = mensajeArnes(fallas, err, ciclo);
    }
    console.log(JSON.stringify(r));
  }
}
