# Graba una escena 3D (pagina ya armada: three.js + modelos + modelos3d.js) como video de cine. window.CINE = {dur}: modelos3d.js mueve la camara y pone el
# pase de cine; MediaRecorder graba el lienzo en tiempo real y ffmpeg lo pasa a H.264 recortado a 21:9. Uso: python graba3d.py pagina.html salida.mp4 [segundos]
# ponytail: graba en tiempo real: sin GPU baja a 720p y el movimiento puede verse a saltos; cuadro por cuadro si hiciera falta
import base64, os, subprocess, sys, tempfile
import navegador

def filtro_21x9(w, h):   # recorte centrado a 21:9 con lados pares (H.264 los pide)
    a = min(h, int(w * 9 / 21)) // 2 * 2
    return f"crop={w // 2 * 2}:{a}:0:{(h - a) // 4 * 2}"

def graba(pagina, salida, dur=10, espera_max=120):
    from playwright.sync_api import sync_playwright
    gpu = os.path.exists("/dev/nvidia0") and os.environ.get("CUDA_VISIBLE_DEVICES") != ""; ancho, alto = (1920, 1080) if gpu else (1280, 720)
    with sync_playwright() as p:
        nav = navegador.abre(p, gpu)
        try:
            pg, url = navegador.pagina(nav, pagina, ancho, alto, f"window.CINE = {{dur: {float(dur)}}}")
            errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:200])); pg.goto(url)
            pg.wait_for_function("() => window.__cine && window.__cine.listo", timeout=espera_max * 1000)
            datos, w, h = pg.evaluate("""dur => new Promise((ok, mal) => { const c = [...document.querySelectorAll('canvas')].sort((a, b) => b.width * b.height - a.width * a.height)[0];
                const r = new MediaRecorder(c.captureStream(30), { mimeType: 'video/webm;codecs=vp9', videoBitsPerSecond: 12e6 }), partes = [];
                r.ondataavailable = e => partes.push(e.data); r.onerror = e => mal(String(e.error));
                r.onstop = () => { const f = new FileReader(); f.onload = () => ok([f.result.split(',')[1], c.width, c.height]); f.readAsDataURL(new Blob(partes)); };
                r.start(1000); setTimeout(() => r.stop(), dur * 1000); })""", float(dur))
        finally: nav.close()
    with tempfile.TemporaryDirectory() as d:
        open(f"{d}/v.webm", "wb").write(base64.b64decode(datos))
        for i, cod in enumerate([["h264_nvenc", "-preset", "p5", "-b:v", "8M"]] * gpu + [["libx264", "-preset", "veryfast", "-crf", "20"]]):
            r = subprocess.run(["ffmpeg", "-nostdin", "-y", "-loglevel", "error", "-i", f"{d}/v.webm", "-vf", filtro_21x9(w, h), "-c:v", *cod, "-pix_fmt", "yuv420p", "-movflags", "+faststart", salida], capture_output=True, text=True, timeout=300)
            if r.returncode == 0: return errs
    raise RuntimeError("ffmpeg: " + r.stderr[-400:])

if __name__ == "__main__":
    if sys.argv[1:] == ["--prueba"]:
        assert filtro_21x9(1920, 1080) == "crop=1920:822:0:128" and filtro_21x9(1281, 721) == "crop=1280:548:0:86"
        import http.server, threading; s = http.server.HTTPServer(('127.0.0.1', 0), http.server.SimpleHTTPRequestHandler); threading.Thread(target=s.serve_forever, daemon=True).start()
        with tempfile.TemporaryDirectory() as d:   # una página mínima que además intenta salir a la red: solo avanza si no puede
            open(f"{d}/a.html", "w").write("""<canvas width=320 height=240></canvas><script>const x = document.querySelector('canvas').getContext('2d'); let n = 0;
                fetch('URL', {mode: 'no-cors'}).then(() => { throw new Error('hay red') }, () => window.__cine = { listo: true });
                setInterval(() => { x.fillStyle = `hsl(${n++ * 9} 80% 50%)`; x.fillRect(0, 0, 320, 240); }, 33)</script>""".replace("URL", f"http://127.0.0.1:{s.server_port}/"))
            assert graba(f"{d}/a.html", f"{d}/a.mp4", 2) == [] and os.path.getsize(f"{d}/a.mp4") > 1000
        print("ok graba3d")
    else:
        if e := graba(sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 10): print("errores de la página:", *e, file=sys.stderr)
