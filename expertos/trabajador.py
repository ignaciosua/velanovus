import os, re, sys, gc, json, time, ctypes, itertools, queue, shutil, hmac, threading, subprocess, concurrent.futures, numpy as np
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
import faulthandler, signal
if hasattr(faulthandler, "register"): faulthandler.register(signal.SIGUSR1, all_threads=True)   # en Windows no existe
from modelos import dentro
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
RAIZ = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [RAIZ, RAIZ + "/externos"]
import orquesta, llm
from torch_opcional import torch
BASE = os.environ.get("VELANOVUS_DATA") or os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "velanovus")
API = f"{BASE}/clientes"; VENTANA, LOTE_MAX = 0.010, int(os.environ.get("LOTE_MAX", 64))   # LOTE_MAX=1: servidor "normal", de una en una (comparacion)
IMG = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"}; AUD = {".wav", ".mp3", ".flac", ".ogg", ".m4a", ".opus", ".aac", ".wma", ".amr", ".awb", ".3gp", ".3ga", ".caf", ".aif", ".aiff", ".weba"}
IMG_LADO, AUDIO_MIN = 2048, 240
os.environ.setdefault("CODIGO_SEG_MAX", "10")   # el codigo corre dentro del lote: mas de 10 s atasca a los demas
GENERALISTA = {"responde", "resume", "corrige", "clasifica_texto"}
def es_charla(plan, adj):   # mensaje del chat sin adjunto cuyo plan solo usa al generalista (o no se entiende): conversacion normal
    if adj is not None: return False
    if orquesta.CORTE in plan and plan_aparte(orquesta.largo_a_peticion(plan)): return False
    if orquesta.CORTE in plan: return True
    try: pasos, _ = orquesta.plan(plan, orquesta.registro())
    except Exception: return True
    return all(nom in GENERALISTA for _, nom, _ in pasos)
# Trozos: archivos grandes para expertos limitados por memoria o tiempo se parten (audio por tiempo, PDF escaneado por paginas), se procesa
# UN trozo por vuelta entre lote y lote (nadie espera mas de un trozo, ~9 s) y al final se unen (audio con fundido; texto en orden).
SOLAPE_S = 1.0
TROZOS = {"limpia_voz": ("audios", "audio", 300, 20 * 60), "separa_musica": ("audios", "audio", 180, 40 * 60), "documentos": ("rutas", "pdf", 6, 80)}
lentos = []   # trabajos en trozos pendientes (ronda)
ocupado = [0.0]
def une_audio(partes, solape=int(SOLAPE_S * 16000)):   # concatena con fundido lineal en el solape (sin chasquidos en las uniones)
    out = np.asarray(partes[0], np.float32)
    for p in partes[1:]:
        p = np.asarray(p, np.float32); n = min(solape, len(out), len(p)); w = np.linspace(0, 1, n, dtype=np.float32)
        out = np.concatenate([out[:len(out) - n], out[len(out) - n:] * (1 - w) + p[:n] * w, p[n:]])
    return out
def solape_de(seg): return min(int(SOLAPE_S * 16000), int(seg * 16000) // 4)
def parte_audio(w, seg):   # trozos de seg segundos + el solape (los expertos aceptan MAX_MIN y 1 s): 4 trozos cubren 4 x seg exactos
    paso = int(seg * 16000); solape = solape_de(seg)
    return [w[i:i + paso + solape] for i in range(0, max(1, len(w) - solape), paso)]
def parte_pdf(ruta, dest, por_trozo):   # sub-PDFs con a lo mas por_trozo paginas escaneadas cada uno (las de texto no cuentan)
    import pypdfium2 as pdfium; d = pdfium.PdfDocument(ruta); grupos, g, esc = [], [], 0
    for i, e in enumerate(escaneadas(d)):
        if e and esc == por_trozo: grupos.append(g); g, esc = [], 0
        g.append(i); esc += e
    grupos.append(g); rutas = []
    if len(grupos) == 1: return [ruta]
    for k, g in enumerate(grupos):
        n = pdfium.PdfDocument.new(); n.import_pages(d, g); r = f"{dest}_parte{k + 1}.pdf"; n.save(r); rutas.append(r)
    return rutas
def escaneadas(d):   # por página: True si solo tiene imagen (hay que leerla con ocr)
    import programas.documentos as D, pypdfium2.raw as pr
    return [len(p.get_textpage().get_text_range().strip()) < D.MIN_TXT and next(p.get_objects(filter=[pr.FPDF_PAGEOBJ_IMAGE]), None) is not None for p in d]
def partir(exp, args, adj, x):
    if exp not in TROZOS or adj is None: return None
    param, tipo, seg, total = TROZOS[exp]
    if tipo == "audio" and isinstance(adj, np.ndarray) and adj.ndim == 1:
        if len(adj) > (total + 1) * 16000: raise ValueError(f"{exp}: maximo {total / 60:.0f} min por audio (se procesa en trozos de {seg / 60:.0f} min)")
        if len(adj) <= (seg + 1) * 16000: return None
        ps = parte_audio(adj, seg)
        return [{**args, param: [p]} for p in ps], lambda rs: [une_audio([r[0] for r in rs], solape_de(seg))]
    if tipo == "pdf" and isinstance(adj, list) and len(adj) == 1 and str(adj[0]).lower().endswith(".pdf"):
        import programas.documentos as D
        import pypdfium2; esc = sum(escaneadas(pypdfium2.PdfDocument(adj[0])))
        if esc > total: raise ValueError(f"documentos: maximo {total} paginas escaneadas por PDF (se leen en trozos de {seg})")
        if esc <= seg: return None
        rs = parte_pdf(adj[0], f"{x['jaula']}/entrada/{x['id']}", seg)
        return [{**args, param: [r]} for r in rs], lambda res: ["\n\n".join(r[0] for r in res)]
    return None
def en_trozos(x, exp, args):   # si el trabajo es grande lo manda a la ronda de trozos; True si se encargo
    try: t = partir(exp, args, x["adj"], x)
    except Exception as e: x["res"] = e; return False
    if not t: return False
    x["partes"], x["unir"], x["hechos"], x["exp"], x["ms_trozos"] = t[0], t[1], [], exp, []; lentos.append(x); return True
APARTE = {"video_monitos", "cancion"}
def toma(x, quien):
    return x.setdefault("dueno", quien) == quien
def espera_o_suelta(x, espera):   # True si hay resultado; False si se solto antes de arrancar (el lote la omite: sin trabajo doble)
    if x["listo"].wait(espera): return True
    if toma(x, "fuera"): return False
    x["listo"].wait(); return True   # ya arranco en la GPU: su resultado es el unico que se entrega
def en_cola(fn, espera=900):   # corre fn en el hilo de la GPU (P0, entre lote y lote) y espera su resultado
    if threading.get_ident() == getattr(orquesta, "HILO_GPU", None): return fn()
    x = dict(id="fn", fn=fn, llega=time.time(), listo=threading.Event()); cola.put(x)
    if not espera_o_suelta(x, espera): raise SinTurno
    if isinstance(x["res"], BaseException): raise x["res"]
    return x["res"]
def plan_aparte(plan):
    try: pasos, fin = orquesta.plan(plan, orquesta.registro())
    except Exception: return None
    if not pasos or pasos[0][1] not in APARTE or len(pasos) > 1 or fin != pasos[0][0]: return None
    return pasos[0][1], pasos[0][2]
APARTE_A_LA_VEZ = threading.BoundedSemaphore(2)
KIT_SEM = threading.BoundedSemaphore(2)
def corre_aparte(x, exp, a):   # en su hilo; x["listo"] al terminar (Go espera la tarea como cualquier otra)
    def f():
        t0 = time.time()
        try:
            APARTE_A_LA_VEZ.acquire()
            m = __import__(exp); m.LLAMA = lambda *p, **k: en_cola(lambda: orquesta.llama(*p, **k))
            args = {k: ((x["texto"] if v == -1 else x["adj"]) if isinstance(v, orquesta.Ref) else v) for k, v in a.items()}; orquesta.en_jaula(args, x["jaula"])
            x["res"] = orquesta.verifica(m.usa(**args, jaula=x["jaula"]))
        except Exception as e: x["res"] = e; registra_error(e, x.get("id", "?"))
        finally: APARTE_A_LA_VEZ.release()
        x["lote"], x["proceso_s"], x["tiempos_ms"] = 1, round(time.time() - t0, 3), {exp: round((time.time() - t0) * 1e3, 1)}; x["listo"].set()
    threading.Thread(target=f, daemon=True).start()
def args_plan(plan, adj):
    try: pasos, _ = orquesta.plan(plan, orquesta.registro())
    except Exception: return None
    if len(pasos) != 1: return None
    _, exp, a = pasos[0]
    if exp not in TROZOS or not (isinstance(a.get(TROZOS[exp][0]), orquesta.Ref) and a[TROZOS[exp][0]] == 0): return None
    return exp, {k: v for k, v in a.items() if not isinstance(v, orquesta.Ref)}
def un_trozo():   # procesa el siguiente trozo del primer trabajo de la ronda
    x = lentos.pop(0); t = time.time()
    try:
        a = dict(x["partes"][len(x["hechos"])]); orquesta.en_jaula(a, x["jaula"])
        if getattr(orquesta.modulo(x["exp"], orquesta.registro()[x["exp"]]), "JAULA", False): a["jaula"] = x["jaula"]
        x["hechos"].append(orquesta.llama(x["exp"], **a)); x["ms_trozos"].append(round((time.time() - t) * 1e3, 1))
        if len(x["hechos"]) < len(x["partes"]): lentos.append(x); return
        x["res"] = x["unir"](x["hechos"])
    except Exception as e: x["res"] = e
    x["tiempos_ms"] = {f"{x['exp']}: {len(x['partes'])} trozos": x["ms_trozos"]}; x["lote"] = f"{len(x['partes'])} trozos"
    x["proceso_s"] = round(sum(x["ms_trozos"]) / 1e3, 3); x["listo"].set()
P0_EXPERTOS = {"vectores", "futo", "habla", "idioma", "clima", "noticias", "precios", "tipo_cambio", "lugares", "calcula", "fechas", "unidades"}
P2_EXPERTOS = {"genera_3d", "modelo_3d"}
PESADOS_RAM = {"genera_3d", "modelo_3d", "genera_imagen", "crea_documento", "separa_musica", "limpia_voz"}

def prioridad_de(x):
    if isinstance(x, dict):
        if x.get("prioridad") in (0, 1, 2): return int(x["prioridad"])
        if x.get("batch"): return 2
        if x.get("fn"): return 0
        exp = x.get("experto")
        if exp in P0_EXPERTOS: return 0
        if exp in P2_EXPERTOS: return 2
        pl = x.get("plan") or ""
        if pl:
            exps = set(re.findall(r"#\d+=(\w+)\(", pl))
            if exps & P2_EXPERTOS: return 2
            if exps and exps <= P0_EXPERTOS: return 0
    return 1

class ColaPrioridad:   # misma interfaz que queue.Queue (put/get/qsize), pero ordenada por (prioridad, orden_llegada)
    def __init__(self): self._q = queue.PriorityQueue(); self._seq = itertools.count()
    def put(self, item): self._q.put((prioridad_de(item), next(self._seq), item))
    def get(self, timeout=None): return self._q.get(timeout=timeout)[2]
    def qsize(self): return self._q.qsize()

_libc = None
def rss_gb():   # RSS actual del proceso en GiB (Linux /proc/self/status)
    try:
        with open("/proc/self/status") as f:
            for ln in f:
                if ln.startswith("VmRSS:"): return int(ln.split()[1]) / (1024 * 1024)
    except Exception: pass
    return 0.0

def trim_ram():   # devuelve arenas libres de glibc/PyTorch al SO tras tareas pesadas (Idol/FLUX/3D)
    global _libc
    gc.collect()
    try:
        if _libc is None: _libc = ctypes.CDLL("libc.so.6")
        return bool(_libc.malloc_trim(0))
    except Exception: return False

RAM_IDLE_S = float(os.environ.get("EXPERTOS_RAM_IDLE_S", "900"))
RAM_PODA_GB = float(os.environ.get("TRABAJADOR_RAM_PODA_GB", "13.0"))
_ram_visto = {}
_estacionados = set()   # bajados a la RAM por GPU ociosa (baja_gpu_inactiva): no caducan a los RAM_IDLE_S, solo salen por el tope de RSS

def poda_ram_inactiva(ahora=None):   # descarga de orquesta._ram los expertos no-FIJOS ociosos o cuando RSS supera RAM_PODA_GB
    t = time.monotonic() if ahora is None else ahora
    ram = orquesta._ram
    for k in list(_ram_visto):
        if k not in ram: _ram_visto.pop(k, None)
    _estacionados.intersection_update(ram)   # el que volvio a la GPU deja de estar estacionado
    for k in ram: _ram_visto.setdefault(k, t)
    en_curso = getattr(orquesta, "_en_curso", ())
    candidatos = sorted((k for k in ram if k not in orquesta.FIJOS and k not in en_curso), key=lambda k: _ram_visto.get(k, t))
    podados = []
    for k in candidatos:
        if (RAM_IDLE_S > 0 and k not in _estacionados and t - _ram_visto.get(k, t) >= RAM_IDLE_S) or (RAM_PODA_GB > 0 and rss_gb() >= RAM_PODA_GB):
            ram.pop(k, None); _ram_visto.pop(k, None); _estacionados.discard(k)
            try:
                if "externos." + k in sys.modules: orquesta._descarga(k)
            except Exception: pass
            podados.append(k)
    if podados:
        stats["ram_podados"] += len(podados)
        trim_ram()
    return podados

GPU_IDLE_S = float(os.environ.get("EXPERTOS_GPU_IDLE_S", "60"))
_ultimo_lote = [time.monotonic()]

def baja_gpu_inactiva(ahora=None):
    t = time.monotonic() if ahora is None else ahora
    if GPU_IDLE_S <= 0 or t - _ultimo_lote[0] < GPU_IDLE_S: return []
    en_curso = getattr(orquesta, "_en_curso", ())
    bajados = [n for n in orquesta._cargados() if n not in en_curso and n not in orquesta._ram and orquesta._a_ram(n)]
    if bajados:
        _estacionados.update(bajados); orquesta._suelta_pools(); stats["gpu_bajados"] += len(bajados)
        print(f"GPU ociosa {round(t - _ultimo_lote[0])} s: a la RAM {bajados}", flush=True)
    return bajados

cola = ColaPrioridad(); stats = dict(lotes=0, tareas=0, ocupado_s=0.0, ram_podados=0, gpu_bajados=0)

def jaula(cliente):
    c = "".join(ch for ch in str(cliente) if ch.isalnum() or ch in "-_")[:64] or "anonimo"; d = f"{API}/{c}"; os.makedirs(d, exist_ok=True); return d

def entrada(ruta):
    e = os.path.splitext(ruta)[1].lower()
    if e in IMG:
        from PIL import Image; im = Image.open(ruta)
        if im.mode in ("RGBA", "LA", "P"):   # transparente (sin_fondo): sobre blanco; con convert("RGB") volvia el fondo original debajo del alfa
            im = im.convert("RGBA"); f = Image.new("RGBA", im.size, (255, 255, 255, 255)); f.alpha_composite(im); im = f
        im = im.convert("RGB"); im.thumbnail((IMG_LADO, IMG_LADO), Image.LANCZOS); return [np.array(im)]   # lista de 1: una HxWx3 suelta la toman como lote (describe, ocr)
    if e in AUD:
        r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", ruta, "-t", str(AUDIO_MIN * 60 + 1), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True, check=True, timeout=120)
        w = np.frombuffer(r.stdout, np.float32).copy()
        if len(w) > AUDIO_MIN * 60 * 16000: raise ValueError(f"audio de mas de {AUDIO_MIN} min; maximo {AUDIO_MIN} min")
        return w
    if e in (".py", ".txt", ".md", ".srt"):
        with open(ruta, encoding="utf-8", errors="replace") as f:
            return f.read(2_000_000)   # codigo y textos (p. ej. una transcripcion guardada por la conversacion): tope 2M caracteres

    return [ruta]   # documentos, video, comprimidos, datos

def hechos_tema(q):
    if not q.get("hechos"): return ""
    try:
        import referencias_img as V; x = V.hechos(V.titulos_del_tema(str(q.get("texto", ""))[:200]))
        return "\n\n" + x if x else ""
    except Exception as e: print("hechos:", e, flush=True); return ""

def registra_error(ex, tarea):   # qué falló y dónde, sin el texto del error: puede traer trozos del mensaje o del archivo
    import traceback
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} error {type(ex).__name__} ({tarea}) en " + " < ".join(f"{os.path.basename(f.filename)}:{f.lineno}" for f in reversed(traceback.extract_tb(ex.__traceback__)[-4:])), flush=True)
    if type(ex).__name__ == "OutOfMemoryError" and debe_reiniciar(OOMS, time.time()):
        print("varios OOM seguidos: el trabajador se reinicia ", flush=True)
        __import__("threading").Timer(2.0, os._exit, (75,)).start()   # 2 s para que salga la respuesta de error
OOMS = []
class SinTurno(Exception): pass
VEC_ESPERA = 2.0   # s que /vectores espera a la cola antes de calcularlos en el CPU
def vectores_cpu(ts, tipo):   # e5 en el CPU, en el hilo de la peticion: no depende de la cola ni de la GPU
    import vectores; return vectores.usa(ts, tipo=tipo, crudo=True)
def vec_cola(ts, tipo, espera=0.5):
    x = dict(id="vectores", fn=lambda: orquesta.llama("vectores", textos=ts, tipo=tipo, crudo=True), llega=time.time(), listo=threading.Event())
    cola.put(x)
    if not espera_o_suelta(x, espera): raise SinTurno
    if isinstance(x["res"], BaseException): raise x["res"]
    return x["res"]
SOLO_API = {"crea_documento", "genera_3d", "modelo_3d"}
def solo_api(nombre, p, jaula, intentos=4):
    import gc
    for k in range(intentos):
        try: return __import__(nombre).usa(**p, jaula=jaula)
        except torch.cuda.OutOfMemoryError:
            gc.collect(); torch.cuda.empty_cache()
            if k == intentos - 1 or not (orquesta._libera(nombre) or orquesta._suelta_pools()): raise
def debe_reiniciar(ooms, ahora, n=2, ventana=600):
    ooms.append(ahora); ooms[:] = [t for t in ooms if ahora - t <= ventana]
    return len(ooms) >= n
def olvida_rescates(): orquesta.RESCATADOS.clear(); orquesta.REPLANEADOS.clear()
COLORES = {"negro": (20, 20, 20), "blanco": (245, 245, 245), "gris": (128, 128, 128), "rojo": (200, 30, 30), "naranja": (240, 140, 30), "amarillo": (240, 220, 40),
           "verde": (40, 150, 60), "azul": (40, 70, 190), "azul claro": (120, 190, 240), "morado": (130, 60, 160), "rosa": (240, 150, 190), "cafe": (120, 75, 40)}
def nota_imagen(a):
    h, w = a.shape[:2]; p = [f"{w}x{h} px"]
    if a.ndim != 3: return p[0]   # mascaras y mapas de profundidad: el color no dice nada
    px = a[..., :3].reshape(-1, 3)
    if a.shape[2] == 4:
        t = float((a[..., 3] < 128).mean()); px = px[a[..., 3].reshape(-1) >= 128]
        if t > 0.01: p.append(f"fondo transparente ({t:.0%} del area)")
    px = px[:: max(1, len(px) // 20000)].astype(np.float32); c = np.array(list(COLORES.values()), np.float32)
    if len(px):
        f = np.bincount(((px[:, None] - c[None]) ** 2).sum(-1).argmin(1), minlength=len(c)) / len(px); nom = list(COLORES)
        p.append("colores: " + ", ".join(f"{nom[i]} {f[i]:.0%}" for i in f.argsort()[::-1][:3] if f[i] >= 0.08))
    return ", ".join(p)
RE_CLIMA = re.compile(r'(\bclima\(lugar=)"([^"]*)"')
def lugar_del_mensaje(plan, mensaje):
    if not plan or not mensaje or not RE_CLIMA.search(plan): return plan
    import lugares; c = lugares.del_mensaje(mensaje); m = lugares.RE_EN_LUGAR.search(str(mensaje).strip())
    if not c or lugares.fon(m[1]) in lugares.fon(RE_CLIMA.search(plan)[2]): return plan
    return RE_CLIMA.sub(lambda m: m[1] + '"' + c.replace('"', "") + '"', plan, count=1)

def nota_archivo(ruta):
    try:
        e = os.path.splitext(ruta)[1].lower()
        if e in IMG:
            from PIL import Image
            with Image.open(ruta) as im:
                orig = im.size
                im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB"); im.thumbnail((512, 512))
                return nota_imagen(np.array(im)).replace(f"{im.size[0]}x{im.size[1]} px", f"{orig[0]}x{orig[1]} px")
        if e in AUD: import soundfile as sf; return f"{sf.info(ruta).duration:.1f} s de audio"
        if e == ".mp4" and os.path.exists(ruta[:-4] + ".json"):
            with open(ruta[:-4] + ".json", encoding="utf-8") as f: return json.load(f).get("_credito")
        if e == ".glb":
            import struct
            with open(ruta, "rb") as f: j = json.loads(f.read(struct.unpack("<12xI4x", f.read(20))[0]))
            return f"modelo 3D: {sum(j['accessors'][p['indices']]['count'] for m in j['meshes'] for p in m['primitives']) // 3:,} triángulos, {os.path.getsize(ruta) / 1e6:.1f} MB"
    except Exception: return None
def con_nota(r, ruta):
    if (t := nota_archivo(ruta)): r["nota"] = t
    if ruta.endswith(".mp4"):   # con música de ACE Music, la interfaz muestra su enlace (lo pide la licencia)
        try:
            with open(ruta[:-4] + ".json", encoding="utf-8") as f: ace = "acemusic.ai" in f.read()
        except OSError: ace = False
        if ace: r["nota"] = (r.get("nota") or "video") + "; Música: ACE Music (acemusic.ai)"
    return r

def salida(x, d, url, n=None):
    if n is None: n = [0]
    if isinstance(x, PermissionError): return {"error": str(x)}
    if isinstance(x, BaseException): registra_error(x, os.path.basename(d)); return {"error": f"{type(x).__name__}: {x}"}
    if torch.is_tensor(x): x = x.detach().cpu().numpy()
    if isinstance(x, np.generic): return x.item()
    if isinstance(x, np.ndarray):
        img = x.ndim == 3 and x.shape[2] in (3, 4) and x.dtype == np.uint8 or x.ndim == 2 and min(x.shape) >= 16 and (x.dtype in (np.uint8, np.bool_) or x.dtype.kind == "f" and x.min() >= 0 and x.max() <= 1 and x.shape[1] != 384)
        if img:
            from PIL import Image; n[0] += 1; f = f"imagen_{n[0]}.png"
            y = x if x.dtype == np.uint8 else (x.astype(np.float32) * 255).astype(np.uint8); Image.fromarray(y).save(f"{d}/{f}"); return {"archivo": f"{url}/{f}", "tipo": "imagen", "nota": nota_imagen(y)}
        if x.ndim == 1 and x.dtype.kind == "f" and len(x) > 1600:
            import soundfile as sf; n[0] += 1; largo = len(x) > 300 * 16000   # mas de 5 min: FLAC (la mitad que WAV de 16 bits, sin perdida)
            f = f"audio_{n[0]}.{'flac' if largo else 'wav'}"; sf.write(f"{d}/{f}", x, 16000, subtype="PCM_16" if largo else None); return {"archivo": f"{url}/{f}", "tipo": "audio", "nota": f"{len(x) / 16000:.1f} s de audio"}
        if x.ndim == 3 and x.dtype.kind in "uf" and x.shape[0] <= 64: return [salida(y, d, url, n) for y in x]   # lote de imagenes
        return x.tolist()
    if isinstance(x, dict): return {str(k): salida(v, d, url, n) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [salida(v, d, url, n) for v in x]
    if isinstance(x, str) and len(x) < 4096 and "\n" not in x and os.path.exists(x):
        j = d.split("/tareas/")[0]; r = os.path.realpath(x)
        if dentro(r, j):   # ya esta en la carpeta del cliente: enlace en su lugar (ruta relativa, sin copiar)
            rel = os.path.relpath(r, os.path.realpath(j)).replace(os.sep, "/"); return con_nota({"archivo": f"{url.split('/tareas/')[0]}/{rel}", "tipo": "carpeta" if os.path.isdir(r) else "archivo", "nombre": rel}, r)
        if os.path.isfile(x):
            f = os.path.basename(x); shutil.copy2(x, f"{d}/{f}"); return con_nota({"archivo": f"{url}/{f}", "tipo": "archivo", "nombre": f}, x)
    if isinstance(x, (str, int, float, bool)) or x is None: return x
    return str(x)

def vista_objetos(plan, res, adj):   # "detecta objetos": cada imagen con sus cajas dibujadas + las detecciones como JSON con nombres (antes: numeros sueltos)
    if not re.fullmatch(r"\s*#(\d+)=objetos\(imagenes=#0[^)]*\)\s*responde\(#\1\)\s*", plan or "") or not isinstance(res, list): return res
    ims = adj if isinstance(adj, list) else [adj]
    if len(ims) != len(res) or not all(isinstance(i, np.ndarray) and i.ndim == 3 for i in ims) or not any(res): return res
    sys.path.insert(0, os.path.join(orquesta.RAIZ, "externos")); import objetos
    return [{"imagen": objetos.dibuja(im, dets), "objetos": [{"clase": c, "confianza": s, "caja": list(bb)} for c, s, bb in dets]} if dets else {"objetos": []} for im, dets in zip(ims, res)]

def _mmss(t): return f"{int(t // 60)}:{t % 60:04.1f}"
def vista_tiempos(plan, res):   # hablantes, vad y sonidos devolvian numeros sueltos ([[0.4, 7.5, 1], ...]): tabla con encabezados, por audio
    m = re.fullmatch(r"\s*#(\d+)=(hablantes|vad|sonidos)\(audios=#0[^)]*\)\s*responde\(#\1\)\s*", plan or "")
    if not m or not isinstance(res, list) or not all(isinstance(r, (list, tuple)) for r in res): return res
    out = []
    for r in res:
        if not r: out.append(""); continue
        if m[2] == "hablantes":
            n = len({int(h) for _, _, h in r})
            out.append(f"**{n} hablante{'s' if n > 1 else ''}**\n\n| Hablante | Desde | Hasta |\n|---|---|---|\n" + "\n".join(f"| {int(h)} | {_mmss(a)} | {_mmss(b)} |" for a, b, h in r))
        elif m[2] == "vad":
            out.append(f"**{len(r)} tramo{'s' if len(r) > 1 else ''} con voz** ({sum(b - a for a, b in r):.1f} s en total)\n\n| Desde | Hasta |\n|---|---|\n" + "\n".join(f"| {_mmss(a)} | {_mmss(b)} |" for a, b in r))
        else: out.append("| Sonido | Probabilidad |\n|---|---|\n" + "\n".join(f"| {n} | {p:.0%} |" for n, p in r))
    return out

VIDEO = {".mp4", ".mkv", ".mov", ".webm", ".avi"}
def es_video(a): return isinstance(a, list) and len(a) == 1 and isinstance(a[0], str) and os.path.splitext(a[0])[1].lower() in VIDEO
PIDE_VIDEO = re.compile(r"\b(v[ií]deos?|videoclip|clip|monitos|animaci[oó]n|music video)\b", re.I)
CREA_VID = re.compile(r"\b(haz|hazme|haga|hagas|hacer|crea|crear|creame|cr[eé]ame|genera|generar|gen[eé]rame|arma|armar|[aá]rmame|make|create|produce)\b|\bpodr[ií]as\b", re.I)
def video_de_cancion(texto, plan, rutas, mensaje=""):
    texto = f"{texto or ''} {mensaje or ''}"
    if not plan or not PIDE_VIDEO.search(texto) or not CREA_VID.search(texto): return None
    r = next((r for r in reversed(rutas) if os.path.splitext(r)[1].lower() in AUD and os.path.isfile(os.path.splitext(r)[0] + ".receta.json")), None)
    if not r: return None
    v = "banda" if orquesta.BANDA.search(texto) else "imagenes"
    return f'#1=cancion(audio=#0, video="{v}", descripcion=#P)\nresponde(#1)\n', r

def plan_video(plan, adj):   # el enrutador ve un video como "datos": describe o documentos sobre el mp4 (OpenCV fallaba; documentos leia binario).
    if not es_video(adj) or not plan: return plan, adj
    if re.search(r"=(describe|documentos)\((imagenes|rutas)=#0", plan): return "#1=responde(preguntas=#P, contexto=#0)\nresponde(#1)\n", adj
    if re.search(r"\bimagenes\s*=\s*#0", plan):
        sys.path.insert(0, os.path.join(orquesta.RAIZ, "externos")); import llm
        fs, _ = llm.cuadros(adj[0])
        if fs: return plan, fs
    return plan, adj

def junta(xs):
    if not xs: return None
    if len(xs) == 1: return xs[0]
    if all(isinstance(x, list) for x in xs) and len({orquesta.tipo_adjunto(x) for x in xs}) == 1: return [y for x in xs for y in x]
    if len({orquesta.tipo_adjunto(x) for x in xs}) > 1: return xs[-1]   # tipos mezclados (el audio y su transcripcion): el mas reciente, que es el que se esta pidiendo
    return xs[0]

def sin_adjunto(mensaje, peticion):
    return mensaje if mensaje and len(mensaje) > len(peticion) + 40 else None   # (si no trae mas que la peticion, no hay que adjuntar: el experto falla con su mensaje)
def carpeta_propia(plan):
    return re.sub(r"\bcarpeta\s*=\s*#0\b", 'carpeta="."', plan)

def sin_expertos(plan, adj):
    return es_charla(plan, adj) or adj is None and "#0" in plan or bool(SOLO_NUMEROS.fullmatch(plan.strip()))

SOLO_NUMEROS = re.compile(r'#1=calcula\(expresiones=\[\s*"[\d\s.,-]*"(\s*,\s*"[\d\s.,-]*")*\s*\]\)\s*responde\(#1\)')
REFIERE = re.compile(r"\b(est[aeo]s?|es[aeo]s?|aquel\w*|anterior\w*|original\w*|adjunt\w*|mism[ao]s?)\b", re.I)
APUNTA = re.compile(r"\b(ha[zc]|hag|rehaz|pon|p[oó]n|cambi|c[aá]mbi|vuelv|vu[eé]lv|convi[eé]rt|ajust|aj[uú]st|edit|ed[ií]t|mejor|quit|qu[ií]t|agr[eé]g|a[nñ]ad|"
                    r"d[eé]j|p[ií]nt|dib[uú]j|recort|rec[oó]rt|gir|g[ií]r|colore|color[eé]|ilumin|ilum[ií]n|oscurec|oscur[eé]c)\w*?(la|lo|las|los|le|les)\b", re.I)
NOMBRA_SU_ARCHIVO = re.compile(r"\b(this|that|these|those|the|est[aeo]s?|es[aeo]s?|del|el|la|los|las)\s+(videos?|v[ií]deos?|audios?|clips?|songs?|canci[oó]n|canciones|recordings?|grabaci[oó]n|grabaciones|"
                               r"photos?|fotos?|images?|im[aá]gen(es)?|pictures?|documents?|documentos?|files?|archivos?|pdfs?)\b", re.I)
CREATIVO = re.compile(r"\b(historias?|cuentos?|chistes?|poemas?|poes[ií]as?|canci[oó]n|canciones|adivinanzas?|stor(y|ies)|jokes?|poems?)\b", re.I)
ARCHIVO = re.compile(r"\b(archivo|im[aá]gen|foto|video|v[ií]deo|audio|documento|pdf|grabaci|transcripci|texto|dibujo)\w*", re.I)
def inventa(texto, plan):
    # contestaba "El archivo no dice una historia" (regla de fidelidad de responde). Si se pide inventar algo y no nombra archivos, van sin ellos
    return bool(plan) and re.fullmatch(r"#1=responde\(preguntas=#P\)\s*responde\(#1\)\s*", plan.strip() + "\n") is not None and bool(CREATIVO.search(texto)) and not REFIERE.search(texto) and not ARCHIVO.search(texto)
DOC = re.compile(r"\b(el|la|los|las|del|al|este|esta|ese|esa)\s+(acta|documento|archivo|contrato|carta|informe|reporte|pdf|nota|texto|transcripci[oó]n|lista|tabla|hoja|libro|presentaci[oó]n|correo)\b", re.I)
def nombra_adjunto(texto, rutas, plan):
    # si el plan sin archivos lee la peticion como texto (textos=#P) y la peticion nombra el adjunto (su nombre o "el documento/el acta..."), van con el archivo
    nombres = {re.sub(r"^[0-9a-f]{16}_\d+_", "", os.path.splitext(os.path.basename(r))[0]).lower() for r in rutas}
    nombra = lambda x: bool(DOC.search(x)) or any(len(n) >= 3 and re.search(rf"\b{re.escape(n)}\b", x.lower()) for n in nombres)
    if re.search(r"\btextos\s*=\s*#P\b", plan or ""): return nombra(texto)
    m = re.search(r'\btextos\s*=\s*\[\s*"([^"]{1,40})"\s*\]', plan or "")
    return bool(m) and nombra(m[1])
def sin_archivos(plan):
    if not plan or "#0" in plan or orquesta.CORTE in plan or REFIERE.search(plan) or re.search(r"\b(rutas|carpeta|patron)\s*=", plan): return False
    if re.search(r"=archivos\(", plan): return False
    if re.search(r"\bdestino\s*=", plan): return False
    try: pasos, _ = orquesta.plan(plan, orquesta.registro())
    except Exception: return False
    reg = orquesta.registro()   # le falta un parametro obligatorio (el archivo, casi siempre): no se hace sin los adjuntos
    if any(a.get(p) == -1 and (orquesta._es_adj(reg[nom], p) or p in ("imagenes", "audios", "rutas")) and re.search(r"imagen|audio|video|archivo|ruta|media", reg[nom]["entrada"][p], re.I)
           and not re.search(r"\btexto", reg[nom]["entrada"][p], re.I) for _, nom, a in pasos if nom in reg for p in a): return False
    if any(p not in a for _, nom, a in pasos for p, d in reg.get(nom, {}).get("entrada", {}).items() if "opcional" not in d.lower() and "por defecto" not in d.lower()): return False
    return any(nom not in GENERALISTA for _, nom, _ in pasos)

def imagen_mezclada(adjs): return len(adjs) > 1 and len(ts := {orquesta.tipo_adjunto(a) for a in adjs}) > 1 and "imagen" in ts

_rutas, _turno = {}, threading.BoundedSemaphore(2)
def enruta_remoto(texto, adj, nivel2=False):   # plan para la petición, con memoria de 2 min (la interfaz pide /plan y luego /tarea). None si el modelo no responde
    k = (texto, None if adj is None else "media" if orquesta.es_media(adj) else orquesta.tipo_adjunto(adj), nivel2)
    if k in _rutas and time.time() - _rutas[k][0] < 120: return _rutas[k][1]
    t0 = time.time()
    try:
        with _turno: planes, niv = orquesta.enruta([texto], adjuntos=[adj])
    except Exception as e: registra_error(e, "plan"); return None
    if len(_rutas) > 512: _rutas.clear()
    r = dict(plan=planes[0], nivel=niv[0], ms=round((time.time() - t0) * 1e3, 1)); _rutas[k] = (time.time(), r); return r
def fatal(donde):
    print(f"{time.strftime('%H:%M:%S')} FATAL: error de CUDA {donde}; el trabajador se reinicia", flush=True); os._exit(3)
def lotes():   # hilo unico que usa la GPU
    orquesta.HILO_GPU = threading.get_ident()   # los expertos que corren aqui llaman a los demas directo (en_cola, video_monitos._expertos)
    while True:
        espera_q = 0.001 if lentos else (30.0 if orquesta._ram or orquesta._uso else None)   # con expertos en la GPU tambien despierta: baja_gpu_inactiva
        try: it = [cola.get(timeout=espera_q)]
        except queue.Empty: it = []
        t = time.time()
        while it and len(it) < LOTE_MAX and (r := VENTANA - (time.time() - t)) > 0:
            try: it.append(cola.get(timeout=r))
            except queue.Empty: break
        if not it:
            if lentos: un_trozo()
            else:
                try: baja_gpu_inactiva(); poda_ram_inactiva()
                except Exception as e: registra_error(e, "mantenimiento")   # este hilo atiende todas las tareas: la limpieza nunca debe matarlo
            continue
        t0 = ocupado[0] = time.time()
        for x in it: x["espera_s"] = round(t0 - x["llega"], 3)
        fns = [x for x in it if x.get("fn")]
        for x in fns:   # P0: embeddings/vectores se despachan y liberan antes de cualquier tarea pesada del lote
            if not toma(x, "gpu"): continue   # quien la pidio se canso y la calculo fuera (CPU): no se repite
            try: x["res"] = x["fn"]()
            except Exception as e: x["res"] = e
            x["lote"] = len(it); x["proceso_s"] = round(time.time() - t0, 3); x["listo"].set()
        it_ = it; it = [x for x in it if not x.get("fn")]
        dir_ = sorted((x for x in it if x.get("experto")), key=prioridad_de); pet = [x for x in it if not x.get("experto")]
        pesado = False
        for x in dir_:
            if x["experto"] in PESADOS_RAM: pesado = True
            if x["experto"] in TROZOS and en_trozos(x, x["experto"], {k: v for k, v in (x.get("params") or {}).items() if v != "#0"}): continue
            if x.get("res") is not None: continue
            try:
                if x["experto"] in SOLO_API:
                    x["res"] = solo_api(x["experto"], x.get("params") or {}, x["jaula"])
                else:
                    a = x["adj"]; a = [a] if a is not None and orquesta.tipo_adjunto(a) in ("audio", "texto") else a   # como en resuelve: el adjunto es un lote de 1
                    p = {k: (a if v == "#0" else v) for k, v in (x.get("params") or {}).items()}; orquesta.en_jaula(p, x["jaula"])
                    if getattr(orquesta.modulo(x["experto"], orquesta.registro()[x["experto"]]), "JAULA", False): p["jaula"] = x["jaula"]
                    if x["experto"] == "ejecuta_codigo" and not orquesta.CODIGO: raise PermissionError("ejecutar codigo solo esta disponible en local (VELANOVUS_CODIGO=1)")
                    x["res"] = orquesta.llama(x["experto"], **p)
            except Exception as e: x["res"] = e
            if prioridad_de(x) < 2:   # P0/P1 responden ya sin esperar a un P2 (3D) en el mismo lote
                x["lote"] = len(it); x["proceso_s"] = round(time.time() - t0, 3); x["listo"].set()
        sin = [x for x in pet if not x.get("plan")]; t_enr, niv = 0.0, [x.get("nivel", 1) for x in pet]
        if sin:   # respaldo: el servicio del enrutador no respondio; se enruta aqui (en el hilo de la GPU)
            try:
                t1 = time.time(); planes, niv = orquesta.enruta([x["texto"] for x in sin], adjuntos=[x["adj"] for x in sin]); t_enr = (time.time() - t1) * 1e3
                for x, p in zip(sin, planes):
                    x["plan"] = p
                    if x["adj"] is None and "#0" in p and (m := sin_adjunto(x.get("mensaje"), x["texto"])) is not None: x["adj"] = m
                    if x["chat"] and es_charla(p, x["adj"]):
                        x["charla"], x["res"], x["lote"], x["proceso_s"] = True, None, len(it), round(time.time() - t0, 3); x["listo"].set()   # Go contesta ya; no espera a los expertos del lote
            except Exception as e:   # sin enrutador: el chat sigue como conversacion; las tareas reciben el error
                if "CUDA error" in str(e): fatal("en el enrutador")
                print(f"{time.strftime('%H:%M:%S')} ERROR del enrutador con {len(sin)} peticiones (largos {[len(x['texto']) for x in sin]}): {type(e).__name__}", flush=True)
                for x in sin:
                    x["charla"], x["res"] = (True, None) if x["chat"] else (False, e)
                    if x["chat"]: x["lote"], x["proceso_s"] = len(it), 0.0; x["listo"].set()
                fuera = {id(x) for x in sin}; pet = [x for x in pet if id(x) not in fuera]
        if pet:
            pet = [x for x in pet if not x.get("charla")]
            for x in pet:
                x["plan"] = orquesta.largo_a_peticion(x["plan"])
                if orquesta.CORTE in x["plan"]: x["res"] = ValueError("peticion demasiado larga para elegir expertos: adjunta el texto como documento (o usa el chat)")
            pet = [x for x in pet if not ((ea := args_plan(x["plan"], x["adj"])) and en_trozos(x, *ea)) and not isinstance(x.get("res"), Exception)]   # grandes: a la ronda de trozos
            for x in [x for x in pet if plan_aparte(x["plan"])]: corre_aparte(x, *plan_aparte(x["plan"])); x["aparte"] = True   # video_monitos: en su hilo
            pet = [x for x in pet if not x.get("aparte")]
        if pet:
            try:
                res, planes, tiempos = orquesta.resuelve([x["texto"] for x in pet], [x["adj"] for x in pet], jaulas=[x["jaula"] for x in pet], planes=[x["plan"] for x in pet], sin_red=[bool(x.get("sin_red")) for x in pet])
                tiempos = {f"enrutador (nivel 2: {list(niv).count(2)})": max([t_enr] + [x.get("ms_enr", 0) for x in pet]) / 1e3, **tiempos}
                for x, r, p in zip(pet, res, planes): x["res"], x["plan"] = r, p
                olvida_rescates()
                tiempos = {k: round(v * 1e3, 1) for k, v in tiempos.items()}
                for x in pet: x["tiempos_ms"] = tiempos
            except Exception as e:
                for x in pet: x["res"] = e
        dt = time.time() - t0
        if it: print(f"{time.strftime('%H:%M:%S')} lote {len(it)} en {dt:.2f} s | {pet[0].get('tiempos_ms') if pet else 'directas'}", flush=True)
        stats["lotes"] += 1; stats["tareas"] += len(it); stats["ocupado_s"] += dt
        if malos := [x for x in it if "CUDA error" in str(x.get("res")) or "AcceleratorError" in type(x.get("res")).__name__]:
            for x in malos: registra_error(x["res"], x.get("id", "?")) if isinstance(x["res"], BaseException) else None
            fatal("en el lote")
        for x in it_:
            if "partes" in x or x.get("charla") or x.get("aparte") or x["listo"].is_set(): continue   # en trozos, charla o ya liberado (P0/P1): no repetir
            x["lote"] = len(it); x["proceso_s"] = round(dt, 3); x["listo"].set()
        if pesado or dt >= 3.0 or any(any(e in (x.get("plan") or "") for e in PESADOS_RAM) for x in pet): trim_ram()
        poda_ram_inactiva()
        ocupado[0] = 0.0; _ultimo_lote[0] = time.monotonic()
        if lentos: un_trozo()   # un trozo entre lote y lote

_hb, _hb_mu = [], threading.Lock()
def habilidades_listas():   # el modelo de vectores se elige una vez (qwen3_emb, e5 o ninguno)
    import habilidades as HB
    with _hb_mu:
        if not _hb:
            HB.modelo = HB.carga_modelo(); _hb.append(1)
            HB.traduce = lambda t: llm.pide("Translate the user's request into English, in one or two sentences. Keep names, tools and file types. Do not answer it: output only the translation.", t, max_tokens=160, aux=True, piensa=False)[0]
    return HB
def afinador():   # cada 10 min: si el trabajador está libre y hay de dónde aprender, afina las carpetas grandes (habilidades.toca_afinar)
    def escribe(ts):
        if cola.qsize() or ocupado[0]: raise RuntimeError("ocupado")   # lo hecho queda guardado: sigue la próxima vez
        return llm.pide(HB.PIDE_SINT, ts, max_tokens=220, temp=0.7, aux=True, piensa=False)
    while True:
        time.sleep(600)
        import habilidades as HB
        try: HB.olvida(time.time() - 30 * 86400)   # los pedidos con los que aprende duran lo mismo que las conversaciones
        except Exception as e: registra_error(e, "olvida habilidades")
        if not _hb: continue
        for ix in list(HB._indices.values()):
            try:
                if not cola.qsize() and not ocupado[0] and HB.toca_afinar(ix): print("habilidades afinadas:", ix.raiz, HB.afina(ix, escribe), flush=True)
            except Exception as e: registra_error(e, "afina habilidades")

CLAVE = os.environ.pop("VELANOVUS_CLAVE", "")
RE_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MAX_CUERPO = 16 << 20
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _json(self, o, c=200):
        b = json.dumps(o, ensure_ascii=False).encode(); self.send_response(c); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _lee_json(self, max_bytes=MAX_CUERPO):
        n = int(self.headers.get("Content-Length") or -1)
        if not 0 <= n <= max_bytes: raise ValueError("tamano de peticion invalido")
        q = json.loads(self.rfile.read(n))
        if not isinstance(q, dict): raise ValueError("se esperaba un objeto JSON")
        return q
    def _permiso(self):   # el puerto es local, pero solo Velanovus tiene la clave: ni otras cuentas del equipo ni una pagina web pueden usar los expertos
        if hmac.compare_digest(self.headers.get("Authorization", "").encode(), f"Bearer {CLAVE}".encode()) or not CLAVE: return True
        self._json({"error": "sin permiso"}, 401); return False
    def do_GET(self):
        if not self._permiso(): return
        if self.path == "/expertos": return self._json(orquesta.lista())
        if self.path == "/salud":
            return self._json(dict(ok=True, cola=cola.qsize(), rss_GB=round(rss_gb(), 2), vram_GB=round(torch.cuda.memory_allocated() / 2**30, 2), pico_GB=round(torch.cuda.max_memory_allocated() / 2**30, 2), aux=llm.AUX, en_ram=sorted(orquesta._ram), gpu_MB=orquesta.vram_expertos(), a_ram=len(orquesta.EN_RAM), descargados=len(orquesta.DESCARGADOS), faltan=orquesta._reg.get("faltan", {}), lote_en_curso_s=round(time.time() - ocupado[0]) if ocupado[0] else 0, **stats))
        if self.path == "/pico_cero":
            torch.cuda.reset_peak_memory_stats(); return self._json({"ok": True})
        self._json({"error": "no existe"}, 404)
    def do_POST(self):
        if not self._permiso(): return
        if self.path == "/wiki":
            try: q = self._lee_json(64 << 10); import wikipedia
            except Exception as e: return self._json({"error": f"{type(e).__name__}: {e}"}, 400)
            try: return self._json(dict(texto=wikipedia.referencia(str(q.get("texto", ""))[:500], "en" if q.get("idioma") == "en" else "es", k=max(1, min(int(q.get("k") or 3), 6)), largo=max(200, min(int(q.get("largo") or 700), 1500)), vec=vec_cola) + hechos_tema(q)))
            except Exception as e: return self._json({"error": f"{type(e).__name__}: {e}"}, 500)
        if self.path == "/vectores":
            try: q = self._lee_json(); assert isinstance(q.get("textos"), list) and len(q["textos"]) <= 4096
            except Exception as e: return self._json({"error": f"{type(e).__name__}: {e}"}, 400)
            ts, tipo = [str(t)[:2000] for t in q["textos"]], q.get("tipo", "pasaje")
            if "vectores" not in orquesta.registro(): return self._json({"error": "la busqueda por significado no esta instalada"}, 503)
            x = dict(id="vectores", fn=lambda: orquesta.llama("vectores", textos=ts, tipo=tipo, crudo=True), llega=time.time(), listo=threading.Event())
            cola.put(x)
            if not espera_o_suelta(x, VEC_ESPERA):
                try: return self._json({"vectores": [[round(float(v), 4) for v in r] for r in vectores_cpu(ts, tipo)]})   # mismo e5 en el CPU (~10 ms por consulta)
                except Exception as e: return self._json({"error": f"{type(e).__name__}: {e}"}, 500)
            if isinstance(x["res"], BaseException): return self._json({"error": str(x["res"])}, 500)
            return self._json({"vectores": [[round(float(v), 4) for v in r] for r in x["res"]]})
        if self.path in ("/habilidades", "/habilidades/evento", "/habilidades/estado", "/habilidades/olvida"):   # Skill Caster (habilidades.py): las carpetas las da Velanovus
            try: q = self._lee_json(256 << 10); rs = [str(r) for r in q.get("raices") or []][:8]; assert all(os.path.isabs(r) for r in rs)
            except Exception as e: return self._json({"error": f"{type(e).__name__}: {e}"}, 400)
            try:
                if self.path == "/habilidades/olvida": import habilidades; habilidades.olvida(); return self._json({"ok": True})
                HB = habilidades_listas()
                if self.path == "/habilidades/estado": return self._json({"carpetas": HB.estado(rs), "modelo": getattr(HB.modelo, "nombre", None)})
                if self.path == "/habilidades/evento": HB.evento(rs[0], str(q.get("consulta", ""))[:2000], str(q.get("ruta", "")), q.get("bueno", True)); return self._json({"ok": True})
                return self._json(HB.busca(rs, str(q.get("consulta", ""))[:4000], max(1, min(int(q.get("k") or 8), 30))))
            except Exception as e: return self._json({"error": f"{type(e).__name__}: {e}"}, 500)
        if self.path == "/es_lugar":
            try: q = self._lee_json(64 << 10); import lugares; return self._json(lugares.es_lugar(str(q.get("texto", ""))[:120], bool(q.get("suelto"))))
            except Exception as e: return self._json({"error": f"{type(e).__name__}: {e}"}, 400)
        if self.path == "/kit_redes":
            try:
                q = self._lee_json(256 << 10)
                j = jaula(q.get("cliente")); j_real = os.path.realpath(j)
                vid = os.path.realpath(str(q.get("video", "")))
                if not dentro(vid, j_real) or not os.path.isfile(vid):
                    return self._json({"error": "video fuera de tu carpeta"}, 403)
            except Exception as e: return self._json({"error": f"{type(e).__name__}: {e}"}, 400)
            if not KIT_SEM.acquire(timeout=15):
                return self._json({"error": "demasiados kits en curso, intenta en unos segundos"}, 429)
            try:
                import kit_redes as KR
                res = KR.usa(vid, titulo=str(q.get("titulo", ""))[:120], incluir_short=bool(q.get("incluir_short")), jaula=j, idioma=q.get("idioma"))
                cli = os.path.basename(j_real)
                def a_url(p):
                    if not p: return None
                    pr = os.path.realpath(p)
                    return f"/v1/archivos/{cli}/{os.path.relpath(pr, j_real).replace(os.sep, '/')}" if dentro(pr, j_real) else None
                for k in ("miniatura_16x9", "portada_9x16", "subtitulos", "short_9x16", "textos_archivo", "zip"):
                    res[k] = a_url(res.get(k))
                return self._json(res)
            except Exception as e: return self._json({"error": f"{type(e).__name__}: {e}"}, 500)
            finally: KIT_SEM.release()
        if self.path not in ("/tarea", "/plan"): return self._json({"error": "no existe"}, 404)   # /plan: lo mismo hasta tener el plan, sin ejecutar (la UI muestra los pasos mientras /tarea trabaja)
        try:
            q = self._lee_json(); tid = str(q.get("id", ""))
            if not RE_ID.fullmatch(tid): return self._json({"error": "id de tarea invalido"}, 400)
            j = jaula(q.get("cliente")); d = os.path.realpath(os.path.join(j, "tareas", tid))
            if not dentro(d, os.path.realpath(j)): return self._json({"error": "id de tarea invalido"}, 400)
            os.makedirs(d, mode=0o700, exist_ok=True)
            adjs = []
            for ruta in q.get("adjuntos") or ([q["adjunto"]] if q.get("adjunto") else []):   # varios: los de la conversacion que se reutilizan
                r = os.path.realpath(ruta)
                if not dentro(r, j) or not os.path.isfile(r): return self._json({"error": "adjunto fuera de tu carpeta"}, 400)
                adjs.append(entrada(r))
            adj = junta(adjs)
        except Exception as e: return self._json({"error": f"{type(e).__name__}: {e}"}, 400)
        rutas_adj = [os.path.realpath(r) for r in q.get("adjuntos") or ([q["adjunto"]] if q.get("adjunto") else [])]
        x = dict(id=tid, texto=q.get("texto", ""), experto=q.get("experto"), params=q.get("params"), chat=bool(q.get("chat")), adj=adj, mensaje=q.get("mensaje"), jaula=j, prioridad=q.get("prioridad"), batch=bool(q.get("batch")), sin_red=bool(q.get("sin_red")), llega=time.time(), listo=threading.Event())
        r = None; n2 = bool(q.get("nivel2"))
        vc = None if x["experto"] else video_de_cancion(x["texto"], "-", rutas_adj, x.get("mensaje"))   # antes de enrutar: el plan sin archivos (video_monitos(historia=#P)) soltaba la cancion
        if not x["experto"] and adjs and not vc:   # con archivos: tambien sin ellos (en paralelo); si el plan se hace sin archivos, se ignoran
            with concurrent.futures.ThreadPoolExecutor(2) as ex:
                f0 = ex.submit(enruta_remoto, x["texto"], None, n2); f1 = None if imagen_mezclada(adjs) else ex.submit(enruta_remoto, x["texto"], adj, n2)
                r0, r = f0.result(), f1 and f1.result()
            ed = orquesta.edicion(x["mensaje"] or x["texto"], r0["plan"]) if r0 and all(p.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")) for p in rutas_adj) else None
            if ed: r = {**r0, "plan": ed}
            elif r0 and (sin_archivos(r0["plan"]) and not nombra_adjunto(x["texto"], rutas_adj, r0["plan"]) and not APUNTA.search(x["texto"]) and not NOMBRA_SU_ARCHIVO.search(x["texto"]) or inventa(x["texto"], r0["plan"])): x["adj"] = adj = None; adjs, rutas_adj, r = [], [], r0
        if vc: x["plan"], x["adj"], x["nivel"], x["ms_enr"] = *vc, 0, 0
        elif not x["experto"] and imagen_mezclada(adjs):   # imagen + audio/documento: un solo #0 no los cubre; cada archivo a texto (describe, futo, documentos) y responde con todos
            x["adj"], x["plan"], x["nivel"], x["ms_enr"] = [rutas_adj], "#1=responde(preguntas=#P, contexto=#0)\nresponde(#1)\n", 0, 0
        elif not x["experto"] and (r := r or enruta_remoto(x["texto"], adj, n2)):
            x["plan"], x["nivel"], x["ms_enr"] = r["plan"], r["nivel"], r["ms"]
            if len(adjs) > 1 and not orquesta.adjunto_ok(x["plan"], adj):   # varios archivos (el audio y su transcripcion): el que encaja con el plan
                x["adj"] = adj = next((a for a in reversed(adjs) if orquesta.adjunto_ok(x["plan"], a)), adj)
            if rutas_adj and re.search(r"\brutas\s*=\s*#0\b", x["plan"]): x["adj"] = [r for r, a in zip(rutas_adj, adjs) if a is adj] or rutas_adj   # solo la ruta del adjunto elegido (no el .srt de al lado)   # formatos, comprime, documentos...: quieren el archivo, no la imagen decodificada
            if adj is None: x["plan"] = carpeta_propia(x["plan"])
            x["plan"], x["adj"] = plan_video(x["plan"], x["adj"]); adj = x["adj"]
            if adj is None and "#0" in x["plan"] and (m := sin_adjunto(x["mensaje"], x["texto"])) is not None: x["adj"] = adj = m   # el texto venia en el mensaje
            x["plan"] = lugar_del_mensaje(x["plan"], x.get("mensaje"))
            if x["chat"] and es_charla(x["plan"], adj) or q.get("de_chat") and sin_expertos(x["plan"], adj):   # conversacion: no toca la cola de la GPU
                return self._json(dict(id=x["id"], charla=True, plan=x["plan"], espera_s=0.0, proceso_s=round(time.time() - x["llega"], 3)))
        if q.get("sin_red"):   # el agente en carpetas: internet solo con permiso
            if x["experto"] in orquesta.CON_RED or orquesta.usa_red(x.get("plan")): return self._json({"error": "esto necesita internet: vuelve a pedirlo con red=true (se le pregunta al usuario)"}, 409)
        if self.path == "/plan": return self._json(dict(id=x["id"], plan=x.get("plan"), charla=False))
        cola.put(x); x["listo"].wait()
        if x.get("charla"): return self._json(dict(id=x["id"], charla=True, plan=x.get("plan"), espera_s=x["espera_s"], proceso_s=x["proceso_s"]))
        url = f"/v1/archivos/{os.path.basename(j)}/tareas/{tid}"
        if not isinstance(x["res"], BaseException): x["res"] = vista_tiempos(x.get("plan"), vista_objetos(x.get("plan"), x["res"], x["adj"]))
        self._json(dict(id=x["id"], respuesta=salida(x["res"], d, url), plan=x.get("plan"), tiempos_ms=x.get("tiempos_ms"), lote=x["lote"], espera_s=x["espera_s"], proceso_s=x["proceso_s"]),
                   200 if not isinstance(x["res"], BaseException) else 422)

if __name__ == "__main__":
    if sys.argv[1:] == ["--prueba"]:
        import io
        for ok_id in ("t1", "doc_0123abcd", "desc_deadbeef-1"): assert RE_ID.fullmatch(ok_id), ok_id
        for bad_id in ("", "..", "../escape", "a/b", "a\\b", "x" * 65, "id con espacios"): assert not RE_ID.fullmatch(bad_id), bad_id
        class _Fake(H):
            def __init__(self, body, cl=None): self.headers = {"Content-Length": str(len(body) if cl is None else cl)}; self.rfile = io.BytesIO(body)
        assert _Fake(b'{"id":"ok"}')._lee_json() == {"id": "ok"}
        for bad_cl, bad_body in ((-1, b"{}"), (MAX_CUERPO + 1, b"{}"), (2, b"[]"), (None, b"not-json")):
            try: _Fake(bad_body, bad_cl)._lee_json(); raise AssertionError((bad_cl, bad_body))
            except ValueError: pass
        print("ok trabajador"); sys.exit(0)
    orquesta.CODIGO = os.environ.get("VELANOVUS_CODIGO") == "1"   # ejecutar Python: solo si quien instala lo activa
    puerto = int(sys.argv[sys.argv.index("--puerto") + 1]) if "--puerto" in sys.argv else 8099
    os.umask(0o077); threading.Thread(target=lotes, daemon=True).start()
    def calienta():   # índices de búsqueda listos antes de la primera petición (con e5, unos segundos la primera vez; luego salen de la caché)
        try: orquesta.busca("hola"); orquesta.ejemplos_rag("hola", 1)
        except Exception as e: registra_error(e, "calienta")
        try: from catalogos import arreglos; arreglos.construye(BASE)
        except Exception as e: registra_error(e, "arreglos")
    threading.Thread(target=calienta, daemon=True).start()
    threading.Thread(target=afinador, daemon=True).start()
    print(f"trabajador listo en 127.0.0.1:{puerto} con {len(orquesta.registro())} expertos; faltan paquetes para {orquesta._reg['faltan']}", flush=True); ThreadingHTTPServer(("127.0.0.1", puerto), H).serve_forever()
