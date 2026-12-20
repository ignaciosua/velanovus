# Experto EXTERNO habla: Kokoro-82M (Apache-2.0) con un segundo llama-server en el CPU (POST /tts).
# Arranca con la primera frase y se apaga tras 10 minutos sin uso. El español pasa antes por expertos/fonetica.py.
import json, os, re, secrets, socket, subprocess, sys, threading, time, urllib.request
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Sintesis de voz en espanol o ingles (Kokoro): convierte texto en audio hablado (lee en voz alta, narra, genera la voz de un mensaje, doblaje), con voz de mujer o de hombre."
ENTRADA = {"textos": "textos a DECIR en voz alta (lista de str)", "voz": "'mujer' u 'hombre' (opcional)", "velocidad": "1.0 normal (opcional)",
           "idioma": "'es', 'en' (ingles americano) o 'auto' (por defecto: el del texto) (opcional)",
           "pausas": "solo la voz del chat (/v1/habla): True acorta los silencios a los de una persona; no lo uses en planes (doblaje y videos necesitan los tiempos tal cual)"}
SALIDA = "por texto un audio (arreglo float32 a 16 kHz)"
POR_ELEMENTO = True
VOCES = {"es": {"mujer": "ef_dora", "hombre": "em_alex"}, "en": {"mujer": "af_heart", "hombre": "am_michael"}}
OCIO, TROZO = 600, 380   # segundos sin uso antes de apagarse; fonemas por petición (la red acepta 510)
_s, _uno = {}, threading.Lock()

def archivos():   # los del ajuste tts_model/tts_mmproj o los de scripts/models
    import modelos
    a = os.environ.get("VELANOVUS_TTS_MODEL"), os.environ.get("VELANOVUS_TTS_MMPROJ")
    return a if all(a) else tuple(modelos.ruta("kokoro", f) for f in ("Kokoro-82M-F32.gguf", "mmproj-Kokoro-82M-F16.gguf"))
def disponible():
    b = os.environ.get("VELANOVUS_LLAMA_SERVER"); return bool(b) and os.access(b, os.X_OK) and all(map(os.path.isfile, archivos()))
def apaga():
    with _uno: _apaga()
def _apaga():
    if "p" in _s: _s["p"].terminate(); _s.pop("p")
def _arranca():   # con _uno tomado
    if "p" in _s and _s["p"].poll() is None: return
    _s.pop("p", None); m, v = archivos(); listo = threading.Event()
    with socket.socket() as k: k.bind(("127.0.0.1", 0)); puerto = k.getsockname()[1]
    clave = secrets.token_hex(24); cmd = [os.environ["VELANOVUS_LLAMA_SERVER"], "--host", "127.0.0.1", "--port", str(puerto), "-m", m, "--mmproj", v, "--no-webui", "-c", "512", "-np", "1", "-ngl", "0"]
    def corre():   # este hilo vive lo que el proceso: si el trabajador muere, el núcleo apaga al hijo (PDEATHSIG va ligado al hilo que lo creó)
        import ctypes; c = ctypes.CDLL(None)
        try: _s["p"] = subprocess.Popen(cmd, env={**os.environ, "LLAMA_API_KEY": clave}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=lambda: c.prctl(1, 15))
        finally: listo.set()
        _s["p"].wait()
    threading.Thread(target=corre, daemon=True).start(); listo.wait(); _s.update(url=f"http://127.0.0.1:{puerto}", clave=clave)
    for _ in range(300):
        if "p" not in _s or _s["p"].poll() is not None: break
        try:
            if _pide("/health", None, 2): return
        except OSError: time.sleep(0.1)
    _apaga(); raise RuntimeError("la voz no pudo arrancar: revisa llama_server y los modelos de Kokoro")
def _pide(ruta, cuerpo, plazo):
    q = urllib.request.Request(_s["url"] + ruta, json.dumps(cuerpo).encode() if cuerpo else None, {"Content-Type": "application/json", "Authorization": "Bearer " + _s["clave"]})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=plazo) as r: return r.read()

SEPARA = (r"(?<=[.!?…])\s+|\n+", r"(?<=[,;:])\s+", r"\s+")
def trozos(t, tope=TROZO, separa=SEPARA):   # en finales de frase; lo que no quepa, en comas; si tampoco, en espacios
    if len(t) <= tope: return [t] if t.strip() else []
    if not separa: return [t[i:i + tope] for i in range(0, len(t), tope)]
    out = []
    for p in re.split(separa[0], t):
        for q in trozos(p, tope, separa[1:]):
            if out and len(out[-1]) + len(q) < tope: out[-1] += " " + q
            else: out.append(q)
    return out
INICIO, FINAL, COMA, PUNTO = 0.04, 0.25, 0.25, 0.35
def _pausas(a, sr=16000, umbral=0.01):
    v = int(sr * 0.01); n = len(a) // v
    if n < 3: return a
    e = np.sqrt((a[:n * v].reshape(n, v) ** 2).mean(1)); voz = np.flatnonzero(e >= umbral)
    if not len(voz): return a
    tr, i = [a[max(0, voz[0] * v - int(INICIO * sr)):voz[0] * v]], voz[0]
    for j in np.flatnonzero(np.diff(voz) > 1):   # cada hueco de silencio entre dos tramos con voz
        fin, sig = voz[j] + 1, voz[j + 1]; hueco = (sig - fin) * 0.01
        tope = COMA if hueco < 0.45 else PUNTO   # Kokoro: las comas dejan < 0.45 s, los puntos ~0.5-0.6 s
        tr += [a[i * v:fin * v], a[fin * v:fin * v + int(min(hueco, tope) * sr)]]; i = sig
    fin = (voz[-1] + 1) * v; return np.concatenate([*tr, a[i * v:fin], a[fin:fin + int(FINAL * sr)]]).astype(np.float32)
def _dice(t, ii, voz, velocidad):
    import fonetica
    partes = []
    for p in trozos(fonetica.fonemas(t) if ii == "es" else t):
        if not any(c.isalnum() for c in p): continue
        with _uno:
            _arranca(); _s["uso"] = time.time()
            wav = _pide("/tts", {"input": p, "voice": VOCES[ii].get(voz, VOCES[ii]["mujer"]), "speed": velocidad, **({"raw_prompt": True} if ii == "es" else {})}, 180)
            r = threading.Timer(OCIO + 1, _ocio); r.daemon = True; r.start()
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "wav", "-i", "pipe:0", "-f", "f32le", "-ac", "1", "-ar", "16000", "-"], input=wav, capture_output=True, check=True)
        partes.append(np.frombuffer(r.stdout, np.float32))
    return np.concatenate(partes) if partes else np.zeros(3200, np.float32)
def _ocio():
    with _uno:
        if time.time() - _s.get("uso", 0) > OCIO: _apaga()
def usa(textos, voz="mujer", velocidad=1.0, idioma="auto", pausas=False):
    import llm
    textos = [textos] if isinstance(textos, str) else list(textos)
    if any(not isinstance(t, str) or os.path.isfile(t) for t in textos): textos = llm.textos(textos)   # rutas de .txt / documentos
    if not any(str(t).strip() for t in textos): raise ValueError("no encontré texto que leer en voz alta")
    v, out = min(2.0, max(0.5, float(velocidad or 1))), []
    for t in textos:
        ii = (llm.idioma_texto(t) or "es") if str(idioma).lower() in ("auto", "none", "") else "en" if str(idioma).lower()[:2] in ("en", "in") else "es"
        a = _dice(str(t), ii, str(voz).lower(), v); out.append(_pausas(a) if str(pausas).lower() == "true" else a)
    return out
if __name__ == "__main__":
    t = "Uno, dos. " * 100 + "x" * 900; T = trozos(t); assert all(len(x) <= TROZO for x in T) and "".join(T).replace(" ", "") == t.replace(" ", ""), T
    s = np.zeros(16000, np.float32); s[4000:6000] = s[12000:13000] = .5; assert len(_pausas(s)) < 13000
    if not disponible(): print("ok habla (sin Kokoro: solo el texto)"); sys.exit()
    import futo
    F = ["Hola, ¿cómo estás? Esta es una prueba de la voz.", "El perro corrió por la montaña y la guitarra del señor sonó muy bien."]
    for voz in VOCES["es"]:
        A = usa(F, voz, pausas=True); assert all(1 < len(a) / 16000 < 12 for a in A)
        if "es" in futo.instalados(): O = futo.usa(A, idioma="es"); assert "prueba de la voz" in O[0] and "montaña" in O[1], O   # lo que se dice se entiende
    p = _s["p"]; apaga(); assert p.wait(5) is not None; print("ok habla")
