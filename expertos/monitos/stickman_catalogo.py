import json, os, re, sys, time, threading, numpy as np
from PIL import Image
import stickman_base as E, modelos
REG = f"{E.DEMO}/catalogo_nuevo.json"
EST = ("Flat 2D vector illustration in the style of a cinematic animated film, soft shading, side view, one single object centered, "
       "fully visible with margin, isolated on a plain pure white background, no text, no letters, no shadow on the floor, no people, no hands. ")
TAMANO = {"chico": 45., "mediano": 100., "grande": 180., "small": 45., "medium": 100., "big": 180., "large": 180.}
_candado = threading.Lock()   # dos videos a la vez no crean el mismo objeto dos veces


def slug(nombre):
    import stickman_guion as G
    return re.sub(r"[^a-z0-9]+", "_", G.llano(nombre)).strip("_")[:40]


def registro():
    try: return json.load(open(REG))
    except (OSError, ValueError): return {}


def propio(nombre):
    """clave del png que ya existe para el nombre o una de sus palabras ('vaso de Ana' -> 'vaso'); o del objeto ya creado; None si no hay"""
    s = slug(nombre)
    if s in E.OBJETOS: return s
    if s in registro() and os.path.exists(f"{E.DEMO}/obj_nuevo_{s}.png"): return f"nuevo_{s}"
    for w in s.split("_"):
        if w in E.OBJETOS: return w
    return None


def faltan(g):
    """objetos del guion sin dibujo propio (cada nombre una vez); las escaleras y puertas los dibuja el codigo"""
    import stickman_guion as G
    vistos, out = set(), []
    for e in g.get("escenas", []):
        for o in e.get("objetos", []):
            n = o.get("nombre") or ""; s = slug(n)
            if not s or s in vistos or propio(n) or G.tipo_de(n, o.get("tipo") or o.get("como")) in ("escalera", "puerta"): continue
            if G.tipo_de(n) not in GENERICOS and G.TIPOS[G.tipo_de(n)].get("sprite"): continue
            vistos.add(s); out.append(o)
    return out


def sano(rgba):
    """(ok, motivo) de un recorte RGBA: no vacio, completo (no toca el borde), una sola pieza"""
    import cv2
    a = np.asarray(rgba)[..., 3] > 128; H, W = a.shape; f = a.mean()
    if f < .01: return False, "vacio"
    if f > .9: return False, "sin recortar"
    ys, xs = np.nonzero(a)
    if ys.min() < 2 or xs.min() < 2 or ys.max() > H - 3 or xs.max() > W - 3: return False, "cortado en el borde"
    n, _, st, _ = cv2.connectedComponentsWithStats(a.astype(np.uint8), connectivity=4); tam = st[1:, 4]; n -= 1
    if tam.max() < .85 * tam.sum(): return False, f"{n} piezas sueltas"
    return True, ""


def recorta(rgba):
    im = Image.fromarray(np.asarray(rgba)).convert("RGBA"); a = np.asarray(im)[..., 3]
    ys, xs = np.nonzero(a > 8); return im.crop((max(0, xs.min() - 4), max(0, ys.min() - 4), xs.max() + 5, ys.max() + 5))


def elige(cand, nombre, dibujo, ve=None):
    """indice de la candidata que es el objeto (Bonsai la ve), o None si ninguna; sin vision -> la primera"""
    import llm
    ve = ve or llm.ve_varias
    c = []
    for k, x in enumerate(cand):
        fondo = Image.new("RGBA", (x.shape[1], x.shape[0]), (235, 235, 235, 255)); fondo.alpha_composite(Image.fromarray(x))
        c += [{"type": "text", "text": f"Candidate {k + 1}:"}, llm.imagen_url(np.asarray(fondo.convert("RGB")), 384)]
    q = (f"These are cut-out drawings for a cartoon. Which candidate is the best {nombre} ({dibujo}), drawn as one single complete object? "
         f"Answer only its number. Answer 0 only if none of them is a {nombre} at all (another thing, a person, a broken or partial object).")
    try: r = ve(c + [{"type": "text", "text": q}], max_tokens=4)
    except Exception as e: print(f"catalogo: sin vision ({str(e)[:100]})", flush=True); return 0
    m = re.search(r"\d+", r or ""); k = int(m.group()) if m else 0
    return k - 1 if 1 <= k <= len(cand) else None


def describe(nombre, fallo=None, ve=None, guion="", contexto="", pista=""):
    """-> (descripcion visual en ingles para el motor de imagenes, lado mayor real en cm o None) (Bonsai). El nombre suelto es ambiguo (serrucho -> cuchillo,
    regadera -> shower/hose, pan -> sarten; traduce tambien falla): lo resuelve la historia donde aparece; pista = lo que dice traduce (reintento)"""
    import llm
    ve = ve or llm.ve_varias
    q = ((f"Story: «{contexto[:800]}»\n" if contexto else "") + f"In this story there is an object called '{nombre}'"
         + (f" (a translator says: '{pista}')" if pista else "") + (f", described as '{guion}' (that may be a bad translation)" if guion else "") + ". "
         "Write its real size (its longest side in cm, as it is in real life), then its English name and in 8 to 15 words how it looks so an illustrator draws it "
         "unmistakably (shape, parts, colors), as '<cm> | a <name>, <description>'. Only if it is a rope, cable or garden tube: it is drawn coiled and its size is the coil (about 50 cm). "
         + (f"The description '{fallo}' produced wrong drawings: be more specific. " if fallo else "") + "Answer only that line.")
    try: r = (ve([{"type": "text", "text": q}], max_tokens=70) or "").strip().strip('".')
    except Exception: r = ""
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*(?:cm)?\s*\|\s*(.+)", r)
    cm, r = (float(m.group(1)), m.group(2).strip().strip('".')) if m else (None, r)
    return (r if len(r) > 8 and not r.isdigit() else (guion or f"a {nombre}")), cm


def alto_de_cm(cm):
    """unidades de la escena para el lado mayor (mesa 130 ~ 75 cm, silla 170 ~ 90 cm: ~1.8/cm); lo chico se agranda para que se vea
    (una moneda de 2.5 cm mediria 4 px) y lo enorme se topa (un arbol no tapa la escena)"""
    return min(450., max(1.8 * cm, 30 + cm))


GENERICOS = {"cosa", "comida"}   # su dibujo (caja, vaso) no es el objeto: un pan o un tambor se dibujan
FALLIDOS = set()   # ponytail: solo en memoria del proceso; un objeto que no salio no se reintenta en cada ronda del mismo video


def crea(o, llama, ve=None, intentos=2, contexto=""):
    """dibuja el objeto o y lo registra -> (clave del sprite o None, nota)"""
    n = o.get("nombre"); s = slug(n); dib, cm = describe(n, ve=ve, guion="" if contexto else (o.get("dibujo") or "").strip(), contexto=contexto)
    for k in range(intentos):
        t = time.time()
        if k:
            try: tr = llama("traduce", textos=[f"un {n}"], a="en")[0]
            except Exception: tr = ""
            dib, cm2 = describe(n, dib, ve, contexto=contexto, pista=tr); cm = cm2 or cm
        cand = [np.asarray(x) for x in llama("mejora_imagen", imagenes=E.pinta(EST + dib, "1:1", 31 + 17 * k, 2), op="quita_fondo")]
        malos = []; buenos = []
        for x in cand:
            ok, por = sano(x); (buenos if ok else malos).append(x if ok else por)
        i = elige(buenos, n, dib, ve) if buenos else None
        if i is not None:
            E.guarda(recorta(buenos[i]), f"{E.DEMO}/obj_nuevo_{s}.png")
            reg = registro(); reg[s] = dict(nombre=n, como=o.get("como") or o.get("tipo"), tamano=o.get("tamano"), cm=cm, dibujo=dib, fecha=time.strftime("%Y-%m-%d %H:%M"), intento=k + 1)
            modelos.guarda(REG, reg)
            return f"nuevo_{s}", f"«{n}» dibujado al vuelo ({time.time() - t:.0f} s, intento {k + 1})"
        print(f"catalogo: «{n}» intento {k + 1} sin candidata buena ({malos or 'Bonsai no eligio ninguna'}; dibujo: {dib})", flush=True)
    FALLIDOS.add(s)
    return None, f"«{n}» no se pudo dibujar: se usa el dibujo de su tipo"


def asegura(g, llama, ve=None, contexto=""):
    """crea los objetos que faltan en el guion -> notas. Nunca falla: sin dibujo, el objeto usa el de su tipo"""
    notas = []
    with _candado:
        for o in faltan(g):
            if slug(o.get("nombre") or "") in FALLIDOS: continue
            try: notas.append(crea(o, llama, ve, contexto=contexto)[1])
            except Exception as e: notas.append(f"«{o.get('nombre')}» no se pudo dibujar ({type(e).__name__}: {str(e)[:80]})")
    return notas
