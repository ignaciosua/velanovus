// Agente en carpetas: cada sesión trabaja en una sola carpeta (agente.html?carpeta=…), elegida o abierta al entrar.
// Conversa, aprueba o rechaza cada cambio y deshace.
// Todo lo que viene de los archivos se muestra como texto (textContent), nunca como HTML.
"use strict";
const LANG = localStorage.idioma || (/^es\b/i.test((navigator.languages || [navigator.language])[0] || "") ? "es" : "en");
const EN = {
  "Agente": "Agent", "Carpeta": "Folder", "Modo": "Mode", "Nueva conversación": "New conversation", "← Chat": "← Chat", "Enviar": "Send", "Detener": "Stop",
  "Pídele algo sobre esta carpeta…": "Ask something about this folder…",
  "planear": "plan", "preguntar": "ask", "editar": "edit", "auto": "autonomous", "autónomo": "autonomous",
  "pendiente": "will ask at the end", "Deshacer todo": "Undo everything", "Permitir siempre las descargas de repositorios conocidos": "Always allow downloads from known package repositories",
  "Comprobado": "Checked", "Terminado, sin poder comprobarlo del todo": "Finished, but not fully checked", "Falta:": "Missing:", "Lo revisé y le falta algo; sigo:": "I checked it and something is missing; continuing:",
  "Cambio de estrategia.": "Changing strategy.",
  "Hoja de ruta": "Roadmap", "Cambió porque:": "Changed because:", "Da por cierto:": "Assumes:", "con la habilidad": "with the skill", "terminado": "done", "ahora": "now",
  "La tarjeta de video se quedó sin memoria. Cierra otros programas que la usen y vuelve a intentarlo; si sigue igual, baja «context» en la configuración.": "The graphics card ran out of memory. Close other programs that use it and try again; if it still happens, lower `context` in the configuration.", "Sigo una guía:": "Following a guide:", "algo falló": "something failed", "volvió a fallar igual después de un cambio": "it failed the same way after a change", "ya cambiaste varios archivos": "several files changed", "sirve para este pedido": "it fits this request", "Me detuve antes de terminar.": "I stopped before finishing.", "Sigue trabajando aunque cierres esta página.": "It keeps working even if you close this page.",
  "¿Cuánto decide solo en esta carpeta?": "How much does it decide on its own in this folder?", "Autónomo (recomendado)": "Autonomous (recommended)", "Me consulta los cambios": "Asks me about changes", "Solo propone": "Only proposes",
  "Trabaja hasta terminar y lo comprueba. Pregunta solo lo que no se pueda deshacer o salga a internet.": "Works until it is done and checks the result. Asks only about what cannot be undone or goes to the internet.",
  "Trabaja hasta terminar: cambia archivos y revisa el resultado. En Windows no corre comandos.": "Works until it is done: changes files and reviews the result. It does not run commands on Windows.",
  "Pide permiso antes de cada cambio y comando.": "Asks permission before each change and command.", "Lee y propone; no cambia nada.": "Reads and proposes; changes nothing.", "Sus cambios se pueden deshacer, y el modo se cambia cuando quieras.": "Its changes can be undone, and you can switch modes at any time.",
  "Listo, lo haré": "Done, I will do it", "y te aviso al terminar.": "and let you know when it is finished.",
  "trabajando": "working", "Lo aprendido": "What it learned", "Todavía no ha aprendido nada en esta carpeta.": "It has not learned anything in this folder yet.", "Olvidar": "Forget", "Cerrar": "Close",
  "Solo en esta computadora. Lo usa como pista en esta carpeta.": "Only on this computer. Used as a hint in this folder.", "Comprobado con": "Checked with",
  "Planear: lee y propone, no cambia nada": "Plan: reads and proposes, changes nothing",
  "Preguntar: pide permiso antes de cada cambio y comando": "Ask: asks before each change and command",
  "Editar: cambia archivos solo; pregunta los comandos": "Edit: changes files on its own; asks before commands",
  "Autónomo: trabaja solo hasta terminar y comprueba; pregunta lo que no se pueda deshacer o salga a internet": "Autonomous: works on its own until done and checks; asks about what cannot be undone or goes to the internet",
  "Cambiar carpeta": "Change folder", "¿En qué carpeta trabajo en esta sesión?": "Which folder should I work in this session?",
  "Solo veré y cambiaré lo que hay dentro de la carpeta que elijas.": "I will only see and change what is inside the folder you pick.",
  "Abrir carpeta…": "Open folder…", "Quitar": "Remove", "Usar esta carpeta": "Use this folder", "Subir": "Up", "Cancelar": "Cancel",
  "Ir": "Go", "No hay subcarpetas.": "No subfolders.", "Quitar el permiso de esta carpeta? Sus archivos no se tocan.": "Remove the permission for this folder? Its files are not touched.",
  "Aplicar": "Apply", "Rechazar": "Reject", "Permitir siempre este comando aquí": "Always allow this command here", "Deshacer": "Undo", "Rehacer": "Redo",
  "hecho": "done", "pregunta": "waiting for you", "rechazado": "rejected", "negado": "not allowed", "error": "error", "trabajando…": "working…",
  "Deshecho: la carpeta quedó como antes de este paso.": "Undone: the folder is back to how it was before this step.",
  "Rehecho.": "Redone.", "Detenido.": "Stopped.", "Sin git, el agente solo puede leer:": "Without git, the agent can only read:",
  "Sin bubblewrap, el agente no ejecuta comandos:": "Without bubblewrap, the agent does not run commands:",
  "Conectado a Velanovus Web: el agente de carpetas solo funciona en modo privado, porque tus archivos no se mandan a velanovus.com. Para volver a privado:": "Connected to Velanovus Web: the folder agent only works in private mode, because your files are not sent to velanovus.com. To go back to private:",
  "Resumí lo anterior de esta conversación para no llenar la memoria del modelo.": "I summarized the earlier part of this conversation so the model's memory does not fill up.",
  "Uso las instrucciones de AGENTS.md de esta carpeta.": "Using the instructions in this folder's AGENTS.md.",
  "Conversaciones recientes en esta carpeta:": "Recent conversations in this folder:",
  "Tema: automático (como el sistema)": "Theme: automatic (system)", "Tema claro": "Light theme", "Tema oscuro": "Dark theme", "Cambiar tema": "Change theme",
};
const T = s => LANG === "es" ? s : (EN[s] || s);
const $ = s => document.querySelector(s);
const el = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };
document.documentElement.lang = LANG;
// Tema: automático (sigue al sistema, también si cambia), claro u oscuro; la elección se comparte con el chat.
const TEMAS = { auto: ["🌗", "Tema: automático (como el sistema)"], claro: ["☀️", "Tema claro"], oscuro: ["🌙", "Tema oscuro"] };
function ponTema(t) {
  if (!TEMAS[t]) t = "auto";
  if (t === "auto") { delete document.documentElement.dataset.tema; localStorage.removeItem("tema"); } else { document.documentElement.dataset.tema = t; localStorage.tema = t; }
  const b = $("#tema"); b.textContent = TEMAS[t][0]; b.title = T(TEMAS[t][1]) + " · " + T("Cambiar tema"); b.setAttribute("aria-label", b.title);
}
ponTema(localStorage.tema);
$("#tema").onclick = () => ponTema({ auto: "claro", claro: "oscuro", oscuro: "auto" }[localStorage.tema || "auto"]);
document.querySelectorAll("[data-t]").forEach(e => e.textContent = T(e.dataset.t));
document.querySelectorAll("[data-tp]").forEach(e => e.placeholder = T(e.dataset.tp));

const AYUDA = { planear: "Planear: lee y propone, no cambia nada", preguntar: "Preguntar: pide permiso antes de cada cambio y comando",
  editar: "Editar: cambia archivos solo; pregunta los comandos", auto: "Autónomo: trabaja solo hasta terminar y comprueba; pregunta lo que no se pueda deshacer o salga a internet" };
const ICONO = { listar: "📂", leer: "📄", buscar: "🔎", explorar: "🔭", escribir: "✏️", editar: "✏️", mover: "↪️", borrar: "🗑️", ejecutar: "▶️", recordar: "🧠", habilidad: "📘", plan: "🗒️", experto: "🧩", avanza: "🗺️", pagina: "🌐" };
let info = null, hist = [], corriendo = null, carpeta = "", sesion = new URLSearchParams(location.search).get("sesion") || "";
const corto = r => r.replace(/^(\/home\/[^/]+|[A-Z]:\\Users\\[^\\]+)/, "~");
const marcaSesion = () => { const u = new URL(location); sesion ? u.searchParams.set("sesion", sesion) : u.searchParams.delete("sesion"); history.replaceState(null, "", u); };

async function post(url, cuerpo, señal) {
  return fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo), signal: señal, credentials: "same-origin" });
}

function abajo() { const m = $("#conv"); m.scrollTop = m.scrollHeight; }

function pinta(e) { $("#conv").append(e); abajo(); return e; }

function conCodigo(t) {   // el texto del modelo con **negritas** y `código`; todo sigue siendo textContent, nunca HTML
  const pon = (padre, txt) => txt.split(/(\*\*[^*\n]+\*\*|`[^`\n]+`)/).forEach((x, i) => {
    if (i % 2 === 0) padre.append(x);
    else if (x[0] === "`") padre.append(el("code", "", x.slice(1, -1)));
    else { const b = el("strong"); pon(b, x.slice(2, -2).trim()); padre.append(b); }
  });
  const d = el("div", "bot"); pon(d, t); return d;
}

function diffPre(d) {   // + en verde, - en rojo, como texto
  const pre = el("pre");
  for (const l of d.split("\n")) pre.append(el("span", l.startsWith("+") ? "mas" : l.startsWith("-") ? "menos" : "", l + "\n"));
  return pre;
}

function que(p) {
  const a = p.args || {};
  if (p.herramienta === "ejecutar") return "$ " + (a.comando || "") + (a.red ? "  (internet)" : "");
  if (p.herramienta === "mover") return `${a.de || ""} → ${a.a || ""}`;
  if (p.herramienta === "buscar") return `/${a.patron || ""}/ ${a.ruta || ""}`;
  if (p.herramienta === "explorar") return (a.ruta ? a.ruta + ": " : "") + (a.pregunta || "");
  if (p.herramienta === "leer" && (a.desde || a.hasta)) return `${a.ruta || ""}:${a.desde || 1}-${a.hasta || ""}`;
  return a.ruta || a.nota || a.nombre || a.pedido || (p.herramienta === "plan" ? "" : ".");
}

const pasos = {};   // id -> caja del paso, para actualizarla cuando cambia de estado
function paso(p) {
  let caja = pasos[p.id];
  if (!caja) {
    caja = pasos[p.id] = pinta(el("details", "paso"));
    const s = el("summary"); s.append(el("span", "", ICONO[p.herramienta] || "•"), el("span", "que", p.herramienta + " " + que(p)), el("span", "estado"));
    caja.append(s, el("div", "cuerpo"));
  }
  caja.className = "paso " + p.estado;
  caja.querySelector(".estado").textContent = T(p.estado);
  const cuerpo = caja.querySelector(".cuerpo"); cuerpo.replaceChildren();
  if (p.aviso) cuerpo.append(el("div", "err", p.aviso));
  if (p.herramienta === "plan") caja.open = true;
  if (p.diff) cuerpo.append(diffPre(p.diff));
  if (p.resultado && p.herramienta !== "leer") cuerpo.append(el("pre", "", p.resultado));
  if (p.estado === "pregunta") {
    caja.open = true;
    const b = el("div", "botones"), si = el("button", "pri", T("Aplicar")), no = el("button", "", T("Rechazar"));
    const responde = async (aprobado, siempre) => { b.remove(); await post("/v1/agente/responde", { id: p.id, aprobado, siempre }); };
    si.onclick = () => responde(true, false); no.onclick = () => responde(false, false);
    b.append(si, no);
    if (p.herramienta === "ejecutar" && !(p.args || {}).red && !/[;&|`$<>()\n\\]/.test((p.args || {}).comando || "")) {
      const sie = el("button", "", T("Permitir siempre este comando aquí")); sie.onclick = () => responde(true, true); b.append(sie);
    }
    if (p.herramienta === "ejecutar" && (p.args || {}).red) {
      const sie = el("button", "", T("Permitir siempre las descargas de repositorios conocidos")); sie.onclick = () => responde(true, true); b.append(sie);
    }
    cuerpo.append(b); si.focus();
  }
  if (p.estado === "hecho" && p.punto && p.herramienta !== "leer") caja.after(botonDeshacer(p.punto));   // a la vista, aunque el paso esté cerrado
  abajo();
}

function botonDeshacer(punto, texto = "Deshacer") {
  const b = el("button", "", T(texto)), caja = el("div", "botones"); caja.append(b);
  b.onclick = async () => {
    const r = await post("/v1/agente/deshacer", { carpeta: carpeta, punto });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) { caja.replaceChildren(el("span", "err", j.error || r.statusText)); return; }
    caja.replaceChildren(el("span", "", T(texto !== "Rehacer" ? "Deshecho: la carpeta quedó como antes de este paso." : "Rehecho.")), botonDeshacer(j.rehacer, texto !== "Rehacer" ? "Rehacer" : "Deshacer"));
  };
  return caja;
}

let espera = null, hojaCaja = null;
function hoja(d) {   // una sola caja por trabajo, que se actualiza
  if (!hojaCaja || !hojaCaja.isConnected) { hojaCaja = pinta(el("details", "paso hoja")); hojaCaja.open = true; }
  const s = el("summary"), n = d.pasos.filter(p => p.hecho).length, ol = el("ol"), hechos = new Set(d.pasos.filter(p => p.hecho).map(p => p.id));
  s.append(el("span", "", "🗺️"), el("span", "que", T("Hoja de ruta")), el("span", "estado", `${n}/${d.pasos.length}`));
  const ahora = d.pasos.find(p => !p.hecho && (p.necesita || []).every(x => hechos.has(x)));
  for (const p of d.pasos) {
    const li = el("li", p.hecho ? "hecho" : p === ahora ? "ahora" : "", p.haz);
    if (p.hecho || p === ahora) li.append(el("span", "mu", " · " + (p.hecho ? "✓ " + T("terminado") : T("ahora"))));
    if (p.con) li.append(el("div", "mu", "📘 " + T("con la habilidad") + " " + p.con));
    if (p.nota) li.append(el("div", "mu", p.nota));
    ol.append(li);
  }
  const cuerpo = el("div", "cuerpo");
  if (d.cambio) cuerpo.append(el("div", "mu", "↻ " + T("Cambió porque:") + " " + d.cambio));
  cuerpo.append(ol);
  if ((d.supuestos || []).length) cuerpo.append(el("div", "mu", T("Da por cierto:") + " " + d.supuestos.join("; ")));
  hojaCaja.replaceChildren(s, cuerpo); abajo();
}

const eventos = {
  hoja,
  paso, texto: d => pinta(conCodigo(d.texto)), error: d => pinta(el("div", "bot err", T(d.error))),
  compactado: d => pinta(el("div", "mu", "🗜️ " + T(d.texto))),
  contexto: () => pinta(el("div", "mu", "📄 " + T("Uso las instrucciones de AGENTS.md de esta carpeta."))),
  guia: d => pinta(el("div", "mu", "🧭 " + T("Sigo una guía:") + " " + d.nombre + " (" + T(d.porque) + ")")),
  atoron: () => pinta(el("div", "mu", "🔀 " + T("Cambio de estrategia."))),
  alto: () => pinta(el("div", "mu", "⏸️ " + T("Me detuve antes de terminar."))),
  revision: d => pinta(el("div", "mu", d.ok ? "✅ " + T("Comprobado") + (d.prueba ? " · " + d.prueba : "") : d.sigue ? "🔍 " + T("Lo revisé y le falta algo; sigo:") + " " + d.falta : "⚠️ " + T("Terminado, sin poder comprobarlo del todo") + (d.falta ? ". " + T("Falta:") + " " + d.falta : ""))),
  fin: d => { hojaCaja = null; if (Array.isArray(d.mensajes)) hist = d.mensajes; sesion = d.sesion || sesion; marcaSesion(); if (d.punto && Object.values(pasos).filter(c => c.classList.contains("hecho")).length > 1) pinta(botonDeshacer(d.punto, "Deshacer todo")); },
};

function trabajando(si) {
  $("#enviar").hidden = si; $("#detener").hidden = !si;
  if (si) { espera = pinta(el("div", "bot", T("trabajando…"))); espera.title = T("Sigue trabajando aunque cierres esta página."); }
  else { if (espera) espera.remove(); espera = null; corriendo = null; $("#texto").focus(); }
}

async function escucha(r) {   // los eventos de un trabajo; si se corta la conexión, vuelve por los que faltan (el trabajo no se entera)
  let n = 0, fin = false;
  for (let intento = 0; !fin; intento++) {
    if (!r) {
      if (intento > 20) throw new Error("conexión");
      await new Promise(s => setTimeout(s, Math.min(500 * intento, 5000)));
      r = await fetch(`/v1/agente/encargo?sesion=${sesion}&desde=${n}`, { credentials: "same-origin" }).catch(() => null);
      if (!r) continue;
    }
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error || r.statusText);
    const lee = r.body.getReader(), dec = new TextDecoder(); let buf = "";
    try {
      for (;;) {
        const { value, done } = await lee.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let i;
        while ((i = buf.indexOf("\n\n")) >= 0) {
          const bloque = buf.slice(0, i); buf = buf.slice(i + 2);
          const ev = (bloque.match(/^event: (.*)$/m) || [])[1], dato = (bloque.match(/^data: (.*)$/m) || [])[1];
          if (!ev || !dato) continue;
          n++; intento = 0;
          if (eventos[ev]) eventos[ev](JSON.parse(dato));
          if (espera) $("#conv").append(espera);   // siempre al final, mientras trabaja
          abajo();
          if (ev === "fin") fin = true;
        }
      }
    } catch (e) { /* se cortó: se vuelve a conectar */ }
    r = null;
  }
}

async function envia() {
  const t = $("#texto").value.trim();
  if (!t || corriendo || !carpeta) return;
  $("#texto").value = "";
  pinta(el("div", "yo", t));
  if (/^\s*(cada|todos los|todas las|de lunes a|entre semana|d[ií]as h[aá]biles|every|weekdays)\s/i.test(t)) {   // «cada lunes a las 8 …»: un encargo programado (422 = no lo es)
    const r = await post("/v1/programadas", { texto: t, idioma: LANG, carpeta });
    if (r.status !== 422) {
      const j = await r.json().catch(() => ({}));
      return void pinta(el("div", r.ok ? "bot" : "bot err", r.ok ? `⏰ ${T("Listo, lo haré")} (${j.programada.horas ? j.programada.horas + " h" : j.programada.hora}) ${T("y te aviso al terminar.")}` : j.error || r.statusText));
    }
  }
  hist.push({ role: "user", content: t });
  corriendo = true; trabajando(true);
  for (const k in pasos) delete pasos[k];
  try {
    const r = await post("/v1/agente", { carpeta: carpeta, modo: $("#modo").value, sesion: sesion, mensajes: hist });
    if (r.ok) { sesion = r.headers.get("X-Sesion") || sesion; marcaSesion(); }
    await escucha(r);
  } catch (e) { pinta(el("div", "bot err", String(e.message || e))); } finally { trabajando(false); }
}

async function detiene() {
  if (!corriendo || !sesion) return;
  await post("/v1/agente/detener", { sesion });
  pinta(el("div", "mu", T("Detenido.")));
}

async function aprendido() {   // lo que aprendió en esta carpeta: se ve y se borra
  const u = "/v1/agente/lecciones?carpeta=" + encodeURIComponent(carpeta), caja = el("section", "elige");
  const ve = async (metodo, id) => {
    const j = await jsonDe(await fetch(u + (id ? "&id=" + id : ""), { method: metodo, credentials: "same-origin" }));
    caja.replaceChildren(el("h2", "", T("Lo aprendido")), el("div", "mu", T(j.lecciones.length ? "Solo en esta computadora. Lo usa como pista en esta carpeta." : "Todavía no ha aprendido nada en esta carpeta.")));
    for (const l of j.lecciones) {
      const f = el("div", "fila"), q = el("div", "abre", l.cuando + ": " + l.haz), b = el("button", "", T("Olvidar"));
      q.title = T("Comprobado con") + " " + l.prueba; b.onclick = () => ve("DELETE", l.id); f.append(q, b); caja.append(f);
    }
    const c = el("button", "", T("Cerrar")); c.onclick = () => caja.remove(); caja.append(c);
  };
  await ve("GET"); pinta(caja);
}

async function restaura() {   // la conversación guardada de ?sesion= (los pasos ya no se pueden aprobar), o las recientes para seguir una
  $("#conv").replaceChildren(); hist = [];
  const base = "/v1/agente/sesiones?carpeta=" + encodeURIComponent(carpeta);
  if (sesion) {
    const r = await fetch(base + "&id=" + sesion, { credentials: "same-origin" });
    const g = r.ok ? await r.json() : null;
    if (g) hist = g.mensajes || []; else { sesion = ""; marcaSesion(); }
    let ver = hist;
    if (g && g.trabajando) {   // sigue en marcha: hasta el último pedido, y lo demás llega con sus eventos
      let u = hist.length - 1; while (u > 0 && !(hist[u].role === "user" && !hist[u].content.startsWith("[Velanovus] "))) u--;
      ver = hist.slice(0, u + 1);
    }
    for (const m of ver) if (!m.content.startsWith("[Velanovus] ") && (m.role === "user" || m.role === "assistant") && m.content) pinta(m.role === "user" ? el("div", "yo", m.content.split("\n\n[Resumen de la conversación anterior")[0]) : conCodigo(m.content));
    if (g && g.trabajando) { corriendo = true; trabajando(true); escucha(null).catch(e => pinta(el("div", "bot err", String(e.message || e)))).finally(() => trabajando(false)); }
    return;
  }
  const r = await fetch(base, { credentials: "same-origin" });
  const ls = r.ok ? ((await r.json()).sesiones || []).slice(0, 5) : [];
  if (!ls.length) return;
  const caja = el("div", "recientes"); caja.append(el("div", "mu", T("Conversaciones recientes en esta carpeta:")));
  for (const x of ls) {
    const a = el("a", "", x.titulo || "…"); a.href = "?carpeta=" + encodeURIComponent(carpeta) + "&sesion=" + x.id;
    const fila = el("div", "fila"); fila.append(a, el("span", "mu", " · " + (x.trabajando ? T("trabajando") + "…" : new Date(x.actualizada).toLocaleString()))); caja.append(fila);
  }
  $("#conv").append(caja);
}

async function jsonDe(r) { const j = await r.json().catch(() => ({})); if (!r.ok) throw new Error(j.error || r.statusText); return j; }

function elegir() {   // sin carpeta: las permitidas, o abrir otra
  const caja = el("section", "elige");
  caja.append(el("h2", "", T("¿En qué carpeta trabajo en esta sesión?")), el("p", "aviso", T("Solo veré y cambiaré lo que hay dentro de la carpeta que elijas.")));
  const err = el("div", "err");
  for (const c of info.carpetas || []) {
    const f = el("div", "fila"), abre = el("button", "abre", corto(c.ruta)), quita = el("button", "", T("Quitar"));
    abre.title = c.ruta;
    abre.onclick = () => { location.search = "?carpeta=" + encodeURIComponent(c.ruta); };
    quita.onclick = async () => {
      if (!confirm(T("Quitar el permiso de esta carpeta? Sus archivos no se tocan."))) return;
      try { info.carpetas = (await jsonDe(await post("/v1/agente/carpeta", { ruta: c.ruta, quitar: true }))).carpetas; elegir(); } catch (e) { err.textContent = e.message; }
    };
    f.append(abre, quita); caja.append(f);
  }
  const abrir = el("button", "pri", T("Abrir carpeta…"));
  abrir.onclick = async () => {
    if (!window.velanovusApp) { abrir.remove(); caja.append(explorador()); return; }   // en el navegador: el explorador propio
    const ruta = await window.velanovusApp.eligeCarpeta();   // en la app de escritorio: el selector del sistema
    if (ruta) usa(ruta).catch(e => { err.textContent = e.message; });
  };
  caja.append(abrir, err);
  if (info.error) caja.append(el("div", "err", info.error));
  $("#conv").replaceChildren(caja);
}

function explorador() {   // navega por las carpetas de esta computadora y permite una
  const caja = el("div", "explora"), f = el("form", "fila"), ruta = el("input"), ir = el("button", "", T("Ir"));
  const subir = el("button", "", "↑ " + T("Subir")), subs = el("div", "subs"), err = el("div", "err");
  const usar = el("button", "pri", T("Usar esta carpeta")), cancelar = el("button", "", T("Cancelar"));
  ruta.setAttribute("aria-label", T("Carpeta")); ruta.spellcheck = false;
  subir.type = "button"; f.append(subir, ruta, ir);
  const pie = el("div", "botones"); pie.append(usar, cancelar);
  caja.append(f, subs, err, pie);
  let actual = "", padre = "", vez = 0;
  const ve = async r => {
    err.textContent = "";
    const esta = ++vez;   // si llegan dos respuestas, solo cuenta la última pedida
    try {
      const j = await jsonDe(await fetch("/v1/agente/explora?ruta=" + encodeURIComponent(r), { credentials: "same-origin" }));
      if (esta !== vez) return;
      actual = ruta.value = j.ruta; padre = j.padre; subir.disabled = j.ruta === j.padre;
      subs.replaceChildren(...(j.carpetas.length ? j.carpetas.map(n => {
        const b = el("button", "", "📁 " + n); b.type = "button"; b.onclick = () => ve(/^[A-Z]:\\$/.test(n) ? n : j.ruta.replace(/\/$/, "") + "/" + n); return b;
      }) : [el("div", "aviso", T("No hay subcarpetas."))]));
    } catch (e) { if (esta === vez) err.textContent = e.message; }
  };
  f.onsubmit = e => { e.preventDefault(); ve(ruta.value.trim()); };
  ruta.oninput = () => { vez++; };   // la persona ya escribe: una respuesta que venía en camino no le borra lo escrito
  subir.onclick = () => ve(padre);
  cancelar.onclick = elegir;
  usar.onclick = () => usa(actual).catch(e => { err.textContent = e.message; });
  ve("");
  return caja;
}

function usa(ruta) {   // una sola pregunta: cuánto decide solo; después la permite (el servidor guarda la ruta real) y abre la sesión en ella
  const ya = (info.carpetas || []).find(c => c.ruta === ruta);
  if (ya) { location.search = "?carpeta=" + encodeURIComponent(ruta); return Promise.resolve(); }
  const caja = el("section", "elige"), err = el("div", "err");
  caja.append(el("h2", "", T("¿Cuánto decide solo en esta carpeta?")), el("p", "aviso", corto(ruta)));
  for (const [modo, nombre, que] of [["auto", "Autónomo (recomendado)", info.windows ? "Trabaja hasta terminar: cambia archivos y revisa el resultado. En Windows no corre comandos." : "Trabaja hasta terminar y lo comprueba. Pregunta solo lo que no se pueda deshacer o salga a internet."],
    ["preguntar", "Me consulta los cambios", "Pide permiso antes de cada cambio y comando."], ["planear", "Solo propone", "Lee y propone; no cambia nada."]]) {
    const b = el("button", "opcion" + (modo === "auto" ? " pri" : "")); b.append(el("strong", "", T(nombre)), el("span", "", T(que)));
    b.onclick = async () => { try { const j = await jsonDe(await post("/v1/agente/carpeta", { ruta, modo })); location.search = "?carpeta=" + encodeURIComponent(j.ruta); } catch (e) { err.textContent = e.message; } };
    caja.append(b);
  }
  caja.append(el("div", "mu", T("Sus cambios se pueden deshacer, y el modo se cambia cuando quieras.")), err);
  $("#conv").replaceChildren(caja); caja.querySelector("button").focus();
  return Promise.resolve();
}

function aviso(t, c) { const a = el("div", "aviso"); a.append(t + " ", el("code", "", c)); $("#conv").prepend(a); }

async function inicio() {
  await fetch("/v1/sesion", { method: "POST", credentials: "same-origin" });
  const r = await fetch("/v1/agente", { credentials: "same-origin" });
  info = r.ok ? await r.json() : { carpetas: [], error: (await r.json().catch(() => ({}))).error };
  if (info.web) return aviso(T("Conectado a Velanovus Web: el agente de carpetas solo funciona en modo privado, porque tus archivos no se mandan a velanovus.com. Para volver a privado:"), "velanovus setup");
  const k = (info.carpetas || []).find(c => c.ruta === new URLSearchParams(location.search).get("carpeta"));
  if (!k) return elegir();
  carpeta = k.ruta;   // fija para toda la sesión; otra carpeta = otra sesión ("Cambiar carpeta")
  $("#carpeta").textContent = corto(carpeta); $("#carpeta").title = carpeta;
  for (const x of ["#carpeta", "#cambiar", "#modo-l", "#nueva", "#aprendido", "footer"]) $(x).hidden = false;
  const m = $("#modo");
  for (const x of info.modos || []) { const o = el("option", "", T(x === "auto" ? "autónomo" : x)); o.value = x; o.title = T(AYUDA[x]); m.append(o); }
  m.value = k.modo || "preguntar"; m.title = T(AYUDA[m.value]);
  m.onchange = () => { m.title = T(AYUDA[m.value]); post("/v1/agente/carpeta", { ruta: carpeta, modo: m.value }); };   // queda para la próxima vez
  restaura();
  if (!info.git) aviso(T("Sin git, el agente solo puede leer:"), info.windows ? "winget install Git.Git" : "sudo apt install git");
  if (!info.bwrap && !info.windows) aviso(T("Sin bubblewrap, el agente no ejecuta comandos:"), "sudo apt install bubblewrap");
  $("#texto").focus();
}

$("#enviar").onclick = envia;
$("#detener").onclick = detiene;
$("#aprendido").onclick = () => aprendido().catch(e => pinta(el("div", "bot err", e.message)));
$("#nueva").onclick = () => { if (corriendo) return; sesion = ""; marcaSesion(); restaura(); };
$("#texto").addEventListener("keydown", e => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); envia(); } });
inicio();
