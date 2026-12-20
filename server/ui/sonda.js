
// nombres: las variables declaradas al nivel superior del codigo (let/const/var, tambien "let a = 1, b = 2"), sin funciones
function nombresSonda(code) {
  const out = new Set(), src = (code.match(/<script(?![^>]*src)[^>]*>([\s\S]*?)<\/script>/gi) || [code]).map(s => s.replace(/<\/?script[^>]*>/gi, "")).join("\n");
  for (const m of src.matchAll(/^(?:let|const|var)\s+([^;\n]+)/gm)) {
    let prof = 0, tramo = "";
    for (const ch of m[1] + ",") {
      if ("([{".includes(ch)) prof++; else if (")]}".includes(ch)) prof--;
      if (ch === "," && prof === 0) { const n = tramo.trim().match(/^([A-Za-z_$][\w$]*)/); if (n) out.add(n[1]); tramo = ""; } else tramo += ch;
    }
  }
  // sin el lienzo ni lo que cambia siempre sin decir nada (relojes, teclas apretadas)
  return [...out].filter(n => !/^(canvas|ctx|c|context|W|H|width|height)$/.test(n) && !/^(last|prev|then)?(ts|time|t|now|stamp|frames?|ticks?|dt|delta)?$/i.test(n) && !/keys|teclas|pressed|input/i.test(n)).slice(0, 40);
}

const SONDA = (nombres, etiqueta = "▶ Demostración: así se juega · toca una tecla para jugar") => `<script>(()=>{const N=${JSON.stringify(nombres)};
const res=(v,p)=>{if(v===null||v===undefined)return v;const t=typeof v;if(t==="number")return Math.round(v*100)/100;if(t==="string")return v.slice(0,40);if(t==="boolean")return v;
if(t==="function"||v instanceof HTMLElement||(typeof CanvasRenderingContext2D!=="undefined"&&v instanceof CanvasRenderingContext2D))return undefined;
if(Array.isArray(v))return p>1?"["+v.length+"]":{n:v.length,primero:v.length?res(v[0],p+1):undefined};
if(t==="object"){if(p>1)return "{…}";const o={};for(const k of Object.keys(v).slice(0,8)){const x=res(v[k],p+1);if(x!==undefined)o[k]=x}return o}};
const lee=()=>{const o={};for(const n of N){try{const x=res((0,eval)(n),0);if(x!==undefined)o[n]=x}catch(e){}}return o};
const lienzo=()=>{const c=[...document.querySelectorAll("canvas")].sort((a,b)=>b.width*b.height-a.width*a.height)[0];if(!c)return null;try{const d=c.getContext("2d").getImageData(0,0,c.width,c.height).data;let h=0,p=0;for(let i=0;i<d.length;i+=4*13){h=(h*31+d[i]+d[i+1]*3+d[i+2]*7)|0;if(d[i+3])p++}return{h,p:Math.round(100*p/(d.length/(4*13)))}}catch(e){return null}};
const tecla=(k,on)=>{const o={key:k,code:k===" "?"Space":k,bubbles:true};(document.activeElement||document.body).dispatchEvent(new KeyboardEvent(on?"keydown":"keyup",o))};
const espera=ms=>new Promise(r=>setTimeout(r,ms));
const cuadro=async()=>window.__cuadro?window.__cuadro():[];   // GRABA (en el head) lleva el registro desde que carga
addEventListener("load",async()=>{const f=[];await espera(300);f.push({t:0.3,v:lee(),l:lienzo()});await espera(1200);f.push({t:1.5,v:lee(),l:lienzo()});
let dibujo=null;try{const g=await cuadro(),L=[...document.querySelectorAll("canvas")].sort((a,b)=>b.width*b.height-a.width*a.height)[0];if(L&&g.length){const vistos=new Set();dibujo={w:L.width,h:L.height,o:g.filter(o=>o.L===L).map(({L,...o})=>o).filter(o=>{const k=JSON.stringify(o);if(vistos.has(k))return false;vistos.add(k);return true}).slice(0,50)}}}catch(e){}
let demo=null;try{const d=(0,eval)("DEMO");if(Array.isArray(d)&&d.length)demo=d.slice(0,8).filter(x=>x&&typeof x==="object")}catch(e){}
let tuyo=false;const toma=e=>{if(e.isTrusted)tuyo=true};for(const t of ["keydown","pointerdown","touchstart"])addEventListener(t,toma,true);
let et=null;if(demo){et=document.createElement("div");et.textContent=${JSON.stringify(etiqueta)};et.style.cssText="position:fixed;top:6px;left:50%;transform:translateX(-50%);background:#000c;color:#fff;font:bold 13px sans-serif;padding:4px 10px;border-radius:6px;z-index:99999;pointer-events:none";document.body.appendChild(et)}
const teclas={},pasos=[];
if(demo){for(const p of demo){if(tuyo)break;const a=lee(),k=String(p.tecla||p.key||""),ms=Math.min(3000,Math.max(100,+p.ms||400));
if(k==="clic"||k==="click"){const c=document.querySelector("canvas")||document.body,r=c.getBoundingClientRect();for(const t of ["mousedown","mouseup","click","pointerdown","pointerup"])c.dispatchEvent(new MouseEvent(t,{bubbles:true,clientX:r.left+r.width*(p.x??0.5),clientY:r.top+r.height*(p.y??0.5)}));await espera(ms)}
else if(k){tecla(k,1);await espera(ms);tecla(k,0)}else await espera(ms);await espera(50);pasos.push({tecla:k,ms,espera:String(p.espera||p.expect||"").slice(0,120),antes:a,despues:lee()})}}
else for(const k of ["ArrowRight","ArrowLeft","ArrowUp","ArrowDown"," "]){const a=lee();tecla(k,1);await espera(250);tecla(k,0);await espera(50);teclas[k]={antes:a,despues:lee()}}
if(et)et.remove();
const c=document.querySelector("canvas");let clic=null;if(c&&!demo){const a=lee(),r=c.getBoundingClientRect();for(const t of ["mousedown","mouseup","click","pointerdown","pointerup"])c.dispatchEvent(new MouseEvent(t,{bubbles:true,clientX:r.left+r.width/2,clientY:r.top+r.height/2}));await espera(250);clic={antes:a,despues:lee()}}
let toques=[];if(!tuyo)try{const L=[...document.querySelectorAll("canvas")].sort((a,b)=>b.width*b.height-a.width*a.height)[0];if(L)for(let k=0;k<3&&!tuyo;k++){const g=(await cuadro()).filter(o=>o.s&&o.L===L);if(!g.length)break;const o=g[k%g.length],r=L.getBoundingClientRect(),a=lee(),x=r.left+(o.b[0]+o.b[2])/2*r.width/L.width,y=r.top+(o.b[1]+o.b[3])/2*r.height/L.height;
for(const t of ["mousedown","mouseup","click","pointerdown","pointerup"])L.dispatchEvent(new MouseEvent(t,{bubbles:true,clientX:x,clientY:y}));await espera(200);toques.push({s:o.s,antes:a,despues:lee()})}}catch(e){}   // 24 nov 2026 (whack-a-mole real: los topos no se podian golpear): clic sobre lo que se ve
let tres=null;try{tres=window.__cajas3d?window.__cajas3d():null}catch(e){}
parent.postMessage({sim:1,sonda:{fotos:f,teclas,clic,pasos,toques,tuyo,dibujo,tres}},"*")})})();<\/script>`;

const GRABA = `<script>(()=>{const P=CanvasRenderingContext2D.prototype,oDI=P.drawImage,oFR=P.fillRect,oRAF=window.requestAnimationFrame;let fr=0;const graba=[];
const oNow=performance.now.bind(performance);let off=0,ult=0;performance.now=()=>oNow()-off;   // al volver de segundo plano el juego no ve el salto de tiempo (avanza un cuadro, no minutos)
window.requestAnimationFrame=f=>oRAF(()=>{const r=oNow();if(ult&&r-ult>250)off+=r-ult-16.7;ult=Math.max(ult,r);fr++;f(r-off)});   // el hueco se mide con el reloj real (la marca de rAF no siempre salta)
const pon=o=>{o.fr=fr;o.t=performance.now();let i=0;while(i<graba.length&&graba[i].fr<fr-2)i++;if(i)graba.splice(0,i);if(graba.length>=5000)graba.splice(0,2500);graba.push(o)};   // los ultimos 3 cuadros   // se graba desde que carga y se toma el ultimo cuadro completo: las escenas estaticas se pintan una sola vez y antes no se veian
const caja=(x,a,b,w,h)=>{const m=x.getTransform(),q=[[a,b],[a+w,b],[a,b+h],[a+w,b+h]].map(([u,v])=>[m.a*u+m.c*v+m.e,m.b*u+m.d*v+m.f]),xs=q.map(p=>p[0]),ys=q.map(p=>p[1]);return [Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)].map(Math.round)};
P.drawImage=function(im,...r){if(im&&im._n&&r.length>=2){const k=im._caja,[x,y,W,H]=r.length===2?[r[0],r[1],im.width,im.height]:r.length===4?r:r.slice(4);let b=caja(this,x,y,W,H);
if(k&&r.length<=4){const e=Math.min(Math.abs(W)/k[2],Math.abs(H)/k[3]),w=k[2]*e,h=k[3]*e;b=caja(this,x+(W-w)/2,y+H-h,w,h)}pon({s:im._n,b,L:this.canvas})}return oDI.call(this,im,...r)};
P.fillRect=function(x,y,w,h){const a=Math.abs(w*h),A=this.canvas.width*this.canvas.height;if(a>=0.01*A)pon({f:String(this.fillStyle).slice(0,20),b:caja(this,x,y,w,h),L:this.canvas,...(a>=0.9*A?{ini:1}:{})});return oFR.call(this,x,y,w,h)};
const oCR=P.clearRect;P.clearRect=function(x,y,w,h){if(Math.abs(w*h)>=0.9*this.canvas.width*this.canvas.height)pon({ini:1,L:this.canvas});return oCR.call(this,x,y,w,h)};
const cuadro=async()=>{const L=[...document.querySelectorAll("canvas")].sort((a,b)=>b.width*b.height-a.width*a.height)[0],g=graba.filter(o=>o.L===L);if(!g.length)return [];
const u=Math.max(...g.map(o=>o.fr)),c=u>0?g.filter(o=>o.fr===u-1):[];let r=c.length?c:g.filter(o=>o.fr===u);
if(!c.length){const ini=r.map((o,i)=>o.ini?i:-1).filter(i=>i>=0);if(ini.length>1)r=r.slice(ini[ini.length-2],ini[ini.length-1]);else if(ini.length)r=r.slice(ini[0])}   // sin requestAnimationFrame: de un borrado del lienzo al siguiente; estatica: todo
return r.filter(o=>!o.ini||o.f).map(({fr,t,ini,...o})=>o)};
window.__cuadro=cuadro})()<\/script>`;
// textoSonda: lo que vio la sonda, en texto corto para Bonsai (solo lo que cambia, salvo la primera foto)
function textoSonda(s) {
  if (!s || !s.fotos || !s.fotos.length) return "";
  const j = v => JSON.stringify(v), dif = (a, b) => Object.keys({ ...a, ...b }).filter(k => j(a[k]) !== j(b[k])).map(k => `${k}: ${j(a[k])} -> ${j(b[k])}`);
  const [f0, f1] = s.fotos, L = [`A los ${f0.t} s: ${Object.entries(f0.v).map(([k, v]) => `${k}=${j(v)}`).join(", ").slice(0, 900)}`];
  const d = f1 ? dif(f0.v, f1.v) : [];
  if (f1) L.push(`A los ${f1.t} s, sin que nadie tocara nada: ${d.length ? d.join("; ").slice(0, 600) : "ninguna variable cambio"}`);
  if (f0.l && f1 && f1.l) L.push(`Lienzo: ${f0.l.h !== f1.l.h ? "se anima" : d.length ? "la imagen no cambio entre 0.3 s y 1.5 s (aunque las variables si)" : "NO cambia entre 0.3 s y 1.5 s (congelado)"}; ${f1.l.p} % pintado`);
  (s.pasos || []).forEach((p, i) => { const c = dif(p.antes, p.despues); L.push(`Demostracion paso ${i + 1} (${p.tecla === " " ? "espacio" : p.tecla || "esperar"} ${p.ms} ms)${p.espera ? `: se esperaba «${p.espera}»` : ""}; paso: ${c.length ? c.join("; ").slice(0, 300) : "no cambio nada"}`); });
  if (s.tuyo) L.push("(el usuario tomo el control antes de terminar la demostracion)");
  for (const [k, x] of Object.entries(s.teclas || {})) { const c = dif(x.antes, x.despues); L.push(`Tecla ${k === " " ? "espacio" : k} (250 ms): ${c.length ? c.join("; ").slice(0, 300) : "no cambio nada"}`); }
  if (s.clic) { const c = dif(s.clic.antes, s.clic.despues); L.push(`Clic en el centro: ${c.length ? c.join("; ").slice(0, 300) : "no cambio nada"}`); }
  for (const x of s.toques || []) { const c = dif(x.antes, x.despues); L.push(`Clic encima de sprite("${x.s}"): ${c.length ? c.join("; ").slice(0, 300) : "no cambio nada"}`); }
  return L.join("\n");
}
function textoDibujo(s) {
  const d = s && s.dibujo; if (!d || !d.o || !d.o.length) return "";
  const L = d.o.map(o => o.s ? `sprite("${o.s}"): x ${o.b[0]}–${o.b[2]}, y ${o.b[1]}–${o.b[3]} (lo visible del dibujo; alto ${o.b[3] - o.b[1]} px = ${Math.round(100 * (o.b[3] - o.b[1]) / d.h)} % del lienzo)` : `fillRect ${o.f}: x ${o.b[0]}–${o.b[2]}, y ${o.b[1]}–${o.b[3]}`);
  const piso = d.o.filter(o => o.f && o.b[2] - o.b[0] >= 0.5 * d.w && o.b[3] >= d.h - 2 && o.b[1] > 0 && o.b[1] < d.h - 2).map(o => o.b[1]);   // franja de piso hasta abajo
  return `Lo que se dibuja en un cuadro, en el orden en que se pinta (lienzo ${d.w}×${d.h}; y crece hacia abajo; fuera de 0–${d.h} no se ve` +
    (piso.length ? `; el piso empieza en y=${Math.min(...piso)}` : "") + `):\n` + L.join("\n");
}
const SUELO = /tree|house|barn|castle|building|home|cottage|hut|tower|church|cow|chicken|hen|pig|horse|sheep|goat|dog|cat|fox|deer|rabbit|bear|knight|farmer|villager|child|kid|boy|girl|man|woman|person|dinosaur|cactus|rock|stone|bush|flower|fence|bench|palm|crab|well|tent|plumber|hero|player|enemy|slime|mushroom|turtle|monster|robot|zombie|ninja|warrior|princess|king|queen|wizard|soldier|pirate|goblin|frog/i;
function acomodoMal(s, usaSprites = false, vista = "") {
  if (vista === "arcade") return "";
  const d = s && s.dibujo; if (!d || !d.o) return "";
  const W = d.w, H = d.h, sp = d.o.filter(o => o.s && o.b[2] > 0 && o.b[0] < W && o.b[3] > 0 && o.b[1] < H);
  const suelos = d.o.filter(o => o.f && o.b[2] - o.b[0] >= 0.5 * W && o.b[3] >= H - 2 && o.b[1] > 0 && o.b[1] < H - 2).map(o => o.b[1]);
  const piso = suelos.length ? Math.min(...suelos) : null;
  const apoyos = d.o.filter(o => (o.f && o.b[2] - o.b[0] >= 0.05 * W && o.b[1] > 0 && o.b[1] < H - 2) || o.s);   // plataformas y otros sprites
  const arriba = vista === "arriba" || piso === null;
  const tol = Math.max(14, 0.05 * H), flotan = arriba ? [] : sp.filter(o => SUELO.test(o.s) && !(piso !== null && o.b[3] >= piso - tol) && !apoyos.some(a => a !== o && a.b[1] !== o.b[1] && Math.abs(o.b[3] - a.b[1]) <= tol && Math.min(o.b[2], a.b[2]) - Math.max(o.b[0], a.b[0]) > 0.3 * (o.b[2] - o.b[0])));   // apoyado = justo encima de algo   // cortado abajo no es flotar
  const solapa = (a, b) => { const w = Math.min(a[2], b[2]) - Math.max(a[0], b[0]), h = Math.min(a[3], b[3]) - Math.max(a[1], b[1]);
    return w > 0 && h > 0 ? w * h / Math.max(1, Math.min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))) : 0; };
  let pares = 0; for (let i = 0; i < sp.length; i++) for (let j = i + 1; j < sp.length; j++) if (sp[i].s === sp[j].s && solapa(sp[i].b, sp[j].b) > 0.5) pares++;
  const m = [];
  const fuera = d.o.filter(o => o.s && !sp.includes(o));
  if (usaSprites && !sp.length && fuera.length) { const o = fuera[0]; return `lo principal se salio de la pantalla: ${[...new Set(fuera.map(o => o.s))].slice(0, 4).join(", ")} se dibuja en x=${Math.round(o.b[0])}, y=${Math.round(o.b[1])}, fuera del lienzo de ${W}x${H}. Que siempre se vea: limita su posicion al area visible, o haz que la escala o la vista lo sigan (por ejemplo ajusta los pixeles por metro a la altura que alcanza)`; }
  if (usaSprites && !sp.length && d.o.length <= 4) return "no se ve ningun sprite: el lienzo solo tiene el fondo. Desde el primer cuadro dibuja con sprite() lo que la escena trata (personaje, plantas, animales, objetos), ya puesto, no hasta que el usuario haga algo";
  if (flotan.length >= 2) m.push(`flotan en el aire cosas que van en el suelo: ${[...new Set(flotan.map(o => o.s))].join(", ")} (su base no toca el piso${piso !== null ? `, que empieza en y=${piso}` : ""} ni una plataforma)`);
  if (pares >= 2) m.push(`hay ${pares} pares de sprites iguales encimados uno sobre otro`);
  if (sp.length > (arriba ? 45 : 22)) m.push(`hay ${sp.length} sprites en pantalla: demasiados, deja ${arriba ? 35 : 15} o menos`);
  const area = sp.reduce((a, o) => a + (o.b[2] - o.b[0]) * (o.b[3] - o.b[1]), 0) / (W * H);
  if (vista === "arriba" && sp.length && sp.length <= 4 && area < 0.04) m.push(`la escena se ve vacia: solo ${sp.length} sprite(s) (${[...new Set(sp.map(o => o.s))].join(", ")}) ocupan el ${(100 * area).toFixed(1)} % del lienzo. Desde el primer cuadro pon lo que la escena trata (cultivos en hileras, arboles, cercas, casa, animales: 15 a 35 sprites) y dibuja el personaje de ${Math.round(0.08 * H)} a ${Math.round(0.12 * H)} px`);
  const chico = Math.max(24, 0.05 * H), grandes = sp.filter(o => SUELO.test(o.s)), chicos = grandes.filter(o => o.b[3] - o.b[1] < chico);   // monedas, frutas y huevos si van chicos
  const hm = chicos.map(o => o.b[3] - o.b[1]).sort((a, b) => a - b)[chicos.length >> 1] || 1;
  if ((chicos.length >= 2 || arriba && chicos.length) && chicos.length >= 0.5 * grandes.length) m.push(`se ven diminutos: ${chicos.length} de ${grandes.length} personajes, animales, arboles o casas miden menos de ${Math.round(chico)} px de alto (la mitad mide ${hm} px o menos: multiplica el ancho y el alto con que los dibujas por ${Math.max(2, Math.round(0.13 * H / hm))}; personajes y animales deben medir de ${Math.round(0.10 * H)} a ${Math.round(0.16 * H)} px, arboles y casas de ${Math.round(0.25 * H)} a ${Math.round(0.45 * H)} px)`);
  let tapan = 0; for (let i = 0; i < sp.length; i++) for (let j = i + 1; j < sp.length; j++) { const x = solapa(sp[i].b, sp[j].b); if (sp[i].s === sp[j].s && x > 0.25 && x <= 0.5) tapan++; }
  if (tapan >= 2 && vista !== "isometrica") m.push(`hay ${tapan} pares de sprites iguales amontonados que se tapan en parte: separalos`);
  const cortados = sp.filter(o => SUELO.test(o.s) && o.b[3] > H + 8 && (o.b[3] - o.b[1]) < 0.6 * H);
  if (cortados.length >= 2) m.push(`quedan cortados por el borde de abajo del lienzo (bajalos menos o reduce su tamano): ${[...new Set(cortados.map(o => o.s))].join(", ")}`);
  return m.join("; ");
}
function noResponde(s, vista = "") {
  if (s && s.tres || /^(diagrama|orbital)$/.test(vista)) return "";
  const fl = v => { const o = {}; for (const [k, x] of Object.entries(v || {})) if (x && typeof x === "object") for (const [kk, y] of Object.entries(x)) o[k + "." + kk] = JSON.stringify(y); else o[k] = JSON.stringify(x); return o; };
  const cambia = (a, b) => { const A = fl(a), B = fl(b); return Object.keys({ ...A, ...B }).filter(k => A[k] !== B[k]); };
  const [f0, f1] = (s && s.fotos) || []; if (!f1 || !Object.keys(f0.v || {}).length || s.tuyo) return "";
  const solas = new Set(cambia(f0.v, f1.v)), ins = [...Object.values(s.teclas || {}), ...(s.pasos || []), ...(s.clic ? [s.clic] : []), ...(s.toques || [])];
  if (!ins.length || ins.some(x => cambia(x.antes, x.despues).some(k => !solas.has(k)))) return "";
  const tq = [...new Set((s.toques || []).map(x => x.s))], qu = [Object.keys(s.teclas || {}).length || (s.pasos || []).length ? "las teclas" : "", s.clic ? "un clic en el centro" : "",
    tq.length ? `un clic encima de ${tq.map(n => `sprite("${n}")`).join(", ")} (lo que se veia)` : ""].filter(Boolean);
  return `al jugar no responde: probe ${qu.join(", ")} y no cambio nada del juego (ni puntos ni estado), solo lo que cambia solo con el tiempo. ` +
    "Revisa que los controles y los clics lleguen a la logica (coordenadas del clic contra la posicion real de lo que se dibuja, con tolerancia, no igualdad exacta)";
}
const VUELA = /bird|plane|jet|helicopter|drone|cloud|balloon|ufo|spaceship|rocket|satellite|planet|moon|sun|star|kite|butterfly|bee|bat|eagle|parrot|lamp|light|sign|flag|banner|chandelier|fan|shelf|window|painting|frame|clock|wall|torch|sconce|lantern|stalactite|tapestry|chain|mirror|curtain|poster|plaque|picture|\bart\b/i;
const SUELO3 = /terrain|ground|floor|road|street|path|grass|tile|water|lake|river|pond|carpet|rug|track|platform|bridge/i;
function acomodo3d(s) {
  const c = (s && s.tres) || []; if (!c.length) return "";
  const m = [], pares = [], cruza = (a, b) => { const w = Math.min(a[3], b[3]) - Math.max(a[0], b[0]), d = Math.min(a[5], b[5]) - Math.max(a[2], b[2]), h = Math.min(a[4], b[4]) - Math.max(a[1], b[1]);
    if (w <= 0 || d <= 0 || h <= 0.2 * Math.min(a[4] - a[1], b[4] - b[1])) return 0; return w * d / Math.max(1e-6, Math.min((a[3] - a[0]) * (a[5] - a[2]), (b[3] - b[0]) * (b[5] - b[2]))); };
  const o = c.filter(x => !SUELO3.test(x.id));
  // una planta sobre una roca, isla o maceta es como se arma una isla (vistas2: el barco entre islas, palmeras en rocas de arrecife)
  const PLANTA = /tree|palm|bush|plant|flower|grass|fern|cactus|mushroom|arbol|árbol|arbusto|planta|flor|palmera|pino|hongo/i, BASE3 = /rock|island|hill|mound|cliff|mountain|pot|planter|stone|roca|piedra|maceta|isla/i;
  const planta = (a, b) => PLANTA.test(a.id) && (BASE3.test(b.id) || PLANTA.test(b.id)) || PLANTA.test(b.id) && BASE3.test(a.id);   // y las copas de un bosque
  const area = x => (x.b[3] - x.b[0]) * (x.b[5] - x.b[2]), dentro = (a, b) => Math.max(area(a), area(b)) > 6 * Math.max(1e-6, Math.min(area(a), area(b)));
  for (let i = 0; i < o.length; i++) for (let j = i + 1; j < o.length; j++) if (!planta(o[i], o[j]) && !VUELA.test(o[i].id) && !VUELA.test(o[j].id) && !dentro(o[i], o[j]) && cruza(o[i].b, o[j].b) > 0.4) pares.push(`${o[i].id} y ${o[j].id} (x ${o[i].b[0]}–${o[i].b[3]}, z ${o[i].b[2]}–${o[i].b[5]})`);
  if (pares.length >= 2) m.push(`hay ${pares.length} pares de modelos encimados o metidos uno en otro: ${pares.slice(0, 4).join("; ")}`);
  const apoya = x => c.some(y => y !== x && y.b[0] < x.b[3] && y.b[3] > x.b[0] && y.b[2] < x.b[5] && y.b[5] > x.b[2] && y.b[4] >= x.b[1] - 0.3 && y.b[1] < x.b[1]);   // sobre otro (palmera en roca, caja en mesa)
  const flotan = o.filter(x => x.b[1] > 0.5 && !VUELA.test(x.id) && !apoya(x)), hundidos = o.filter(x => x.b[4] < 0.05);
  if (flotan.length >= 2) m.push(`flotan en el aire: ${[...new Set(flotan.map(x => x.id))].slice(0, 6).join(", ")} (su base esta arriba de y=0)`);
  if (hundidos.length) m.push(`quedan bajo el suelo: ${[...new Set(hundidos.map(x => x.id))].slice(0, 6).join(", ")}`);
  if (!c.some(x => x.ve)) m.push("la camara no ve ningun modelo: apunta la camara a la escena");
  const vis = o.filter(x => x.ve && typeof x.h === "number"), mayor = vis.reduce((a, x) => x.h > (a ? a.h : -1) ? x : a, null);
  if (mayor && mayor.h < 0.095) m.push(`todo se ve diminuto, como un punto a lo lejos: lo mas grande en pantalla (${mayor.id}) ocupa el ${Math.round(mayor.h * 100)} % del alto. Acerca la camara a lo principal del pedido para que ocupe de un cuarto a la mitad del alto`);
  return m.join("; ");
}
function textoCajas3d(s) {
  const c = (s && s.tres) || []; if (!c.length) return "";
  return "Donde queda cada modelo en metros (x, y altura, z; y=0 es el suelo):\n" + c.slice(0, 40).map(x => `modelo("${x.id}"): x ${x.b[0]}–${x.b[3]}, y ${x.b[1]}–${x.b[4]}, z ${x.b[2]}–${x.b[5]}${x.ve ? "" : " (fuera de camara)"}`).join("\n");
}
// terminaSolo: el juego llega a game over o a 0 vidas sin que nadie lo toque (en la foto de 0.3 s o 1.5 s)
function terminaSolo(s) {
  for (const f of (s && s.fotos) || []) for (const [k, v] of Object.entries(f.v || {})) {
    const vals = v && typeof v === "object" && !("n" in v) ? Object.entries(v) : [[k, v]];
    for (const [kk, x] of vals) {
      if (typeof x === "string" && /^(game ?over|gameover|lost|lose|dead|perdi(o|ste)?|muert[oa]|fin)$/i.test(x.trim())) return true;
      if (typeof x === "number" && x <= 0 && /^(lives|vidas?|life|hp|salud|health)$/i.test(kk)) return true;
      if (x === false && /^(alive|is_?alive|vivo|viva)$/i.test(kk) || x === true && /^(dead|is_?dead|muert[oa]|game_?over|is_?game_?over)$/i.test(kk)) return true;
    }
  }
  return false;
}
if (typeof module !== "undefined") module.exports = { nombresSonda, SONDA, GRABA, textoSonda, textoDibujo, terminaSolo, acomodoMal, noResponde, acomodo3d, textoCajas3d };
