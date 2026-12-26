# Orquestador: convierte una petición en un plan de expertos y lo ejecuta.
import importlib, importlib.util, json, math, os, sys, threading, unicodedata
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
from torch_opcional import torch
LIBRE_MAX = 512 * 2**20
import numpy as np
RAIZ = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, RAIZ)
_modelos = {}

_reg = {}
def registro():   # en memoria; se relee solo si cambia el archivo (experto.py / programa.py registran expertos nuevos)
    t = os.path.getmtime(f"{RAIZ}/expertos.json")
    if _reg.get("t") != t:
        with open(f"{RAIZ}/expertos.json", encoding="utf-8") as f: todos = json.load(f)
        _reg.update(t=t, r={k: e for k, e in todos.items() if not faltan(k)}, faltan={k: x for k in todos if (x := faltan(k))})
    return _reg["r"]
# Paquetes que cada experto necesita para trabajar. Si falta alguno, ese experto no se ofrece (y /salud dice cuál falta).
NECESITA = {"collatz": ["!gcc"], "calcula": ["sympy"], "codigos": ["cv2"], "documentos": ["pypdfium2", "docx", "openpyxl", "pptx", "bs4"], "formatos": ["PIL", "soundfile"], "ejecuta_codigo": ["!bwrap"], "vectores": ["onnxruntime", "tokenizers", "@e5"], "video3d": ["playwright", "!ffmpeg", "!navegador"],
            "crea_documento": ["docx", "openpyxl", "pptx", "latex2mathml", "mathml2omml"], "diseno": ["playwright", "!navegador"], "kit_redes": ["PIL", "!ffmpeg"],
            "futo": ["onnxruntime", "!ffmpeg", "@futo_es|futo_en"], "habla": ["!ffmpeg", "!voz"],
            "vad": ["onnxruntime", "!ffmpeg", "@vad"], "sonidos": ["onnxruntime", "!ffmpeg", "@sonidos_ast"], "idioma": ["!ffmpeg", "@idioma"], "hablantes": ["onnxruntime", "!ffmpeg", "@hablantes", "@vad"],
            "limpia_voz": ["onnxruntime", "!ffmpeg", "@limpia_voz"], "separa_musica": ["onnxruntime", "!ffmpeg", "@separa_musica"], "subtitula": ["onnxruntime", "!ffmpeg", "@futo_es|futo_en"], "recorta": ["onnxruntime", "!ffmpeg", "@futo_es|futo_en"],
            "genera_imagen": ["onnxruntime", "!imagen", "@filtro_imagen"], "mejora_imagen": ["onnxruntime", "@sin_fondo|escala"], "ocr": ["onnxruntime", "@ocr"], "describe": ["onnxruntime", "tokenizers", "@describe"], "objetos": ["onnxruntime", "@objetos"],
            "segmenta": ["onnxruntime", "@segmenta", "@objetos"], "profundidad": ["onnxruntime", "@profundidad"], "rostros": ["cv2", "@rostros"], "busca_imagen": ["onnxruntime", "tokenizers", "@busca_imagen"], "busca_objeto": ["onnxruntime", "!ffmpeg", "@objetos"],
            "video_monitos": ["PIL", "cv2", "onnxruntime", "!ffmpeg", "!voz", "!imagen", "@filtro_imagen", "@sin_fondo", "@monitos"],
            "traduce": ["onnxruntime", "tokenizers", "@traduce"],
            "reordena": ["onnxruntime", "tokenizers", "@reordena", "@e5"],
            "extrae": ["onnxruntime", "tokenizers", "@extrae"],
            "busca_docs": ["onnxruntime", "tokenizers", "@e5", "@reordena", "pypdfium2", "docx", "openpyxl", "pptx", "bs4"],
            "dobla": ["onnxruntime", "tokenizers", "!ffmpeg", "!voz", "@futo_es|futo_en", "@traduce"],
            "lugares": ["@lugares"],
            "clima": ["!internet", "@lugares"],
            "tipo_cambio": ["!internet"],
            "noticias": ["!internet", "onnxruntime", "tokenizers", "@e5"],
            "busca_web": ["!internet", "!VELANOVUS_SEARCH_URL", "bs4"],
            "acciones": ["!internet", "!VELANOVUS_FINNHUB_KEY_FILE"],
            "cancion": ["!musica", "!ffmpeg", "onnxruntime"],
            "comprime": ["PIL"],
            "descomprime": ["PIL"]}   # «!programa», «@modelo» (modelos.json; «|»: basta uno)
def _voz(): sys.path[:0] = [] if f"{RAIZ}/externos" in sys.path else [f"{RAIZ}/externos"]; import habla; return habla.disponible()
def _imagen(): _m = f"{RAIZ}/externos"; sys.path[:0] = [] if _m in sys.path else [_m]; import genera_imagen; return genera_imagen.disponible()
def _musica(): _m = f"{RAIZ}/externos"; sys.path[:0] = [] if _m in sys.path else [_m]; import cancion; return cancion.disponible()
FUNCIONES = ("video3d", "crea_documento", "diseno", "kit_redes")   # no son expertos del plan: las usa el servidor y la interfaz las ofrece si está lo que necesitan
def faltan(k):
    import shutil, modelos, navegador
    hay = lambda p: navegador.ruta() is not None if p == "!navegador" else _voz() if p == "!voz" else _imagen() if p == "!imagen" else _musica() if p == "!musica" else os.environ.get("VELANOVUS_INTERNET") == "1" if p == "!internet" else bool(os.environ.get(p[1:])) if p.startswith("!VELANOVUS_") else shutil.which(p[1:]) is not None if p[0] == "!" else any(map(modelos.instalado, p[1:].split("|"))) if p[0] == "@" else importlib.util.find_spec(p) is not None
    if k == "describe" and os.environ.get("VELANOVUS_VISION") == "1": return []   # lo hace el modelo de chat
    return [p.replace("@", "modelo ").replace("|", " o ").lstrip("!") for p in NECESITA.get(k, []) if not hay(p)]
_pl = {}
def _plantillas():   # plantillas cuyo plan solo usa expertos instalados
    if _pl.get("reg") is not registro():
        import types, plantillas as E
        P = {f: v for f, v in E.P.items() if set(re.findall(r"=(\w+)\(", v[1])) <= set(registro())}
        _pl.update(reg=registro(), E=types.SimpleNamespace(P=P, ejemplo=lambda r, val, fam: E.ejemplo(r, val, fam, fams=list(P))))
    return _pl["E"]
CON_RED = ("clima", "tipo_cambio", "noticias", "busca_web", "acciones")   # los expertos que salen a internet
SIN_RED = set()   # peticiones del agente en carpetas sin permiso de internet
def usa_red(plan): return bool(re.search(r"\b(" + "|".join(CON_RED) + r")\(", plan or ""))
def lista(): return {k: {c: e.get(c) for c in ("tipo", "perfil", "descripcion", "entrada", "salida", "ubicacion", "ubicacion_gpu")} for k, e in registro().items()} | {k: {"tipo": "funcion"} for k in FUNCIONES if not faltan(k)}


OOM_ESPERAS = (1.0, 2.5)
def _espera_oom(intentos):   # True si espero y vacio cache; en pruebas sin CUDA inicializada devuelve False sin dormir
    if not torch.cuda.is_initialized() or intentos >= len(OOM_ESPERAS): return False
    import gc; gc.collect(); torch.cuda.empty_cache(); time.sleep(OOM_ESPERAS[intentos]); gc.collect(); torch.cuda.empty_cache(); return True



def llama(nombre, **p):
    if nombre == "ejecuta_codigo" and not CODIGO: raise PermissionError("ejecutar codigo solo esta disponible en local (VELANOVUS_CODIGO=1)")
    e = registro()[nombre]
    if e["tipo"] == "programa":
        p = _validos(nombre, next(iter(importlib.import_module("programas." + nombre).VARIANTES.values())), p)
        x = next(iter(p.values())); n = len(x); en_gpu = torch.is_tensor(x) and x.is_cuda and e.get("ubicacion_gpu")
        u = e["ubicacion_gpu"] if en_gpu else e["ubicacion"]; lote = min(u, key=lambda L: abs(math.log10(max(n, 1)) - math.log10(int(L))))
        v = u[lote].removeprefix("copia+")
        if not v.startswith("gpu-residente") and torch.is_tensor(x): p = {k: t.cpu().numpy() for k, t in p.items()}
        return importlib.import_module("programas." + nombre).VARIANTES[v](**p)   # import_module usa sys.modules: barato
    if e["tipo"] == "externo":   # carga y compila dentro del modulo, una vez por proceso; si la VRAM se llena, baja a la RAM (o descarga) los menos recientes y reintenta
        _a_gpu(nombre); _uso.pop(nombre, None); _uso[nombre] = 1
        p = _validos(nombre, modulo(nombre, e).usa, p)
        _en_curso[nombre] = _en_curso.get(nombre, 0) + 1
        vacio, esperas = False, 0
        try:
            while True:
                try:
                    r = modulo(nombre, e).usa(**p)
                    if torch.cuda.memory_reserved() - torch.cuda.memory_allocated() > LIBRE_MAX: torch.cuda.empty_cache()   # devuelve el pico temporal de este experto: el siguiente lo reusa
                    return r
                except torch.cuda.OutOfMemoryError as ex:
                    ultimo = str(ex)
                    FALTAS.append((nombre, round(torch.cuda.memory_allocated() / 2**30, 2), round(torch.cuda.memory_reserved() / 2**30, 2), str(ex).split("Tried to allocate ")[-1].split(". ")[0] if "Tried" in str(ex) else "?",
                                   {k: (type(v).__name__, len(v) if hasattr(v, "__len__") else v, [getattr(x, "shape", type(x).__name__) for x in v][:4] if isinstance(v, list) else getattr(v, "shape", None)) for k, v in p.items()}))
                import gc; gc.collect()
                if not _libera(nombre) and not _suelta_pools():
                    if not vacio:
                        vacio = True; torch.cuda.empty_cache()
                    elif _espera_oom(esperas):
                        esperas += 1
                    else:
                        raise torch.cuda.OutOfMemoryError(ultimo)
        finally:
            if _en_curso.get(nombre, 0) <= 1: _en_curso.pop(nombre, None)
            else: _en_curso[nombre] -= 1
    raise ValueError(f"experto de tipo desconocido: {e['tipo']}")
_en_curso = {}   # expertos externos ejecutandose en la pila: _libera nunca descarga ni borra sus globales (evita NameError en subtitula/dobla)
def _suelta_pools():   # ultimo recurso tras bajar a todos a la RAM: el bloque compartido de los grafos CUDA (externos/grafo.py; hay dos modulos: "grafo" y "externos.grafo")
    return any([m.suelta_pool() for m in {id(m): m for m in (sys.modules.get("grafo"), sys.modules.get("externos.grafo")) if m}.values()])
def _libera(nombre):   # hace lugar en la GPU quitando al experto menos reciente que no sea `nombre` ni este en ejecucion: True si libero algo
    viejos = [n for n in _cargados() if n != nombre and n not in _en_curso]
    viejos = [n for n in viejos if n not in FIJOS] or [n for n in viejos if n in FIJOS]   # la voz (futo, habla) sale solo como ultimo recurso: al volver regraba sus grafos (~3 s
    if not viejos: return False
    if _a_ram(viejos[0]): return True   # a la RAM: sus funciones compiladas siguen sirviendo al volver (no hace falta reset)
    if viejos[0] in FIJOS: return False   # la voz no se descarga: recompilarla tarda mucho mas
    _descarga(viejos[0])
    torch._dynamo.reset(); _sin_grafos(); import gc; gc.collect(); torch.cuda.empty_cache()   # sin reset, las cachés de torch.compile retienen los modelos
    return True
def _sin_grafos():
    for n in list(_uso):   # y su replay daba "illegal memory access" (objetos tras descargar otro: el trabajador se reiniciaba). Se vuelven a grabar en su siguiente llamada
        if (m := sys.modules.get("externos." + n)) is not None:
            for g in _busca_modelos(m)[1]: g.g.clear()
def _descarga(n):   # quita el modulo y sus variables (modelos, grafos CUDA): sus funciones compiladas lo referencian y si no, no se libera
    m = sys.modules.pop("externos." + n); sys.modules.pop(n, None); _uso.pop(n, None); _ram.pop(n, None); DESCARGADOS.append(n)
    for k in [k for k in m.__dict__ if not k.startswith("__")]: del m.__dict__[k]
RAM_MAX_GB = float(os.environ.get("EXPERTOS_RAM_GB", 16))
_ram = {}
def _busca_modelos(m):
    if getattr(torch, "FALTA", False): return [], [], []   # sin torch no hay modelos en la GPU que mover
    import torch.nn as nn, types
    try: from externos.grafo import Grafo
    except Exception: Grafo = ()
    mods, grafos, tens, vistos = [], [], [], set()
    def anda(x, prof):
        if id(x) in vistos or prof > 4: return
        vistos.add(id(x))
        if isinstance(x, nn.Module): mods.append(x); return
        if type(x).__name__ == "Grafo" and isinstance(getattr(x, "g", None), dict): grafos.append(x); anda(getattr(x.fn, "__self__", None), prof + 1); return
        if isinstance(x, dict):
            for k, v in list(x.items()):
                if torch.is_tensor(v) and v.is_cuda: tens.append((x, k))
                else: anda(v, prof + 1)
        elif isinstance(x, list):
            for i, v in enumerate(x):
                if torch.is_tensor(v) and v.is_cuda: tens.append((x, i))
                else: anda(v, prof + 1)
        elif isinstance(x, tuple):
            for v in x: anda(v, prof + 1)
        elif hasattr(x, "__dict__") and not isinstance(x, (type, types.FunctionType, types.MethodType, types.BuiltinFunctionType)) and type(x).__module__ not in ("builtins",) and not type(x).__module__.startswith(("importlib", "_frozen")):
            anda(vars(x), prof + 1)
    anda({k: v for k, v in vars(m).items() if not k.startswith("__") and not isinstance(v, type(sys))}, 0)
    return mods, grafos, tens
def _bytes(mods, tens): return sum(p.numel() * p.element_size() for x in mods for p in list(x.parameters()) + list(x.buffers()) if p.is_cuda) + sum(c[k].numel() * c[k].element_size() for c, k in tens)
def vram_expertos():   # MB en la GPU por externo cargado (los /salud del trabajador): para ver quien se queda cuando falta memoria
    r = {}
    for n in _cargados():
        mods, _, tens = _busca_modelos(sys.modules["externos." + n]); r[n] = round(_bytes(mods, tens) / 2**20)
    return r
def _cargados():
    reg = registro()   # llama y no estaban en _uso: sus ~340 MB nunca bajaban a la RAM y FLUX.2 dejaba de caber. Van primero (no se sabe cuando se usaron)
    sueltos = [n for n in reg if reg[n].get("tipo") == "externo" and n not in _uso and n not in _ram and "externos." + n in sys.modules]
    return [n for n in sueltos if _bytes(*_busca_modelos(sys.modules["externos." + n])[::2])] + [n for n in _uso if "externos." + n in sys.modules]   # sin GPU no: descargarlos romperia a quien los importo
def _a_ram(n):   # True si quedo en la RAM; False si no habia modelos de torch que mover (el que llama lo descarga)
    m = sys.modules.get("externos." + n)
    if m is None: return False
    mods, grafos, tens = _busca_modelos(m); b = _bytes(mods, tens)
    mods = [x for x in mods if any(p.is_cuda for p in list(x.parameters()) + list(x.buffers()))]
    if not b or b + sum(r[2] for r in _ram.values()) > RAM_MAX_GB * 2**30: return False
    for g in grafos: g.g.clear()
    for x in mods: x.to("cpu")
    for c, k in tens: c[k] = c[k].cpu()
    orig = m.usa
    def usa(*a, **kw): _a_gpu(n); _uso.pop(n, None); _uso[n] = 1; return m.usa(*a, **kw)
                                                                                    # volver a _uso quedaba en la GPU sin poder bajar (~340 MB) y FLUX.2 ya no cabia
    m.usa = usa; _ram[n] = (mods, tens, b, orig); _uso.pop(n, None); EN_RAM.append(n)
    import gc; gc.collect(); torch.cuda.empty_cache(); return True
def _a_gpu(n):
    if n not in _ram: return                       # fallaba con "weight is on cpu" hasta reiniciar el trabajador)
    mods, tens, b, orig = _ram[n]
    esperas = 0
    while True:
        try:
            for x in mods: x.to("cuda")
            for c, k in tens: c[k] = c[k].cuda()
            break
        except torch.cuda.OutOfMemoryError:
            for x in mods: x.to("cpu")
            for c, k in tens: c[k] = c[k].cpu()
            import gc; gc.collect(); torch.cuda.empty_cache()
            if _libera(n) or _suelta_pools(): continue
            if _espera_oom(esperas): esperas += 1; continue
            mod = sys.modules.get("externos." + n)
            if mod is not None and callable(getattr(mod, "_en_bloques", None)) and mod._en_bloques(): break
            raise
    _ram.pop(n); sys.modules["externos." + n].usa = orig
EN_RAM = []   # historial (como DESCARGADOS): experto bajado a la RAM por falta de VRAM
FIJOS = {"futo", "habla"}
DESCARGADOS = []; FALTAS = []
_uso = {}   # externos cargados, del menos al mas reciente (dict ordenado)
RESCATADOS = []   # (plan roto, error): se contesto con responde; el trabajador los registra (registros/planes_rescatados.jsonl)
IGNORADOS = []   # (experto, parametros que el plan inventaba): el nivel 2 a veces pone el adjunto en un experto que no lo usa
def _validos(nombre, f, p):   # quita los parametros que la funcion no tiene ("genera_imagen(..., imagenes=#0)" con una imagen en la conversacion)
    import inspect
    sig = inspect.signature(f).parameters
    if any(x.kind == x.VAR_KEYWORD for x in sig.values()): return p
    malos = [k for k in p if k not in sig]
    if malos: IGNORADOS.append((nombre, malos)); p = {k: v for k, v in p.items() if k in sig}
    faltan = [k for k, x in sig.items() if x.default is x.empty and x.kind in (x.POSITIONAL_OR_KEYWORD, x.KEYWORD_ONLY) and k not in p]
    if faltan: raise ValueError(f"{nombre}: falta {', '.join(faltan)} (el archivo o el texto con que trabajar)")   # antes: TypeError "usa() missing ... 'textos'" (registro real)
    rs = p.get("rutas"); rs = [rs] if isinstance(rs, str) else rs if isinstance(rs, (list, tuple)) else []
    if any(not isinstance(r, str) or len(r) > 4096 or "\n" in r or not os.path.exists(os.path.expanduser(r)) for r in rs):   # dobla(rutas=<una transcripcion>) daba un error de ffmpeg con el texto
        raise ValueError(f"{nombre}: necesita un archivo (audio, video o documento) y recibió {'texto' if rs and isinstance(rs[0], str) else type(rs[0]).__name__ if rs else 'nada'}: elige el archivo de la conversación")
    ims = p.get("imagenes"); ims = [ims] if isinstance(ims, str) else ims if isinstance(ims, (list, tuple)) else []
    if any(isinstance(r, str) and (len(r) > 4096 or "\n" in r or not os.path.isfile(os.path.expanduser(r))) for r in ims):
        raise ValueError(f"{nombre}: necesita una imagen y recibió texto: adjunta o genera la imagen primero")
    return p
def modulo(nombre, e):
    if e["tipo"] != "externo": return importlib.import_module("programas." + nombre)
    # un solo modulo por experto: dobla/subtitula/recorta hacen "import futo" y el orquestador "externos.futo"; eran dos objetos con
    # dos FUTO (y sus grafos) en la VRAM. Se registra con los dos nombres.
    m = sys.modules.get("externos." + nombre) or sys.modules.get(nombre) or importlib.import_module("externos." + nombre)
    sys.modules["externos." + nombre] = sys.modules[nombre] = m; return m

import ast, random, re, time, unicodedata
# --- Busqueda de expertos (para el nivel 2: solo las definiciones de los k mas parecidos van al prompt) ---
# Palabras de cada experto: nombre + descripcion + entrada + "ejemplos" del registro (si los tiene) + las plantillas de ENTRENAMIENTO del
# enrutador que lo usan. Puntaje = coseno TF-IDF (binario): un experto con mucho vocabulario no gana solo por tener mas palabras.
# ponytail: lexico con IDF; embeddings si el registro crece a cientos de expertos y esto falla.
_VACIAS = set("oye oyes porfa favor por necesito quiero hola dame me te el la los las lo de del un una unos unas y o a en con que es este esta esto mi tu su se al".split())
def _raices(t): return [w[:5] for w in re.findall(r"[a-z0-9]+", unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()) if not w.isdigit() and w not in _VACIAS]   # ponytail: lista corta de palabras de relleno
_idx = {}
def _indice():
    reg = registro()
    if _idx.get("reg") is not reg:
        E = _plantillas(); doc = {}
        for k, e in reg.items():
            if k.startswith("enrutador"): continue   # el enrutador plano y los del arbol no son expertos que se llamen
            doc[k] = set(_raices(" ".join([k, e["descripcion"], *(f"{p} {d}" for p, d in e["entrada"].items()), *e.get("ejemplos", [])])))
        for pl, plan_ in E.P.values():
            for k in set(re.findall(r"=(\w+)\(", plan_)) & set(doc): doc[k] |= set(_raices(" ".join(pl[:-2])))   # solo plantillas de entrenamiento
        df = {}
        for d in doc.values():
            for w in d: df[w] = df.get(w, 0) + 1
        idf = {w: math.log(len(doc) / n) for w, n in df.items()}   # una raiz que tienen todos los expertos pesa 0
        _idx.update(reg=reg, doc=doc, idf=idf, norma={k: math.sqrt(sum(idf[w] ** 2 for w in d)) or 1.0 for k, d in doc.items()})
    return _idx
def _lexico(texto):
    I = _indice(); q = set(_raices(texto)); return {n: sum(I["idf"][w] ** 2 for w in q & I["doc"][n]) / I["norma"][n] for n in I["doc"]}
_vec = {}
def _semantico(texto):   # coseno e5 (experto vectores) con la descripcion del experto y con cada plantilla de entrenamiento suya: el maximo
    reg = registro()
    with _arma:
        if _vec.get("reg") is not reg:
            E = _plantillas(); I = _indice(); ns = list(I["doc"]); txt, de = [], []
            for n in ns: txt.append(" ".join([n, reg[n]["descripcion"], *(f"{p} {d}" for p, d in reg[n]["entrada"].items()), *reg[n].get("ejemplos", [])])); de.append(n)
            for pl, plan_ in E.P.values():
                for n in set(re.findall(r"=(\w+)\(", plan_)) & set(ns): txt += [re.sub(r"\s+", " ", re.sub(r"\{\w+\}", "", t)).strip() for t in pl[:-2]]; de += [n] * len(pl[:-2])
            _vec.update(reg=reg, V=_fijos(txt), de=np.array(de), ns=ns)
    s = _consultas([texto])[0] @ _vec["V"].T
    return {n: float(s[_vec["de"] == n].max()) for n in _vec["ns"]}
_qv = {}
def _consultas(textos):   # vectores de consulta con cache (enruta los pide todos juntos al empezar: un lote en vez de uno por peticion)
    k = [" ".join(t.split()) for t in textos]; faltan = list(dict.fromkeys(x for x in k if x not in _qv))
    if faltan:
        if len(_qv) > 4096: _qv.clear()
        _qv.update(zip(faltan, llama("vectores", textos=faltan, tipo="consulta", crudo=True)))
    return [_qv[x] for x in k]
BUSCA = os.environ.get("VELANOVUS_BUSCA", "auto")   # auto: por significado si está el experto vectores; si no, por palabras
def busca(texto, k=3):   # los k expertos mas parecidos a la peticion
    if BUSCA == "lexico" or "vectores" not in registro(): s = _lexico(texto)   # sin el experto vectores (registros de prueba): lexico
    elif BUSCA == "e5": s = _semantico(texto)
    else:   # fusion por rango reciproco
        a, b = _lexico(texto), _semantico(texto); ra = {n: i for i, n in enumerate(sorted(a, key=lambda n: -a[n]))}; rb = {n: i for i, n in enumerate(sorted(b, key=lambda n: -b[n]))}
        s = {n: (1 / (60 + ra[n]) if a[n] > 0 else 0) + 1 / (60 + rb[n]) for n in a}   # sin ninguna palabra en común, el orden léxico no dice nada
    return sorted(s, key=lambda n: -s[n])[:k]
def firma(n, nombre=None, params=None):
    e = registro()[n]; return f"{nombre or n}({', '.join(f'{(params or {}).get(p, p)}: {d}' for p, d in e['entrada'].items())}) - {e['descripcion']}"
def sistema(nombres, ren=None, renp=None): return "Expertos:\n" + "\n".join(firma(n, (ren or {}).get(n), (renp or {}).get(n)) for n in nombres)
def tipo_adjunto(a):   # el nivel 2 ve "[adjunto #0: <tipo>]" en la peticion y elige el parametro que recibe ese tipo
    if isinstance(a, str): return "texto"
    if isinstance(a, list) and a and isinstance(a[0], np.ndarray) and a[0].ndim >= 2: return "imagen"   # lote de imagenes de distinto tamano
    a = np.asarray(a); return "imagen" if a.ndim >= 2 else "audio" if a.dtype.kind == "f" else "datos"
def con_adjunto(t, a): return t if a is None else f"{t}\n[adjunto #0: {tipo_adjunto(a)}]"
def esquema(n):   # definicion en formato nativo de herramientas (OpenAI / plantilla de chat de Qwen)
    e = registro()[n]; props = {p: ({"type": "array", "items": {}} if re.search(r"lista|arreglo|enteros|digitos|imagenes|comienzos", d) else {"type": "string"}) | {"description": d} for p, d in e["entrada"].items()}
    return {"type": "function", "function": {"name": n, "description": e["descripcion"], "parameters": {"type": "object", "properties": props, "required": list(props)[:1] if len(props) == 1 else []}}}

K_EXPERTOS, K_EJEMPLOS, HILOS_PLAN = 6, 5, 2   # expertos y ejemplos parecidos que ve el modelo al elegir el plan
def _a_plan(msg):
    tc = msg.get("tool_calls") or []
    if tc:
        ls = []
        for i, c in enumerate(tc, 1):
            a = c["function"]["arguments"]
            try: a = json.loads(a) if isinstance(a, str) else a
            except json.JSONDecodeError: return "ARGUMENTOS MAL FORMADOS"
            ls.append(f"#{i}={c['function']['name']}(" + ",".join(f"{p}={json.dumps(v, separators=(',', ':'), ensure_ascii=False)}" for p, v in a.items()) + ")")
        return "\n".join(ls) + f"\nresponde(#{len(tc)})\n"
    s = (msg.get("content") or "").strip().removeprefix("```").strip() + "\n"; j = s.find("responde(#"); k = s.find("\n", j)   # "responde(#": el experto responde(...) no es el final
    return s[:k + 1] if j >= 0 and k >= 0 else (s + "\n" if j >= 0 else s)
REGLAS = """Convierte la peticion del usuario en un plan de llamadas a los expertos de la lista. Responde SOLO con el plan, sin explicaciones ni comillas de codigo.
Formato: una linea por paso, #k=experto(parametro=valor,...), y al final responde(#k) con el paso cuyo resultado se entrega.
Valores: numeros, listas [1,2], textos entre comillas dobles copiados tal cual de la peticion, True/False. #0 = el adjunto del usuario, #P = la peticion completa, #k = el resultado del paso k.
Problemas con numeros: calcula con la operacion COMPLETA que da lo que se pregunta, no una parte. Cuenta de 900 entre 3 con 15% de propina: (900+900*0.15)/3. 2 piezas de 150 con 10% de descuento: 2*150*(1-0.10). Area de 4 por 6: 4*6. Comprar a 50 y vender a 60, ganancia en %: (60-50)/50*100.
Ejemplos:
suma 12 y 30 -> #1=suma(a=[12],b=[30])
responde(#1)
transcribe el audio y traducelo al ingles [adjunto #0: audio] -> #1=futo(audios=#0)
#2=traduce(textos=#1,a="en")
responde(#2)
que es un agujero negro -> #1=responde(preguntas=#P)
responde(#1)"""
NOMBRA = {"dobla": r"\bdobl|\bdub", "subtitula": r"subt[ií]tul|subtitle", "descomprime": r"descomprim|\bunzip", "habla": r"en voz alta|\baloud\b"}
def nombrados(t): return [n for n, r in NOMBRA.items() if n in registro() and re.search(r, t, re.I)]
_rag = {}; _arma = threading.RLock()   # los índices se arman una vez, aunque lleguen varias peticiones juntas
def _tipo_adj(plan):
    m = re.search(r"=(\w+)\([^)]*?(\w+)=#0", plan); e = registro().get(m[1]) if m else None
    if not e: return None
    d = e["entrada"].get(m[2], "").lower(); return next((t for t in ("datos", "imagen", "audio", "texto", "media") if t in d), "imagen")
def _fijos(textos): sys.path.insert(0, f"{RAIZ}/externos"); import vectores; return vectores.fijos(textos)
def ejemplos_rag(texto, k):
    with _arma:
        if _rag.get("reg") is not registro():
            E = _plantillas(); r = random.Random(11); vistos = set(); ej = []
            for _ in range(RAG_N):
                p, pl, _f = E.ejemplo(r, False, True)
                if p in vistos: continue
                vistos.add(p); a = _tipo_adj(pl); ej.append((p + (f"\n[adjunto #0: {a}]" if a else ""), pl.strip()))
            _rag.update(reg=registro(), ej=ej, R=[set(_raices(p)) for p, _ in ej], V=_fijos([p for p, _ in ej]) if "vectores" in registro() else None)
            df = {}
            for q in _rag["R"]:
                for w in q: df[w] = df.get(w, 0) + 1
            _rag["idf"] = {w: math.log(1 + len(ej) / n) for w, n in df.items()}
    if _rag["V"] is not None: s = np.asarray(_consultas([texto])[0]) @ _rag["V"].T
    else:
        q, idf = set(_raices(texto)), _rag["idf"]; s = np.array([sum(idf[w] for w in q & e) / math.sqrt(sum(idf[w] ** 2 for w in e) or 1) for e in _rag["R"]])
    out, planes = [], set()
    for i in np.argsort(-s):
        fam = re.sub(r"\(.*?\)", "()", _rag["ej"][i][1])
        if _rag["ej"][i][1] not in planes and sum(re.sub(r"\(.*?\)", "()", x[1]) == fam for x in out) < 2: planes.add(_rag["ej"][i][1]); out.append(_rag["ej"][i])   # variedad de planes
        if len(out) == k: break
    return out
RAG_N = 3000
_LISTA = re.compile(r"\blista de (str|rutas|textos|numeros|fechas|enteros|imagenes|audios)\b|\(lista\)")   # el TIPO; no "'puntos' (lista de ideas)" de resume.largo
def corrige_formato(pl):
    reg = registro()
    def arregla(m):
        e = reg.get(m[2])
        if not e: return m[0]
        out = []
        for p, v in _args_crudos(m[3]).items():
            d = e["entrada"].get(p, "")
            if v in ('""', "''"): continue   # noticias(consulta="") = noticias()
            if re.fullmatch(r"\[\s*(#\d+|#P)\s*\]", v): v = v.strip("[] ")   # rutas=[#0]: #0 ya es la lista de adjuntos
            elif _LISTA.search(d) and re.fullmatch(r"\"[^\"]*\"|'[^']*'", v): v = f"[{v}]"
            out.append(f"{p}={v}")
        return f"{m[1]}={m[2]}({','.join(out)})"
    return re.sub(r"(#\d+)=(\w+)\((.*)\)", arregla, pl)

def _sin_acentos(z): return unicodedata.normalize("NFKD", str(z).lower()).encode("ascii", "ignore").decode()
def _segundos(x):   # la duracion de un texto en segundos (la misma lectura que el experto cancion)
    from programas.duracion import segundos; return segundos(x)
def copia_ok(texto, pl):   # el plan copia bien: sus numeros (sin las #k) son los de la peticion, y sus textos entre comillas aparecen en ella
    num = lambda x: sorted(re.findall(r"\d+", x)); txt = re.findall(r'"([^"]*)"', pl)
    ops = " ".join(_sin_acentos(json.dumps(registro().get(e, {}).get("entrada", {}), ensure_ascii=False)) for e in re.findall(r"=(\w+)\(", pl))
    tn = _sin_acentos(texto)
    sentido = {t for t in re.findall(r'\btema\s*=\s*"([^"]*)"', pl)} | set(re.findall(r'\bcancion\([^\n]*?\bdescripcion\s*=\s*"([^"]*)"', pl))
    bilingue = {v for e, args in re.findall(r"=(\w+)\((.*)\)", pl) for p_, v in re.findall(r'(\w+)\s*=\s*"([^"]*)"', args)
                if len(v.split()) <= 3 and "espanol o ingles" in _sin_acentos(registro().get(e, {}).get("entrada", {}).get(p_, ""))}
    medio = lambda t: (ps := [w for w in re.findall(r"\w{4,}", _sin_acentos(t))]) and sum(w in tn for w in ps) * 2 >= len(ps)
    dur = {v for e, args in re.findall(r"=(\w+)\((.*)\)", pl) for p_, v in re.findall(r'(\w+)\s*=\s*"([^"]*)"', args)
           if "tal como la dijo" in _sin_acentos(registro().get(e, {}).get("entrada", {}).get(p_, "")) and _segundos(v) == _segundos(texto)}
    if not all(_sin_acentos(t) in tn or len(t) <= 4 or f"'{_sin_acentos(t)}'" in ops or (t in sentido and medio(t)) or t in bilingue or t in dur for t in txt): return False
    if dur: texto = re.sub(r"\d+(?:[.,]\d+)?(?=[\s-]*(?:y medio\s*)?(?:min|seg|second|s\b))", " ", texto, flags=re.I)   # su numero ya se reviso
    if "#P" in pl: return True   # la peticion entera va al experto (responde): no hay numeros que copiar
    for t in txt: texto = texto.replace(t, " ") if any(c.isdigit() for c in t) else texto   # numeros dentro de textos copiados (fechas): ya se revisaron como texto
    return num(re.sub(r"#\d+", "", re.sub(r'"[^"]*"', "", pl))) == num(texto)

NIVEL1_TOPK = 12
ACCION = re.compile(r"\b(recort\w*|transcrib\w*|subt[ií]tul\w*|dobl[ae]\w*|traduc\w*|quit[ae]\w*|qu[ií]ta\w*|escal[ae]\w*|convi[eé]rt\w*|comprim\w*|descomprim\w*|genera\w*|dibuj\w*|detect\w*|separa\w*|limpi\w*|en voz alta)\b", re.I)
DATO = re.compile(r"\b(d[oó]lar\w*|euros?|tipo de cambio|divisas?|clima|temperatura|llov\w*|lluvia|pron[oó]stico|precios?|cu[aá]nto cuesta|acciones|bolsa|noticias?)\b", re.I)
CANCION = re.compile(r"\b(haz|hazme|crea|creame|genera|generame|comp[oó]n|comp[oó]nme|componer|c[aá]ntame|make|create|compose|sing)\b.*\b(canci[oó]n(es|cita)?|jingles?|raps?|corridos?|himnos?|baladas?|boleros?|cumbias?|reggaet[oó]n(es)?|bachatas?|serenatas?|rancheras?|songs?|lullab(y|ies)|ballads?|(lo-?fi|music|instrumental|beat|song)\s+tracks?)\b", re.I | re.S)
CANCION_NO = re.compile(r"v[ií]deo|monitos|\breels?\b|tik ?toks?|\bjuego|\bgame\b|p[aá]gina|\bletra\b|lyrics", re.I)
VIDEO_MUSICAL = re.compile(r"v[ií]deo ?musical|v[ií]deo ?clip|music video|lyric video|karaoke", re.I)
BANDA_MONITOS = re.compile(r"(banda|grupo|band)\s+de\s+monitos|monitos\s+(tocando|cantando)|stick ?(man|figure)s?\s+band", re.I)   # con una cancion pedida (CANCION)
BANDA = re.compile(r"monitos|\bbanda\b|\bband\b|\bgrupo\b|stick ?(man|figure)|tocando|playing", re.I)
CREA_VIDEO = re.compile(r"\b(haz|hazme|haga|crea|creame|genera|generame|make|create|produce)\b|\bpodr[ií]as\b", re.I)
EXISTE = re.compile(r"\b(esta|esa|mi|this|that|my) (canci[oó]n|song)\b", re.I)   # el de una cancion que ya existe aun no se hace
def video_musical(t, pl, a):   # pedir un video musical (sin archivo): el plan es cancion con video=True (el nivel 2 olvida el parametro o da video_monitos)
    if a is not None or not (VIDEO_MUSICAL.search(t) or BANDA_MONITOS.search(t) and CANCION.search(t)) or not CREA_VIDEO.search(t) or EXISTE.search(t) or re.search(r"\bjuegos?\b|\bgames?\b|p[aá]gina|\bweb\b|\bapp\b", t, re.I): return pl
    v = '"banda"' if BANDA.search(t) else '"imagenes"'
    if "cancion(" not in pl:
        d = re.search(r"\b(?:\d+(?:[.,]\d+)?|una?|medio|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|one|two|three|four|five)\s*(?:segundos?|seg|minutos?|min|seconds?|minutes?)\b(?:\s+y\s+medio)?", t, re.I)
        return f"#1=cancion(descripcion=#P, video={v}" + (f", duracion={d[0]!r}" if d else "") + ")\nresponde(#1)\n"
    if "video_monitos(" in pl: pl = "#1=" + re.search(r"cancion\([^\n]*\)", pl)[0] + "\nresponde(#1)\n"
    pl = re.sub(r"(cancion\([^\n]*?)video=(True|False|\"[^\"]*\"|'[^']*')", lambda m: m[1] + f"video={v}", pl, count=1)   # el modo lo dice la peticion, no el nivel 2
    return pl if re.search(r"cancion\([^\n]*video=", pl) else pl.replace("cancion(", f"cancion(video={v}, ", 1)

UMBRAL = 0.0
               # el umbral no ayuda; subirlo manda al nivel 2 planes que el nivel 1 ya tenia bien y baja la precision. 0 = no se calcula
def _es_adj(e, p):   # parametro que recibe un adjunto (su descripcion lo dice); "nunca recibe el adjunto" (futo puntua) dice lo contrario
    d = e["entrada"].get(p, ""); return "adjun" in _raices(d) and "nunca recibe" not in d   # parametro que recibe un adjunto (su descripcion lo dice)
def _solo_adj(e, p):
    return _es_adj(e, p) and "peticion" not in _sin_acentos(e["entrada"].get(p, ""))
def ajusta_adjunto(pl, a):   # chequeo de tipos del plan (gratis): (1) #0 va al parametro que nombra el tipo del adjunto; (2) un parametro de adjunto
    reg = registro(); t = tipo_adjunto(a)[:5] if a is not None else None   # nunca recibe literales: van al unico parametro que no es de adjunto
    def arregla(m):
        e = reg.get(m[2]); args = m[3]
        if not e: return m[0]
        if t and "=#0" in args:
            ps = [p for p, d in e["entrada"].items() if t in _raices(d)]; actual = re.search(r"(\w+)=#0", args)[1]
            ps = [p for p in ps if _es_adj(e, p)] or ps   # si varios nombran el tipo, el que se declara de adjunto
            if len(ps) == 1 and actual not in ps: args = args.replace(f"{actual}=#0", f"{ps[0]}=#0")
        otros = [p for p in e["entrada"] if not _es_adj(e, p)]
        for p in list(_args_crudos(args)):
            if _solo_adj(e, p) and not _args_crudos(args)[p].startswith("#") and len(otros) == 1 and otros[0] not in _args_crudos(args):
                args = re.sub(rf"(^|,){p}=", rf"\g<1>{otros[0]}=", args)
        return f"{m[1]}={m[2]}({args})"
    return re.sub(r"(#\d+)=(\w+)\((.*)\)", arregla, pl)
def _args_crudos(s):
    out, prof, com, ini = {}, 0, None, 0
    for i, ch in enumerate(s + ","):
        if com: com = None if ch == com else com
        elif ch in "\"'": com = ch
        elif ch in "([": prof += 1
        elif ch in ")]": prof -= 1
        elif ch == "," and prof == 0 and "=" in s[ini:i]: k, v = s[ini:i].split("=", 1); out[k.strip()] = v.strip(); ini = i + 1
    return out

MEDIA = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v", ".mp3", ".wav", ".ogg", ".opus", ".m4a", ".flac", ".aac", ".wma", ".amr", ".awb", ".3gp", ".3ga", ".caf", ".aif", ".aiff", ".weba"}
def es_media(a):
    return isinstance(a, list) and bool(a) and all(isinstance(x, str) and os.path.splitext(x)[1].lower() in MEDIA for x in a)
def adjunto_ok(pl, a):   # cada uso de #0 va a un parametro cuya descripcion nombra el tipo del adjunto (y si no hay adjunto, no se usa #0)
    reg = registro()
    for m in re.finditer(r"=(\w+)\((.*)\)", pl):   # un parametro de adjunto nunca recibe literales
        if m[1] in reg and any(_solo_adj(reg[m[1]], p) and not v.startswith("#") for p, v in _args_crudos(m[2]).items()): return False
    if a is None: return "=#0" not in pl
    t = tipo_adjunto(a)[:5]; reg = registro(); ts = {t} | ({"audio"} if es_media(a) else set())   # un video o audio por ruta tambien va a un parametro de audios (futo, idioma... aceptan rutas)
    return all(any(x in _raices(reg[m[1]]["entrada"].get(m[2], "")) for x in ts) and (_es_adj(reg[m[1]], m[2]) or not any(_es_adj(reg[m[1]], q) for q in reg[m[1]]["entrada"])) for m in re.finditer(r"=(\w+)\([^)]*?(\w+)=#0", pl) if m[1] in reg)
def planea(textos, adjuntos=None):   # el modelo de chat escribe el plan, con los expertos y los ejemplos más parecidos a la vista
    import concurrent.futures as cf
    sys.path.insert(0, f"{RAIZ}/externos"); import llm
    def pide(t):
        ns = list(dict.fromkeys(nombrados(t) + busca(t.replace("\n[adjunto #0:", " ").rstrip("]"), K_EXPERTOS)))   # el tipo del adjunto también cuenta en la búsqueda
        ej = "\n\n".join(f"{p} ->\n{pl}" for p, pl in ejemplos_rag(t, K_EJEMPLOS))
        return corrige_formato(_a_plan({"content": llm.uno(REGLAS, f"{sistema(ns)}\n\nEjemplos parecidos (peticion -> plan):\n{ej}\n\nPeticion:\n{t}", 512)}))
    with cf.ThreadPoolExecutor(HILOS_PLAN) as ex: return list(ex.map(pide, [con_adjunto(t, a) for t, a in zip(textos, adjuntos or [None] * len(textos))]))
ENRUTA_MAX, CORTE = 400, " [...] "   # el enrutador (modelos de la L2, entrenados con peticiones cortas) ve a lo mas 400 caracteres: principio y final.
def corto(t): return t if len(t) <= ENRUTA_MAX else t[:ENRUTA_MAX // 2] + CORTE + t[-ENRUTA_MAX // 2:]
def _error_plan(pl):
    try: plan(pl, registro()); return ""
    except (ValueError, SyntaxError) as e: return str(e)[:200]

def enruta(textos, umbral=None, adjuntos=None):   # (planes, niveles): el plan del modelo, revisado; si no es válido se le pide otra vez con el error a la vista
    adjuntos = adjuntos or [None] * len(textos); textos = [corto(t) for t in textos]
    planes = [ajusta_adjunto(p, a) for p, a in zip(planea(textos, adjuntos), adjuntos)]
    for i, (t, a) in enumerate(zip(textos, adjuntos)):
        e = _error_plan(planes[i])
        if e:
            p2 = ajusta_adjunto(planea([f"{t}\n(Tu plan anterior no sirvio: {e}. Escribe el plan otra vez, con una sola linea responde(#k) al final.)"], [a])[0], a)
            planes[i] = p2 if not _error_plan(p2) else "#1=responde(preguntas=#P" + (", contexto=#0" if a is not None else "") + ")\nresponde(#1)\n"
    return ajusta(textos, planes, adjuntos), [2] * len(textos)

DIJO = re.compile(r"se dijo|dijeron|se dice|dicen|menci[oó]n|mencion|coment|habl[aoó]n? (de|sobre)|platic|said|talk(ed)? about|mention", re.I)
OYE = re.compile(r"=(futo|transcribe|responde|resume|subtitula|dobla|traduce|recorta)\([^)\n]*#0")
_PARAM_ARCHIVO = {"imagenes", "audios", "rutas", "videos", "carpeta"}
DE_LA_VOZ = {"hablantes": r"habl|voces|\bvoz|qui[eé]n|persona|speak|talk|\bwho|people|voice", "vad": r"\bvoz|voces|silenci|habl|pausa|speech|speak|talk|voice|silence", "idioma": r"idioma|lengua|language|habl|speak"}
def ajusta(textos, planes, adjuntos):   # reglas fijas sobre los planes (las de enruta; tambien a los replaneados)
    planes = [con_sentimiento(t, sin_lista(decimales_a_calcula(pl, t), a)) for t, pl, a in zip(textos, planes, adjuntos)]
    for i, t in enumerate(textos):
        if adjuntos[i] is None and GRAFICA.search(t) and "ejecuta_codigo(" not in planes[i]: planes[i] = "#1=ejecuta_codigo(codigo=#P)\nresponde(#1)\n" if CODIGO else "#1=responde(preguntas=#P)\nresponde(#1)\n"
        if not CODIGO and "ejecuta_codigo(" in planes[i]: planes[i] = "#1=responde(preguntas=#P)\nresponde(#1)\n"
        if adjuntos[i] is None and "#0" in planes[i]: planes[i] = re.sub(r"(\w+)=#0\b", lambda m: m[0] if m[1] in _PARAM_ARCHIVO else f"{m[1]}=#P", re.sub(r",\s*contexto=#0\b", "", planes[i]))
        if es_media(adjuntos[i]) and DIJO.search(t) and not OYE.search(planes[i]): planes[i] = "#1=responde(preguntas=#P, contexto=#0)\nresponde(#1)\n"   # pregunta a lo que se dice en el video o audio: responde lo transcribe
        if (m := re.fullmatch(r"\s*#1=(hablantes|vad|idioma)\(audios=#0[^\n]*\)\s*responde\(#1\)\s*", planes[i])) and "?" in t and not re.search(DE_LA_VOZ[m[1]], t, re.I): planes[i] = "#1=responde(preguntas=#P, contexto=#0)\nresponde(#1)\n"   # «¿cuándo llegan los camiones?» pregunta por lo dicho, no por quién habla
    planes = [video_musical(t, con_sonidos(t, solo_lugares(a_formatos(t, idioma_destino(t, problema_a_chat(t, corrige_reales(t, pl, a), a)), a)), a), a) for t, pl, a in zip(textos, planes, adjuntos)]
    for i, t in enumerate(textos):
        if not pedido_ok(t, planes[i]): planes[i] = "#1=responde(preguntas=#P" + (", contexto=#0" if adjuntos and adjuntos[i] is not None else "") + ")\nresponde(#1)\n"
        if adjuntos[i] is None and (m := VIDEO_MONITOS.match(t)): planes[i] = f"#1=video_monitos(historia={json.dumps(m[1].strip(), ensure_ascii=False)})\nresponde(#1)\n"
    return planes
VIDEO_MONITOS = re.compile(r"Video:\s*(\S.*)", re.S)   # el prefijo lo pone solo api/chat.go (pideVideoMonitos: con monitos, o un short/reel que explique algo)

PIDE = {"dobla": r"dobl|dub",
        "busca_objeto": r"aparec|\bsalen?\b|se ve|\bven?\b|muestra|d[oó]nde (est|hay)|en qu[eé] (parte|momento|segundo|minuto)|cu[aá]ndo|busca|encuentr|appear|where|when",   # "que se dijo sobre los camiones en el video" no es buscar camiones con el detector
        "busca_docs": r"busca|encuentr|document|archivo|carpeta|d[oó]nde dice|search|find|pdf|word|excel",   # "haz una grafica de ventas" iba a busca_docs(carpeta="ventas")
        "subtitula": r"subt[ií]t|subtitle|caption|\bsrt\b",
        "recorta": r"cort|recort|fragment|clip|trozo|segmento|pedazo|parte|momento|minuto|d[oó]nde|\bcut\b|trim|where",   # "(busca) que se dijo sobre X" es pregunta, no recorte
        "extrae": r"extra|entidad|saca|nombr|persona|lugar|fecha|empresa|organiza|qui[eé]n|d[oó]nde|cu[aá]ndo|dato|cantidad|dinero|identifica|mencion|\bnames?\b|people|entit|extract",
        "clasifica_texto": r"clasific|categor|sentimiento|sient|tono|opin|positiv|negativ|favorable|bien o mal|urgen|spam|etiquet|tema de|de que tema|classif|sentiment",
        "digitos": r"d[ií]gito|manuscrit|escrit[oa] a mano|mnist|\bdigit|\b(un|el|del|al) (n[uú]mero )?\d\b(?=\s*($|[,.;:?!]|y\b|e\b|en\b|escrito|a mano|clasif|reconoc))",
        "cuentos": r"contin[uú]a|sigue|termina|arranq|empiec|empiez|comienc|comienz|[\"“«]|:\s*[A-Z][a-z]+\b|tinystories|\bstory\b",
        "clima": r"clima|tiempo|temperatura|llov|lluvi|calor|fr[ií]o|pron[oó]stico|nubl|grados|paraguas|chamarra|su[eé]ter|soleado|weather|forecast|rain"}   # "describe lo que se dice" no es clasificar   # expertos que solo se usan si la peticion los nombra ("traduce la transcripcion" no es doblar)
CODIGO = True
FONDO = re.compile(r"(?i)\b(fondo|background|transparen\w*|recort\w*|sin\s+fondo|silueta|png\b|cut\s*out)")
ESCALA = re.compile(r"(?i)(escal|resoluci|nitid|calidad|agrand|ampl[ií]|upscal|enhanc|mejora|\b[fu]?hd\b|1080p?\b|2160p?\b|4k|borros|pixel|resolution|sharp|bigger|enlarg)")
PIDE_OP = {"quita_fondo": FONDO, "escala": ESCALA}   # mejora_imagen solo si el texto pide esa op; si no, editar con FLUX
CODIGO_IMAGEN = re.compile(r"(?i)\bqr\b|c[oó]dig|\bbarras\b|\bcodes?\b|barcode|esc[aá]n|\bscan|\b(ean|upc|isbn)\b")
def corrige_reales(t, pl, a):
    if re.search(r"describe\([^)]*idioma=['\"]en", pl) and not re.search(r"(?i)ingl[eé]s|english", t) and len(re.findall(r"(?i)\b(qu[eé]|la|el|de|esta|imagen|foto|hay|ves|es|en|cu[aá]l)\b", t)) >= 2:
        pl = re.sub(r",?\s*idioma=['\"]en['\"]", "", pl)   # el 4B pedía la descripción en inglés a quien escribe en español
    if a is None and CANCION.search(t) and not CANCION_NO.search(t) and "cancion" in registro() and ("cancion(" not in pl or not re.search(r"(?i)instrumental|sin voz|\bbeat|pista|letra|lyrics|perifoneo|cu[ñn]a|spot|:", t)):   # el modelo chico la contestaba con texto o la inventaba instrumental
        d = re.search(r"(?i)\b\d+\s*(segundos?|minutos?|seg|min|s)\b", t)
        return "#1=cancion(descripcion=#P" + (f", duracion={d[0]!r}" if d else "") + ")\nresponde(#1)\n"
    q = json.dumps(t.strip(), ensure_ascii=False)   # la peticion tal cual (no #P: asi el plan se lee completo en los registros)
    if MARCADOR.search(t) and "noticias(" not in pl: return f"#1=noticias(consulta={q})\nresponde(#1)\n"
    if PRECIO_ACCION.search(t) and "acciones(" not in pl: return f"#1=acciones(empresas={q})\nresponde(#1)\n"   # el experto limpia "que precio tienen las acciones de"
    if (m := re.search(r'noticias\(consulta="([^"]*)"', pl)) and m[1] and not _en_texto(m[1], t):
        tema = re.sub(r"(?i)^.*?\bnoticias?\b\s*(m[aá]s\s+)?(recientes|de hoy|[uú]ltimas)?\s*(de|del|sobre|en|acerca de)?\s*(la|el|los|las)?\s*", "", t).strip(" ?¿.")
        return pl.replace(m[0], "noticias(consulta=" + json.dumps(tema, ensure_ascii=False)) if tema else re.sub(r'noticias\(consulta="[^"]*"\)', "noticias()", pl)
    if a is not None and tipo_adjunto(a) == "imagen" and "=codigos(" in pl and not CODIGO_IMAGEN.search(t):   # «what number is in this picture?» no habla de un QR: es texto
        return "#1=ocr(imagenes=#0)\nresponde(#1)\n"
    if a is not None and tipo_adjunto(a) == "imagen" and (op := re.search(r'mejora_imagen\(.*?op=["\'](\w+)', pl)) and op[1] in PIDE_OP and not PIDE_OP[op[1]].search(t):
        return f"#1=genera_imagen(descripciones=[{q}],imagenes=#0)\nresponde(#1)\n"
    if a is not None and (m := re.search(r'busca_docs\(carpeta="([^"]*)"', pl)) and not _en_texto(m[1], t):
        return "#1=responde(preguntas=#P, contexto=#0)\nresponde(#1)\n"
    if a is not None and tipo_adjunto(a) == "imagen" and re.fullmatch(r"\s*#1=habla\(textos=#P\)\s*responde\(#1\)\s*", pl) and len(re.findall(r"\w{2,}", LEER.sub(" ", t))) < 2:   # "léelo en voz alta" con la imagen: leia la orden vacia; lee su descripcion
        return "#1=describe(imagenes=#0)\n#2=habla(textos=#1)\nresponde(#2)\n"
    if a is None and (m := HABLA_LITERAL.match(t)) and m[1].strip() and "genera_imagen(" in pl:
        return f"#1=habla(textos=[{json.dumps(m[1].strip(), ensure_ascii=False)}])\nresponde(#1)\n"
    if a is None and (m := TRADUCE_LITERAL.match(t)) and m[2].strip():
        return f"#1=traduce(textos=[{json.dumps(m[2].strip(), ensure_ascii=False)}],a=\"{IDIOMAS[m[1].lower()[:4]]}\")\nresponde(#1)\n"
    if a is None and IMAGEN.search(t) and not GRAFICA.search(t) and "genera_imagen(" not in pl and not ("digitos(" in pl and pedido_ok(t, pl)): return f"#1=genera_imagen(descripciones=[{q}])\nresponde(#1)\n"
    return pl
PROSA = 20
VOZ_PIDE = re.compile(r"(?i)voz|voice|audio|sonid|suen[ae]|pronunc|escuch|\bo[iy]e|grab|hablad|dij|dice|\bdi\b|say|speak|hear|spoken|sound")
def problema_a_chat(t, pl, a):
    calc = re.fullmatch(r"(\s*#\d+=(calcula|suma|aritmetica)\([^\n]*\)\s*)+responde\(#\d+\)\s*", pl or "") and len(re.findall(r"[^\W\d_]{2,}", t or "")) >= PROSA
    voz = "=voz(" in (pl or "") and a is None and not VOZ_PIDE.search(t or "")
    return "#1=responde(preguntas=#P" + (", contexto=#0" if a is not None else "") + ")\nresponde(#1)\n" if calc or voz else pl
def solo_lugares(pl):
    # sobraba: el parrafo general ya sale del articulo de Wikipedia (api/lugares.go). Queda una llamada a lugares (con cerca si alguna lo pedia; la de distancia si hay una)
    pasos = re.findall(r"#\d+=(\w+)\((.*)\)", pl or "")
    if not pasos or {e for e, _ in pasos} - {"lugares", "responde", "busca_web"} or not any(e == "lugares" for e, _ in pasos) or all(e == "lugares" for e, _ in pasos) and len(pasos) == 1: return pl
    ls = [a for e, a in pasos if e == "lugares"]; a = next((x for x in ls if "otro=" in x), ls[0])
    if any("cerca=True" in x for x in ls) and "cerca=" not in a: a += ", cerca=True"
    return f"#1=lugares({a})\nresponde(#1)\n"
def _en_texto(x, t):   # cada palabra de x (sin acentos ni mayusculas) esta en t
    n = lambda z: unicodedata.normalize("NFKD", z.lower()).encode("ascii", "ignore").decode()
    return all(w in n(t) for w in re.findall(r"\w+", n(x)) if len(w) > 2)
PRECIO_ACCION = re.compile(r"(?i)^(?!.*noticia).*((precio|cotizaci[oó]n|valor)\s+((que\s+)?tienen?\s+|de\s+)?(las\s+|la\s+)?acci[oó]n(es)?\b|\bcotiza(n)?\s+(hoy|en la bolsa))")
DESTINO = re.compile(r"\b(?:al|a|to|into)\s+(ingl|engl|espa|span|fran|fren|alem|germ|port|ital|japo|chin|core|ruso|árab|arab)\w*", re.I)
CONVIERTE = re.compile(r"\b(convi[eé]rt\w*|pas\w*|c[aá]mbi\w*|guard\w*|exporta\w*|convert\w*|save)\b.*\b(?:a|en|como|to|as)\s+(?:(?:el\s+)?formato\s+|format\s+)?\.?(webp|png|jpe?g|gif|bmp|tiff?|mp3|wav|ogg|flac|m4a|opus)\b", re.I)
PIDE_MEJORA = re.compile(r"\b(qu[ií]t\w*|elimin\w*|remuev\w*|borr\w*|escal\w*|agrand\w*|aument\w*|mejor\w*)\b", re.I)
def a_formatos(t, pl, a):
    if a is None or not (m := CONVIERTE.search(t or "")): return pl
    if "=formatos(" in (pl or "") and not ("=mejora_imagen(" in (pl or "") and not PIDE_MEJORA.search(t or "")): return pl
    return f'#1=formatos(rutas=#0,a="{m[2].lower().replace("jpeg", "jpg")}")\nresponde(#1)\n'
SONIDOS = re.compile(r"(?i)\bqu[eé]\s+(sonidos|ruidos|instrumentos)\b|\bwhat\s+(sounds|noises|instruments)\b")
def con_sonidos(t, pl, a):
    return "#1=sonidos(audios=#0)\nresponde(#1)\n" if a is not None and SONIDOS.search(t or "") and "=sonidos(" not in (pl or "") else pl
def idioma_destino(t, pl):
    if not (m := DESTINO.search(t or "")) or not re.search(r"=(traduce|subtitula|dobla)\(", pl or ""): return pl
    return re.sub(r'(=(?:traduce|subtitula|dobla)\([^\n]*?\ba=)"[A-Za-z][A-Za-z-]{1,15}"', lambda x: f'{x[1]}"{IDIOMAS[m[1].lower()[:4]]}"', pl)
IDIOMAS = {"ingl": "en", "engl": "en", "espa": "es", "span": "es", "fran": "fr", "fren": "fr", "alem": "de", "germ": "de", "port": "pt", "ital": "it", "japo": "ja", "chin": "zh", "core": "ko", "ruso": "ru", "árab": "ar", "arab": "ar"}
HABLA_LITERAL = re.compile(r"(?is)^\s*(?:por favor\s+)?(?:l[eé]e(?:lo|la|me)?|di(?:lo|me)?|read(?: it)?(?: out)?)\s+(?:en voz alta|aloud|out loud)\s*[:：]\s*(.+?)\s*$")
TRADUCE_LITERAL = re.compile(r"(?is)^\s*(?:por favor\s+)?(?:trad[uú]c\w*|translate)(?:\s+(?:esto|this))?\s+(?:al?|to|en)\s+(ingl[eé]s|english|espa[nñ]ol|spanish|franc[eé]s|french|alem[aá]n|german|portugu[eé]s|portuguese|italiano|italian|japon[eé]s|chino|chinese|coreano|ruso|[aá]rabe|arabic)\s*[:：]\s*(.+?)\s*$")
MARCADOR = re.compile(r"(?i)marcador|c[oó]mo qued[oó] (el|la)|resultado del partido|qui[eé]n gan[oó] (el|la|ayer|hoy)|\bscore\b")
IMAGEN = re.compile(r"(?i)\b(genera|haz|hazme|crea|cr[eé]ame|dibuja|dib[uú]jame|ilustra|pinta)\w*\b.{0,30}\b(imagen|imagenes|imágenes|dibujo|ilustraci[oó]n|mosaico|foto|retrato|logo)\b|^\s*dib[uú]ja")
NUEVA = re.compile(r"(?i)\b(dibuja|dib[uú]jame|genera(me)?|gen[eé]rame|crea(me)?|cr[eé]ame|draw|create|generate|otr[oa]s?|another|nuev[oa]s?|new|(una?|an?)\s+(imagen|foto\w*|dibujo|ilustraci[oó]n|retrato|logo|image|picture|photo|drawing))\b")
def edicion(mensaje, plan):   # "ahora que sea de noche" con una imagen elegida: el plan la redibujaba desde cero; si no se pide una nueva, se edita esa
    m = re.fullmatch(r"\s*#1=genera_imagen\(([^\n]*)\)\s*responde\(#1\)\s*", plan or "")
    return f"#1=genera_imagen({m[1]},imagenes=#0)\nresponde(#1)\n" if m and "imagenes=" not in m[1] and not IMAGEN.search(mensaje) and not NUEVA.search(mensaje) else None
LEER = re.compile(r"(?i)\b(l[eé]e(lo|la|me|melo|mela)?|d[ií](lo|la|melo)?|en voz alta|aloud|read( it)?( out)?|por favor|please)\b")
GRAFICA = re.compile(r"(?i)\bgr[aá]fic[ao]s?\b|\bchart\b|\bplot\b|histograma|diagrama de (barras|pastel|dispersi)")
def sin_lista(pl, a):
    m = re.fullmatch(r'\s*#1=archivos\(op="lista"\)\s*#2=(\w+)\((\w+)=#1([^)]*)\)\s*responde\(#2\)\s*', pl or "")
    return f"#1={m[1]}({m[2]}=#0{m[3]})\nresponde(#1)\n" if m and a is not None and m[1] != "archivos" else pl
SENTIMIENTO = re.compile(r"(?i)positiv[oa] o negativ|negativ[oa] o positiv|sentimiento|\b(el|su) tono\b|de buen o mal humor|enojad|contento o|sentiment")
def con_sentimiento(t, pl):
    m = re.fullmatch(r"\s*#1=(futo|transcribe|ocr|documentos|traduce|resume)\(([^\n]*)\)\s*responde\(#1\)\s*", pl or "")
    return f"#1={m[1]}({m[2]})\n#2=clasifica_texto(textos=#1)\nresponde(#2)\n" if m and SENTIMIENTO.search(t or "") else pl
def decimales_a_calcula(pl, t=""):
    m = re.fullmatch(r"\s*#1=(suma|aritmetica)\(a=\[([^\]]*)\],\s*b=\[([^\]]*)\]\)\s*responde\(#1\)\s*", pl or "")
    if not m: return pl
    dec = re.findall(r"\d+\.\d+", t or "")
    con = lambda x: next((d for d in dec if d.split(".")[0] == x), x)
    a, b = [con(x.strip()) for x in m[2].split(",")], [con(x.strip()) for x in m[3].split(",")]
    if not any("." in x for x in a + b): return pl
    return "#1=calcula(expresiones=[" + ", ".join(f'"{x}+{y}"' for x, y in zip(a, b)) + "])\nresponde(#1)\n"
NO_PIDE = {"busca_objeto": r"se dijo|dijeron|dice|habl[oóa]|menci[oó]n|coment|platic|informaci|said|talk|mention|information about"}
def pedido_ok(t, pl): return all(re.search(v, t, re.I) for k, v in PIDE.items() if re.search(rf"=\s*{k}\((?![^)\n]*etiquetas=)", pl)) and not any(re.search(v, t, re.I) for k, v in NO_PIDE.items() if f"={k}(" in pl)   # con etiquetas dadas ("urgente o normal") no se exige palabra
def _sano(t, pl, a):
    try: plan(pl, registro())
    except (ValueError, SyntaxError): return False
    return copia_ok(t, pl) and adjunto_ok(pl, a) and pedido_ok(t, pl)

ORDEN_HABLA = re.compile(r"^\s*(?:por favor\s*,?\s*)?(?:l[eé]e\w*|di\w*|dilo|read|say)\b[^:\n]{0,40}:\s*", re.I)
def largo_a_peticion(pl):
    m = re.fullmatch(r'#1=(\w+)\((\w+)=\[?("(?:[^"\\]|\\.)*")\]?(.*)\)\nresponde\(#1\)\n', pl or "", re.S)
    if m and CORTE in m[3] and CORTE not in m[4]: return f"#1={m[1]}({m[2]}=#P{m[4]})\nresponde(#1)\n"
    m = re.fullmatch(r'(#1=cancion\(.*)letra="(?:[^"\\]|\\.)*"(.*\)\nresponde\(#1\)\n)', pl or "", re.S)
    return f"{m[1]}letra=#P{m[2]}" if m and pl.count(CORTE) == 1 and CORTE not in m[1] + m[2] else pl
ORDEN_TRADUCE = re.compile(r"^\s*(?:por favor\s*,?\s*)?(?:trad[uú]c\w*|translate)\b[^:\n]{0,40}:\s*", re.I)
def arg(piz, i, v, nom):
    if isinstance(v, Ref) or v == "#P" or v == ["#P"]:   # el nivel 2 a veces escribe textos=["#P"]: era el texto "#P" literal
        x = piz[i][-1 if not isinstance(v, Ref) else v]
        if nom == "traduce" and (v == -1 or not isinstance(v, Ref)): x = [ORDEN_TRADUCE.sub("", t) for t in x]
        if nom == "habla" and (v == -1 or not isinstance(v, Ref)): x = [ORDEN_HABLA.sub("", t) for t in x]
        return x
    if isinstance(v, (str, list)) and (ks := _varias_refs(v)):
        return "\n\n".join(_texto_de(piz[i][k]) for k in ks if (k in piz[i] if isinstance(piz[i], dict) else 0 <= k < len(piz[i])))
    if nom == "calcula" and re.search(r"#\d", str(v)):
        def num(m):
            k = int(m[1]); x = piz[i][k] if k < len(piz[i]) else None; x = x[0] if isinstance(x, list) and len(x) == 1 else x
            return f"({x})" if isinstance(x, (int, float)) and not isinstance(x, bool) else m[0]
        sub = lambda e: re.sub(r"#(\d+)", num, e) if isinstance(e, str) else e
        return sub(v) if isinstance(v, str) else [sub(e) for e in v] if isinstance(v, list) else v
    return v
def _varias_refs(v):
    t = ", ".join(v) if isinstance(v, list) and all(isinstance(x, str) for x in v) else v if isinstance(v, str) else ""
    return [int(k) for k in re.findall(r"\d+", t)] if re.fullmatch(r"\s*#\d+(?:\s*,\s*#\d+)+\s*", t) else []
def _texto_de(x):   # resultado de un paso como texto para juntarlo con otros: el campo texto si lo trae (busca_web), si no el texto tal cual
    if isinstance(x, dict) and isinstance(x.get("texto"), str): return x["texto"]
    return x if isinstance(x, str) else "\n".join(map(_texto_de, x)) if isinstance(x, list) else json.dumps(x, ensure_ascii=False, default=str)
class Ref(int): pass

def _valor(v):
    v = v.strip(); return Ref(-1) if v == "#P" else Ref(int(v[1:])) if re.fullmatch(r"#\d+", v) else ast.literal_eval(v)   # literal_eval: solo literales (seguro)
def _args(s):
    out, prof, com, ini = {}, 0, None, 0
    for i, ch in enumerate(s + ","):
        if com: com = None if ch == com else com
        elif ch in "\"'": com = ch
        elif ch in "([": prof += 1
        elif ch in ")]": prof -= 1
        elif ch == "," and prof == 0:
            x = s[ini:i]; ini = i + 1
            if not x.strip(): continue
            k, v = x.split("=", 1) if re.match(r"\s*\w+\s*=(?!=)", x) else (f"_{len(out)}", x); out[k.strip()] = _valor(v)
    return out
def _estructura(s):
    pila, com, txt, cur = [], None, [], ""
    for ch in s:
        if com:
            if ch == com: com = None; txt.append(cur); cur = ""
            else: cur += ch
        elif ch in "\"'": com = ch
        elif ch in "([": pila.append(")]"["([".index(ch)])
        elif ch in ")]":
            if not pila or pila.pop() != ch: return None
    return None if com else ("".join(reversed(pila)), txt)
def _repara(l):
    m = re.fullmatch(r"(#\d+=\w+\()(.*)", l.strip())   # se prueba mover o poner la ultima comilla en los ultimos 3 caracteres y cerrar lo abierto;
    if not m: return None                                 # vale si la estructura cierra y el texto entre comillas queda con parentesis balanceados (codigo)
    c, q = m[2], m[2].rfind('"'); cands = []
    if q >= 0: cands += [c[:q] + c[q + 1:q + 1 + d] + '"' + c[q + 1 + d:] for d in range(4) if q + 1 + d <= len(c)]
    cands += [c[:len(c) - d] + '"' + c[len(c) - d:] for d in range(4) if d <= len(c)]
    for x in cands:
        e = _estructura(m[1] + x)
        if e and e[0].startswith(")") and all(t.count("(") == t.count(")") and t.count("[") == t.count("]") for t in e[1]):
            try: _args((x + e[0])[:-1]); return m[1] + x + e[0]
            except (ValueError, SyntaxError): pass
    return None
def junta_responde(txt):
    # que no es valido (el chat lo tomaba como charla y Bonsai decia que no tenia precios). Si todos los pasos son el mismo experto y solo cambia un
    # parametro, se juntan en un paso con ese parametro como lista; si no, se responde el ultimo
    m = re.search(r"^\s*responde\((#\d+(?:\s*,\s*#\d+)+)\)\s*$", txt, re.M)
    if not m: return txt
    ks = [int(x) for x in re.findall(r"\d+", m[1])]
    pasos = [re.fullmatch(r"#(\d+)=(\w+)\((.*)\)", l.strip()) for l in txt.strip().split("\n") if l.strip() and not l.strip().startswith("responde(")]
    if all(pasos) and sorted(ks) == [int(p[1]) for p in pasos] == list(range(1, len(pasos) + 1)) and len({p[2] for p in pasos}) == 1:
        args = [_args_crudos(p[3]) for p in pasos]
        difs = {k for a in args for k in a if any(b.get(k) != a.get(k) for b in args)}
        if len(difs) == 1 and all(difs <= a.keys() for a in args):
            d = difs.pop(); vs = [a[d] for a in args]
            if not any(v.startswith("#") or v.startswith("[") for v in vs):
                return f"#1={pasos[0][2]}(" + ",".join(f"{k}=[{', '.join(vs)}]" if k == d else f"{k}={v}" for k, v in args[0].items()) + ")\nresponde(#1)\n"
    return txt[:m.start()] + f"responde(#{max(ks)})" + txt[m.end():]


def plan(txt, reg):
    txt = junta_responde(txt)
    pasos, resp = [], None
    for l in txt.strip().split("\n"):
        if not re.fullmatch(r"#(\d+)=(\w+)\((.*)\)", l.strip()) or _estructura(l.strip()) is None: l = _repara(l) or l
        if m := re.fullmatch(r"#(\d+)=(\w+)\((.*)\)", l.strip()):
            if m[2] not in reg: raise ValueError(f"experto desconocido: {m[2]}")
            a = _args(m[3]); libres = [p for p in reg[m[2]].get("entrada", {}) if p not in a]
            for k in [k for k in a if re.fullmatch(r"_\d+", k)]:   # el nivel 2 a veces omite el nombre: va al primer parametro libre del experto, en orden
                if not libres: raise ValueError(f"{m[2]}: argumento sin nombre y sin parametro libre")
                a[libres.pop(0)] = a.pop(k)
            ent = reg[m[2]].get("entrada", {}); opc = {p for p, d in ent.items() if re.search(r"opcional|por defecto", d, re.I)}
            for k in [k for k in a if k in ("imagenes", "audios", "rutas", "videos", "textos_archivo")]:
                if a[k] == 0 or a[k] == [0]: a[k] = Ref(0)
            a = {k: v for k, v in a.items() if not (k in opc and isinstance(v, (list, tuple)) and len(v) == 0)}   # "segundos=[]": un opcional vacio se omite
            falta = [p for p in ent if p not in opc and p not in a]
            if len(a) == 1 and len(falta) == 1 and next(iter(a)) in opc and falta[0] not in ("rutas", "imagenes", "audios"): a = {falta[0]: next(iter(a.values()))}
            pasos.append((int(m[1]), m[2], a))
        elif m := re.fullmatch(r"responde\(#(\d+)\)", l.strip()): resp = int(m[1])
        else: raise ValueError(f"linea invalida: {l!r}")
    if resp is None: raise ValueError("falta responde(#k)")
    if [k for k, _, _ in pasos] != list(range(1, len(pasos) + 1)): raise ValueError("pasos repetidos o fuera de orden (#1, #2, ...)")
    if resp not in range(1, len(pasos) + 1): raise ValueError(f"responde(#{resp}) no es un paso")
    if any(isinstance(v, (list, tuple)) and len(v) == 0 for _, _, a in pasos for v in a.values()): raise ValueError("lista vacia")
    if any(isinstance(v, Ref) and not -1 <= v < k for k, _, a in pasos for v in a.values()): raise ValueError("referencia a un paso que no existe o que va despues")
    return pasos, resp

HILOS_ES = 8   # programas de e/s en paralelo dentro de un lote (codigo: 8 x 4 GB como maximo)
def _junta(vs):
    if all(isinstance(v, (list, tuple)) for v in vs): return [x for v in vs for x in v]
    if all(isinstance(v, (str, int, float, bool)) or v is None for v in vs):   # el mismo valor para todas (a="en"): uno; distintos: no se juntan
        if len(set(map(repr, vs))) == 1: return vs[0]
        raise LookupError
    return np.concatenate([np.asarray(v) for v in vs])

def _ruta(v):   # parece una ruta de archivo: absoluta, con ~ o ./, o existe desde la carpeta actual
    return isinstance(v, str) and len(v) < 4096 and "\n" not in v and (v.startswith(("/", "~", "./", "../")) or ("/" in v and os.path.exists(v))
        or os.name == "nt" and (v.startswith(("\\", ".\\", "..\\")) or bool(re.match(r"[A-Za-z]:[\\/]", v)) or ("\\" in v or v[1:2] == ":") and os.path.exists(v)))
def en_jaula(x, jaula):   # API: todo argumento que sea ruta debe quedar dentro de la carpeta del cliente (nada de leer ni escribir fuera)
    from modelos import dentro
    for v in x.values():
        for r in (v if isinstance(v, (list, tuple)) else [v]):
            if _ruta(r) and not dentro(os.path.expanduser(r), jaula): raise PermissionError(f"fuera de tu carpeta: {r}")

VUELTAS = 2
REPLANEADOS = []
def replaneable(e):   # se reintenta lo que un plan distinto podria arreglar; no: negativas a proposito (filtro, jaula), falta el archivo, sin memoria de GPU
    return isinstance(e, Exception) and not isinstance(e, (PermissionError, MemoryError)) and "OutOfMemory" not in type(e).__name__ and "CUDA" not in str(e) and not str(e).startswith("falta el archivo")
def verifica(r):   # verificador exacto y barato: una salida que es solo "error: ..." (calcula devuelve asi lo que no puede) cuenta como fallo
    if isinstance(r, (list, tuple)) and r and all(isinstance(x, str) and x.startswith("error: ") for x in r): return ValueError("; ".join(x[7:] for x in r)[:300])
    return r
JUEZ = True
REHUSA = re.compile(r"(?i)\bproporcion(a|e|ar)(me|nos)?\b.{0,40}\b(video|audio|archivo|imagen|imágenes|imagenes|texto|documento|nota)|no (puedo|pude|es posible) (procesar|acceder|ver|abrir|leer|escuchar|oir|oír)|no tengo acceso|no (me )?proporcionaste|no encontr[eé] documentos|no (has|se ha) (adjuntado|proporcionado|compartido)")
def resumen(r, n=400):   # el resultado como texto corto para el juez: archivos por nombre y tipo, arreglos por forma
    if isinstance(r, str): return r[:n]
    if isinstance(r, np.ndarray) or torch.is_tensor(r): return f"<arreglo {tuple(r.shape)}>"
    if isinstance(r, dict): return "<archivo " + str(r.get("etiqueta") or r.get("nombre") or r["archivo"]).rsplit("/", 1)[-1] + ">" if "archivo" in r else json.dumps({k: resumen(v, 120) for k, v in list(r.items())[:6]}, ensure_ascii=False, default=str)[:n]
    if isinstance(r, (list, tuple)): return ("[" + ", ".join(resumen(x, 160) for x in r[:4]) + (f", ... ({len(r)})" if len(r) > 4 else "") + "]")[:n]
    return str(r)[:n]
def _prosa(r):   # el resultado si es texto en lenguaje natural (str, lista de str, o {"respuesta": str} de busca_docs); si no, None
    if isinstance(r, dict): r = r.get("respuesta")
    if isinstance(r, (list, tuple)) and r and all(isinstance(x, str) for x in r): r = "\n".join(r)
    return r[:400] if isinstance(r, str) and len(re.findall(r"[^\W\d_]{2,}", r)) >= 3 and '"archivo"' not in r else None
def juzga(t, pl, r):
    x = _prosa(r)
    return ValueError("el resultado no responde a la peticion: el experto pidio un archivo o dijo que no lo podia abrir, pero la peticion ya lo trae") if x and REHUSA.search(x) else None
def con_error(t, pl, e):   # la peticion con lo que fallo, para el nivel 2
    return f"{t}\n[El plan anterior fallo. Plan: {' ; '.join(l for l in pl.strip().splitlines() if l)} -> error: {type(e).__name__}: {str(e)[:240]}. Haz otro plan que si funcione: corrige el valor o usa otro experto.]"
def replanea(textos, planes, errores, adjuntos, sin_red=None):   # nivel 2 con el error a la vista + las mismas reglas fijas de enruta
    nuevos = [ajusta_adjunto(pl, a) for pl, a in zip(planea([con_error(t, pl, e) for t, pl, e in zip(textos, planes, errores)], adjuntos), adjuntos)]
    sr = sin_red or [False] * len(textos)
    nuevos = [pl if (no_red or t in SIN_RED) and usa_red(n) else n for t, pl, n, no_red in zip(textos, planes, nuevos, sr)]   # sin permiso de internet, un plan corregido tampoco sale
    return ajusta(textos, nuevos, adjuntos)

def resuelve(textos, adjuntos=None, log=None, jaulas=None, planes=None, vueltas=None, sin_red=None):   # planes: ya enrutados (la API decide antes si un mensaje del chat es conversacion o tarea)   # jaulas: una carpeta por peticion (API); las rutas no salen de ahi y los expertos con JAULA trabajan dentro
    """Peticiones en espanol -> respuestas. El enrutador (modelo en la L2) planea todas de una vez; luego, paso a paso, cada experto
    se llama UNA vez con el trabajo de todas las peticiones (si es por elemento). Devuelve (respuestas, planes, tiempos)."""
    reg = registro(); t = {}; t0 = time.perf_counter(); vueltas = VUELTAS if vueltas is None else vueltas
    if planes is None: planes, niveles = enruta(textos, adjuntos=adjuntos); t[f"enrutador (nivel 2: {niveles.count(2)})"] = time.perf_counter() - t0
    piz = [{0: [a] if a is not None and tipo_adjunto(a) in ("audio", "texto") else a, -1: [t]} for a, t in zip(adjuntos or [None] * len(textos), textos)]; P = []   # adjunto = lote de 1
    for i, txt in enumerate(planes):
        if not CODIGO and "ejecuta_codigo(" in txt: planes[i] = txt = "#1=responde(preguntas=#P)\nresponde(#1)\n"   # venga de donde venga el plan (servicio del enrutador, API): Python solo en local
        try:
            P.append(plan(txt, reg))
            if piz[i][0] is None and any(v == 0 and isinstance(v, Ref) for _, _, a in P[-1][0] for v in a.values()):
                P[-1] = ValueError("falta el archivo o el texto con que trabajar: adjúntalo, elígelo de la conversación o pégalo en el mensaje"); continue
        except (ValueError, SyntaxError) as e:   # plan roto (comilla sin cerrar, linea cortada...): en vez de un error, contesta el generalista con la peticion
            if "responde" not in reg or vueltas > 0: P.append(e); continue   # con vueltas, primero se replanea (abajo)
            planes[i] = "#1=responde(preguntas=#P" + (", contexto=#0" if piz[i][0] is not None else "") + ")\nresponde(#1)\n"
            RESCATADOS.append((txt, f"{type(e).__name__}: {e}")); P.append(plan(planes[i], reg))
    for paso in range(max((len(p[0]) for p in P if not isinstance(p, Exception)), default=0)):
        grupos = {}
        for i, p in enumerate(P):
            if not isinstance(p, Exception) and paso < len(p[0]):
                k, nom, a = p[0][paso]; grupos.setdefault((nom, tuple(sorted(a))), []).append((i, k, a))
        for (nom, _), it in grupos.items():
            t1 = time.perf_counter(); e = reg[nom]
            try: mod = modulo(nom, e)
            except Exception as ex:   # no cargo (VRAM, archivo): fallan solo las peticiones de este experto, no el lote entero
                for i, _, _ in it: P[i] = ex
                continue
            args = []
            try:
                args = [{c: arg(piz, i, v, nom) for c, v in a.items()} for i, _, a in it]
                if jaulas:
                    for x, (i, _, _) in zip(args, it): en_jaula(x, jaulas[i])   # una sola fuera de su jaula: falla la junta y abajo solo esa
                    if getattr(mod, "JAULA", False): [x.__setitem__("jaula", jaulas[i]) for x, (i, _, _) in zip(args, it)]; raise LookupError   # de una en una, cada una en su carpeta
                if getattr(mod, "POR_ELEMENTO", True) and len(it) > 1:   # una llamada para todas las peticiones
                    n = [len(next(v for v in x.values() if isinstance(v, (list, tuple, np.ndarray)))) for x in args]   # el largo del lote: el primer parametro que es lista ("en" no cuenta)
                    if any(len(v) != k for x, k in zip(args, n) for v in x.values() if isinstance(v, (list, tuple, np.ndarray))): raise LookupError   # parametros de distinto largo (1 pregunta, 2 archivos): juntarlos mezclaria las peticiones
                    out = llama(nom, **{c: _junta([x[c] for x in args]) for c in args[0]})
                    if len(out) != sum(n): raise LookupError   # una salida por elemento o no se sabe de quien es cada una: de una en una
                    cs = np.cumsum([0] + n); [piz[i].__setitem__(k, out[cs[j]:cs[j + 1]]) for j, (i, k, _) in enumerate(it)]
                else: raise LookupError   # de una en una (abajo)
            except Exception:   # la llamada junta fallo (o no aplica): de una en una, asi un plan malo no tumba a los demas
                if len(args) != len(it): args = [None] * len(it)   # fallo al armar los argumentos (un #k que no esta): cada una arma los suyos y falla sola
                def uno(ikx):
                    (i, k, a), x = ikx
                    try:
                        if x is None: x = {c: arg(piz, i, v, nom) for c, v in a.items()}
                        if jaulas and getattr(mod, "JAULA", False): x["jaula"] = jaulas[i]
                        if jaulas: en_jaula(x, jaulas[i])
                        piz[i][k] = llama(nom, **x)
                    except Exception as ex: P[i] = ex
                if e["tipo"] == "programa" and getattr(mod, "PERFIL", "") == "e/s":   # archivos, codigo, documentos: CPU y disco, en paralelo
                    import concurrent.futures as cf
                    with cf.ThreadPoolExecutor(min(len(it), HILOS_ES)) as ex_: list(ex_.map(uno, zip(it, args)))
                else: [uno(ikx) for ikx in zip(it, args)]
            t[f"paso {paso + 1}: {nom} x{len(it)}"] = time.perf_counter() - t1
    resp = [p if isinstance(p, Exception) else verifica(piz[i].get(p[1], KeyError(f"#{p[1]} no existe"))) for i, p in enumerate(P)]
    antes = {}
    if vueltas > 0 and JUEZ:
        for i, r in enumerate(resp):
            if not isinstance(r, Exception) and (e := juzga(textos[i], planes[i], r)): antes[i], resp[i] = r, e
    if vueltas > 0 and (malos := [i for i, r in enumerate(resp) if replaneable(r)]):   # ciclo: el error regresa al nivel 2, que corrige el plan
        t1 = time.perf_counter(); adj = adjuntos or [None] * len(textos); sr = sin_red or [False] * len(textos)
        try: nuevos = replanea([textos[i] for i in malos], [planes[i] for i in malos], [resp[i] for i in malos], [adj[i] for i in malos], sin_red=[sr[i] for i in malos])
        except Exception: nuevos = None
        if not nuevos:
            for i in antes: resp[i] = antes[i]
        if nuevos:
            r2, p2, t2 = resuelve([textos[i] for i in malos], [adj[i] for i in malos], jaulas=[jaulas[i] for i in malos] if jaulas else None, planes=nuevos, vueltas=vueltas - 1, sin_red=[sr[i] for i in malos])
            for i, r, p in zip(malos, r2, p2):
                ok = not isinstance(r, Exception); REPLANEADOS.append((textos[i], planes[i], f"{type(resp[i]).__name__}: {resp[i]}"[:300], p, ok))
                if ok or isinstance(r, PermissionError): resp[i], planes[i] = r, p
                elif i in antes: resp[i] = antes[i]
            t[f"replaneacion ({len(malos)})"] = time.perf_counter() - t1
    if log: log(" | ".join(f"{k} {v * 1e3:.1f} ms" for k, v in t.items()))
    return resp, planes, t

if __name__ == "__main__":   # chequeo sin modelo: registro, búsqueda, ejemplos, planes y programas
    print(sorted(registro()), "| faltan:", _reg["faltan"])
    assert "unidades" in busca("cuantas millas son 10 kilometros") and "fechas" in busca("que dia de la semana cae el 2026-12-24")
    assert any("unidades(" in pl for _, pl in ejemplos_rag("pasa 12 km a millas", 5))
    pl = '#1=suma(a=[12],b=[30])\nresponde(#1)\n'; r, _, _ = resuelve(["suma 12 y 30"], planes=[pl]); assert int(np.asarray(r[0]).ravel()[0]) == 42, r
    assert _error_plan("#1=noexiste(a=1)\nresponde(#1)\n")
    pl = '#1=genera_imagen(descripciones=["un faro de noche"],formato="16:9")\nresponde(#1)\n'
    assert edicion("ahora que sea de noche", pl) == '#1=genera_imagen(descripciones=["un faro de noche"],formato="16:9",imagenes=#0)\nresponde(#1)\n'
    _reg["r"]["cancion"] = {}; assert corrige_reales("hazme una cumbia corta de 30 segundos sobre mi perro", "#1=responde(preguntas=#P)\nresponde(#1)\n", None) == "#1=cancion(descripcion=#P, duracion='30 segundos')\nresponde(#1)\n" and "instrumental" not in corrige_reales("hazme una cumbia sobre Firulais", '#1=cancion(descripcion="cumbia",instrumental=True)\nresponde(#1)\n', None) and "cancion" not in corrige_reales("escribe la letra de una cumbia", "#1=responde(preguntas=#P)\nresponde(#1)\n", None); del _reg["r"]["cancion"]
    assert "idioma" not in corrige_reales("¿Qué figuras ves en esta imagen?", "#1=describe(imagenes=#0,idioma='en',detalle=True)\nresponde(#1)\n", None) and "idioma='en'" in corrige_reales("describe la foto en inglés", "#1=describe(imagenes=#0,idioma='en')\nresponde(#1)\n", None)
    assert not any(edicion(m, pl) for m in ("dibuja un perro", "ahora otro faro", "quiero una imagen de un barco", "haz una imagen de un barco")) and edicion("que sea de noche", "#1=describe(imagenes=#0)\nresponde(#1)\n") is None
    import types as _t; sys.modules["externos._prueba"] = _t.ModuleType("_prueba"); _uso["_prueba"] = 1   # con un experto usado y la GPU ociosa no truena (mataba el hilo del trabajador)
    vram_expertos(); assert not _a_ram("_prueba"); _uso.pop("_prueba")
    _pl_orig = planea; planea = lambda ts, adj=None: ['#1=clima(lugar="Puebla")\nresponde(#1)\n' for _ in ts]
    assert replanea(["clima Puebla"], ["#1=responde(preguntas=#P)\nresponde(#1)\n"], [ValueError("x")], [None], sin_red=[True])[0].startswith("#1=responde(") and not SIN_RED
    planea = _pl_orig; print("ok")
