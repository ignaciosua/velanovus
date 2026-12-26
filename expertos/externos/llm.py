# El modelo de chat de este equipo (llama-server), para los expertos que necesitan redactar, resumir o ver una imagen.
import os, sys, json, subprocess, urllib.request, concurrent.futures as cf
URL = os.environ.get("VELANOVUS_LLM", "http://127.0.0.1:8098").rstrip("/")
CLAVE = os.environ.pop("LLAMA_API_KEY", "")   # fuera del entorno: los programas que lanzan los expertos no la heredan
HILOS = int(os.environ.get("LLM_HILOS", 4))
AUX = {"ok": 0, "escala": 0, "cae": 0}
def _abre(ruta, cuerpo, plazo):   # sin proxy: es un servicio de este equipo
    r = urllib.request.Request(URL + ruta, json.dumps(cuerpo).encode(), {"Content-Type": "application/json", **({"Authorization": f"Bearer {CLAVE}"} if CLAVE else {})})
    return json.load(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=plazo))
def arranca(siembra=True): pass   # llama-server lo arranca Velanovus, no los expertos
def plazo_aux(max_tokens): return 5 + max_tokens * 0.025
_modelo = {}
def razona(q, plazo=1800, piensa=True):   # Bonsai razona siempre, salvo pedidos auxiliares (piensa=False), con los ajustes que recomienda Prism ML (server/muestreo.go)
    if "nombre" not in _modelo:
        try:
            r = urllib.request.Request(URL + "/v1/models", headers={"Authorization": f"Bearer {CLAVE}"} if CLAVE else {}); p = urllib.request.Request(URL + "/props", headers=r.headers); ab = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
            _modelo.update(ctx=json.load(ab(p, timeout=10))["default_generation_settings"]["n_ctx"], nombre=os.path.basename(json.load(ab(r, timeout=10))["data"][0]["id"]).lower())
        except (OSError, KeyError, IndexError, ValueError): pass   # todavía no contesta, o no es llama-server: se pregunta la próxima vez
    n = _modelo.get("nombre", "bonsai"); sale = lambda c: (_abre("/v1/chat/completions", c, plazo)["choices"][0]["message"].get("content") or "").split("</think>")[-1].strip()
    if "bonsai" not in n: return sale({**q, "chat_template_kwargs": {"enable_thinking": False}})
    fijo = dict(top_k=20, min_p=0.0, repeat_last_n=64); fijo["repeat_penalty"] = q.get("repeat_penalty", 1.0)
    if not piensa:
        return sale({**q, **fijo, "temperature": 0.7, "top_p": 0.8, "presence_penalty": 1.5, "chat_template_kwargs": {"enable_thinking": False}})
    usa = sum(len(p.get("text", "")) // 3 if p.get("type") == "text" else 1100 for m in q["messages"] for p in (m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]))
    tope = max(1024, min(16384, _modelo.get("ctx", 24576) - usa - q["max_tokens"] - 256))
    r = sale({**q, **fijo, "temperature": 1.0, "top_p": 0.95, "presence_penalty": 0.0 if "27b" in n else 1.0, "max_tokens": q["max_tokens"] + tope, "thinking_budget_tokens": tope, "chat_template_kwargs": {"enable_thinking": True}})
    return r or sale({**q, **fijo, "temperature": 0.7, "top_p": 0.8, "presence_penalty": 1.5, "chat_template_kwargs": {"enable_thinking": False}})   # se le acabó el espacio pensando: directo
def uno(sistema, texto, max_tokens=512, temp=0.0, lora=None, aux=False, plazo=None, valida=None, piensa=True):
    c = {"messages": ([{"role": "system", "content": sistema}] if sistema else []) + [{"role": "user", "content": texto}], "temperature": temp, "max_tokens": max_tokens, "cache_prompt": True}
    return razona(c, plazo=1800 if plazo is None else max(60, plazo), piensa=piensa)
def imagen_url(imagen, lado=768):
    import base64, io; from PIL import Image
    im = Image.open(imagen) if isinstance(imagen, str) else Image.fromarray(imagen); im = im.convert("RGB"); im.thumbnail((lado, lado)); b = io.BytesIO(); im.save(b, "JPEG", quality=90)
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()}}
def ve_varias(partes, max_tokens=200):
    c = {"messages": [{"role": "user", "content": partes}], "temperature": 0.0, "max_tokens": max_tokens}
    return razona(c)
def ve(imagen, pregunta, max_tokens=200): return ve_varias([imagen_url(imagen), {"type": "text", "text": pregunta}], max_tokens)   # una foto y una pregunta
def pide(sistema, textos, max_tokens=512, temp=0.0, aux=False, valida=None, piensa=True):
    arranca(); textos = [textos] if isinstance(textos, str) else list(textos)
    plazo = plazo_aux(max_tokens) if aux and not piensa else None
    with cf.ThreadPoolExecutor(2 if aux else HILOS) as ex: return list(ex.map(lambda t: uno(sistema, t, max_tokens, temp, aux=aux, plazo=plazo, valida=valida, piensa=piensa), textos))
def mismo_idioma(a, b):
    ia, ib = idioma_texto(a), idioma_texto(b); return ia is None or ib is None or ia == ib
def tokens(texto): return len(texto) // 3   # ponytail: estimacion (espanol ~3.5 caracteres por token); /tokenize si hiciera falta exacto
_ES = set("de la que el en y a los se del las un por con no una su para es al lo como mas pero sus le ya o este si porque esta entre cuando muy sin sobre tambien".split())
_EN = set("the of and to a in is that for it as was with be by on not he this are or his from at which but have an they you were her she will we".split())
def idioma_texto(t):   # 'es', 'en' o None (ponytail: palabras comunes; basta para elegir voz y sentido de traduccion entre es y en)
    import re; p = re.findall(r"[a-z]+", str(t).lower()[:4000]); e, i = sum(w in _ES for w in p), sum(w in _EN for w in p)
    return None if e + i < 2 else ("es" if e > i else "en")
MEDIOS = (".wav", ".mp3", ".flac", ".ogg", ".m4a", ".opus", ".aac", ".wma", ".amr", ".awb", ".3gp", ".3ga", ".caf", ".aif", ".aiff", ".weba", ".mp4", ".mkv", ".mov", ".webm", ".avi")
IMAGENES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
VIDEOS = (".mp4", ".mkv", ".mov", ".webm", ".avi")
def cuadros(ruta, n=3, lado=512):
    import subprocess, numpy as np
    d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta], capture_output=True, text=True, timeout=30).stdout.strip() or 0)
    fs = []
    for i in range(n):
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-ss", f"{d * (i + 0.5) / n:.2f}", "-i", ruta, "-frames:v", "1", "-vf", f"scale={lado}:{lado}:force_original_aspect_ratio=decrease,pad=ceil(iw/2)*2:ceil(ih/2)*2",
                            "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, timeout=30)
        if r.returncode == 0 and r.stdout:
            from PIL import Image; import io; fs.append(np.array(Image.open(io.BytesIO(r.stdout)).convert("RGB")))
    return fs, d
def video_texto(ruta, oye=None):   # un video como texto: lo que se ve (3 cuadros descritos) y lo que se oye. Antes solo el audio: un video sin voz quedaba vacio
    import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import orquesta
    fs, d = cuadros(ruta); ve = ""
    if fs:
        ds = orquesta.llama("describe", imagenes=fs, detalle=True)
        ve = " ".join(f"{i + 1}) {t}" for i, t in enumerate(ds)) if len(ds) > 1 else ds[0]
    if oye is None:
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import futo; oye = futo.usa([ruta], puntua=True)[0].strip()
        except Exception: oye = ""
    return (f"(video de {d:.0f} s) Lo que se ve, al inicio, a la mitad y al final: {ve or '(no se pudo ver)'}\n"
            f"Lo que se oye: {'«' + oye + '»' if len(oye.split()) >= 3 else '(sin voz: musica, ruido o silencio)'}")
def textos(x, ver=False):
    import numpy as np
    es_img = lambda t: isinstance(t, np.ndarray) and t.ndim == 3 and t.shape[2] in (3, 4) and t.dtype == np.uint8
    x = [x] if isinstance(x, (str, np.ndarray)) and not (isinstance(x, np.ndarray) and x.ndim > 1 and not es_img(x)) else list(x)
    if im := [i for i, t in enumerate(x) if es_img(t)]:
        import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import orquesta
        for i, d in zip(im, orquesta.llama("describe", imagenes=[x[i] for i in im], detalle=True)): x[i] = f"(imagen) {d}"
    if ver: x = [video_texto(t) if isinstance(t, str) and t.lower().endswith(VIDEOS) and os.path.isfile(t) else t for t in x]
    vid = {i for i, t in enumerate(x) if isinstance(t, str) and t.lower().endswith(VIDEOS) and os.path.isfile(t)}; rutas = list(x)
    if any(isinstance(t, np.ndarray) or (isinstance(t, str) and t.lower().endswith(MEDIOS) and os.path.isfile(t)) for t in x):
        import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import futo
        x = [futo.usa([t], puntua=True)[0] if isinstance(t, np.ndarray) or (isinstance(t, str) and t.lower().endswith(MEDIOS) and os.path.isfile(t)) else t for t in x]
        x = [video_texto(rutas[i], t) if i in vid and len(str(t).split()) < 3 else t for i, t in enumerate(x)]   # video sin voz: lo que se ve (antes quedaba vacio)
    if im := [i for i, t in enumerate(x) if isinstance(t, str) and t.lower().endswith(IMAGENES) and os.path.isfile(t)]:   # "cuentame de la imagen y el audio"
        import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import orquesta
        for i, d in zip(im, orquesta.llama("describe", imagenes=[x[i] for i in im], detalle=True)): x[i] = f"(imagen) {d}"
    if any(isinstance(t, str) and len(t) < 4096 and "\n" not in t and os.path.isfile(t) for t in x):
        import sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import programas.documentos as D
        x = [D.uno(t) if isinstance(t, str) and len(t) < 4096 and "\n" not in t and os.path.isfile(t) else t for t in x]
    return [str(t) for t in x]
