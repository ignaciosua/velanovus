const ES = /^es\b/i.test((navigator.languages || [navigator.language])[0] || "");
const [L, TIT, TXT, BOT] = ES ? ["es", "Sin conexión", "Velanovus necesita internet. Revisa tu conexión e inténtalo de nuevo.", "Reintentar"]
  : ["en", "No connection", "Velanovus needs the internet. Check your connection and try again.", "Retry"];
const SIN_RED = `<!doctype html><html lang="${L}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Velanovus</title>
<body style="margin:0;min-height:100vh;display:grid;place-items:center;background:#000;color:#fff;font:18px system-ui,sans-serif;text-align:center;padding:24px">
<div><p style="font-size:22px;font-weight:600">${TIT}</p><p>${TXT}</p>
<button onclick="location.reload()" style="font:inherit;padding:10px 22px;border-radius:10px;border:2px solid #fff;background:#fff;color:#000">${BOT}</button></div></body></html>`;
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  if (e.request.mode === "navigate") e.respondWith(fetch(e.request).catch(() => new Response(SIN_RED, { headers: { "Content-Type": "text/html; charset=utf-8" } })));
});
