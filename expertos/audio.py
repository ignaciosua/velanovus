# Ayudas de audio para los expertos: leer cualquier formato (ffmpeg) y partir una grabación larga en sus silencios.
import os, subprocess, numpy as np
SR = 16000
def lee(ruta, sr=SR):   # cualquier formato -> float32 mono
    if not os.path.isfile(ruta): raise ValueError("no encontré ese audio")
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", os.path.abspath(ruta), "-f", "f32le", "-ac", "1", "-ar", str(sr), "-"], capture_output=True)
    if r.returncode or not r.stdout: raise ValueError("no pude leer el audio: el archivo no tiene sonido o está dañado")
    return np.frombuffer(r.stdout, np.float32)
def ondas(audios):   # rutas u ondas -> lista de float32 a 16 kHz
    if isinstance(audios, str) or (isinstance(audios, np.ndarray) and audios.ndim == 1): audios = [audios]
    return [lee(a) if isinstance(a, str) else np.asarray(a, np.float32).reshape(-1) for a in audios]
def cortes(w, minimo=12.0, maximo=18.0):   # inicios de trozo: el punto de menor energía (ventanas de 10 ms) entre minimo y maximo segundos
    e = np.convolve((w[: len(w) // 160 * 160].reshape(-1, 160) ** 2).mean(1), np.ones(20) / 20, "same"); C, i = [0], 0
    while len(w) / SR - i / 100 > maximo: i += int(minimo * 100) + int(np.argmin(e[i + int(minimo * 100): i + int(maximo * 100)])); C.append(i * 160)
    return C + [len(w)]
VIDEO = (".mp4", ".mkv", ".mov", ".webm", ".avi")
def codifica(entrada, sal, plazo=600):   # video H.264 con NVENC; sin GPU libre (o un video diminuto), x264 en el CPU
    for cv in (["h264_nvenc", "-preset", "p4", "-cq", "23"], ["libx264", "-preset", "veryfast", "-crf", "23"]):
        if subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-y", *entrada, "-c:v", *cv, "-pix_fmt", "yuv420p", sal], capture_output=True, timeout=plazo).returncode == 0: return sal
    raise RuntimeError(f"ffmpeg no pudo escribir {os.path.basename(sal)}")
def archivo(w, jaula, carpeta):   # una onda suelta -> .wav en la carpeta del cliente
    import tempfile, soundfile as sf, programas.archivos as A
    d = os.path.join(jaula or tempfile.mkdtemp(prefix="velanovus_"), carpeta); os.makedirs(d, exist_ok=True); f = A._libre(os.path.join(d, "audio.wav")); sf.write(f, np.asarray(w, np.float32).reshape(-1), SR); return f
if __name__ == "__main__":
    w = 0.1 * np.random.default_rng(0).standard_normal(40 * SR).astype(np.float32); w[15 * SR:15 * SR + 8000] = 0
    c = cortes(w); assert c[0] == 0 and c[-1] == len(w) and 15 <= c[1] / SR <= 15.5 and all(b - a <= 18 * SR for a, b in zip(c, c[1:])), c
    print("ok audio")
