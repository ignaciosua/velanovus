const ES = /^es\b/i.test((navigator.languages || [navigator.language])[0] || "");
// En esta computadora (127.0.0.1) no falta internet: falta que Velanovus esté corriendo; la página reintenta sola.
const LOCAL = /^(127\.0\.0\.1|localhost|\[::1\])$/.test(self.location.hostname);
const [L, TIT, TXT, BOT] = LOCAL
  ? (ES ? ["es", "Velanovus no está corriendo", "Ábrelo desde el menú de aplicaciones o con: velanovus start. Esta página se recarga sola cuando arranque.", "Reintentar"]
        : ["en", "Velanovus is not running", "Open it from the applications menu or with: velanovus start. This page reloads by itself when it starts.", "Retry"])
  : (ES ? ["es", "Sin conexión", "Velanovus necesita internet. Revisa tu conexión e inténtalo de nuevo.", "Reintentar"]
        : ["en", "No connection", "Velanovus needs the internet. Check your connection and try again.", "Retry"]);
const SIN_RED = `<!doctype html><html lang="${L}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Velanovus</title>
<body style="margin:0;min-height:100vh;display:grid;place-items:center;color-scheme:light dark;background:Canvas;color:CanvasText;font:18px system-ui,sans-serif;text-align:center;padding:24px">
<div><p style="font-size:22px;font-weight:600">${TIT}</p><p>${TXT}</p>
<button onclick="location.reload()" style="font:inherit;padding:10px 22px;border-radius:10px;border:2px solid CanvasText;background:CanvasText;color:Canvas">${BOT}</button></div>
${LOCAL ? "<script>setInterval(()=>fetch('/v1/salud',{cache:'no-store'}).then(r=>r.ok&&location.reload(),()=>{}),3000)</script>" : ""}</body></html>`;
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.mode === "navigate") e.respondWith(fetch(e.request).catch(() => new Response(SIN_RED, { headers: { "Content-Type": "text/html; charset=utf-8" } })));
});
