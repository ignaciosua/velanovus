# Experto EXTERNO comprime: cada archivo con el método que le conviene. Biblioteca estándar, Pillow y ffmpeg; el original no se toca.
import json, os, shutil, subprocess, sys, tarfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DESCRIPCION = "Compresor de archivos: comprime audio, imagenes, video, documentos o carpetas eligiendo el mejor metodo para cada tipo (Opus, FLAC, AVIF, WebP, AV1, zip, tar.xz). Modos: equilibrado, maximo o sin perdida."
ENTRADA = {"rutas": "archivos o carpetas ADJUNTOS a comprimir: una ruta (texto) o lista de rutas (datos)", "modo": "'equilibrado' (por defecto), 'maximo' o 'sin_perdida'", "formato": "'zip' para juntar todo en un zip (opcional)"}
SALIDA = "por archivo: ruta comprimida, metodo, bytes antes y despues, y por que se eligio"
POR_ELEMENTO = False
JAULA = True
IMAGEN = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}; AUDIO = {".wav", ".flac", ".mp3", ".ogg", ".opus", ".m4a", ".aac", ".wma", ".aiff"}; VIDEO = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv", ".wmv", ".m4v"}
YA = {".zip", ".zst", ".7z", ".gz", ".xz", ".bz2", ".rar", ".tgz", ".avif", ".docx", ".xlsx", ".pptx", ".odt", ".epub", ".apk", ".jar"}
MAX_GB = 2
def hojas(r):   # (archivo, nombre dentro del paquete); sin enlaces: podrían apuntar fuera de la carpeta
    if os.path.isfile(r) and not os.path.islink(r): yield r, os.path.basename(r)
    for d, _, fs in os.walk(r): yield from ((os.path.join(d, f), os.path.relpath(os.path.join(d, f), os.path.dirname(r.rstrip("/")))) for f in sorted(fs) if not os.path.islink(os.path.join(d, f)))
def pesa(r): return sum(os.path.getsize(f) for f, _ in hojas(r))
def _ff(r, sal, *a):
    if not shutil.which("ffmpeg"): raise ValueError("para comprimir audio o video hace falta ffmpeg")
    return subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-y", "-i", r, *a, sal], capture_output=True, timeout=3600, env=os.environ | {"SVT_LOG": "1"}).returncode == 0
def paquete(rutas, sal, modo):
    if sal.endswith(".zip"):
        vistos = set()
        with zipfile.ZipFile(sal, "w", zipfile.ZIP_DEFLATED, compresslevel=9 if modo == "maximo" else 6) as z:
            for r in rutas:
                for f, n in hojas(r):
                    b, e = os.path.splitext(n); k = 1
                    while n in vistos: n = f"{b} ({k}){e}"; k += 1
                    vistos.add(n); z.write(f, n)
        return "zip (se abre en cualquier equipo)"
    with tarfile.open(sal, "w:xz", preset=9) as t: [t.add(f, n, recursive=False) for r in rutas for f, n in hojas(r)]
    return "tar.xz (mas lento, mas chico)"
def _audio(r, modo, base):
    if modo == "sin_perdida": return (s := base + ".flac"), _ff(r, s, "-vn", "-c:a", "flac", "-compression_level", "8"), "FLAC (sin perdida)"
    musica = True
    try:
        import modelos
        if modelos.instalado("sonidos_ast"): import audio, orquesta; p = dict(orquesta.llama("sonidos", audios=[audio.lee(r)[:30 * 16000]], n=20)[0]); musica = p.get("Music", 0) >= p.get("Speech", 0)
    except Exception as e: print(f"comprime: no supe si es voz o musica ({e})", file=sys.stderr)
    k = {(True, "equilibrado"): "96k", (True, "maximo"): "48k", (False, "equilibrado"): "32k", (False, "maximo"): "16k"}[musica, modo]
    return (s := base + ".opus"), _ff(r, s, "-vn", "-c:a", "libopus", "-b:a", k, *([] if musica else ["-ac", "1"])), f"{'musica' if musica else 'voz'} -> Opus {k[:-1]} kbps"
def _imagen(r, modo, base):
    from PIL import Image, ImageOps, features
    with Image.open(r) as im:
        if getattr(im, "n_frames", 1) > 1: return r, False, ""   # animada: no se toca
        icc = im.info.get("icc_profile"); im = ImageOps.exif_transpose(im); im = im if im.mode in ("RGB", "RGBA") else im.convert("RGBA" if "A" in im.mode or "transparency" in im.info else "RGB"); x = {"icc_profile": icc} if icc else {}
        if modo == "sin_perdida": im.save(s := base + ".webp", lossless=True, quality=80, method=4, **x); return s, True, "WebP sin perdida"
        if features.check("avif"): q = 45 if modo == "maximo" else 63; im.save(s := base + ".avif", quality=q, speed=6, **x); return s, True, f"AVIF calidad {q}"
        q = 50 if modo == "maximo" else 78; im.save(s := base + ".webp", quality=q, method=5, **x); return s, True, f"WebP calidad {q}"
def _video(r, modo, base):
    if modo == "sin_perdida": return r, False, ""
    s = base + ".mp4"; a = ["-c:a", "aac", "-b:a", "96k", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]
    if modo == "equilibrado" and _ff(r, s, "-c:v", "av1_nvenc", "-preset", "p5", "-cq", "40", *a): return s, True, "AV1 en la GPU"
    return s, _ff(r, s, "-c:v", "libsvtav1", "-crf", "45" if modo == "maximo" else "36", "-preset", "8", *a) or _ff(r, s, "-c:v", "libx264", "-crf", "30" if modo == "maximo" else "26", "-preset", "medium", *a), "AV1 o H.264 en el CPU"
def uno(r, modo, carpeta):
    import programas.archivos as A
    r = r.rstrip("/"); e = os.path.splitext(r)[1].lower() if os.path.isfile(r) else ""; b0 = pesa(r); t = "carpeta" if os.path.isdir(r) else "imagen" if e in IMAGEN else "audio" if e in AUDIO else "video" if e in VIDEO else "otro"
    igual = lambda por: dict(ruta=r, salida=r, metodo="sin cambio: " + por, bytes_antes=b0, bytes_despues=b0, tipo=t)
    if e in YA: return igual("ya esta comprimido")
    tmp = os.path.join(carpeta, f".comprime-{os.getpid()}"); sal = ""
    try:
        if t in ("imagen", "audio", "video"): sal, ok, met = {"imagen": _imagen, "audio": _audio, "video": _video}[t](r, modo, tmp)
        else: sal = tmp + (".tar.xz" if modo == "maximo" else ".zip"); met = paquete([r], sal, modo); ok = True
        if not ok or os.path.getsize(sal) > .97 * b0: return igual("comprimirlo otra vez no ahorra" if ok or sal == r else "no pude convertirlo")
        fin = A._libre(os.path.join(carpeta, os.path.splitext(os.path.basename(r))[0] + sal[len(tmp):])); os.replace(sal, fin); return dict(ruta=r, salida=fin, metodo=met, bytes_antes=b0, bytes_despues=os.path.getsize(fin), tipo=t)
    finally:
        if sal and sal != r and os.path.exists(sal): os.remove(sal)
MODOS = {"maxima": "maximo", "max": "maximo", "maximo": "maximo", "sin perdida": "sin_perdida", "sinperdida": "sin_perdida", "sin_perdida": "sin_perdida"}
def usa(rutas, modo="equilibrado", formato=None, jaula=None):
    import programas.archivos as A
    rutas = [str(r) for r in ([rutas] if isinstance(rutas, str) else rutas)]
    if (b := sum(map(pesa, rutas))) > MAX_GB * 2**30: raise PermissionError(f"Son {b / 2**30:.1f} GB y el límite por pedido es {MAX_GB} GB: elige archivos o una carpeta más chica.")
    modo = MODOS.get(str(modo).lower(), "equilibrado"); c = os.path.join(jaula, "comprimidos") if jaula else os.path.dirname(os.path.abspath(rutas[0])); os.makedirs(c, exist_ok=True)
    if formato:
        s = A._libre(os.path.join(c, (os.path.splitext(os.path.basename(rutas[0].rstrip("/")))[0] if len(rutas) == 1 else "archivos") + ".zip")); met = paquete(rutas, s, modo); return [dict(ruta=", ".join(map(os.path.basename, rutas)), salida=s, metodo=met, bytes_antes=b, bytes_despues=os.path.getsize(s), tipo="paquete")]
    return [uno(r, modo, c) for r in rutas]
if __name__ == "__main__":
    import tempfile, numpy as np
    from PIL import Image
    import descomprime as DE
    with tempfile.TemporaryDirectory() as t:
        Image.fromarray(np.random.default_rng(0).integers(0, 256, (40, 60, 3), np.uint8)).resize((600, 400), Image.BICUBIC).save(f"{t}/foto.png"); os.makedirs(f"{t}/docs/sub")
        for n in ("docs/a.txt", "docs/sub/b.txt", "datos.csv"): open(f"{t}/{n}", "w").write("hola, mundo\n" * 5000)
        os.symlink("/etc/passwd", f"{t}/docs/enlace"); original = open(f"{t}/datos.csv", "rb").read()
        for m in ("equilibrado", "maximo", "sin perdida"):
            for r in usa([f"{t}/datos.csv", f"{t}/docs", f"{t}/foto.png"], m, jaula=t): assert r["salida"] != r["ruta"] and r["bytes_despues"] < r["bytes_antes"], r
        z = usa([f"{t}/datos.csv", f"{t}/docs", f"{t}/docs/a.txt"], formato="zip", jaula=t)[0]["salida"]; assert zipfile.ZipFile(z).namelist() == ["datos.csv", "docs/a.txt", "docs/sub/b.txt", "a.txt"], zipfile.ZipFile(z).namelist()
        for p in (z, usa(f"{t}/docs", "maximo", jaula=t)[0]["salida"]): d = DE.usa(p, jaula=t)[0]["salida"]; assert open(f"{d}/docs/sub/b.txt", "rb").read() == original and not os.path.lexists(f"{d}/docs/enlace")
        assert usa(z, jaula=t)[0]["metodo"].startswith("sin cambio") and open(f"{t}/datos.csv", "rb").read() == original and not [f for f in os.listdir(f"{t}/comprimidos") if f.startswith(".")]
        if shutil.which("ffmpeg"):
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=440:duration=3", "-f", "lavfi", "-i", "testsrc=duration=3:size=640x360", "-c:v", "mjpeg", "-q:v", "2", f"{t}/v.avi", "-map", "0:a", f"{t}/s.wav"], check=True)
            for r in usa([f"{t}/s.wav", f"{t}/v.avi"], jaula=t): assert r["bytes_despues"] < r["bytes_antes"] / 2, r
    print("ok comprime")
