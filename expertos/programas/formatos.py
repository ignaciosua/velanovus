# Experto PROGRAMA formatos: convierte archivos de imagen (PIL) y de audio (soundfile; ffmpeg para mp3/m4a/opus) a otro formato.
import shutil, os, subprocess, tempfile, numpy as np, soundfile as sf
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
DESCRIPCION = "Convertir archivos de formato: imagenes (png, jpg, webp, bmp, tiff, gif) y audio (wav, flac, ogg, mp3, m4a, opus). Guarda el archivo nuevo junto al original."
ENTRADA = {"rutas": "archivos ADJUNTOS a convertir: una ruta (texto) o lista de rutas (datos)", "a": "formato destino, p. ej. 'png', 'jpg', 'wav', 'mp3'"}
SALIDA = "rutas de los archivos convertidos"
PERFIL = "e/s"
LOTES, REPETICIONES = (1, 10, 100), 5
EJEMPLOS = ["convierte esta imagen a png", "pasa el audio a mp3", "cambia estas fotos a jpg"]
IMG = {"png": "PNG", "jpg": "JPEG", "jpeg": "JPEG", "webp": "WEBP", "bmp": "BMP", "tiff": "TIFF", "gif": "GIF"}
AUD = {"wav": "WAV", "flac": "FLAC", "ogg": "OGG"}   # el resto (mp3, m4a, opus) con ffmpeg
PERMITIDOS = set(IMG) | set(AUD) | {"mp3", "m4a", "opus", "aac", "aiff", "mp4", "webm", "mkv", "mov"}
def _archivo(x):
    x = np.asarray(x); d = tempfile.mkdtemp(prefix="formatos_")
    if x.ndim >= 2:
        r = f"{d}/imagen.png"; Image.fromarray(x if x.dtype == np.uint8 else (np.clip(x, 0, 1) * 255).astype(np.uint8)).save(r)
    else: r = f"{d}/audio.wav"; sf.write(r, x.astype(np.float32), 16000)
    return r
def _lista(rutas):   # una ruta, una lista de rutas, una imagen o audio suelto, o un lote de imagenes
    if isinstance(rutas, str) or isinstance(rutas, np.ndarray) and rutas.ndim in (1, 2, 3) and rutas.dtype != object: return [rutas]
    return list(rutas)
def uno(ruta, a):
    if not isinstance(ruta, str): ruta = _archivo(ruta)
    a = str(a).lower().strip().lstrip(".")
    if a not in PERMITIDOS: raise ValueError(f"formatos: formato destino no soportado: {a}")
    sal = os.path.splitext(ruta)[0] + "." + a
    if a in IMG:
        im = Image.open(ruta); im = im.convert("RGB") if a in ("jpg", "jpeg") and im.mode not in ("RGB", "L") else im; im.save(sal, IMG[a])
    elif a in AUD and os.path.splitext(ruta)[1].lower().lstrip(".") in (*AUD, "aiff"):
        x, sr = sf.read(ruta, dtype="float32", always_2d=True); sf.write(sal, x, sr, format=AUD[a])
    elif not shutil.which("ffmpeg"): raise ValueError("formatos: para convertir este audio hace falta ffmpeg (sudo apt install ffmpeg)")
    else: subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-protocol_whitelist", "file,pipe", "-y", "-i", ruta, "-t", "7200", sal], check=True, timeout=300)
    return sal
def cpu_secuencial(rutas, a): return [uno(r, a) for r in _lista(rutas)]
_pool = ThreadPoolExecutor(8)
def cpu_hilos(rutas, a): rutas = _lista(rutas); return list(_pool.map(uno, rutas, [a] * len(rutas)))   # PIL, libsndfile y ffmpeg sueltan el GIL
VARIANTES = {"cpu-secuencial": cpu_secuencial, "cpu-hilos": cpu_hilos}
def ejemplos(n, semilla=0):
    g = np.random.default_rng(semilla); rutas = []; _dir = ejemplos.__dict__.setdefault("dir", tempfile.mkdtemp(prefix="formatos_"))   # solo al probar, no al importar
    for i in range(n):
        r = f"{_dir}/s{semilla}_{n}_{i}"
        if semilla % 2: r += ".wav"; os.path.exists(r) or sf.write(r, (0.3 * np.sin(np.arange(16000) * g.uniform(0.01, 0.3))).astype(np.float32), 16000)
        else: r += ".png"; os.path.exists(r) or Image.fromarray(g.integers(0, 256, (240, 320, 3), dtype=np.uint8)).save(r)
        rutas.append(r)
    return dict(rutas=rutas, a=["flac", "ogg"][semilla // 2 % 2] if semilla % 2 else ["webp", "jpg"][semilla // 2 % 2])
def chequea(salida, rutas, a):   # existe, tiene la extension pedida y el contenido corresponde (mismo tamano de imagen; audio sin perdida igual)
    for s, r in zip(salida, rutas):
        if not (os.path.exists(s) and s.endswith("." + a)): return False
        if r.endswith(".png"):
            if Image.open(s).size != Image.open(r).size: return False
        elif a == "flac" and not np.array_equal(sf.read(s, dtype="int16")[0], sf.read(r, dtype="int16")[0]): return False
        elif a != "flac" and len(sf.read(s)[0]) != len(sf.read(r)[0]): return False
    return len(salida) == len(rutas)
if __name__ == "__main__":
    for s in range(4): p = ejemplos(5, s); assert chequea(cpu_secuencial(**p), **p) and chequea(cpu_hilos(**p), **p), s
    p = ejemplos(1, 1); assert uno(p["rutas"][0], "mp3").endswith(".mp3") and os.path.getsize(p["rutas"][0][:-4] + ".mp3") > 1000   # ruta ffmpeg
    print("OK formatos")
