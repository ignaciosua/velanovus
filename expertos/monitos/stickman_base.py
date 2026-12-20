# Base del video de monitos: medidas, caminar, letra, audio y los dibujos (fondos y objetos).
# El esqueleto sale de stickman-video-director (MIT, ver LICENSE-stickman-video-director). Los dibujos no vienen en el proyecto:
# los hace el motor de imágenes de este equipo la primera vez que una historia los usa y quedan guardados.
import functools, math, os, subprocess, sys, threading
import numpy as np
from PIL import Image, ImageDraw, ImageFont
AQUI = os.path.dirname(os.path.abspath(__file__)); _E = os.path.dirname(AQUI)
sys.path[:0] = [p for p in (AQUI, _E, f"{_E}/externos") if p not in sys.path]
import modelos
from actor import THIGH, SHIN
from performance import pose, sample
BIB = modelos.ruta("monitos", "audio")
DEMO = os.path.join(os.environ.get("VELANOVUS_DATA") or os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "velanovus"), "monitos")
W, H, FPS, SR = 1280, 720, 30, 48000

K = 0.9

SUELO = 816.0       # el suelo del esqueleto en sus unidades

PIERNA = THIGH + SHIN - 0.6

def suave(q):
    q = max(0., min(1., q)); return q * q * q * (10 + q * (-15 + 6 * q))

def raiz(t, ta, tb, x0, v, rampa=.35):
    """x de la cadera: acelera al empezar y frena al terminar (sin frenar en cada paso)"""
    def vel(s): return v * min(1, suave((s - ta) / rampa), suave((tb - s) / rampa)) if ta <= s <= tb else 0
    t = min(max(t, ta), tb); n = max(2, int((t - ta) * 60)); h = (t - ta) / n
    return x0 + h * (sum(vel(ta + i * h) for i in range(1, n)) + (vel(ta) + vel(t)) / 2)

@functools.lru_cache(maxsize=64)
def pasos(ta, tb, x0, v, med=.56, ini=None):
    """lista de pasos de cada pie: (despega, pisa, x_destino). Al terminar, el pie de atras se acomoda junto al otro."""
    golpes = {0: [], 1: []}; k = 0
    while ta + med * (k + 1) <= tb - .15:
        th = ta + med * (k + 1); golpes[k % 2].append((th, raiz(th, ta, tb, x0, v) + 20)); k += 1
    xf = raiz(tb, ta, tb, x0, v)
    out = {}
    for pie in (0, 1):
        otros = sorted(golpes[1 - pie]); g = []
        for th, x in golpes[pie]:
            antes = [o for o, _ in otros if o < th]; lift = antes[-1] if antes else ta
            g.append((lift, max(lift + .08, th - med * 1.2), th, x))
        out[pie] = g
    # paso final: el que quedo atras pisa junto al otro
    ini = ini or (x0 + 12, x0 - 12)
    ult = {p: (out[p][-1][3] if out[p] else ini[p]) for p in (0, 1)}
    atras = min(ult, key=ult.get); delante = 1 - atras
    hit = tb + .3; lift = max([g[2] for g in out[delante]] + [tb - .2])
    out[atras].append((lift, lift + .08 if hit - lift > .2 else lift, hit, max(xf - 10, ult[delante] - 24)))
    return out, ini

def pie(t, x, pasos_pie):
    for lift, leave, hit, nx in pasos_pie:
        if t < lift: return (x, SUELO), 0.
        if t < hit:
            q = (t - leave) / max(1e-3, hit - leave) if t >= leave else 0; u = suave(q)
            return (x + (nx - x) * u, SUELO - 14 * math.sin(math.pi * q) ** 2), (18 - 30 * u) if t >= leave else 14 * suave((t - lift) / max(1e-3, leave - lift))
        x = nx
    return (x, SUELO), 0.

def cadera_y(hx, pies):
    """la cadera baja lo justo para que ningun pie quede fuera de alcance (asi sale el rebote natural del paso)"""
    return max(668., max(SUELO - math.sqrt(max(0, PIERNA ** 2 - (hx - f[0]) ** 2)) for f in pies) + .3)

def caminar(t, ta, tb, x0, v, extra=None, ini=None):
    """estado del esqueleto (mundo) caminando de ta a tb a v unidades/s"""
    pp, ini = pasos(ta, tb, x0, v, ini=ini)
    (n, na), (f, fa) = pie(t, ini[0], pp[0]), pie(t, ini[1], pp[1])
    hx = raiz(t, ta, tb, x0, v); act = min(1, suave((t - ta) / .35), suave((tb - t) / .35)) if ta <= t <= tb else 0
    sw = act * math.cos(math.pi * (t - ta) / .56)
    p = pose((hx, cadera_y(hx, (n, f))), -88 + 2 * act, (90 - 24 * sw, 104 - 22 * sw, 90 + 24 * sw, 104 + 18 * sw), (n, f), **(extra or {}))
    s = sample(0, [(0, p)]); s["foot_pitch"], s["farfoot_pitch"] = na, fa
    return s, p

def pasos_tiempos(ta, tb, x0, v, ini=None):
    pp, _ = pasos(ta, tb, x0, v, ini=ini); return sorted(h for pie_ in pp.values() for _, _, h, _ in pie_)

V = 115.0  # unidades/s (paso de ~64 unidades: un paso normal; con 80 se veia arrastrando los pies)

RECORTE = {"cielo": .84, "espacio": .8}   # sin suelo: se quita la franja de piso que el motor de imagenes pone abajo

def renglones(texto, medir, ancho):
    """1 renglon si cabe; si no, 2 parejos partidos en un espacio (el mas cercano a la mitad del ancho)"""
    if medir(texto) <= ancho: return [texto]
    ps = texto.split(); mejor = min(range(1, len(ps)), key=lambda i: abs(medir(" ".join(ps[:i])) - medir(" ".join(ps[i:]))))
    return [" ".join(ps[:mejor]), " ".join(ps[mejor:])]

def parte(texto, medir, ancho):
    """renglones de a lo mas `ancho` (llenando cada uno)"""
    rs = []
    for p in texto.split():
        if rs and medir(rs[-1] + " " + p) <= ancho: rs[-1] += " " + p
        else: rs.append(p)
    return rs

BLANCO, DORADO, AMARILLO, GRIS = (255, 255, 255), (244, 189, 53), (255, 222, 0), (170, 170, 170)

def karaoke(texto, clave, avance):
    """la palabra que se dice se ilumina. [(palabra, color)]: la etiqueta («Ana:») dorada, lo dicho blanco,
    la palabra actual amarilla y lo que falta gris. ponytail: el avance se reparte por letras (no hay tiempos por palabra);
    si se nota desfasado, tiempos de palabra con el reconocimiento de voz sobre el audio de la linea"""
    ps = texto.split(); n = len(clave.split()) if clave and texto.startswith(clave) else 0
    letras = [len(p) + 1 for p in ps[n:]]; hecho = max(0., avance) * sum(letras); k, acum = 0, 0
    while k < len(letras) - 1 and acum + letras[k] <= hecho: acum += letras[k]; k += 1
    if avance >= 1: k = len(letras)
    return [(p, DORADO) for p in ps[:n]] + [(p, BLANCO if i < k else AMARILLO if i == k else GRIS) for i, p in enumerate(ps[n:])]

def subtitulo(im, texto, clave, t, a, b, y0=46, avance=None):
    """subtitulo (1-2 renglones; arriba, o en y0) con la palabra clave en dorado: entra con un pequeno salto y se desvanece al final.
    Se ajusta al ancho del cuadro: en vertical (720 px) la letra baja hasta que los 2 renglones caben"""
    if not a <= t <= b: return
    Wi = im.width; d = ImageDraw.Draw(im, "RGBA"); tam = 44
    rs = renglones(texto, lambda x: d.textlength(x, font=fuente(tam)), Wi - 120)
    if max(d.textlength(r, font=fuente(tam)) for r in rs) > Wi - 60:   # angosto (vertical): hasta 3 renglones antes de achicar la letra
        tam = 40; rs = parte(texto, lambda x: d.textlength(x, font=fuente(tam)), Wi - 70)
        while tam > 30 and len(rs) > 3: tam -= 2; rs = parte(texto, lambda x: d.textlength(x, font=fuente(tam)), Wi - 70)
    q = min(1, (t - a) / .25, (b - t) / .25); esc = .88 + .12 * suave((t - a) / .25)
    f = fuente(round(tam * esc))
    colores = karaoke(texto, clave, avance) if avance is not None else None; w0 = 0
    for j, ren in enumerate(rs):
        if colores:   # renglones parten en espacios: las palabras van en orden
            nw = len(ren.split()); partes = [(p + (" " if i < nw - 1 else ""), c) for i, (p, c) in enumerate(colores[w0:w0 + nw])]; w0 += nw
        else:
            cl = next((c for c in (clave, *clave.split()) if c in ren), "")
            pre, sep, post = ren.partition(cl) if cl else (ren, "", "")
            partes = [(x, c) for x, c in ((pre, BLANCO), (sep, DORADO), (post, BLANCO)) if x]
        x = (Wi - sum(d.textlength(x_, font=f) for x_, _ in partes)) / 2; y = y0 + j * round(tam * 1.32)
        for s_, c in partes:
            for dx, dy in ((3, 3), (0, 3), (3, 0)): d.text((x + dx, y + dy), s_, font=f, fill=(0, 0, 0, round(150 * q)))
            d.text((x, y), s_, font=f, fill=(*c, round(255 * q))); x += d.textlength(s_, font=f)

def lee(ruta, dur=None):
    """cualquier audio -> float32 mono a SR (ffmpeg)"""
    cmd = ["ffmpeg", "-v", "error", "-i", ruta, *(["-t", str(dur)] if dur else []), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).copy()

def suma(mezcla, x, t, g):
    i = int(t * SR); n = min(len(x), len(mezcla) - i)
    if n > 0: mezcla[i:i + n] += g * x[:n]

def en_bucle(x, n):
    return np.tile(x, n // len(x) + 1)[:n] if len(x) else np.zeros(n, np.float32)


FUENTE = modelos.ruta("monitos", "Poppins-Bold.ttf")
@functools.lru_cache(maxsize=64)
def fuente(n): return ImageFont.truetype(FUENTE, n)


SONIDO = {"golpe": ("kenney-impact/impactSoft_heavy_000.ogg", .6), "aterriza": ("kenney-impact/impactSoft_medium_000.ogg", .45),
          "aplauso": ("kenney-impact/impactPunch_medium_000.ogg", .5), "tira": ("artisticdude-swishes/swish-1.wav", .4),
          "atrapa": ("kenney-impact/impactSoft_medium_001.ogg", .45), "arrastra": ("kenney-rpg/creak1.ogg", .35)}

PASO = {"ciudad": "concrete", "cruce": "concrete", "bosque": "grass", "cima": "grass"}


def icono(d, sim, x, y, t, t0, t1):
    if not t0 <= t <= t1: return
    q = min(1, (t - t0) / .2, (t1 - t) / .2)
    if sim == "flash":   # destello (foto, cambio de ropa): estrella blanca que crece y se apaga
        u = (t - t0) / max(1e-3, t1 - t0); r = 30 + 60 * u; a = round(255 * (1 - u))
        pts = [(x + 30 + (r if k % 2 == 0 else r * .35) * math.cos(k * math.pi / 4), y - 70 + (r if k % 2 == 0 else r * .35) * math.sin(k * math.pi / 4)) for k in range(8)]
        d.polygon(pts, fill=(255, 255, 240, a)); return
    if sim in ("3", "2", "1", "0"):   # cuenta regresiva: numero grande que crece y se desvanece
        u = (t - t0) / max(1e-3, t1 - t0); f = fuente(round(70 + 50 * u))
        d.text((x + 30, y - 150), sim, font=f, fill=(255, 214, 64, round(255 * (1 - u))), stroke_width=4, stroke_fill=(30, 20, 10, round(220 * (1 - u))), anchor="mm"); return
    col = {"?": (255, 255, 255), "!": (244, 189, 53), "#": (230, 60, 50), "ja": (244, 189, 53), "Z": (220, 230, 255)}[sim]
    if sim == "Z":   # tres Z que suben y se desvanecen
        for k in range(3):
            u = ((t - t0) * .6 + k / 3) % 1; f = fuente(round(26 + 20 * u))
            d.text((x + 20 + 40 * u, y - 40 - 90 * u), "Z", font=f, fill=(*col, round(255 * q * (1 - u))), stroke_width=3, stroke_fill=(20, 20, 30, round(200 * q * (1 - u))))
        return
    f = fuente(round(52 * (.6 + .4 * min(1, (t - t0) / .15)))); sal = 4 * math.sin(10 * t) if sim in ("#", "ja") else 0
    d.text((x + 18, y - 92 + sal), sim, font=f, fill=(*col, round(255 * q)), stroke_width=4, stroke_fill=(20, 20, 30, round(220 * q)))

# ---------- dibujos ----------
EST_FONDO = ("Flat 2D vector illustration, cinematic animated film background, rich layered depth, soft atmospheric lighting, "
       "side view wide panorama, completely empty of people and animals, no text, no signs with letters. "
       "A flat walkable ground strip runs straight and level across the full width in the bottom fifth of the image. ")
FONDOS = {"ciudad": "A quiet city street at early dawn: row of small shops and apartment buildings with warm lit windows, street lamps, distant skyline, pink and orange sky, sidewalk along the bottom.",
     "cruce":  "The edge of a town where the sidewalk meets a narrow dirt path leading into a lush green park with tall trees, morning golden light rays, a wooden gate, dirt path along the bottom.",
     "bosque": "A magical forest trail with giant trees, glowing fireflies, ferns and moss, god rays through the canopy, misty distance, dirt trail along the bottom.",
     "recamara": "A cozy bedroom interior at night seen from the side: wooden floor, a window with moonlight and stars, a lamp on a nightstand, bookshelves and posters without text, warm lamp light, empty floor space across the bottom, no bed.",
     "alberca": "A sunny backyard of a modern white villa seen from the side: bright blue sky with soft clouds, tall palm trees, tropical plants and flowers, the villa wall with big windows far behind. The ground line is a flat light stone deck exactly at the middle height of the image; everything below the middle is plain flat light stone.",
     "playa": "A tropical beach seen from the side: bright blue sky with soft clouds, a calm turquoise sea up to the horizon, a small far island, palm trees on the far left. The ground line is flat golden sand exactly at the middle height of the image; everything below the middle is plain flat golden sand.",
     "aeropuerto": "An airport apron seen from the side: flat grey tarmac with painted yellow lines along the bottom, a modern glass terminal building and a control tower far behind, tiny distant planes on the horizon, bright morning sky with soft clouds, no airplane in the foreground.",
     "cielo": "High above the clouds seen from the side: an endless sea of fluffy white clouds filling the bottom third, clear deep blue sky above with a soft sun glow, a few thin cloud wisps, no ground, no aircraft.",
     "plataforma": "A rocket launch site seen from the side: flat concrete launch pad along the bottom, desert scrubland and distant red hills, a far away water tower and hangars, clear blue sky, no rocket.",
     "espacio": "Outer space seen from orbit: the curved blue Earth with white clouds filling the bottom third, black sky full of stars with a soft purple nebula glow, a bright sun flare at the far right, no spacecraft.",
     "luna": "The surface of the Moon seen from the side: flat grey dusty ground with small craters along the bottom, rocky grey hills behind, black sky full of stars, the small blue Earth above the horizon.",
     "estudio": "A modern TV news studio interior seen from the side: glossy dark blue walls with soft light panels, a large blank glowing video wall showing an abstract blue city skyline at night, studio spotlights from the ceiling, polished dark floor, empty floor space across the bottom, no desk, no people, no text, no logos.",
     "salon": "A bright school classroom interior seen from the side: a big empty green chalkboard on the wall with no writing, large windows with daylight, a wall clock, shelves with books and a globe, pale yellow walls, wooden floor, empty floor space across the bottom, no desks, no text.",
     "oficina": "A modern open office interior seen from the side: glass windows with a city view, light grey walls, potted plants, shelves with binders, ceiling lights, a water cooler, light wooden floor, empty floor space across the bottom, no desks in the foreground, no people, no text.",
     "mercado": "A colorful Mexican street market seen from the side: rows of stalls with striped awnings, crates of fruits and vegetables, hanging papel picado without letters, warm afternoon light, a church tower far behind, flat stone pavement along the bottom, no people, no text.",
     "consultorio": "A clean doctor's office interior seen from the side: white and light teal walls, a medical cabinet with glass doors, an anatomy poster without text, a window with daylight, a hand washing sink, light tiled floor, empty floor space across the bottom, no bed, no people, no text.",
     "jardin": "A sunny backyard vegetable garden seen from the side: raised wooden garden beds with green sprouts and tomato plants, a wooden fence, a small tool shed, a watering can and flower pots far behind, fruit trees, blue sky with soft clouds, flat dirt and grass ground along the bottom, no people, no text.",
     "escenario": "A big rock concert stage interior seen from the side: black stage floor, colorful spotlight beams cutting through haze, a truss with stage lights above, a giant blank glowing LED wall behind, speaker stacks on both far sides, empty stage floor across the bottom, no instruments, no people, no text, no logos.",
     "azotea": "A city rooftop at night seen from the side: flat concrete roof floor with a low parapet, water tanks and antennas, a glowing skyline of tall buildings with lit windows behind, purple and blue night sky with a big moon, string lights, empty roof floor across the bottom, no people, no text.",
     "cochera": "A cozy home garage used as a band rehearsal room seen from the side: concrete floor with a worn rug, pegboard wall with tools, old sofa far at the back, posters without text, a half-open roll-up door showing a suburban street at dusk, warm bulb light, empty floor space across the bottom, no instruments, no people, no text.",
     "bodega": "An abandoned industrial warehouse interior seen from the side: tall brick walls, broken high windows with blue moonlight beams, rusty steel beams and chains, puddles reflecting light, dusty concrete floor across the bottom, dramatic shadows, no people, no text.",
     "bosque_oscuro": "A dark frozen pine forest at night seen from the side: black twisted trees, thin snow on the ground, cold blue moonlight and thick mist, a full pale moon behind bare branches, snowy flat ground along the bottom, gloomy and eerie, no people, no text.",
     "ruinas": "Ancient stone castle ruins at dusk seen from the side: broken gothic arches and crumbling towers, ivy, burning torches on the walls, stormy red and purple sky with lightning far away, flat stone courtyard floor along the bottom, no people, no text.",
     "cima":   "A grassy hilltop overlooking a vast valley with a winding river, layered blue mountains and a huge glowing sunset sun, dramatic clouds, grassy ground along the bottom."}

EST_OBJETO = ("Flat 2D vector illustration in the style of a cinematic animated film, soft shading, side view, one single object centered, "
       "fully visible with margin, isolated on a plain pure white background, no text, no shadow on the floor. ")
OBJETOS = {"mapa": "An old folded treasure map made of parchment paper, slightly open, with a dotted path and a red X.",
       "linterna": "A vintage brass camping lantern with a handle on top and a warm glowing flame inside the glass.",
       "banca": "A wooden park bench with black iron legs, seen exactly from the side, long and low.",
       "caja": "A big closed cardboard box with tape on top, front view, simple and sturdy.",
       "pelota": "A red and white beach ball, perfectly round.",
       "vaso": "A tall glass of orange juice with a striped straw.",
       "auto": "A small cute red hatchback car seen exactly from the side, facing right, with clear light blue side windows, round wheels.",
       "cama": "A single wooden bed with a white mattress, a pillow at the left end and a high headboard on the left, seen exactly from the side, no blanket.",
       "mesa": "A small round wooden cafe table with one central leg, seen exactly from the side.",
       "silla": "A simple wooden chair seen exactly from the side, the backrest on the left, facing right.",
       "bici": "A simple teal city bicycle seen exactly from the side, facing right, thin black tires, brown saddle, black handlebar, no rider.",
       "refri": "A tall light blue retro kitchen refrigerator, front view, closed doors, simple chrome handles.",
       "refri_abierto": "A tall light blue retro kitchen refrigerator, front view, with its door wide open showing shelves with food and bottles inside, the open door on the right.",
       "caja_abierta": "A big open cardboard box with the top flaps open, front view, simple and sturdy, empty.",
       "puerta": "A closed wooden front door inside its white door frame, front view, brass knob on the right.",
       "puerta_abierta": "A wooden front door inside its white door frame, front view, the door swung wide open inward showing a dark warm interior.",
       "tele": "A flat screen television on a low wooden TV stand, front view, the screen black and off.",
       "lampara_pie": "A tall floor lamp with a cream fabric lampshade and a thin black metal pole, switched off.",
       "escoba": "A wooden broom with straw bristles, standing upright, the handle on top.",
       "telefono": "A black smartphone, front view, standing upright, dark screen.",
       "camara": "A small black photo camera with a lens, front view.",
       "libro": "A closed red hardcover book seen from the side, standing upright.",
       "guitarra": "An acoustic wooden guitar standing upright, the neck on top, front view.",
       "estufa": "A small light green kitchen stove with an oven and a steel cooking pot on top, front view.",
       "laptop": "An open silver laptop computer seen exactly from the side, the screen on the left.",
       "escalera_mano": "A tall wooden step ladder seen exactly from the side, standing upright, thin, many rungs.",
       "sombrilla": "A big beach umbrella with red and white stripes on a thin pole, open, seen exactly from the side, the pole straight down.",
       "sofa": "A comfortable blue three-seat sofa seen exactly from the side, the backrest on the left, facing right, long and low."}
ANCHO = ("banca", "auto", "cama", "bici", "sofa")   # se piden 3:2

LLAMA = None   # la pone quien hace el video: orquesta.llama o la cola del trabajador
_turno, _lisos = threading.RLock(), {}


def _llama(*a, **k):
    if LLAMA: return LLAMA(*a, **k)
    import orquesta; return orquesta.llama(*a, **k)


def pinta(descripcion, formato, semilla, n=1):
    import tempfile
    with tempfile.TemporaryDirectory(prefix="velanovus-monitos-") as d:
        return [np.asarray(Image.open(r).convert("RGB")) for r in _llama("genera_imagen", descripciones=[descripcion], n=n, formato=formato, idioma="en", semilla=semilla, jaula=d)]


def guarda(im, ruta):   # de una vez: un corte a la mitad no deja un dibujo roto guardado para siempre
    os.makedirs(os.path.dirname(ruta), exist_ok=True); im.save(ruta + ".tmp", "PNG"); os.replace(ruta + ".tmp", ruta)


def dibujo(clave):
    """ruta del PNG de «fondo_x» u «obj_x»; si todavía no existe, se dibuja"""
    ruta = f"{DEMO}/{clave}.png"
    with _turno:
        if os.path.exists(ruta): return ruta
        if clave in _lisos: return _lisos[clave]
        tipo, n = clave.split("_", 1); print(f"monitos: dibujando {clave}", flush=True)
        if tipo == "fondo": guarda(Image.fromarray(pinta(EST_FONDO + FONDOS[n], "3:1", 7 + list(FONDOS).index(n))[0]), ruta); return ruta
        if n == "toalla":   # se dibuja con código
            import stickman_agua as A
            os.makedirs(DEMO, exist_ok=True); A.toalla_png(ruta); return ruta
        import stickman_catalogo as CAT
        ultimo = None
        for k in range(3):   # el recorte debe salir completo y de una pieza
            x = np.asarray(_llama("mejora_imagen", imagenes=pinta(EST_OBJETO + OBJETOS[n], "3:2" if n in ANCHO else "1:1", 11 + 20 * k), op="quita_fondo")[0]); ok, por = CAT.sano(x)
            if por not in ("vacio", "sin recortar"): ultimo = x if ultimo is None or ok else ultimo
            if ok: break
        if ultimo is None:   # el video sale igual, con una pieza lisa; no se guarda como definitiva: el siguiente arranque lo intenta otra vez
            print(f"monitos: no se pudo dibujar {n} ({por}); sale una pieza lisa", flush=True); _lisos[clave] = f"{DEMO}/liso_{n}.png"
            im = Image.new("RGBA", (300, 300) if n not in ANCHO else (450, 300)); ImageDraw.Draw(im).rounded_rectangle((2, 2, im.width - 3, 297), 30, fill=(196, 154, 108, 255), outline=(120, 84, 50, 255), width=6); guarda(im, _lisos[clave]); return _lisos[clave]
        guarda(CAT.recorta(ultimo), ruta); return ruta


@functools.lru_cache(maxsize=8)
def fondo(nombre):
    im = Image.open(dibujo(f"fondo_{nombre}")).convert("RGB")
    if nombre in RECORTE: im = im.crop((0, 0, im.width, round(im.height * RECORTE[nombre])))
    return np.asarray(im.resize((round(im.width * H / im.height), H), Image.LANCZOS))
