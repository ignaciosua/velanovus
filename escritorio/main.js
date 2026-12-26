// Velanovus como app de escritorio: una ventana sobre el servidor local (http://127.0.0.1:…), que arranca scripts/app.
// La página no tiene Node (sandbox, contextIsolation); solo navega dentro del servidor local, lo demás se abre en el navegador.
const { app, BrowserWindow, dialog, ipcMain, nativeTheme, Notification, shell, session } = require("electron");
const path = require("node:path");

const url = (process.argv.find(a => a.startsWith("--url=")) || "").slice(6);
const origen = (() => { try { const u = new URL(url); return /^(127\.0\.0\.1|localhost)$/.test(u.hostname) && u.protocol === "http:" ? u.origin : ""; } catch { return ""; } })();
const prueba = process.env.VELANOVUS_APP_PRUEBA === "1";   // scripts_test: abre, cuenta y cierra
let ventana = null;

if (!origen) { console.error("uso: electron escritorio --url=http://127.0.0.1:PUERTO"); app.exit(2); }
if (!prueba && !app.requestSingleInstanceLock()) app.exit(0);   // ya abierta: la otra instancia se enfoca
app.on("second-instance", () => { if (ventana) { if (ventana.isMinimized()) ventana.restore(); ventana.focus(); } });

const propio = u => { try { return new URL(u).origin === origen; } catch { return false; } };
const fuera = u => { if (/^https?:\/\//.test(u)) shell.openExternal(u); };

ipcMain.handle("elige-carpeta", async e => {
  if (!propio(e.senderFrame.url)) return "";
  const es = /^es/i.test(app.getLocale()) || /^es/i.test(await e.sender.executeJavaScript("localStorage.idioma || ''").catch(() => ""));
  const r = await dialog.showOpenDialog(ventana, { title: es ? "Elige la carpeta para el agente" : "Choose the folder for the agent",
    buttonLabel: es ? "Usar esta carpeta" : "Use this folder", defaultPath: app.getPath("home"), properties: ["openDirectory", "createDirectory"] });
  return r.canceled ? "" : r.filePaths[0];
});

const avisados = new Set();   // una notificación por aviso mientras la app está abierta
ipcMain.on("avisa", (e, titulo, texto) => {
  if (!propio(e.senderFrame.url) || typeof titulo !== "string" || typeof texto !== "string" || avisados.size >= 200 || avisados.has(titulo) || !Notification.isSupported()) return;
  avisados.add(titulo);
  const n = new Notification({ title: titulo.slice(0, 80), body: texto.slice(0, 200), icon: path.join(__dirname, "..", "icono.png") });
  n.on("click", () => { if (ventana) { ventana.show(); ventana.focus(); } });
  n.show();
});

app.whenReady().then(() => {
  // micrófono (voz) y portapapeles solo para el servidor local; lo demás, no
  session.defaultSession.setPermissionRequestHandler((wc, permiso, ok, d) =>
    ok(propio(d.requestingUrl || wc.getURL()) && ["media", "clipboard-sanitized-write", "notifications", "fullscreen"].includes(permiso)));
  ventana = new BrowserWindow({
    width: 1200, height: 820, show: !prueba, title: "Velanovus", backgroundColor: nativeTheme.shouldUseDarkColors ? "#000000" : "#ffffff", autoHideMenuBar: true,
    icon: path.join(__dirname, "..", "icono.png"),
    webPreferences: { preload: path.join(__dirname, "preload.js"), sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false },
  });
  const wc = ventana.webContents;
  wc.setWindowOpenHandler(({ url: u }) => { fuera(u); return { action: "deny" }; });
  wc.on("will-navigate", (e, u) => { if (!propio(u)) { e.preventDefault(); fuera(u); } });
  wc.on("will-redirect", (e, u) => { if (!propio(u)) e.preventDefault(); });
  if (prueba) wc.once("did-finish-load", async () => {
    const r = await wc.executeJavaScript("JSON.stringify({titulo: document.title, carpetas: typeof window.velanovusApp?.eligeCarpeta, avisa: typeof window.velanovusApp?.avisa, node: typeof require})");
    console.log("prueba " + r);
    app.exit(0);
  });
  ventana.loadURL(url);
});
app.on("window-all-closed", () => app.quit());
