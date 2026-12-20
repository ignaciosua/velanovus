# El Chrome o Chromium instalado en el equipo, sin ventana y SIN red: graba escenas 3D (graba3d.py). El código que abre lo escribió el modelo:
# caja de arena del navegador encendida y toda petición que no sea el propio archivo se corta.
import os, shutil
NOMBRES = ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser", "microsoft-edge-stable", "brave-browser")
ARGS = ["--autoplay-policy=no-user-gesture-required", "--ignore-gpu-blocklist", "--enable-unsafe-swiftshader",
        # sin red tambien para lo que page.route no ve (WebSocket, WebRTC): todo va a un proxy muerto y sin DNS
        "--proxy-server=127.0.0.1:9", "--proxy-bypass-list=<-loopback>", "--host-resolver-rules=MAP * ~NOTFOUND", "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"]
GPU = ["--use-angle=vulkan", "--enable-features=Vulkan"]

def ruta():
    e = os.environ.get("VELANOVUS_CHROME")
    return (e if os.access(e, os.X_OK) else None) if e else next((r for n in NOMBRES if (r := shutil.which(n))), None)

def abre(p, gpu=False): return p.chromium.launch(executable_path=ruta(), args=ARGS + (GPU if gpu else []), chromium_sandbox=True)

def pagina(nav, archivo, ancho, alto, antes=""):   # -> (página lista para goto, url): sin red ni otros file://
    url = "file://" + os.path.realpath(archivo); pg = nav.new_page(viewport={"width": ancho, "height": alto})
    pg.route("**/*", lambda r: r.continue_() if r.request.url == url or r.request.url.startswith(("data:", "blob:", "about:")) else r.abort())
    if antes: pg.add_init_script(antes)
    return pg, url
