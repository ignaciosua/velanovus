// Franjas de arriba. Conectado a Velanovus Web (velanovus.com): no se puede cerrar, para que siempre se sepa que los mensajes salen.
// Tarjeta de video sin memoria libre para el modelo: se cierra hasta la próxima visita.
"use strict";
fetch("/v1/salud", { cache: "no-store" }).then(r => r.json()).then(s => {
  if (!s.web && (!s.tarjeta_llena || sessionStorage.tarjetaLlena)) return;
  const es = (localStorage.idioma || ((navigator.languages || [navigator.language])[0] || "")).startsWith("es");
  const b = document.createElement("div");
  b.setAttribute("role", "status");
  b.style.cssText = "position:sticky;top:0;z-index:1001;padding:6px 12px;text-align:center;font:14px/1.4 system-ui,sans-serif;background:#8a5a00;color:#fff";
  b.textContent = !s.web ? (es ? "🐢 La tarjeta de video no tenía memoria libre suficiente para el modelo: las respuestas serán lentas. Cierra otros programas que la usen y reinicia Velanovus. "
      : "🐢 The graphics card did not have enough free memory for the model: answers will be slow. Close other programs that use it and restart Velanovus. ") : es ? "🌐 Conectado a Velanovus Web: tus mensajes se procesan en velanovus.com, no en esta computadora. Para volver a privado: velanovus setup"
                     : "🌐 Connected to Velanovus Web: your messages are processed on velanovus.com, not on this computer. To go back to private: velanovus setup";
  if (!s.web) {
    const x = document.createElement("button"); x.textContent = es ? "Entendido" : "Got it";
    x.style.cssText = "font:inherit;padding:0 10px;border-radius:8px;border:1px solid currentColor;background:transparent;color:inherit;cursor:pointer";
    x.onclick = () => { sessionStorage.tarjetaLlena = "1"; b.remove(); }; b.append(x);
  }
  document.body.prepend(b);
}).catch(() => {});
