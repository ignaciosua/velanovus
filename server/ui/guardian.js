// Panel y control local de Velanovus Guardián (autoprotección, vigilancia del equipo,
// escáner personalizado, motores locales ClamAV/YARA y modo ALL IN solo lectura).
// Todo texto del sistema se pinta con textContent, nunca como HTML.
"use strict";
(() => {
  const LANG = localStorage.idioma || (/^es\b/i.test((navigator.languages || [navigator.language])[0] || "") ? "es" : "en");
  const EN = {
    "Guardián": "Guardian",
    "Apagado": "Off",
    "Solo Velanovus": "Velanovus only",
    "Velanovus + Equipo": "Velanovus + System",
    "Escaneo rápido": "Quick scan",
    "Modo ALL IN (Caza profunda)": "ALL IN Mode (Deep Hunt)",
    "Detener caza": "Stop hunt",
    "Alertas": "Alerts",
    "Cuarentena": "Quarantine",
    "Confiables": "Trusted",
    "Sin alertas activas. Todo en orden.": "No open alerts. Everything looks clean.",
    "La cuarentena está vacía.": "Quarantine is empty.",
    "No hay elementos en la lista de confiables.": "No trusted items yet.",
    "Restaurar": "Restore",
    "Quitar": "Remove",
    "Cuarentena reversible": "Quarantine (reversible)",
    "Reparar permisos 0600": "Fix 0600 permissions",
    "Pausar proceso": "Pause process",
    "Detener proceso": "Stop process",
    "Deshabilitar autostart": "Disable autostart",
    "Revocar llave API": "Revoke API key",
    "Revocar LAN": "Revoke LAN device",
    "Actualizar baseline": "Update baseline",
    "Confiar": "Trust",
    "Descartar": "Dismiss",
    "Explicar con IA": "Explain with AI",
    "Investigar en chat": "Investigate in chat",
    "Incluir resumen con IA local": "Include local AI summary",
    "Solo lectura · Solo esta computadora · Sin modificar nada": "Read-only · This computer only · Makes no changes",
    "Motores locales:": "Local engines:",
    "Escáner Velanovus": "Velanovus Scanner",
    "IOCs locales": "Local IOCs",
    "Reglas YARA": "YARA rules",
    "no instalado": "not installed",
    "último escaneo:": "last scan:",
    "Caza profunda ALL IN en curso (solo lectura)…": "ALL IN deep hunt running (read-only)…",
    "Caza profunda terminada:": "Deep hunt finished:",
    "archivos revisados": "files scanned",
    "hallazgos": "findings",
    "Modo ALL IN (Caza profunda) inspeccionará únicamente esta computadora en modo 100% SOLO LECTURA (sin borrar, mover ni modificar ningún archivo ni salir a otros equipos). ¿Confirmas que quieres iniciar la caza profunda?":
      "ALL IN Mode (Deep Hunt) will inspect strictly this computer in 100% READ-ONLY mode (never deleting, moving, or modifying files and never scanning other devices). Confirm starting the deep hunt?",
    "Iniciar ALL IN": "Start ALL IN",
    "Guardián apagado.": "Guardian turned off.",
    "Guardián activado (Solo Velanovus).": "Guardian enabled (Velanovus only).",
    "Guardián activado (Velanovus + Equipo).": "Guardian enabled (Velanovus + System).",
  };
  const T = s => LANG === "es" ? s : (EN[s] || s);
  const $ = s => document.querySelector(s);
  const mk = (tag, cls, txt) => { const e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; };

  const ACCION_ET = {
    cuarentena: "Cuarentena reversible",
    repara_permisos: "Reparar permisos 0600",
    pausa_proceso: "Pausar proceso",
    detiene_proceso: "Detener proceso",
    deshabilita_autostart: "Deshabilitar autostart",
    revoca_llave: "Revocar llave API",
    revoca_lan: "Revocar LAN",
    actualiza_baseline: "Actualizar baseline",
    confiar: "Confiar",
    descartar: "Descartar",
  };

  let estado = null, tab = "alertas", huntCtrl = null;

  async function api(ruta, metodo = "GET", cuerpo) {
    const r = await fetch("/v1/guardian" + ruta, {
      method: metodo,
      headers: cuerpo !== undefined ? { "Content-Type": "application/json" } : {},
      body: cuerpo !== undefined ? JSON.stringify(cuerpo) : undefined,
      credentials: "same-origin",
    });
    const j = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(j.error || ("HTTP " + r.status));
    return j;
  }

  function pintaInsignia(abiertas, modo) {
    const b = $("#n-guardian");
    if (!b) return;
    if (abiertas > 0) { b.textContent = String(abiertas); b.hidden = false; }
    else { b.textContent = ""; b.hidden = true; }
    const btn = $('[data-hoja="h-guardian"]');
    if (btn) btn.classList.toggle("on", modo && modo !== "off");
  }

  function pintaMotores(m) {
    const box = $("#g-motores"); if (!box || !m) return;
    box.replaceChildren();
    const partes = [
      `${T("Escáner Velanovus")}: OK`,
      `${T("IOCs locales")}: ${m.iocs || 0}`,
      `ClamAV: ${m.clamav || T("no instalado")}`,
      `YARA: ${m.yara ? `${m.reglas_yara || 0} ${T("Reglas YARA")}` : T("no instalado")}`,
    ];
    box.textContent = T("Motores locales:") + " " + partes.join(" · ");
  }

  function pintaLista() {
    const cont = $("#g-lista"); if (!cont || !estado) return;
    cont.replaceChildren();
    if (tab === "alertas") {
      const as = (estado.alertas || []).filter(a => !a.resuelta);
      if (!as.length) { cont.append(mk("p", "mu", T("Sin alertas activas. Todo en orden."))); return; }
      as.forEach(a => {
        const card = mk("div", "g-card sev-" + (a.severidad || "media"));
        const hd = mk("div", "g-hd");
        hd.append(mk("span", "g-sev", (a.severidad || "media").toUpperCase()), mk("b", "", a.titulo), mk("span", "mu", `${a.origen || ""} · ${(a.hora || "").slice(0, 19).replace("T", " ")}`));
        card.append(hd, mk("div", "g-det", a.detalle));
        const ev = a.evidencia || {};
        const meta = [ev.ruta && `ruta: ${ev.ruta}`, ev.pid && `PID: ${ev.pid}`, ev.puerto && `puerto: ${ev.puerto}`, ev.motor && `motor: ${ev.motor}`, ev.regla && `regla: ${ev.regla}`, ev.sha256 && `sha256: ${ev.sha256.slice(0, 16)}…`].filter(Boolean).join(" · ");
        if (meta) card.append(mk("div", "mu g-ev", meta));
        if (ev.muestra) card.append(mk("pre", "g-muestra", ev.muestra));
        if (a.analisis_ia) card.append(mk("div", "g-ia", a.analisis_ia));
        const bar = mk("div", "g-acc");
        (a.acciones || ["confiar", "descartar"]).forEach(ac => {
          const btn = mk("button", "accion" + (ac === "cuarentena" || ac === "detiene_proceso" ? " peligro" : ""), T(ACCION_ET[ac] || ac));
          btn.onclick = async () => {
            if (ac === "cuarentena" || ac === "detiene_proceso" || ac === "deshabilita_autostart" || ac === "revoca_llave" || ac === "revoca_lan") {
              const ok = await window.pregunta?.(`${T(ACCION_ET[ac] || ac)}: ${a.titulo}?`, { si: T(ACCION_ET[ac] || ac), peligro: ac === "detiene_proceso" });
              if (!ok) return;
            }
            btn.disabled = true;
            try {
              const r = await api("/accion", "POST", { alerta_id: a.id, accion: ac });
              window.aviso?.(r.mensaje || "OK");
              await cargaGuardian();
            } catch (e) { window.aviso?.(e.message); btn.disabled = false; }
          };
          bar.append(btn);
        });
        const bia = mk("button", "accion", T("Explicar con IA"));
        bia.onclick = async () => {
          bia.disabled = true;
          try {
            const r = await api("/analiza", "POST", { alerta_id: a.id, idioma: LANG });
            a.analisis_ia = r.analisis_ia;
            pintaLista();
          } catch (e) { window.aviso?.(e.message); bia.disabled = false; }
        };
        const bchat = mk("button", "accion", T("Investigar en chat"));
        bchat.onclick = () => {
          window.cierraHojas?.();
          const txt = $("#txt");
          if (txt) {
            txt.value = (LANG === "en"
              ? `Help me evaluate this Velanovus Guardian alert (${a.severidad}): ${a.titulo}. Details: ${a.detalle}${ev.ruta ? " Path: " + ev.ruta : ""}${ev.regla ? " Rule: " + ev.regla : ""}. What should I check first?`
              : `Ayúdame a evaluar esta alerta de Velanovus Guardián (${a.severidad}): ${a.titulo}. Detalle: ${a.detalle}${ev.ruta ? " Ruta: " + ev.ruta : ""}${ev.regla ? " Regla: " + ev.regla : ""}. ¿Qué debo revisar primero?`);
            txt.dispatchEvent(new Event("input")); txt.focus();
          }
        };
        bar.append(bia, bchat);
        card.append(bar);
        cont.append(card);
      });
    } else if (tab === "cuarentena") {
      const qs = estado.cuarentena || [];
      if (!qs.length) { cont.append(mk("p", "mu", T("La cuarentena está vacía."))); return; }
      qs.forEach(q => {
        const card = mk("div", "g-card");
        card.append(mk("b", "", q.ruta_original), mk("div", "mu", `${q.motivo} · ${(q.fecha || "").slice(0, 19).replace("T", " ")} · sha256:${(q.sha256 || "").slice(0, 14)}…`));
        const rbtn = mk("button", "accion", T("Restaurar"));
        rbtn.onclick = async () => {
          if (!await window.pregunta?.(`${T("Restaurar")} ${q.ruta_original}?`, { si: T("Restaurar") })) return;
          try {
            await api("/cuarentena/restaurar", "POST", { id: q.id });
            window.aviso?.(T("Restaurar") + ": OK");
            await cargaGuardian();
          } catch (e) { window.aviso?.(e.message); }
        };
        const bar = mk("div", "g-acc"); bar.append(rbtn); card.append(bar);
        cont.append(card);
      });
    } else {
      const al = estado.allowlist || [];
      if (!al.length) { cont.append(mk("p", "mu", T("No hay elementos en la lista de confiables."))); return; }
      al.forEach(f => {
        const row = mk("div", "g-card g-row");
        row.append(mk("code", "", f));
        const b = mk("button", "accion", T("Quitar"));
        b.onclick = async () => {
          try { await api("/allowlist", "DELETE", { firma: f }); await cargaGuardian(); }
          catch (e) { window.aviso?.(e.message); }
        };
        row.append(b); cont.append(row);
      });
    }
  }

  async function cargaGuardian() {
    try {
      estado = await api("");
    } catch (_) { return; }
    pintaInsignia(estado.abiertas || 0, estado.modo);
    const sel = $("#g-modo"); if (sel) sel.value = estado.modo || "off";
    const sc = $("#g-scan"); if (sc) sc.disabled = estado.modo === "off";
    pintaMotores(estado.motores);
    const ult = $("#g-ultimo");
    if (ult) ult.textContent = estado.ultimo_escaneo ? `${T("último escaneo:")} ${estado.ultimo_escaneo.slice(0, 19).replace("T", " ")}` : "";
    const tA = $("#gt-alertas"), tQ = $("#gt-cuarentena"), tC = $("#gt-confiables");
    if (tA) tA.textContent = `${T("Alertas")} (${estado.abiertas || 0})`;
    if (tQ) tQ.textContent = `${T("Cuarentena")} (${(estado.cuarentena || []).length})`;
    if (tC) tC.textContent = `${T("Confiables")} (${(estado.allowlist || []).length})`;
    pintaLista();
  }

  async function cambiaModo(modo) {
    try {
      await api("/modo", "POST", { modo });
      await cargaGuardian();
      window.aviso?.(T(modo === "off" ? "Guardián apagado." : modo === "system" ? "Guardián activado (Velanovus + Equipo)." : "Guardián activado (Solo Velanovus)."));
      return true;
    } catch (e) {
      window.aviso?.(e.message);
      return false;
    }
  }

  async function iniciaHunt() {
    if (huntCtrl) return;
    const ok = await window.pregunta?.(
      T("Modo ALL IN (Caza profunda) inspeccionará únicamente esta computadora en modo 100% SOLO LECTURA (sin borrar, mover ni modificar ningún archivo ni salir a otros equipos). ¿Confirmas que quieres iniciar la caza profunda?"),
      { si: T("Iniciar ALL IN") }
    );
    if (!ok) return;
    const out = $("#g-hunt-out"), btn = $("#g-hunt"), stopBtn = $("#g-hunt-stop");
    if (out) { out.hidden = false; out.replaceChildren(mk("div", "puntos", T("Caza profunda ALL IN en curso (solo lectura)…"))); }
    if (btn) btn.hidden = true;
    if (stopBtn) stopBtn.hidden = false;
    huntCtrl = new AbortController();
    const analizarIA = !!$("#g-hunt-ia")?.checked;
    try {
      const r = await fetch("/v1/guardian/hunt", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ confirmado: true, analizar_ia: analizarIA, idioma: LANG }),
        signal: huntCtrl.signal,
        credentials: "same-origin",
      });
      if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j.error || ("HTTP " + r.status)); }
      const rd = r.body.getReader(), dec = new TextDecoder();
      let buf = "", ultimoRep = null;
      const logDiv = mk("div", "g-hunt-log");
      if (out) { out.replaceChildren(mk("div", "mu", T("Solo lectura · Solo esta computadora · Sin modificar nada")), logDiv); }
      for (;;) {
        const { value, done } = await rd.read(); if (done) break;
        buf += dec.decode(value, { stream: true });
        let idx;
        while ((idx = buf.indexOf("\n\n")) >= 0) {
          const blk = buf.slice(0, idx); buf = buf.slice(idx + 2);
          const ev = (blk.match(/^event: (.*)$/m) || [])[1], dt = (blk.match(/^data: (.*)$/m) || [])[1];
          if (!ev || !dt) continue;
          const d = JSON.parse(dt);
          if (ev === "fase") logDiv.append(mk("div", "", `▸ ${d.descripcion || d.fase}`));
          else if (ev === "progreso") {
            let p = logDiv.querySelector(".g-prog");
            if (!p) { p = mk("div", "mu g-prog"); logDiv.append(p); }
            p.textContent = `${d.revisados} / ${d.total} ${T("archivos revisados")}`;
          } else if (ev === "hallazgo") {
            logDiv.append(mk("div", "g-find sev-" + (d.severidad || "media"), `[${(d.severidad || "").toUpperCase()}] ${d.titulo}`));
          } else if (ev === "fin") {
            ultimoRep = d;
            logDiv.append(mk("b", "", `${T("Caza profunda terminada:")} ${d.archivos_revisados || 0} ${T("archivos revisados")}, ${(d.hallazgos || []).length} ${T("hallazgos")} (${((d.duracion_ms || 0) / 1000).toFixed(1)} s)`));
            (d.correlaciones || []).forEach(c => logDiv.append(mk("div", "g-ia", c)));
            if (d.resumen_ia) logDiv.append(mk("div", "g-ia", d.resumen_ia));
          } else if (ev === "error") {
            logDiv.append(mk("div", "err", d.error || "error"));
          }
        }
      }
      if (ultimoRep) await cargaGuardian();
    } catch (e) {
      if (e.name !== "AbortError") window.aviso?.(e.message);
    } finally {
      huntCtrl = null;
      if (btn) btn.hidden = false;
      if (stopBtn) stopBtn.hidden = true;
    }
  }

  // Comandos naturales desde el chat (solo local; ALL IN siempre pide confirmación explícita).
  window.ordenGuardian = async texto => {
    if (document.body.classList.contains("publico")) return null;
    const t = String(texto || "").trim();
    if (/^(?:activa|enciende|prende|habilita|pon|enable|turn on|start)\s+(?:el\s+)?(?:modo\s+)?guardi[aá]n\s+(?:de\s+|del\s+)?(?:sistema|equipo|completo|system)\b/i.test(t) ||
        /^(?:enable|turn on)\s+system\s+guardian\b/i.test(t)) {
      const ok = await cambiaModo("system");
      return ok ? T("Guardián activado (Velanovus + Equipo).") : "No se pudo activar el Guardián.";
    }
    if (/^(?:activa|enciende|prende|habilita|pon|enable|turn on|start)\s+(?:el\s+)?(?:modo\s+)?guardi[aá]n\b/i.test(t)) {
      const ok = await cambiaModo("velanovus");
      return ok ? T("Guardián activado (Solo Velanovus).") : "No se pudo activar el Guardián.";
    }
    if (/^(?:apaga|desactiva|det[eé]n|quita|disable|turn off|stop)\s+(?:el\s+)?(?:modo\s+)?guardi[aá]n\b/i.test(t)) {
      const ok = await cambiaModo("off");
      return ok ? T("Guardián apagado.") : "No se pudo apagar el Guardián.";
    }
    if (/^(?:modo\s+all\s+in|all\s+in|caza\s+profunda|escanea\s+(?:toda\s+)?(?:mi\s+)?(?:compu|computadora|equipo|sistema)|deep\s+hunt|run\s+guardian\s+hunt)\b/i.test(t)) {
      const b = $('[data-hoja="h-guardian"]');
      if (b) b.click();
      setTimeout(iniciaHunt, 120);
      return LANG === "en"
        ? "🛡️ Opened Guardian — confirm the read-only ALL IN deep hunt dialog to start."
        : "🛡️ Abrí el panel de Guardián: confirma el aviso de solo lectura para iniciar el modo ALL IN.";
    }
    return null;
  };

  window.cargaGuardian = cargaGuardian;

  function init() {
    const sel = $("#g-modo");
    if (sel) sel.onchange = () => cambiaModo(sel.value);
    const sc = $("#g-scan");
    if (sc) sc.onclick = async () => {
      sc.disabled = true;
      try {
        const r = await api("/escaneo", "POST");
        window.aviso?.(LANG === "en" ? `Quick scan done (${r.nuevas} new)` : `Escaneo rápido listo (${r.nuevas} nuevas)`);
        await cargaGuardian();
      } catch (e) { window.aviso?.(e.message); }
      finally { sc.disabled = estado?.modo === "off"; }
    };
    const bh = $("#g-hunt"); if (bh) bh.onclick = iniciaHunt;
    const bs = $("#g-hunt-stop");
    if (bs) bs.onclick = async () => {
      huntCtrl?.abort();
      await api("/hunt/detener", "POST").catch(() => {});
    };
    [["#gt-alertas", "alertas"], ["#gt-cuarentena", "cuarentena"], ["#gt-confiables", "confiables"]].forEach(([id, k]) => {
      const b = $(id);
      if (b) b.onclick = () => {
        tab = k;
        document.querySelectorAll(".g-tabs button").forEach(x => x.classList.toggle("on", x === b));
        pintaLista();
      };
    });
    // Primer chequeo tras cargar sesión local; luego cada 45s.
    setTimeout(() => { if (!document.body.classList.contains("publico")) cargaGuardian(); }, 1500);
    setInterval(() => { if (!document.hidden && !document.body.classList.contains("publico")) cargaGuardian(); }, 45000);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
