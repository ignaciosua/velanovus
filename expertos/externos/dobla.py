# Experto EXTERNO dobla: futo (tiempos por palabra) -> traduce -> habla -> mezcla con el fondo (separa_musica) -> ffmpeg. Todo local.
import os, subprocess, sys, numpy as np
DESCRIPCION = ("Doblaje: traduce la voz de un video o audio (espanol <-> ingles) y la reemplaza por una voz sintetica en el otro idioma, en los mismos tiempos y "
               "conservando la musica y el ambiente de fondo. Devuelve el video doblado (con el audio original como segunda pista).")
ENTRADA = {"rutas": "videos o audios ADJUNTOS a doblar (ruta o lista de rutas: datos)", "a": "idioma del doblaje: 'es' o 'en' (opcional; por defecto el otro)",
           "idioma": "idioma hablado en el original: 'es', 'en' o 'auto' (opcional)", "voz": "'mujer' u 'hombre' (opcional)", "fondo": "True: conserva musica y ambiente (por defecto)"}
SALIDA = "ruta del video (o audio) doblado"
POR_ELEMENTO = False
JAULA = True
MAX_MIN = 30    # más largo: rechazo claro
VEL_MAX = 1.6   # la frase sintetizada se acelera hasta esto para caber en su hueco; si aun no cabe, se recorta con fundido
SR = 16000
def coloca(n, inicios, audios):
    pista = np.zeros(n, np.float32)
    for a, b, x in zip(inicios, inicios[1:] + [n / SR], audios):
        i, hueco = int(a * SR), max(1, int(b * SR) - int(a * SR)); x = x[:hueco].copy()
        if len(x) == hueco and len(x) > 320: x[-320:] *= np.linspace(1, 0, 320, dtype=np.float32)
        pista[i:i + len(x)] += x[:max(0, n - i)]
    return pista
def ambiente(w):   # música y ambiente sin la voz, en trozos de 3 min con 1 s de fundido
    import separa_musica
    T, S = 180 * SR, SR; out = np.zeros(len(w), np.float32); peso = np.zeros(len(w), np.float32)
    for a in range(0, len(w), T):
        b = min(len(w), a + T + S); f = np.asarray(separa_musica.usa([w[a:b]], fuente="musica")[0], np.float32)[:b - a]; v = np.ones(len(f), np.float32); s = min(S, len(f))
        if a: v[:s] = np.linspace(0.001, 1, s)
        if b < len(w): v[-s:] = np.linspace(1, 0.001, s)
        out[a:a + len(f)] += f * v; peso[a:a + len(f)] += v
    return out / np.maximum(peso, 1e-6)
def dobla(w, a, idioma, voz, con_fondo):
    import futo, traduce, habla, subtitula
    ii = futo.detecta([w])[0] if idioma in (None, "auto") else ("en" if str(idioma).lower()[:2] in ("en", "in") else "es")
    a = traduce._codigo(a) if a else {"es": "en", "en": "es"}[ii]
    if a not in ("es", "en"): raise ValueError(f"el doblaje es solo en español o inglés (pediste: {a}); para otro idioma pide subtítulos")
    C = subtitula.cortes(futo.usa([w], tiempos=True, idioma=ii)[0])
    if not C: raise ValueError("no se oye voz: no hay nada que doblar")
    tr = traduce.usa([t for _, _, t in C], a, ii) if a != ii else [t for _, _, t in C]
    X = list(habla.usa(tr, voz, idioma=a)); ini = [x for x, _, _ in C]
    for k, (s, x) in enumerate(zip(ini[1:] + [len(w) / SR], X)):   # no cabe en su hueco: otra vez, más rápido
        hueco = max(0.2, s - ini[k])
        if len(x) / SR > hueco * 1.02: X[k] = habla.usa([tr[k]], voz, velocidad=min(VEL_MAX, len(x) / SR / hueco * 1.05), idioma=a)[0]
    import orquesta
    m = coloca(len(w), ini, X) + (ambiente(w) if con_fondo and not orquesta.faltan("separa_musica") else 0)
    return m / max(1.0, float(np.abs(m).max()) / 0.98), a, tr
def usa(rutas, a=None, idioma="auto", voz="mujer", fondo=True, jaula=None):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import audio, soundfile as sf, programas.archivos as A
    rutas = [rutas] if isinstance(rutas, str) or (isinstance(rutas, np.ndarray) and rutas.ndim == 1) else list(rutas); out = []
    for r in rutas:
        if not isinstance(r, str): r = audio.archivo(r, jaula, "doblajes")
        w = audio.lee(r)
        if len(w) > (MAX_MIN * 60 + 1) * SR: raise ValueError(f"el audio dura {len(w) / SR / 60:.0f} min; para doblar, máximo {MAX_MIN} min")
        d, cod, _ = dobla(w, a, idioma, voz, str(fondo).lower() not in ("false", "0", "no")); base = os.path.splitext(r)[0]; wav = A._libre(f"{base}.doblado.{cod}.wav"); sf.write(wav, d, SR)
        if not r.lower().endswith(audio.VIDEO): out.append(wav); continue
        sal = A._libre(f"{base}.doblado.{cod}.mp4"); pon = lambda *v: subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-y", "-i", r, "-i", wav, "-map", "0:v:0", "-map", "1:a:0", "-map", "0:a:0?", *v,
            "-c:a", "aac", "-b:a", "160k", "-disposition:a:0", "default", "-disposition:a:1", "0", "-movflags", "+faststart", sal], check=True, timeout=1800, capture_output=True)
        try:   # la imagen va sin recodificar; si el códec no cabe en un mp4, x264
            try: pon("-c:v", "copy")
            except subprocess.CalledProcessError: pon("-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p")
        finally: os.remove(wav)
        out.append(sal)
    return out
if __name__ == "__main__":
    sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]; import audio, futo, habla, json, re, tempfile, time
    p = coloca(SR * 2, [0.0, 1.0], [np.ones(SR * 3, np.float32), np.ones(100, np.float32)]); assert len(p) == 2 * SR and p[SR // 2] == 1 and p[SR - 1] == 0 and p[SR + 50] == 1 and p[SR + 200] == 0
    if not habla.disponible() or {"es", "en"} - set(futo.instalados()): print("ok dobla (sin voz o sin futo: solo los tiempos)"); raise SystemExit
    with tempfile.TemporaryDirectory() as d:
        w = habla.usa(["Good morning everyone. The weather is very nice today, so we are going to walk in the park with our dog."])[0]; w = np.concatenate([w, np.zeros(SR, np.float32)])
        a = audio.archivo(w + 0.03 * np.sin(2 * np.pi * 220 * np.arange(len(w)) / SR).astype(np.float32), d, "a"); v = d + "/a/v.mp4"; audio.codifica(["-f", "lavfi", "-i", f"color=c=navy:s=320x240:d={len(w) / SR:.2f}", "-i", a, "-c:a", "aac", "-shortest"], v)
        t = time.time(); q = usa(v, "es")[0]; t = time.time() - t
        s = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", q], capture_output=True, text=True).stdout)["streams"]; assert [x["codec_type"] for x in s] == ["video", "audio", "audio"], s
        o = audio.lee(q); assert abs(len(o) - len(w)) < SR; e = futo.usa([o], idioma="es")[0].lower(); assert len(set(re.findall(r"\w+", e)) & {"buenos", "días", "parque", "perro", "tiempo", "hoy", "caminar"}) >= 4, e
    habla.apaga(); print(f"ok dobla ({len(w) / SR:.0f} s en {t:.0f} s): {e}")
