// Conectado a Velanovus Web (velanovus.com): una franja fija que no se puede cerrar, para que siempre se sepa que los mensajes salen.
"use strict";
fetch("/v1/salud", { cache: "no-store" }).then(r => r.json()).then(s => {
  if (!s.web) return;
  const es = (localStorage.idioma || ((navigator.languages || [navigator.language])[0] || "")).startsWith("es");
  const b = document.createElement("div");
  b.setAttribute("role", "status");
  b.style.cssText = "position:sticky;top:0;z-index:1001;padding:6px 12px;text-align:center;font:14px/1.4 system-ui,sans-serif;background:#8a5a00;color:#fff";
  b.textContent = es ? "🌐 Conectado a Velanovus Web: tus mensajes se procesan en velanovus.com, no en esta computadora. Para volver a privado: velanovus setup"
                     : "🌐 Connected to Velanovus Web: your messages are processed on velanovus.com, not on this computer. To go back to private: velanovus setup";
  document.body.prepend(b);
}).catch(() => {});
