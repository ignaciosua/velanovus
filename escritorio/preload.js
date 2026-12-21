// Lo único que la página recibe de la app: el selector de carpetas y las notificaciones del sistema. Nada de Node.
const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("velanovusApp", {
  eligeCarpeta: () => ipcRenderer.invoke("elige-carpeta"),
  avisa: (titulo, texto) => ipcRenderer.send("avisa", String(titulo), String(texto)),   // versión nueva: notificación del sistema
});
