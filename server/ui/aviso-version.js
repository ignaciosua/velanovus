// Aviso de versión nueva, solo en esta computadora (en el sitio público /v1/actualizacion no existe).
// Actualizar cuando la persona quiera; "Más tarde" lo calla un día. En la app de escritorio, también una notificación del sistema.
"use strict";
(() => {
  const ES = (localStorage.idioma || ((navigator.languages || [navigator.language])[0] || "")).startsWith("es");
  const T = (es, en) => ES ? es : en;
  const corre = async () => {
    if (Date.now() < +(localStorage.avisoVersionHasta || 0)) return;
    let r = null;
    for (let i = 0; i < 6; i++) {   // la sesión la abre la página misma; aquí solo se espera
      r = await fetch("/v1/actualizacion", { credentials: "same-origin" }).catch(() => null);
      if (!r || r.status !== 401) break;
      await new Promise(f => setTimeout(f, 2000));
    }
    if (!r || !r.ok) return;
    const a = await r.json();
    if (!a.hay) return;
    if (window.velanovusApp && window.velanovusApp.avisa) window.velanovusApp.avisa("Velanovus " + a.nueva, T("Hay una versión nueva. Actualiza cuando quieras.", "A new version is available. Update whenever you want."));

    const barra = document.createElement("div"), txt = document.createElement("span"), notas = document.createElement("a");
    barra.setAttribute("role", "status");
    barra.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:1000;max-width:min(440px,calc(100vw - 32px));display:flex;gap:8px 10px;align-items:center;flex-wrap:wrap;padding:12px 14px;font:14px/1.4 system-ui,sans-serif;background:var(--bg,#fff);color:var(--tx,#0f1419);border:1px solid var(--bd,#ddd);border-radius:12px;box-shadow:0 6px 24px #0003";
    txt.textContent = T(`Velanovus ${a.nueva} está disponible (tienes ${a.actual}).`, `Velanovus ${a.nueva} is available (you have ${a.actual}).`);
    notas.href = a.notas; notas.target = "_blank"; notas.rel = "noopener"; notas.textContent = T("Novedades", "What's new");
    const boton = (t, f) => { const b = document.createElement("button"); b.textContent = t; b.onclick = f; b.style.cssText = "font:inherit;padding:3px 12px;border-radius:8px;border:1px solid currentColor;background:transparent;color:inherit;cursor:pointer"; return b; };
    const luego = boton(T("Más tarde", "Later"), () => { localStorage.avisoVersionHasta = Date.now() + 864e5; barra.remove(); });
    barra.append(txt, notas);
    if (a.puede) {
      barra.append(boton(T("Actualizar", "Update"), async () => {
        if (!confirm(T(`¿Actualizar a ${a.nueva}? Velanovus se reinicia solo; tus conversaciones, modelos y ajustes se quedan.`, `Update to ${a.nueva}? Velanovus restarts by itself; your conversations, models and settings stay.`))) return;
        const p = await fetch("/v1/actualizacion", { method: "POST", credentials: "same-origin" });
        if (!p.ok) { txt.textContent = (await p.json().catch(() => ({}))).error || p.statusText; return; }
        barra.replaceChildren(txt);
        txt.textContent = T(`Actualizando a ${a.nueva}… La página se recarga cuando esté lista.`, `Updating to ${a.nueva}… The page reloads when it is ready.`);
        const inicio = Date.now();
        const mira = setInterval(async () => {
          const s = await fetch("/v1/salud", { cache: "no-store" }).then(x => x.json()).catch(() => null);
          if (s && s.version === a.nueva) { clearInterval(mira); location.reload(); }
          else if (Date.now() - inicio > 15 * 60e3) { clearInterval(mira); txt.textContent = T("La actualización no terminó. Mira ~/.local/state/velanovus/update.log o corre en una terminal: velanovus update", "The update did not finish. See ~/.local/state/velanovus/update.log or run in a terminal: velanovus update"); }
        }, 3000);
      }));
    } else {
      const como = document.createElement("a");   // instalado sin el comando de un paso: los pasos del README
      como.href = "https://github.com/ignaciosua/velanovus#5-update-or-roll-back"; como.target = "_blank"; como.rel = "noopener";
      como.textContent = T("Cómo actualizar", "How to update");
      barra.append(como);
    }
    barra.append(luego);
    document.body.append(barra);
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", corre); else corre();
})();
