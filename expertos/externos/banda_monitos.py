# Banda de monitos: voz, guitarra, bajo y batería tocan la canción al ritmo, cada golpe en su momento (separa_musica), con la letra en karaoke.
# Los instrumentos se dibujan con código; los escenarios, con el motor de imágenes si lo hay.
import functools, json, math, os, re, sys, tempfile
import numpy as np
_E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [p for p in (_E, f"{_E}/externos", f"{_E}/monitos") if p not in sys.path]
import video_musical as VM

FONDOS = {
    "escenario": (.88, .78), "azotea": (.9, .72), "cochera": (.9, .72), "bodega": (.88, .74), "bosque_oscuro": (.9, .82), "ruinas": (.92, .85)}
LUGARES = {   # por genero: intro, versos (rotan), coro, solo; el final vuelve al escenario
    "metal": ("bosque_oscuro", ("ruinas", "bodega", "bosque_oscuro"), "escenario", "ruinas"),
    "rock": ("cochera", ("bodega", "azotea", "cochera"), "escenario", "azotea"),
    "pop": ("azotea", ("ciudad", "playa", "azotea"), "escenario", "cima"),
    "suave": ("cima", ("bosque", "jardin", "azotea"), "escenario", "playa")}
ROPA = {   # vestuario por genero (stickman_figura.ESTILOS): voz, guitarra, bajo, bateria
    "metal": [dict(piel="#e9c9b0", camisa="#151515", manga="larga", pantalon="#111111", zapatos="#111111", cabello=("largo", "#0d0d0d")),
              dict(piel="#d9a982", camisa="#1e1e1e", manga="sin", pantalon="#222222", zapatos="#111111", cabello=("largo", "#2a1a10")),
              dict(piel="#f0d2b8", camisa="#2a0f12", manga="larga", pantalon="#141414", zapatos="#111111", cabello=("largo", "#b8b8b8")),
              dict(piel="#c58c64", camisa="#111111", manga="sin", pantalon="#1a1a1a", zapatos="#111111", cabello=("calvo", "#111111"))],
    "rock": [dict(piel="#f3d9c4", camisa="#c62828", manga="corta", pantalon="#263238", zapatos="#111111", cabello=("corto", "#3a2a1a")),
             dict(piel="#d9a982", camisa="#212121", manga="sin", pantalon="#1565c0", zapatos="#eeeeee", cabello=("largo", "#5d4037")),
             dict(piel="#e9c3a3", camisa="#6a1b9a", manga="larga", pantalon="#212121", zapatos="#111111", cabello=("coleta", "#7a3b1e")),
             dict(piel="#8d5b3e", camisa="#fbc02d", manga="corta", pantalon="#37474f", zapatos="#111111", cabello=("corto", "#111111"), gorra="#d32f2f")],
    "pop": [dict(piel="#e9c3a3", camisa="#ec407a", manga="corta", pantalon=None, falda="#7e57c2", zapatos="#ffffff", cabello=("largo", "#f2c14e")),
            dict(piel="#f3d9c4", camisa="#26c6da", manga="corta", pantalon="#ffffff", zapatos="#ff7043", cabello=("corto", "#3a2a1a")),
            dict(piel="#8d5b3e", camisa="#ffca28", manga="corta", rayas="#ff7043", pantalon="#1e88e5", zapatos="#ffffff", cabello=("coleta", "#1b120c")),
            dict(piel="#c58c64", camisa="#66bb6a", manga="sin", pantalon="#424242", zapatos="#ffffff", cabello=("corto", "#111111"), gorra="#ffffff")]}
ROPA["suave"] = ROPA["pop"]
ANCLA = (.24, .66)   # punto del cuerpo de la guitarra que va bajo la mano que rasguea (fraccion del sprite)
LARGO = {"guitarra": 190., "bajo": 215., "microfono": 40.}


def ataques(y, sr=16000, hop=160, n=1024, gap=.05):
    y = np.asarray(y, np.float32)
    if len(y) < n or float(np.abs(y).max(initial=0)) < 1e-4: return np.zeros(0), np.zeros(0)
    fr = np.lib.stride_tricks.sliding_window_view(np.pad(y, (n // 2, n // 2)), n)[::hop] * np.hanning(n)
    S = np.log1p(np.abs(np.fft.rfft(fr, axis=1)) * 10); o = np.r_[0, np.maximum(0, np.diff(S, axis=0)).sum(1)]
    c = np.cumsum(np.r_[0, o]); w = 25; loc = (c[np.minimum(np.arange(len(o)) + w, len(o))] - c[np.maximum(np.arange(len(o)) - w, 0)]) / (2 * w)   # media local (+-0.25 s)
    ref = np.percentile(o, 95) + 1e-9; pico = (o >= np.maximum.reduce([np.roll(o, k) for k in range(-3, 4)])) & (o > 1.5 * loc) & (o > .12 * ref)
    ts, fs, ult = [], [], -1.
    for i in np.nonzero(pico)[0]:
        t = i * hop / sr
        if t - ult >= gap: ts.append(t); fs.append(min(1., o[i] / ref)); ult = t
    return np.asarray(ts), np.asarray(fs)


def clase_bateria(y, ts, fs, sr=16000):   # por ataque: "bombo" | "caja" | "hihat" | "crash" (energia por bandas en los 40 ms siguientes)
    y = np.asarray(y, np.float32); out = []; n = int(.04 * sr); fq = np.fft.rfftfreq(n, 1 / sr)
    for t, f in zip(ts, fs):
        i = int(t * sr); x = y[i:i + n]
        if len(x) < n: x = np.pad(x, (0, n - len(x)))
        e = np.abs(np.fft.rfft(x * np.hanning(n))) ** 2; tot = e.sum() + 1e-12
        bajo, alto = e[fq < 150].sum() / tot, e[fq > 4000].sum() / tot
        out.append("bombo" if bajo > .5 else ("crash" if f > .8 else "hihat") if alto > .4 else "caja")
    return out


def pistas_de(drums, bass, other):
    td, fd = ataques(drums, gap=.03); tb, fb = ataques(bass, gap=.07); tg, fg = ataques(other, gap=.07)   # 30 ms en la bateria: los blast beats del metal (50 ms juntaba golpes)
    return {"bateria": list(zip(td.tolist(), clase_bateria(drums, td, fd), fd.tolist())), "bajo": list(zip(tb.tolist(), fb.tolist())), "guitarra": list(zip(tg.tolist(), fg.tolist()))}


def voz_de(estilo):
    e = estilo.lower()
    if re.search(r"\brobot", e): return "robot"
    if re.search(r"female|wom[ae]n|girl|mujer|femenin|chica|ni[ñn]a", e): return "mujer"
    if re.search(r"\bmale\b|\bman\b|\bmen\b|\bboy|hombre|masculin|chico|ni[ñn]o", e): return "hombre"
    return None
def ropa_voz(r, voz):   # el vestuario del vocalista segun su voz: mujer con pelo largo; hombre sin falda y con pelo corto
    if voz == "mujer" and r["cabello"][0] not in ("largo", "coleta"):
        return {k: v for k, v in r.items() if k != "gorra"} | {"cabello": ("largo", r["cabello"][1] if r["cabello"][0] != "calvo" else "#3a2a1a")}
    if voz == "hombre" and (r.get("falda") or r["cabello"][0] in ("largo", "coleta") and r.get("pantalon") is None):
        return {k: v for k, v in r.items() if k != "falda"} | {"pantalon": "#263238", "cabello": ("corto", r["cabello"][1])}
    return r
def genero(estilo):
    e = estilo.lower()
    if re.search(r"metal|death|thrash|grind|doom|black|hardcore|screamo|grunge", e): return "metal"
    if re.search(r"rock|punk|indie|garage|blues|alternative", e): return "rock"
    if re.search(r"ballad|balada|lullab|cuna|acoustic|acustic|folk|lo-?fi|jazz|bolero|calm|soft|suave", e): return "suave"
    return "pop"


PISO, CIELO = .86, .78   # donde empieza el piso del escenario (fraccion de alto) y su horizonte: el piso lo pone el codigo, asi cualquier imagen sirve
def escenario(ruta, nombre):
    from PIL import Image
    import stickman_escena as S, stickman_base as E
    with Image.open(ruta) as i: a = np.asarray(i.convert("RGB")).astype(np.float32)
    h = a.shape[0]; y0 = int(PISO * h); n = h - y0
    refl = a[y0 - 1::-1][:n] if y0 >= n else np.resize(a[:y0][::-1], (n, *a.shape[1:]))   # el fondo reflejado en el piso
    k = np.linspace(0, 1, n)[:, None, None]; base = np.float32([22, 20, 26]) + .12 * a[:y0].mean((0, 1))
    piso = base * (1 - .28 * (1 - k)) + refl * .28 * (1 - k) ** 1.5; piso[:3] = np.float32([150, 150, 160]) * .5 + piso[:3] * .5   # borde con luz
    a[y0:] = piso; Image.fromarray(a.clip(0, 255).astype(np.uint8)).save(ruta)
    E._lisos[f"fondo_{nombre}"] = ruta; S.SUELOS[nombre] = PISO + .03; S.HORIZONTE[nombre] = CIELO   # solo para este video: no entra a la biblioteca de dibujos
    return nombre


FONDO_IA = ("Flat 2D vector illustration, animated film background, rich layered depth, dramatic colored stage lights and haze, side view wide panorama, "
              "completely empty of people and animals, no musicians, no instruments, no text, no letters, no logos. A rock concert stage set in this place: ")
def escenarios(pts, secs, estilo, semilla, guarda, jaula=None):
    vis = VM.visuales(secs, estilo[:300], vacio=True)
    if not vis: return None
    coro = next((q for q, (n, _) in enumerate(secs) if re.search(r"chorus|coro|estribillo|hook", n, re.I)), None)
    def clave(p):
        if p["tipo"] in ("intro", "final") or p.get("seccion") is None: return "intro"
        if p["tipo"] in ("coro", "instrumental") and coro is not None: return f"s{coro}"
        return f"s{p['seccion']}"
    claves = list(dict.fromkeys(clave(p) for p in pts))[:6]
    desc = {c: (vis[0] + f" Mood of the music: {estilo[:200]}" if c == "intro" else vis[int(c[1:])]) for c in claves}
    rutas = VM._llama("genera_imagen", descripciones=[FONDO_IA + desc[c] for c in claves], formato="3:1", idioma="en", semilla=int(semilla or 0), guarda=guarda, jaula=jaula)
    if len(rutas) != len(claves): return None   # el filtro quitó alguno
    uid = "mv" + os.path.basename(guarda)
    nom = {c: escenario(r, f"{uid}_{c}") for c, r in zip(claves, rutas)}
    return [nom.get(clave(p), nom[claves[0]]) for p in pts]


def lugar(p, k_verso, gen):   # escenario de una parte (dict de video_musical.partes)
    intro, versos, coro, solo = LUGARES[gen]
    return {"intro": intro, "coro": coro, "instrumental": solo, "final": coro}.get(p["tipo"], versos[k_verso % len(versos)])


# --- la banda: poses en el espacio canonico del monito (mira a la derecha); cada clave cae en un golpe ---
def _mano(m, hip, torso, mano, otra, cab, pies=None):   # pies: canonicos (la coreografia los mueve); None = donde estan   # como Monito._mano, pero un objetivo fuera de alcance se acerca al hombro (radio 100)
    from poses import polar
    from actor import TORSO
    sh = polar(hip, TORSO, torso)
    def cerca(q):
        if q is None: return None
        dx, dy = q[0] - sh[0], q[1] - sh[1]; r = math.hypot(dx, dy) or 1.; k = min(108., max(40., r)) / r; return q if k == 1 else (sh[0] + dx * k, sh[1] + dy * k)   # ni fuera de alcance ni pegado al hombro
    sube = min(0., hip[1] - 671.); base = pies or m.p["feet"]; pies = [(x, y + sube) for x, y in base] if sube < -1 else base   # en el brinco los pies dejan el piso
    return m._mano(hip, torso, cerca(mano), cerca(otra), head=cab, feet=pies)


def _rasgueo(m, hip, abajo, cab, amp=13., torso=-90., cuello=(80, 44), pies=None, atras=False):   # cuello: la mano del mastil desde el hombro; amp < 0: arriba; atras: a la espalda
    from poses import polar
    from actor import TORSO
    sh = polar(hip, TORSO, torso); y = 70 + (amp if abajo else -amp)
    return _mano(m, hip, torso, (sh[0] + (-26 if atras else 22), sh[1] + y), (sh[0] + cuello[0], sh[1] + cuello[1]), cab, pies)


def _canta(m, hip, cab, otra=None, canta=True, torso=-90., pies=None, mano=None):
    from poses import polar
    from actor import TORSO
    sh = polar(hip, TORSO, torso); mano = mano or ((59, -8) if canta else (30, 62))
    return _mano(m, hip, torso, (sh[0] + mano[0], sh[1] + mano[1]), (sh[0] + otra[0], sh[1] + otra[1]) if otra else None, cab, pies)


def _golpe(m, hip, mano, otra, cab):
    return _mano(m, hip, -98, mano, otra, cab)


def _claves_en(m, claves):
    if claves and m.t == 0 and not m.segs: m.p = claves[0][1]   # arranca ya en su primera pose (si no, el primer cuadro de cada parte salia con los brazos colgando)
    cl, t = [], m.t
    for tt, p in claves:
        if tt > t + 0.02: cl.append((tt - t, p)); t = tt
    if cl: m._claves(cl)


FIGURAS = {
    "cuerdas": {"seccion": ("firme", "abierto", "avanza", "agachado", "atras", "al_frente"), "coro": ("abierto", "brinca", "avanza", "atras", "al_cielo", "patada", "al_frente", "giro"),
                "instrumental": ("al_cielo", "rodilla", "duelo", "agachado", "atras", "giro", "espalda"), "otra": ("firme", "abierto", "atras", "avanza"), "suave": ("firme", "atras", "avanza")},
    "voz": {"seccion": ("firme", "camina", "agachado", "atras", "senala", "al_frente"), "coro": ("brinca", "camina", "senala", "atras", "puno", "al_frente", "giro"),
            "instrumental": ("aplaude", "camina", "puno", "brinca"), "otra": ("firme", "camina", "senala"), "suave": ("firme", "camina", "atras")},
    "bateria": {"coro": ("ritmo", "redoble", "platillos"), "instrumental": ("redoble", "platillos", "ritmo"), "otra": ("ritmo", "redoble", "ritmo")}}
FIG = {
    "firme": (0, -90, (80, 44), 22), "abierto": (12, -92, (80, 44), 48), "avanza": (0, -92, (80, 44), 22), "agachado": (50, -104, (78, 50), 40),
    "atras": (6, -74, (74, 22), 30), "al_cielo": (4, -80, (78, 0), 34), "rodilla": (84, -92, (76, 34), 0), "brinca": (0, -90, (80, 44), 22),
    "duelo": (10, -94, (80, 40), 46), "patada": (0, -86, (80, 40), 22), "giro": (8, -90, (80, 44), 30), "espalda": (6, -84, (-30, -56), 30), "al_frente": (0, -92, (80, 44), 22), "camina": (0, -90, None, 22), "senala": (0, -88, None, 26), "puno": (0, -90, None, 30), "aplaude": (0, -88, None, 30)}
CUADRO = 4   # golpes por compas


def figuras(n, rol, tipo, e, rng, cada=8, acentos=()):   # [figura por golpe]: una por bloque de 'cada' golpes, nunca la misma dos bloques seguidos;
    tabla = FIGURAS[rol]; pool = tabla.get("suave" if e < .35 and "suave" in tabla else tipo, tabla["otra"]); out, ult, ini = [], None, 0   # un acento de la musica
    for i in range(n):                                                                                                                       # (VM.acentos) abre bloque
        if i == 0 or i - ini >= cada or (i in acentos and i - ini >= 4): ult = str(rng.choice([x for x in pool if x != ult] or pool)); ini = i
        out.append(ult)
    return out


def bloques(figs):   # [posicion del golpe dentro de su bloque]: los bloques cambian de figura (nunca dos iguales seguidos)
    out, j = [], 0
    for i, f in enumerate(figs): j = 0 if i == 0 or f != figs[i - 1] else j + 1; out.append(j)
    return out


RANGO = {"Guitarra": ((-100, 110), 130), "Bajo": ((-80, 70), 120), "Voz": ((-150, 60), 0)}   # (adelante/atras, duelo) sin encimarse: el mastil del guitarrista no tapa
TARIMA = 60.   # la bateria va sobre una tarima (se ve por encima de los demas)
def recorrido(figs, rng, lejos=(-90, 170), duelo=230):   # [desplazamiento hacia adelante por golpe]: camina en 4 golpes a la meta de su bloque
    off, meta, out = 0., 0., []
    for f, j in zip(figs, bloques(figs)):
        if j == 0:
            if f in ("avanza", "camina"): meta = float(rng.choice([x for x in np.linspace(*lejos, 6) if abs(x - off) > 60]))
            elif f == "duelo": meta = float(duelo)
            elif abs(off) > 200: meta = 0.
        off += (meta - off) / (4 - j) if j < 4 else 0.
        out.append(off)
    return out


def profundidad(figs, z0, frente=140.):
    z, out = z0, []
    for f, j in zip(figs, bloques(figs)):
        meta = z0 - frente if f == "al_frente" else z0; z += (meta - z) / (4 - j) if j < 4 else 0.; out.append(z)
    return out


def pies_en(x, k, ancho, fig):   # pies (canonicos) en el golpe k (fraccion): cada pie da su paso en golpes alternos; en el aire a medio paso
    from stickman_acciones import SUELO
    if fig == "rodilla": i = int(k); return ((x[min(i, len(x) - 1)] + 50, SUELO), (x[min(i, len(x) - 1)] - 62, SUELO))
    out = []
    for a, lado in ((0, 1), (1, -1)):
        j = int(k) - ((int(k) - a) % 2); prox = j + 2; xa = x[max(0, min(j, len(x) - 1))]; xb = x[min(prox, len(x) - 1)]
        sube = abs(xb - xa) > 4 and prox - 1 <= k < prox   # el golpe antes de pisar: el pie va en el aire a medio camino
        out.append(((xa + xb) / 2 + lado * ancho if sube else xa + lado * ancho, SUELO - (18 if sube else 0)))
    return tuple(out)


def banda(p, golpes, energia, voz_env, gen, semilla=0, pistas=None, voz=None):
    from stickman_acciones import Monito, SUELO
    from performance import pose
    rng = np.random.default_rng(semilla); a, b = p["a"], p["b"]; T = b - a
    g = [t - a for t in golpes if a <= t < b]; ei = [e for t, e in zip(golpes, energia) if a <= t < b]; n = len(g); gi = np.arange(n)
    per = float(np.median(np.diff(golpes))) if len(golpes) > 2 else 0.5; em = float(np.mean(ei)) if ei else .3
    duro = gen in ("metal", "rock"); coro = p["tipo"] == "coro"; solo = p["tipo"] == "instrumental"; tipo = p["tipo"] if p["tipo"] in ("seccion", "coro", "instrumental") else "otra"
    ac = {int(np.argmin(np.abs(np.asarray(g) - (t - a)))) for t in VM.acentos([p], golpes, energia)} if n else set()   # la musica cambia: cambia la figura
    en = lambda clave: [(t - a, *r) for t, *r in (pistas or {}).get(clave, []) if a <= t < b] if pistas else None
    X = {"guitarra": 660., "voz": 1310., "bajo": 1680., "bateria": 1000.}; Z = {"Bateria": 1112., "Guitarra": 1000., "Bajo": 1000., "Voz": 960.}
    ropa = ROPA[gen]
    m_g = Monito(X["guitarra"], 1, "Guitarra", ropa[1]); m_v = Monito(X["voz"], 1, "Voz", __import__("stickman_figura").ESTILOS["robot"] if voz == "robot" else ropa_voz(ropa[0], voz))
    m_b = Monito(X["bajo"], -1, "Bajo", ropa[2]); m_d = Monito(BATERO, 1, "Bateria", dict(ropa[3], baquetas=True))
    def cab(i, fuerte):   # cabeceo: metal/rock fuerte en el primer golpe del compas
        return (34 if fuerte else 4) if duro and (coro or solo or ei[i] > .6) else (12 if fuerte else 2)
    def kk_de(t): return float(np.interp(t, g, gi)) if n else 0.
    fg = figuras(n, "cuerdas", tipo, em, rng, acentos=ac); fb = [("duelo" if x == "duelo" else ("abierto" if y in ("duelo", "espalda") else y)) for x, y in zip(fg, figuras(n, "cuerdas", tipo, em, rng, acentos=ac))]
    for m, amp, sub, figs, at in ((m_g, 15., 4 if solo else 2, fg, en("guitarra")), (m_b, 10., 2, fb, en("bajo"))):
        hx = m.p["hip"][0]; xs = [hx + o for o in recorrido(figs, rng, *RANGO[m.nombre])] or [hx]; m.z_en = (g, profundidad(figs, Z[m.nombre]))
        if at is None: at = [(t + k * per / sub, .6) for t in g for k in range(sub)]
        ev = sorted([(t, 1, f) for t, f in at] + [(t, 0, i) for i, t in enumerate(g) if not any(abs(t - x) < .04 for x, _ in at)])
        cl = []; abajo = False; y_mano = 0.
        for t, es_ataque, v in ev:
            kk = kk_de(t); i = min(int(kk + 1e-6), max(n - 1, 0)); f = figs[i] if n else "firme"; baja, torso, cuello, ancho = FIG[f]
            if es_ataque: abajo = not abajo; y_mano = (amp * (.5 + v)) * (1 if abajo else -1)
            en_golpe = n and abs(kk - round(kk)) < .1; salto = -42 * max(0., 1 - abs(kk - round(kk / 4) * 4) / .5) if f in ("brinca", "patada") else 0
            hip = (float(np.interp(kk, gi, xs)) if n else hx, 671 + baja + (6 if en_golpe else 0) + salto)
            pies = pies_en(xs, kk, ancho, f)
            if f == "patada" and salto < -20: pies = ((pies[0][0] + 60, SUELO - 70), pies[1])   # patada en el aire
            cl.append((t, _rasgueo(m, hip, True, cab(i, i % CUADRO == 0) if en_golpe else 6, y_mano, torso + (-6 if solo and m is m_g else 0), cuello, pies, f == "espalda")))
        _claves_en(m, cl); m.espera_hasta(T); _gira_y_espalda(m, figs, g, per)
    # bateria: cada golpe de la pista (o un ritmo de rock en los golpes) en SU tambor; cada mano con sus papeles; muneca arriba antes y rebote despues
    cl, est_d = tocar_bateria(m_d, en("bateria") or ritmo_rock(g, ei, per, p["tipo"], ac), T, p["tipo"] == "final")
    m_d.estilos = [(0., est_d)]; m_d.niveles = [(0., TARIMA)]   # sentado en la tarima: todo el baterista se dibuja mas arriba
    _claves_en(m_d, cl); m_d.espera_hasta(T)
    # voz: microfono frente a la boca mientras canta (la boca sigue la voz); camina, se agacha, pasa al frente, senala; sin cantar, punos, aplausos y brincos
    env = voz_env[int(a * 100):int(b * 100)] if voz_env is not None else np.zeros(0)
    if len(env): m_v.voz.append((0., env))
    def canta_en(t): k = int(t * 100); return len(env) > 0 and env[max(0, k - 30):k + 80].max(initial=0) > .15   # 0.8 s antes: sube el micro antes de cantar (la envolvente de una voz rasposa llega tarde)
    fv = figuras(n, "voz", tipo, em, rng, acentos=ac); hx = m_v.p["hip"][0]; xs = [hx + o for o in recorrido(fv, rng, *RANGO["Voz"])] or [hx]; cl = []
    m_v.z_en = (g, profundidad(fv, Z["Voz"]))
    for i, t in enumerate(g):
        c = canta_en(t); f = fv[i]; baja, torso, _, ancho = FIG[f]
        otra = {"senala": (96, -38) if i % 2 == 0 else (92, -20), "puno": (34, -96) if i % 2 == 0 else (40, -40), "aplaude": ((20, -104) if i % 2 else (44, -100))}.get(f, (44, 34))
        mano = (14, -108) if f == "aplaude" and not c else None
        salto = -40 if f == "brinca" and not c and i % 2 == 0 else 0
        for k in (0, 1):
            kk = i + k / 2; hip = (xs[min(int(kk + .5), len(xs) - 1)], 671 + baja + salto * (k == 0) + (5 if k == 0 else 0))
            cl.append((t + k * per / 2, _canta(m_v, hip, cab(i, i % CUADRO == 0) // (2 if c else 1) if k == 0 else 3, otra, c, torso, pies_en(xs, kk, ancho, f), mano)))
    _claves_en(m_v, cl); m_v.espera_hasta(T); _gira_y_espalda(m_v, fv, g, per)
    m_d.z_en = None
    actores = [(m_d, Z["Bateria"], None), (m_g, Z["Guitarra"], None), (m_b, Z["Bajo"], None), (m_v, Z["Voz"], None)]
    fijos = [("amplificador", X["guitarra"] - 170, 1060.), ("amplificador", X["bajo"] + 170, 1060.), ("bateria_lado", BATERO + (KIT_X0 + KIT_X1) / 2, 1110.)]
    return actores, fijos


BATERO, LB = 975., 56.   # cadera del baterista (sentado, mira a la derecha) y largo de la baqueta
KIT_X0, KIT_X1, KIT_Y0 = -30., 215., 500.   # caja del sprite relativa a BATERO (x) y arriba (y); abajo es el suelo
PARCHE = {
    "caja": ((85, 668), 26, "izq"), "hihat": ((90, 630), 8, "der"), "tom": ((126, 650), 24, "izq"),
    "tom_piso": ((140, 700), 30, "der"), "crash": ((140, 592), 4, "der")}
PARCHE = {k: ((BATERO + x, y), a, m) for k, ((x, y), a, m) in PARCHE.items()}


def dibuja_bateria(px=4):   # bateria de perfil (sprite RGBA) en unidades del monito; x relativa a BATERO, y absoluta (suelo 816)
    from PIL import Image, ImageDraw
    from stickman_acciones import SUELO
    ss = px * 2; W, H = round((KIT_X1 - KIT_X0) * ss), round((SUELO - KIT_Y0) * ss); im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    P = lambda x, y: ((x - KIT_X0) * ss, (y - KIT_Y0) * ss)
    def caja_(x0, y0, x1, y1, fill, out="#0a0a0a", r=0): d.rounded_rectangle([*P(x0, y0), *P(x1, y1)], radius=r * ss, fill=fill, outline=out, width=round(1.6 * ss))
    def linea(*pts, w=2.4, c="#8c8c8c"): d.line([P(*q) for q in pts], fill=c, width=round(w * ss))
    def platillo(cx, cy, w, ang):
        import math as m
        a = m.radians(ang); dx, dy = w / 2 * m.cos(a), w / 2 * m.sin(a)
        d.polygon([P(cx - dx, cy - dy - 2.2), P(cx + dx, cy + dy - 2.2), P(cx + dx, cy + dy + 2.2), P(cx - dx, cy - dy + 2.2)], fill="#c9a24a", outline="#6b5320")
        d.ellipse([*P(cx - 4, cy - 5), *P(cx + 4, cy + 1)], fill="#a8862f", outline="#6b5320")
    S = SUELO
    caja_(KIT_X0 + 2, S - TARIMA, KIT_X1 - 2, S, "#262626", r=2); linea((KIT_X0 + 2, S - TARIMA + 4), (KIT_X1 - 2, S - TARIMA + 4), w=1.4, c="#4a4a4a")   # tarima
    P = lambda x, y: ((x - KIT_X0) * ss, (y - TARIMA - KIT_Y0) * ss)   # todo lo demas, sobre la tarima (mismas coordenadas que el baterista sin subir)
    linea((0, 722), (0, S), w=3.2); linea((-14, S), (0, 790), (14, S)); caja_(-24, 716, 24, 726, "#3a3a3a", r=4)   # banco
    linea((100, 640), (100, S)); linea((86, S), (100, 792), (114, S)); platillo(100, 633, 56, 0); platillo(100, 639, 56, 0)   # hi-hat
    linea((86, 684), (86, S)); linea((74, S), (86, 796), (98, S)); caja_(60, 668, 112, 684, "#d8d8d8", r=2); linea((60, 676), (112, 676), w=1.2, c="#9a9a9a")   # caja
    linea((190, 596), (190, S)); linea((176, S), (190, 790), (204, S)); platillo(165, 590, 84, -8)   # platillo de choque (su pie detras del bombo)
    caja_(148, 699, 196, 760, "#1b1b1b", r=3); linea((152, 760), (152, S)); linea((192, 760), (192, S))   # tom de piso (detras del bombo)
    caja_(96, 722, 206, S - 1, "#1b1b1b", r=3); caja_(96, 722, 104, S - 1, "#9a9a9a"); caja_(198, 722, 206, S - 1, "#9a9a9a")   # bombo acostado con sus aros
    linea((92, S - 2), (82, 800), w=3, c="#5a5a5a")   # pedal
    linea((150, 722), (140, 680)); d.polygon([P(110, 664), P(150, 652), P(158, 680), P(118, 692)], fill="#1b1b1b", outline="#0a0a0a"); linea((110, 664), (150, 652), w=2, c="#9a9a9a")   # tom montado
    return im.resize((W // 2, H // 2), Image.LANCZOS)


# De frente: donde cae cada baqueta (de un dibujo de 944 px de ancho; ESC_F: unidades del monito por pixel; el pixel 472 = BATERO).
ESC_F = .26
PARCHE_F = {
    "caja": {"der": ((384, 238), 40), "izq": ((384, 238), 140)}, "hihat": {"der": ((249, 160), 70), "izq": ((249, 160), 160)},
    "crash": {"der": ((149, 45), 200), "izq": ((794, 50), -20)}, "tom": {"der": ((414, 100), 20), "izq": ((554, 100), 160)},
    "tom_piso": {"der": ((254, 232), 50), "izq": ((694, 195), 130)}}
PARCHE_F = {k: {m: ((BATERO + (px - 472) * ESC_F, 816 - (608 - py) * ESC_F), a) for m, ((px, py), a) in v.items()} for k, v in PARCHE_F.items()}   # y sin la tarima (como PARCHE)


def ritmo_rock(g, ei, per, tipo, acentos=()):   # sin pista de bateria: hi-hat en corcheas, caja en 2 y 4, bombo en 1 y 3, crash en los acentos, redoble al cerrar el bloque
    out = []
    for i, t in enumerate(g):
        e = ei[i] if i < len(ei) else .5
        if i % 8 >= 6 and e > .5 and tipo != "intro":   # redoble por los toms (semicorcheas)
            for k in range(4): out.append((t + k * per / 4, "tom" if (i % 8 - 6) * 4 + k < 4 else "tom_piso", .5))
            continue
        out.append((t, "crash" if i in acentos or i == 0 else "hihat", .9 if i in acentos else .5)); out.append((t + per / 2, "hihat", .4))
        out.append((t, "caja" if i % 2 else "bombo", .8))
        if i % 4 == 2 and e > .6: out.append((t + per / 2, "bombo", .6))
    return sorted(out)


def tocar_bateria(m, hits, T, final=False):
    from poses import polar
    from actor import TORSO
    from stickman_acciones import SUELO
    hip = (BATERO, 712.); sh = polar(hip, TORSO, -90); pies0 = ((BATERO + 84, SUELO), (BATERO + 46, SUELO))   # el pie cercano en el pedal
    def cerca(q, r=105., rmin=42.):   # al alcance del brazo: ni mas lejos que r ni tan pegado al hombro que el codo no se pueda doblar
        dx, dy = q[0] - sh[0], q[1] - sh[1]; d = math.hypot(dx, dy) or 1.; k = min(r, max(rmin, d)) / d; return (sh[0] + dx * k, sh[1] + dy * k)
    def toque(clase):   # (mano en el golpe, angulo real de la baqueta hacia la punta)
        tip, a, _ = PARCHE[clase]; h = cerca((tip[0] - LB * math.cos(math.radians(a)), tip[1] - LB * math.sin(math.radians(a))))
        return h, math.degrees(math.atan2(tip[1] - h[1], tip[0] - h[0]))
    reposo = {"der": (cerca((BATERO + 46, 664.)), 34.), "izq": (cerca((BATERO + 34, 668.)), 30.)}   # sin tocar: manos bajas, baquetas inclinadas hacia abajo
    ev = {k: [(0., *v[0], v[1])] for k, v in reposo.items()}; ult = {"der": -9., "izq": -9.}
    # de frente (misma mano, mismos tiempos): hombros a los lados; angulo de la baqueta en pantalla; arriba = la punta gira hacia arriba
    shf = {"der": (BATERO - 21, sh[1] + 3), "izq": (BATERO + 21, sh[1] + 3)}
    def cerca_f(mano, q, r=105.):
        o = shf[mano]; dx, dy = q[0] - o[0], q[1] - o[1]; d = math.hypot(dx, dy) or 1.; k = min(r, max(42., d)) / d; return (o[0] + dx * k, o[1] + dy * k)
    def toque_f(clase, mano):
        (x, y), a = PARCHE_F[clase][mano]; return cerca_f(mano, (x - LB * math.cos(math.radians(a)), y - LB * math.sin(math.radians(a)))), a
    sube = lambda a, g: a - g if math.cos(math.radians(a)) > 0 else a + g
    reposo_f = {"der": (cerca_f("der", (BATERO - 55, 700.)), 30.), "izq": (cerca_f("izq", (BATERO + 55, 700.)), 150.)}
    evf = {k: [(0., *v[0], v[1])] for k, v in reposo_f.items()}
    def descansa(t):   # mas de 1.5 s sin tocar: las manos bajan a reposo y vuelven antes del siguiente golpe
        for k in ev:
            if t - ult[k] > 1.5 and ev[k][-1][0] < t - .8:
                t0 = max(ev[k][-1][0] + .3, ult[k] + .5); ev[k] += [(t0, *reposo[k][0], reposo[k][1]), (t - .45, *reposo[k][0], reposo[k][1])]
                evf[k] += [(t0, *reposo_f[k][0], reposo_f[k][1]), (t - .45, *reposo_f[k][0], reposo_f[k][1])]
    pie = [(0., SUELO - 6)]; cab = []
    for t, clase, f in hits:
        if final and t > T - 2.6: break
        if clase == "bombo": pie += [(t - .06, SUELO - 18), (t, SUELO), (t + .08, SUELO - 6)]; cab.append(t); continue
        if clase not in PARCHE: clase = "caja"
        descansa(t)
        mano = PARCHE[clase][2]
        if t - ult[mano] < .09 and clase in ("caja", "tom", "tom_piso"): mano = "der" if mano == "izq" else "izq"   # redoble: la otra mano
        (hx, hy), ang = toque(clase); prev = ev[mano][-1]; dt = min(.07, max(.025, (t - prev[0]) * .45))
        alto = 26 * (.5 + f)   # mas fuerte, mas arriba
        ev[mano] += [(t - dt, *cerca((hx - 6, hy - alto)), ang - 50), (t, hx, hy, ang), (t + min(.09, dt * 1.3), *cerca((hx - 3, hy - alto * .4)), ang - 18)]
        (fx, fy), af = toque_f(clase, mano)
        evf[mano] += [(t - dt, *cerca_f(mano, (fx, fy - alto)), sube(af, 50)), (t, fx, fy, af), (t + min(.09, dt * 1.3), *cerca_f(mano, (fx, fy - alto * .4)), sube(af, 18))]
        ult[mano] = t
        if clase in ("caja", "crash"): cab.append(t)
    if final:   # baquetas arriba
        for mano, (x, y) in (("der", (BATERO + 40, 470.)), ("izq", (BATERO + 8, 465.))): ev[mano] += [(T - 2.4, *cerca((x, y), 110), -70.)]
        for mano, x, a in (("der", BATERO - 60, -110.), ("izq", BATERO + 60, 290.)): evf[mano] += [(T - 2.4, *cerca_f(mano, (x, 500.), 110), a)]
    for mano in ev: ev[mano] = sorted(e for e in ev[mano] if e[0] >= 0); evf[mano] = sorted(e for e in evf[mano] if e[0] >= 0)
    m.frente_bat = {k: tuple(np.asarray([e[j] for e in v]) for j in range(4)) for k, v in evf.items()}   # (t, x, y, angulo) por mano: frente() lo lee
    ts = sorted({round(e[0], 3) for k in ev for e in ev[k]} | {round(t, 3) for t, _ in pie})
    def en(lista, t, j): return float(np.interp(t, [e[0] for e in lista], [e[j] for e in lista]))
    cl = []
    for t in ts:
        der = (en(ev["der"], t, 1), en(ev["der"], t, 2)); izq = (en(ev["izq"], t, 1), en(ev["izq"], t, 2))
        y_pie = float(np.interp(t, [x for x, _ in pie], [y for _, y in pie])); c = 14 if any(abs(t - x) < .03 for x in cab) else 4
        cl.append((t, _mano(m, hip, -90, der, izq, c, ((BATERO + 84, y_pie), pies0[1]))))
    lin = lambda k: (np.asarray([e[0] for e in ev[k]]), np.asarray([e[3] for e in ev[k]]))
    return cl, dict(m.estilo, baquetas={"hand": lin("der"), "farhand": lin("izq")})


def _brazo_f(sh, mano, lado, rmin=40.):   # codo abajo y hacia afuera; la mano al alcance (rmin..112 del hombro; el micro dobla el brazo entero: rmin chico)
    from poses import ik
    from actor import UPPER, FORE
    dx, dy = mano[0] - sh[0], mano[1] - sh[1]; d = math.hypot(dx, dy) or 1.; k = min(112., max(rmin, d)) / d; mano = (sh[0] + dx * k, sh[1] + dy * k)
    a, b = ik(sh, mano, UPPER, FORE, 1), ik(sh, mano, UPPER, FORE, -1)
    pesa = lambda e: e[1] + .5 * (e[0] - sh[0]) * lado   # codo abajo y hacia afuera (no levantado como ala)
    return max(a, b, key=pesa), mano


CUERPO_F, MANO_MASTIL = 84., .5   # de frente: el ancla de la guitarra bajo el hombro; la mano del mastil a medio largo del instrumento desde el ancla
def frente(m, s, t):
    from poses import ik
    from actor import THIGH, SHIN
    cx, hy = s["hip"]; sh = s["shoulder"]; shy = sh[1] + 3; hd = (cx, s["head"][1] + 2)
    f = {"vista": "frente", "facing": 1, "hip": (cx, hy), "pelvis": (cx, hy), "neck": (cx, shy - 14), "head": hd, "shoulder_r": (cx - 21, shy), "shoulder_l": (cx + 21, shy)}
    w = max(14., abs(s["foot"][0] - s["farfoot"][0]) * .5 + 8)   # piernas abiertas como de lado
    for k, sg, pie in (("r", -1, "foot"), ("l", 1, "farfoot")):
        hp = (cx + 11 * sg, hy); ft = (cx + w * sg, s[pie][1]); a, b = ik(hp, ft, THIGH, SHIN, 1), ik(hp, ft, THIGH, SHIN, -1)
        f[f"hip_{k}"], f[f"foot_{k}"], f[f"knee_{k}"] = hp, ft, (a if (a[0] - cx) * sg >= (b[0] - cx) * sg else b)
    rel = lambda q: (q[0] - sh[0], q[1] - sh[1])
    rmin = {"r": 40., "l": 40.}
    if m.nombre in ("Guitarra", "Bajo"):
        # el cuerpo (sube y baja como de lado); la del mastil SOBRE el mastil, a medio largo, con la inclinacion que tiene de lado (al cielo, etc.)
        sx = s["shoulder"]; cu = (sx[0] + 22 * m.sentido, sx[1] + 70); fh = s["farhand"]
        a = math.radians(max(-10., min(55., math.degrees(math.atan2(-(fh[1] - cu[1]), abs(fh[0] - cu[0]) or 1.)))))
        B0 = (cx, shy + CUERPO_F); R = MANO_MASTIL * LARGO["guitarra" if m.nombre == "Guitarra" else "bajo"]   # a 72 la mano que rasguea quedaba tan cerca del hombro que el codo salia como ala
        manos = {"r": (B0[0], B0[1] + s["hand"][1] - cu[1]), "l": (B0[0] + R * math.cos(a), B0[1] - R * math.sin(a))}
    elif m.nombre == "Voz":   # cantando: el brazo del micro doblado (codo abajo) y la bola bajo la boca; si no, a un lado; la otra mano igual que de lado
        (rx, ry), (fx, fy) = rel(s["hand"]), rel(s["farhand"]); canta = ry < 10
        manos = {"r": (cx - 6, hd[1] + 47) if canta else (cx - 34, shy + ry), "l": (cx + 34, shy + 94) if fy > 20 else (cx + 30 + .6 * abs(fx), shy + fy)}   # mano baja de lado: colgando relajada (antes cruzaba el pecho)
        if canta: rmin["r"] = 8.
    else:
        fb = getattr(m, "frente_bat", None); dy = hy - 712.   # 712: la cadera de tocar_bateria (sin la tarima)
        en = lambda k, j: float(np.interp(t, fb[k][0], fb[k][j])) + (dy if j == 2 else 0.)
        manos = {"r": (en("der", 1), en("der", 2)) if fb else (cx - 30, shy + 60), "l": (en("izq", 1), en("izq", 2)) if fb else (cx + 30, shy + 60)}
        if fb: f["baq"] = {"hand": en("der", 3), "farhand": en("izq", 3)}
    for k, sg in (("r", -1), ("l", 1)): f[f"elbow_{k}"], f[f"hand_{k}"] = _brazo_f(f[f"shoulder_{k}"], manos[k], sg, rmin[k])
    if rmin["r"] < 40:   # el micro: codo pegado al costado y el antebrazo sube a la boca (escorzo: el brazo va hacia la camara)
        o = f["shoulder_r"]; f["elbow_r"], f["hand_r"] = (o[0] - 16, o[1] + 50), manos["r"]
    f.update(shoulder=f["shoulder_r"], farshoulder=f["shoulder_l"], elbow=f["elbow_r"], farelbow=f["elbow_l"], hand=f["hand_r"], farhand=f["hand_l"],
             knee=f["knee_r"], farknee=f["knee_l"], foot=f["foot_r"], farfoot=f["foot_l"])
    return f


class DeFrente:   # el mismo monito visto de frente (la escena de frente usa estos en lugar de los monitos)
    def __init__(self, m): self._m = m
    def __getattr__(self, k): return getattr(self._m, k)
    def estado(self, t, sigue=True): return frente(self._m, self._m.estado(t, sigue), t)


PROF = 2.5   # unidades del mundo por unidad de z (la bateria, 112 atras, ~280 detras de los cuerdas; con 4 y 30 grados se encimaban sobre la bateria)
def tres_cuartos(m, s, t, th):
    f = frente(m, s, t); cx = s["hip"][0]; c, n = math.cos(math.radians(th)), math.sin(math.radians(th)); wy = n * n
    if m.sentido == -1: f = {k: (2 * cx - v[0], v[1]) if isinstance(v, tuple) and len(v) == 2 else v for k, v in f.items()}   # mira a la izquierda: gira hacia el otro lado
    mez = lambda a, b: (cx + (a[0] - cx) * c + (b[0] - cx) * n, a[1] * (1 - wy) + b[1] * wy)
    out = dict(f, giro_cara=c * m.sentido)
    for k, lados in (("r", ("shoulder", "elbow", "hand", "hip", "knee", "foot")), ("l", ("farshoulder", "farelbow", "farhand", "hip", "farknee", "farfoot"))):
        for j, sk in zip(("shoulder", "elbow", "hand", "hip", "knee", "foot"), lados): out[f"{j}_{k}"] = mez(s[sk], f[f"{j}_{k}"])
    out.update(neck=mez(s["neck"], f["neck"]), head=mez(s["head"], f["head"]), pelvis=mez(s["hip"], f["pelvis"]), hip=s["hip"])
    out.update(shoulder=out["shoulder_r"], farshoulder=out["shoulder_l"], elbow=out["elbow_r"], farelbow=out["elbow_l"], hand=out["hand_r"], farhand=out["hand_l"],
               knee=out["knee_r"], farknee=out["knee_l"], foot=out["foot_r"], farfoot=out["foot_l"])
    if m.nombre == "Bateria" and "baq" in f:   # cada baqueta: mango y punta de lado y de frente, mezclados igual (la punta cae en su tambor girado)
        angs = (m.estilo_en(t) or {}).get("baquetas"); angs = angs if isinstance(angs, dict) else None
        for k, (a, b), (af, bf) in zip(("farhand", "hand"), baquetas(s, angs, t), baquetas_frente(f)): out[f"baq_{k}_0"], out[f"baq_{k}_1"] = mez(a, af), mez(b, bf)
    return out


PIEZAS3D = [
    ("platillo", (140, 592), "crash/izq", 40), ("tom", (126, 650), "tom/izq", 23), ("piso", (140, 700), "tom_piso/izq", 26),
    ("hihat", (90, 630), "hihat/der", 28), ("caja", (85, 668), "caja/der", 25), ("tom", (126, 650), "tom/der", 23),
    ("piso", (140, 700), "tom_piso/der", 26), ("platillo", (140, 592), "crash/der", 40)]
BOMBO3D = ((96., 206.), 768., 770., 45.)   # largo hacia adelante (de lado), y del centro de lado y de frente, radio


def pieza3d(lado, frente_, th):
    c, n = math.cos(math.radians(th)), math.sin(math.radians(th)); w = n * n
    return lado[0] * c + frente_[0] * n, lado[1] * (1 - w) + frente_[1] * w


def piezas3d(th):   # [(profundidad hacia la camara, tipo, x rel., y, tamano)] de la bateria girada th
    c, n = math.cos(math.radians(th)), math.sin(math.radians(th)); out = []
    for tipo, lado, cual, r in PIEZAS3D:
        k, mano = cual.split("/"); (fx, fy), _ = PARCHE_F[k][mano]; fr = (fx - BATERO, fy)
        x, y = pieza3d(lado, fr, th); out.append((lado[0] * n - fr[0] * c, tipo, x, y, r))   # hacia la camara: adelante al girar de frente; su derecha, de lado
    (f0, f1), yl, yf, R = BOMBO3D; out.append(((f0 + f1) / 2 * n, "bombo", 0., yl * c * c + yf * n * n, R))
    return sorted(out, key=lambda q: q[0])   # de atras hacia adelante


def dibuja_bateria3d(th, px=4):   # sprite RGBA de la bateria girada th grados (centro x = BATERO, abajo = el suelo, con su tarima)
    from PIL import Image, ImageDraw
    c, n = math.cos(math.radians(th)), math.sin(math.radians(th)); MX, Y0 = 300., 520.
    ss = px * 2; W, H = round(2 * MX * ss), round((816 - Y0) * ss); im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    P = lambda x, y: ((x + MX) * ss, (y - Y0) * ss)   # x relativa a BATERO; y absoluta
    up = lambda y: y - TARIMA   # todo va sobre la tarima
    def elipse(x, y, rx, ry, fill, out="#0a0a0a", w=1.4): d.ellipse([*P(x - rx, up(y) - ry), *P(x + rx, up(y) + ry)], fill=fill, outline=out, width=round(w * ss))
    def linea(*pts, w=2.4, col="#8c8c8c"): d.line([P(x, up(y)) for x, y in pts], fill=col, width=round(w * ss))
    pz = piezas3d(th); xs = [x for _, _, x, _, _ in pz]; x0, x1 = min(xs) - 50, max(xs) + 50; S = 816.
    d.rectangle([*P(x0, S - TARIMA), *P(x1, S)], fill="#262626", outline="#0a0a0a", width=round(1.6 * ss))   # tarima
    d.line([P(x0 + 4, S - TARIMA + 4), P(x1 - 4, S - TARIMA + 4)], fill="#4a4a4a", width=round(1.4 * ss))
    (f0, f1), _, _, _ = BOMBO3D
    for prof, tipo, x, y, r in pz:
        if tipo in ("platillo", "hihat"):
            linea((x, y), (x, S)); linea((x - 12, S), (x, S - 14), (x + 12, S))
            for dy in ((0, 6) if tipo == "hihat" else (0,)): elipse(x, y + dy, r, r * .16, "#c9a24a", "#6b5320")
        elif tipo == "bombo":
            xa, xb = sorted((f0 * c, f1 * c)); d.rectangle([*P(xa, up(y) - r), *P(xb, up(y) + r)], fill="#1b1b1b")
            ex = max(1.5, r * n); cerca = f1 * c   # el parche que da al publico
            elipse(f0 * c, y, ex, r, "#1b1b1b"); elipse(cerca, y, ex, r, "#9a9a9a", "#0a0a0a", 3.); elipse(cerca, y, ex * .86, r * .86, "#cfcfcf", "#9a9a9a")
            if n > .5: elipse(cerca + ex * .3, y + r * .4, ex * .2, r * .2, "#111")   # el hoyo del parche
        else:
            alto = {"caja": 16, "tom": 34, "piso": 60}[tipo]; col = "#d8d8d8" if tipo == "caja" else "#1b1b1b"
            if tipo == "tom": linea((x, y + alto), (x, y + alto + 40))
            else: linea((x - r * .8, y + alto), (x - r * .8, S)); linea((x + r * .8, y + alto), (x + r * .8, S))
            d.rectangle([*P(x - r, up(y)), *P(x + r, up(y + alto))], fill=col, outline="#0a0a0a", width=round(1.4 * ss))
            elipse(x, y + alto, r, r * .22, col); elipse(x, y, r, r * .22, "#ececec" if tipo == "caja" else "#b9b9b9", "#555")
    return im.resize((W // 2, H // 2), Image.LANCZOS)


def objeto(nombre, im, alto):   # un dibujo hecho aquí entra en la tabla de objetos de la escena
    import stickman_escena as S
    S.OBJ[nombre] = dict(alto=alto, ancla=(.5, 1.), sprite=nombre); S.DIBUJOS[nombre] = im


def bateria3d(th):   # nombre del objeto de la bateria girada (cada 2 grados)
    import stickman_escena as S
    nom = f"bateria3d_{int(round(th / 2) * 2)}"
    if nom not in S.DIBUJOS: objeto(nom, dibuja_bateria3d(int(round(th / 2) * 2)), 816 - 520.)
    return nom


@functools.lru_cache(maxsize=None)
def dibuja_instrumento(cual, ss=4):   # guitarra, bajo y micrófono acostados (la punta a la derecha), y el amplificador de frente
    from PIL import Image, ImageDraw
    W, H = {"guitarra": (640, 210), "bajo": (760, 210), "microfono": (240, 70), "amplificador": (300, 300)}[cual]; im = Image.new("RGBA", (W * ss, H * ss)); d = ImageDraw.Draw(im); N = "#0a0a0a"
    E_ = lambda *c: [v * ss for v in c]
    def elipse(x0, y0, x1, y1, c, w=4): d.ellipse(E_(x0, y0, x1, y1), fill=c, outline=N, width=w * ss)
    def caja(x0, y0, x1, y1, c, r=6, w=4): d.rounded_rectangle(E_(x0, y0, x1, y1), r * ss, fill=c, outline=N, width=w * ss)
    if cual in ("guitarra", "bajo"):
        bajo = cual == "bajo"; c, luz = ("#8e1b1b", "#c0392b") if bajo else ("#1c1c24", "#454556"); y = 138; fin = W - 74   # el mástil a la altura del ancla (66 % del alto)
        for g, col in ((5, N), (0, c)):   # cuerpo con dos cuernos, primero el borde
            for x0, y0, x1, y1 in ((6, 66, 150, 206), (96, 78, 236, 200), (176, 56, 262, 112), (176, 164, 250, 206)): d.ellipse(E_(x0 - g, y0 - g, x1 + g, y1 + g), fill=col)
        d.ellipse(E_(22, 80, 110, 130), fill=luz)
        caja(228, y - 11, fin, y + 11, "#6b4426", 2)
        for k in range(12): x = 262 + (fin - 280) * (1 - .9 ** k) / (1 - .9 ** 12); d.line(E_(x, y - 8, x, y + 8), fill="#d8d8d8", width=2 * ss)   # trastes
        d.polygon(E_(fin - 4, y - 13, W - 8, y - 26, W - 6, y + 10, fin - 4, y + 13), fill=c, outline=N, width=4 * ss)
        for k in range(2 if bajo else 3): x = fin + 14 + 19 * k; elipse(x, y - 38, x + 13, y - 24, "#d8d8d8", 2); elipse(x, y + 10, x + 13, y + 24, "#d8d8d8", 2)   # clavijas
        for x in (134, 182): caja(x, y - 20, x + 20, y + 20, "#e8e8e8" if not bajo else "#222222", 4, 3)   # pastillas
        caja(62, y - 20, 84, y + 20, "#bdbdbd", 3, 3); elipse(96, 172, 112, 188, "#e8c15a", 2); elipse(122, 176, 138, 192, "#e8c15a", 2)
        for k in range(4 if bajo else 6): v = y - 8 + k * (16 / (3 if bajo else 5)); d.line(E_(72, v, fin + 20, v), fill="#f0f0f0", width=ss)
    elif cual == "microfono":
        d.polygon(E_(8, 24, 160, 14, 160, 56, 8, 46), fill="#1d1d1d", outline=N, width=4 * ss); caja(150, 10, 176, 60, "#9a9a9a", 4); elipse(168, 4, 234, 66, "#c9c9c9")
        for k in range(5): d.line(E_(180 + 10 * k, 12, 180 + 10 * k, 58), fill="#8a8a8a", width=2 * ss); d.line(E_(176, 16 + 9 * k, 228, 16 + 9 * k), fill="#8a8a8a", width=2 * ss)
    else:
        caja(6, 10, 294, 296, "#1a1a1a", 16, 6); caja(22, 26, 278, 72, "#c9a24a", 6); caja(22, 84, 278, 282, "#3a3a3a", 8)
        for k in range(6): elipse(38 + 38 * k, 38, 60 + 38 * k, 60, "#222222", 2)
        for x in range(34, 270, 12): d.line(E_(x, 92, x, 274), fill="#4b4b4b", width=2 * ss)
        elipse(62, 92, 238, 268, "#2a2a2a", 5); elipse(122, 152, 178, 208, "#151515", 4)
    return im.resize((W, H), Image.LANCZOS)


def orbita_xz(x, z, phi):   # punto del escenario (x, z) visto con la camara girada phi grados alrededor del centro
    a = math.radians(phi); dx, dz = x - CENTRO, (z - 1000.) * PROF
    return CENTRO + dx * math.cos(a) + dz * math.sin(a), min(1200., max(880., 1000. + (-dx * math.sin(a) + dz * math.cos(a)) / PROF))


class Orbita(DeFrente):   # el monito para la camara que orbita: _cuadro fija phi y su lugar (coloca) en cada cuadro
    phi = dx = 0.
    def coloca(self, t, z, phi):
        self.phi = phi; hx = self._m.estado(t)["hip"][0]; x2, z2 = orbita_xz(hx, z, phi); self.dx = x2 - hx; return z2
    def estado(self, t, sigue=True):
        th = min(75., max(15., 45. + self.phi))   # el baterista tambien: su bateria se dibuja girada (bateria3d)
        b = tres_cuartos(self._m, self._m.estado(t, sigue), t, th)
        return {k: (v[0] + self.dx, v[1]) if isinstance(v, tuple) and len(v) == 2 else v for k, v in b.items()}


def _gira_y_espalda(m, figs, g, per):
    giros, m.espalda = [], []
    for i, (f, j) in enumerate(zip(figs, bloques(figs))):
        if f == "giro" and j == 0: giros.append((g[i], g[i] + max(.45, per)))
        if f == "espalda" and j == 0:
            k = i
            while k + 1 < len(figs) and figs[k + 1] == "espalda": k += 1
            m.espalda.append((g[i], g[k] + per))
    if not giros: return
    orig = m.estado
    def estado(t, sigue=True):   # el estado se aplasta de lado (coseno) y se voltea a la mitad: una vuelta en 2D
        s = orig(t, sigue)
        for a, b in giros:
            if a <= t < b:
                c = math.cos(2 * math.pi * (t - a) / (b - a)); c2 = c if abs(c) > .12 else math.copysign(.12, c); hx = s["hip"][0]
                s = {k: ((hx + (v[0] - hx) * c2, v[1]) if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], (int, float)) else v) for k, v in s.items()}
                s["facing"] = s.get("facing", 1) * (1 if c >= 0 else -1); s["giro"] = c2; break
        return s
    m.estado = estado


def z_en(m, z, t):   # profundidad del monito en t (pasa al frente del escenario)
    zz = getattr(m, "z_en", None)
    return float(np.interp(t, zz[0], zz[1])) if zz and len(zz[0]) else z


def _registra():   # los dibujos de la banda y los escenarios en las tablas de los monitos
    import stickman_escena as S, stickman_base as E, stickman_figura as F
    objeto("amplificador", dibuja_instrumento("amplificador"), 150.); objeto("bateria_lado", dibuja_bateria(), 816. - KIT_Y0); objeto("bateria_frente", dibuja_bateria3d(90), 816 - 520.)
    for f, (s, h) in FONDOS.items(): S.SUELOS.setdefault(f, s); S.HORIZONTE.setdefault(f, h)
    if not getattr(F._cuerpo, "banda", False): F._cuerpo = _con_baquetas(F._cuerpo)   # solo dibuja algo mas con est["baquetas"]
    return S, E


def _pega(im, spr, centro, ang, esc, espejo, ancla, sx=1.):   # sprite RGBA rotado ang grados, con su punto ancla (fraccion) en centro (px); sx: aplastado (giro)
    from PIL import Image
    if espejo: spr = spr.transpose(Image.FLIP_LEFT_RIGHT); ancla = (1 - ancla[0], ancla[1])
    w, h = spr.size; s = spr.resize((max(1, round(w * esc * sx)), max(1, round(h * esc))), Image.BILINEAR)
    ax, ay = ancla[0] * s.width - s.width / 2, ancla[1] * s.height - s.height / 2   # ancla relativa al centro, antes de rotar
    r = s.rotate(ang, expand=True, resample=Image.BICUBIC); a = math.radians(ang)
    rx, ry = ax * math.cos(a) + ay * math.sin(a), -ax * math.sin(a) + ay * math.cos(a)
    im.paste(r, (round(centro[0] - r.width / 2 - rx), round(centro[1] - r.height / 2 - ry)), r)


def instrumentos(im, esc, actores, t, camc, sprites):   # guitarra y bajo en el cuerpo (cuello hacia la mano lejana), microfono en la mano del vocalista
    from stickman_escena import K
    for m, z, _ in actores:
        s = m.estado(t); e = esc.esc(z); f = 1 if s["hip"][0] <= s["farhand"][0] or m.sentido == 1 else -1
        if s.get("vista") == "frente": _instrumento_frente(im, esc, m, s, z, e, t, camc, sprites); continue
        if m.nombre in ("Guitarra", "Bajo"):
            c = s.get("giro", 1.); atras = any(a <= t < b for a, b in getattr(m, "espalda", ()))   # giro: aplastado; espalda: la guitarra detras del cuerpo
            sh = s["shoulder"]; cuerpo = (sh[0] + (-24 if atras else 22) * m.sentido * c, sh[1] + (66 if atras else 70)); cuello = s["farhand"]   # el mastil apunta a la mano del mastil
            d = 1 if cuello[0] >= cuerpo[0] else -1   # hacia donde va el mastil
            ang = min(55., math.degrees(math.atan2(-(cuello[1] - cuerpo[1]), abs(cuello[0] - cuerpo[0]))))   # inclinacion (mas de 55 grados: el brazo se le encimaba)
            spr, eje = sprites["guitarra" if m.nombre == "Guitarra" else "bajo"]
            esc_px = LARGO["guitarra" if m.nombre == "Guitarra" else "bajo"] * K * e / math.hypot(*spr.size)
            _pega(im, spr, esc.pant(*cuerpo, z, camc), (ang - eje) * d, esc_px, d == -1, ANCLA, max(.15, abs(c)))
            if atras: capa, esq = esc.actor(s, z, camc, None, m, t); im.paste(capa, esq, capa)   # el monito entero delante de la guitarra
            else: _brazo_encima(im, esc, m, s, z, camc, t)
            if not atras: _mano_encima(im, esc, m, s, z, camc, t)   # y los dedos de la mano del mastil sobre el mastil (antes quedaba escondida detras)
        elif m.nombre == "Voz":
            import stickman_figura as F
            spr, _ = sprites["microfono"]; mano = s["hand"]; boca = F._loc(s, 44, -16)   # frente a la boca, no encima de la cara
            ang = math.degrees(math.atan2(-(boca[1] - mano[1]), boca[0] - mano[0]))   # la bola apunta a la boca
            _pega(im, spr, esc.pant(*mano, z, camc), ang, LARGO["microfono"] * K * e / spr.width, False, (.38, .5))


def _instrumento_frente(im, esc, m, s, z, e, t, camc, sprites):   # de frente: la guitarra cruzada (mastil a la derecha de la pantalla) y los dos brazos encima; microfono vertical a la boca
    from stickman_escena import K
    if m.nombre in ("Guitarra", "Bajo"):
        atras = any(a <= t < b for a, b in getattr(m, "espalda", ())); cuello = s["hand_l"]; d = 1 if cuello[0] >= s["hand_r"][0] else -1   # d: hacia donde va el mastil
        cuerpo = (s["hand_r"][0], s["shoulder_r"][1] + 3 + CUERPO_F)   # bajo la mano que rasguea (a su altura media): la mano del mastil cae sobre el mastil
        ang = max(-10., min(55., math.degrees(math.atan2(-(cuello[1] - cuerpo[1]), abs(cuello[0] - cuerpo[0])))))
        k = "guitarra" if m.nombre == "Guitarra" else "bajo"; spr, eje = sprites[k]; tam = LARGO[k] * K * e / math.hypot(*spr.size)
        if atras:   # a la espalda: solo asoma el mastil detras del cuerpo
            _pega(im, spr, esc.pant(*cuerpo, z, camc), (70 - eje) * d, tam, d == -1, ANCLA); capa, esq = esc.actor(s, z, camc, None, m, t)
        else:
            _pega(im, spr, esc.pant(*cuerpo, z, camc), (ang - eje) * d, tam, d == -1, ANCLA); capa, esq = esc.actor(dict(s, solo_brazos=True), z, camc, None, m, t)
        im.paste(capa, esq, capa)
        if not atras: _mano_encima(im, esc, m, s, z, camc, t)   # el brazo del mastil detras del mastil; solo sus dedos encima, sujetandolo
    elif m.nombre == "Voz":
        spr, _ = sprites["microfono"]; mano = s["hand_r"]; boca = (s["head"][0] + 14 * s.get("giro_cara", 0.), s["head"][1] + 15)
        _pega(im, spr, esc.pant(*mano, z, camc), math.degrees(math.atan2(-(boca[1] - mano[1]), boca[0] - mano[0])), LARGO["microfono"] * K * e / spr.width, False, (.38, .5))


def _mano_encima(im, esc, m, s, z, camc, t):   # solo la mano lejana (la del mastil), encima del instrumento
    import stickman_figura as F
    def mano(p, s, est, cara, t): hx, hy = s["farhand"]; p.ellipse((hx - 7, hy - 6.5, hx + 7, hy + 6.5), F._oscurece(est["piel"], .9))
    orig = F._cuerpo; F._cuerpo = mano
    try: capa, esq = esc.actor(s, z, camc, None, m, t)
    finally: F._cuerpo = orig
    im.paste(capa, esq, capa)


def _brazo_encima(im, esc, m, s, z, camc, t):   # vuelve a dibujar solo el brazo cercano (el de la mano que rasguea) sobre el instrumento
    import stickman_figura as F
    from poses import limb, point
    def solo_brazo(p, s, est, cara, t):   # el brazo cercano de stickman_figura._cuerpo, sin el resto del cuerpo
        sh, el, ha = s["shoulder"], s["elbow"], s["hand"]; limb(p, [sh, el, ha], [7.45, 7.45, 6.6], est["piel"]); cam = est.get("camisa")
        if cam and est.get("manga") == "corta": limb(p, [sh, point(sh, el, .72)], [10, 9.6], cam)
        elif cam and est.get("manga") == "larga": limb(p, [sh, el, point(el, ha, .82)], [10, 9.4, 8.6], cam)
    orig = F._cuerpo; F._cuerpo = solo_brazo
    try: capa, esq = esc.actor(s, z, camc, None, m, t)
    finally: F._cuerpo = orig
    im.paste(capa, esq, capa)


def baquetas(s, angulos=None, t=0.):   # [(mango, punta)] de las dos baquetas; angulos: {mano: (tiempos, grados hacia abajo)} de tocar_bateria
    d = s.get("facing", 1); out = []
    for mano, ang in (("farhand", 20), ("hand", 32)):
        if angulos: ang = float(np.interp(t, *angulos[mano]))
        hx, hy = s[mano]; c, sn = math.cos(math.radians(ang)) * d, math.sin(math.radians(ang)); out.append(((hx - 8 * c, hy - 8 * sn), (hx + LB * c, hy + LB * sn)))
    return out


def baquetas_frente(s):   # de frente: angulo en pantalla de cada baqueta (s["baq"], de frente())
    out = []
    for mano in ("farhand", "hand"):
        ang = (s.get("baq") or {}).get(mano, 30. if mano == "hand" else 150.); hx, hy = s[mano]; c, sn = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        out.append(((hx - 8 * c, hy - 8 * sn), (hx + LB * c, hy + LB * sn)))
    return out


def _con_baquetas(orig):   # stickman_figura._cuerpo + las baquetas si el vestuario las lleva: van en la capa del baterista, asi la bateria (delante) las tapa
    def f(p, s, est, cara, t):
        orig(p, s, est, cara, t)
        if est and est.get("baquetas"):
            from poses import limb
            b0 = est["baquetas"]; angs = b0 if isinstance(b0, dict) else None
            par = [(s[f"baq_{k}_0"], s[f"baq_{k}_1"]) for k in ("farhand", "hand")] if "baq_hand_1" in s else baquetas_frente(s) if s.get("vista") == "frente" else baquetas(s, angs, t)
            for a, b in par: limb(p, [a, b], [3.4, 3.0], "#3c2819"); limb(p, [a, b], [2.4, 2.0], "#e8c896")
    f.banda = True; return f


def _sprites(): return {k: (dibuja_instrumento(k), 0.) for k in ("guitarra", "bajo", "microfono")}   # dibujo e inclinación de su eje


def cantos(voz_env, fps=100, umbral=.12, junta=.5, minimo=.4):
    v = np.asarray(voz_env if voz_env is not None else [], float) > umbral; out = []
    if not len(v): return out
    d = np.diff(np.r_[0, v.astype(int), 0]); ini, fin = np.nonzero(d == 1)[0] / fps, np.nonzero(d == -1)[0] / fps
    for a, b in zip(ini, fin):
        if out and a - out[-1][1] < junta: out[-1] = (out[-1][0], b)
        else: out.append((a, b))
    return [(a, b) for a, b in out if b - a >= minimo]


def entradas(segs, pausa=1.5, primera_min=1.):   # inicios de canto tras una pausa; la primera, la primera frase de verdad (>= 1 s: no un ruido de la separacion)
    out = []; fin = -99.
    for a, b in segs:
        if (out or b - a >= primera_min) and a - fin >= pausa: out.append(a)
        if out: fin = b
    return out


FOCO_GOLPES = 8   # la primera vez que canta: 2 compases en el vocalista (de frente, acercandose); despues los planos varian


_PLANOS = {}
def _planos(p, golpes, semilla, foco=None):
    clave = (round(p["a"], 3), semilla, foco)
    if clave not in _PLANOS:
        rng = np.random.default_rng(int(semilla) * 7919 + int(p["a"] * 100)); g = [x for x in golpes if p["a"] <= x < p["b"]]
        pool = {"intro": ["abierta", "abierta", "bateria", "guitarra"], "coro": ["abierta", "voz", "voz", "guitarra", "bajo", "bateria"],
                "instrumental": ["guitarra", "guitarra", "abierta", "bateria", "bajo"], "final": ["abierta", "voz", "abierta"]}.get(p["tipo"], ["voz", "voz", "guitarra", "abierta", "bateria", "bajo"])
        largos = (4, 4, 6, 8, 2) if p["tipo"] in ("coro", "instrumental") else (6, 8, 8, 12, 16)
        out, k, ult = [], 0, None
        while not out or k < len(g):
            quien = str(rng.choice([q for q in pool if q != ult] or pool)); ult = quien
            giro = float(rng.choice((-5., 5.))) if quien != "abierta" and rng.random() < .3 else 0.   # camara ladeada
            espejo = quien == "abierta" and rng.random() < .35   # contraplano: el escenario visto del otro lado
            fuerte = p["tipo"] in ("coro", "instrumental"); r = rng.random(); largo = int(rng.choice(largos)); mov = str(rng.choice(("quieta", "acerca", "aleja", "barrido")))
            vista = "orbita" if r < (.3 if fuerte else .15) else "frente" if r < (.65 if fuerte else .5) else "lado"
            if vista == "orbita": giro, espejo, largo, mov = 0., False, max(largo, 6), "quieta"   # la orbita ya mueve: sin ladear ni espejo, y dura lo que tarda en girar
            out.append((g[k] if out else p["a"], quien, mov, giro, espejo, vista, float(rng.choice((-1., 1.))))); k += largo
        if foco and p["a"] <= foco[0] < p["b"]:   # la entrada del vocalista: su toma corta los planos que caigan dentro y luego sigue el que tocaba
            ta, tb = foco[0], min(foco[1], p["b"]); sigue = max([x for x in out if x[0] <= tb + 1e-6], key=lambda x: x[0])
            out = [x for x in out if not (ta - 1e-6 <= x[0] < tb)] + [(ta, "voz", "acerca", 0., False, "frente", 1.)]
            if tb < p["b"] - 1e-6: out.append((tb, *sigue[1:]))
            out.sort(key=lambda x: x[0])
        _PLANOS[clave] = out
    return _PLANOS[clave]


def incluye_voz(ent, T, dura=2.5, rampa=.4):   # 0..1: que tanto debe salir el vocalista (entra a cantar: sube antes y baja despues)
    return max([min(1., max(0., min((T - (e - .2 - rampa)) / rampa, (e + dura + rampa - T) / rampa))) for e in ent] or [0.])


def _con_voz(caja, bb, W=1280, H=720, m=30., AR=None):   # la caja mas chica (proporcion AR, la del video) que contiene caja y bb, dentro del escenario W x H
    AR = AR or W / H; l, tp, cw, ch = caja; x0, y0 = min(l, bb[0] - m), min(tp, bb[1] - m); x1, y1 = max(l + cw, bb[2] + m), max(tp + ch, bb[3] + m)
    cw2 = min(W, H * AR, max(x1 - x0, (y1 - y0) * AR)); ch2 = cw2 / AR; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return min(max(0., cx - cw2 / 2), W - cw2), min(max(0., cy - ch2 / 2), H - ch2), cw2, ch2


def camara(p, t, golpes, ests, esc, actores, camc, semilla, foco=None, ent=(), AR=16 / 9):   # caja (l, arriba, ancho, alto) de la toma: planos de _planos que se mueven (acerca, aleja, barrido)
    W, H = 1280, 720; vert = AR < 1
    pl = _planos(p, golpes, semilla, foco); T = p["a"] + t; k = max([i for i, x in enumerate(pl) if x[0] <= T + 1e-6] or [0])
    t0, quien, mov = pl[k][:3]; t1 = pl[k + 1][0] if k + 1 < len(pl) else p["b"]; u = min(1., max(0., (T - t0) / max(.1, t1 - t0)))
    if quien == "abierta":
        if vert: return (0., 0., float(W), float(H), k)
        cx, cy, ch = W / 2, H / 2, H
    else:
        i = {"bateria": 0, "guitarra": 1, "bajo": 2, "voz": 3}[quien]; m, z, _ = actores[i]; s = ests[i]
        cx, cy = esc.pant_v(s["head"][0], (s["head"][1] + s["hip"][1]) / 2 + 10, z, camc); ch = H / ((1.6 if quien == "voz" else 1.35) if vert else (2.3 if quien == "voz" else 1.9))
    ch *= {"acerca": 1 - .14 * u, "aleja": .86 + .14 * u, "quieta": 1 - .03 * u}.get(mov, .9)
    cw = ch * AR
    if mov == "barrido": cx += (2 * u - 1) * cw * .1
    caja = min(max(0., cx - cw / 2), W - cw), min(max(0., cy - ch / 2), H - ch), cw, ch
    w = incluye_voz(ent, T) if quien not in ("abierta", "voz") else 0.
    if w > 0:   # entra a cantar y el foco es otro: la camara se abre lo justo para que tambien salga el vocalista
        sv, zv = ests[3], actores[3][1]; (hx, hy), (px_, py_) = esc.pant_v(*sv["head"], zv, camc), esc.pant_v(*sv["hip"], zv, camc); r = 48 * esc.esc(zv) * esc.alejar
        bb = (min(hx, px_) - r, hy - r * 1.2, max(hx, px_) + r, py_ + r * .4)
        if vert and max(caja[0] + caja[2], bb[2] + 30) - min(caja[0], bb[0] - 30) > H * AR:   # en vertical no caben los dos: la abierta mientras entra a cantar
            return (0., 0., float(W), float(H), k) if w > .5 else (*caja, k)
        caja = tuple(a * (1 - w) + b * w for a, b in zip(caja, _con_voz(caja, bb, AR=AR)))
    return (*caja, k)


PROCESOS = min(8, os.cpu_count() or 1)   # ~70 ms por cuadro en un nucleo: 3 min de cancion = 7 min; con 8, ~1 min
_R = {}
def _cuadro(k):
    import cv2
    cv2.setNumThreads(1)   # en el proceso hijo: el pool de hilos de OpenCV heredado del trabajador no sirve tras el fork
    R = _R; W, H, FPS, g = R["W"], R["H"], R["FPS"], R["golpes"]; t = k / FPS; dur = R["dur"]; escenas = R["escenas"]
    q = max([i for i, (p, _, _) in enumerate(escenas) if p["a"] <= t] or [0]); p, escs, acts = escenas[q]; tl = max(0., t - p["a"])
    pl = _planos(p, g, R["semilla"], R.get("foco")); vista = pl[max([i for i, x in enumerate(pl) if x[0] <= t + 1e-6] or [0])][5]; esc, act = escs[vista], acts[vista]
    act = [(m, z_en(m, z, tl), ti) for m, z, ti in act]   # pasar al frente del escenario: z cambia con el tiempo
    foco = CENTRO
    if vista == "orbita":   # la camara gira 40 grados alrededor de la banda en la toma (suave al empezar y al terminar)
        kp = max([i for i, x in enumerate(pl) if x[0] <= t + 1e-6] or [0]); t1 = pl[kp + 1][0] if kp + 1 < len(pl) else p["b"]
        u = min(1., max(0., (t - pl[kp][0]) / max(.1, t1 - pl[kp][0]))); phi = pl[kp][6] * (40 * u * u * (3 - 2 * u) - 20)
        act = [(m, m.coloca(tl, z, phi), ti) for m, z, ti in act]; esc.fijos = [(bateria3d(45. + phi) if n == "bateria_frente" else n, *orbita_xz(x, z, phi)) for n, x, z in esc.fijos0]; foco = CENTRO + 4 * phi   # el fondo se corre (paralaje)
    esc.actores = act
    _, ests = esc.orden(tl); camc = esc.camara(tl, foco, ests); im = esc.cuadro(tl, foco)
    instrumentos(im, esc, act, tl, camc, R["spr"])
    OW, OH = R.get("OW", W), R.get("OH", H)
    l, tp, cw, ch, k = camara(p, tl, g, ests, esc, act, camc, R["semilla"], R.get("foco"), R.get("entradas", ()), OW / OH)
    carta = cw / ch > OW / OH * 1.05; VW, VH = (W, H) if carta else (OW, OH)   # carta: la abierta en vertical (escenario entero en medio)
    ac = R["acentos"]; prev = ac[ac <= t + 1e-3]; pul = .05 * np.exp(-(t - prev[-1]) / .15) if len(prev) else 0.   # golpe de zoom solo en los acentos (VM.acentos)
    s = VW / cw * (1 + pul); M = np.float32([[s, 0, VW / 2 - s * (l + cw / 2)], [0, s, VH / 2 - s * (tp + ch / 2)]])
    giro, espejo = pl[k][3:5]
    if giro: M = (np.vstack([cv2.getRotationMatrix2D((VW / 2, VH / 2), giro, 1 + abs(giro) * .02), [0, 0, 1]]) @ np.vstack([M, [0, 0, 1]]))[:2].astype(np.float32)   # ladeada (con zoom para no ver bordes)
    if espejo: M = (np.float32([[-1, 0, VW], [0, 1, 0], [0, 0, 1]]) @ np.vstack([M, [0, 0, 1]]))[:2].astype(np.float32)
    f = cv2.warpAffine(np.asarray(im), M, (VW, VH), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT).astype(np.float32)
    if carta: f = _carta(f, OW, OH)
    if p["tipo"] in ("coro", "instrumental"):
        gp = g[(g >= p["a"]) & (g <= t + 1e-3)]
        if q % 2 and len(gp): c = LUCES[(len(gp) // 4) % len(LUCES)]; a = .18 * np.exp(-(t - gp[(len(gp) - 1) // 4 * 4]) / .35)
        else: x = (tl / 4) % len(LUCES); c = np.float32(LUCES[int(x)]) * (1 - x % 1) + np.float32(LUCES[(int(x) + 1) % len(LUCES)]) * (x % 1); a = .1
        f = f * (1 - a) + np.float32(c) * a
    if tl < .3 and q: f = f + (255 - f) * (1 - tl / .3) * .6 if p["tipo"] == "coro" else f * (tl / .3)   # destello al entrar al coro; de negro a lo demas
    if t < .5: f *= t / .5
    if dur - t < 1.: f *= max(0., dur - t)
    return np.clip(f, 0, 255).astype(np.uint8).tobytes()
def _carta(f, OW, OH):
    import cv2
    h, w = f.shape[:2]; k = OH / h; bw = round(w * k)
    fondo = cv2.resize(cv2.GaussianBlur(cv2.resize(f, (w // 8, h // 8), interpolation=cv2.INTER_AREA), (0, 0), 2.5), (bw, OH))[:, (bw - OW) // 2:(bw - OW) // 2 + OW] * .55
    fh = round(h * OW / w); y = (OH - fh) // 2; fondo[y:y + fh] = cv2.resize(f, (OW, fh), interpolation=cv2.INTER_AREA); return fondo
LUCES = ((255, 40, 80), (40, 120, 255), (255, 200, 40), (180, 60, 255))
CENTRO = 1190.   # x del mundo al centro de la camara (la banda va de 720 a 1660)


def render(audio, pts, golpes, energia, voz_env, ass_txt, sal, estilo, semilla=0, pistas=None, fondos=None, lineas=None, formato="horizontal"):   # lineas: el karaoke alineado [(inicio, fin, palabras)]; fondos: [nombre por parte]
    S, E = _registra(); gen = genero(estilo); spr = _sprites(); W, H, FPS = 1280, 720, VM.FPS; OW, OH = VM.TAM.get(formato, (W, H)); dur = pts[-1]["b"]
    g = np.asarray(golpes, float); kv = 0; escenas = []
    for q, p in enumerate(pts):   # una escena (fondo + banda) por parte
        if p["a"] >= dur: break
        act, fij = banda(p, golpes, energia, voz_env, gen, semilla + q, pistas, voz_de(estilo))
        fondo = fondos[q] if fondos else lugar(p, kv, gen); kv += p["tipo"] == "seccion"
        act_f = [(DeFrente(m), z, ti) for m, z, ti in act]; fij_f = [("bateria_frente", BATERO, 1110.) if n == "bateria_lado" else (n, x, z) for n, x, z in fij]
        act_o = [(Orbita(m), z, ti) for m, z, ti in act]; esc_o = S.Escena(fondo, act_o, fijos=fij_f); esc_o.fijos0 = list(fij_f)
        escenas.append((p, {"lado": S.Escena(fondo, act, fijos=fij), "frente": S.Escena(fondo, act_f, fijos=fij_f), "orbita": esc_o}, {"lado": act, "frente": act_f, "orbita": act_o}))
    global _R
    ent = entradas([(float(a), float(b)) for a, b, *_ in lineas] if lineas else cantos(voz_env)); per = float(np.median(np.diff(golpes))) if len(golpes) > 2 else .5
    foco = (max(0., ent[0] - .2), ent[0] - .2 + FOCO_GOLPES * per) if ent else None   # corta a la voz justo antes de la primera nota
    _R = dict(foco=foco, entradas=ent[1:], escenas=escenas, golpes=g, acentos=np.asarray(VM.acentos(pts, golpes, energia), float), spr=spr, semilla=semilla, dur=dur, W=W, H=H, OW=OW, OH=OH, FPS=FPS)
    for fo in {e["lado"].fondo for _, e, _ in escenas}: E.fondo(fo)   # se cargan (o se dibujan) antes de repartir el trabajo
    def cuadros():
        import multiprocessing as mp
        with mp.get_context("fork").Pool(PROCESOS) as pool: yield from pool.imap(_cuadro, range(int(dur * FPS)), chunksize=FPS)   # los procesos heredan las escenas ya armadas (solo PIL, numpy y OpenCV)
    return VM.escribe(cuadros, audio, ass_txt, sal, OW, OH, dur)


def envolvente_voz(voz16k):
    from stickman_acciones import envolvente
    return envolvente(np.asarray(voz16k, np.float32), 16000)


def usa(audio, letra, estilo, sal, credito=None, palabras=None, voz=None, jaula=None, semilla=None, formato="horizontal"):
    import audio as au, orquesta, stickman_base as E
    E.LLAMA = VM._llama; dur = len(au.lee(audio, 8000)) / 8000; secs = VM.secciones(letra); lineas = [l for _, ls in secs for l in ls]; pistas = fondos = None
    separa = "separa_musica" in orquesta.registro()
    if voz is None: voz = VM._llama("separa_musica", audios=[audio], fuente="vocals")[0] if lineas else np.zeros(int(dur * 16000), np.float32)
    if palabras is None and lineas: palabras = VM.oye(voz, letra)
    al = [x for x in (VM.alinea(lineas, palabras, [k for k, (_, ls) in enumerate(secs) for _ in ls]) if lineas else []) if x[0] < dur - .5]
    pts = VM.partes(secs, al, dur, estilo[:300]); bpm, golpes, energia = VM.ritmo(audio)
    if separa:   # cada golpe y rasgueo en su ataque real; si falla, la banda toca en los golpes
        try: pistas = pistas_de(*[VM._llama("separa_musica", audios=[audio], fuente=f)[0] for f in ("drums", "bass", "other")])
        except Exception as e: print(f"banda_monitos: sin pistas ({type(e).__name__}: {e})", file=sys.stderr, flush=True)
    with tempfile.TemporaryDirectory(prefix="velanovus-banda-") as d:
        if lineas:
            try: fondos = escenarios(pts, secs, estilo, semilla, d, jaula)   # escenarios según la letra
            except Exception as e: print(f"banda_monitos: escenarios fijos ({type(e).__name__}: {e})", file=sys.stderr, flush=True)
        try: render(audio, pts, golpes, energia, envolvente_voz(voz), VM.ass(al, credito, dur, *VM.TAM.get(formato, VM.TAM["horizontal"])), sal, estilo, int(semilla or 0), pistas, fondos, al, formato)
        finally: E.fondo.cache_clear(); [E._lisos.pop(f"fondo_{f}", None) for f in fondos or []]
    meta = {"modo": "banda", "idioma": "en" if __import__("llm").idioma_texto(letra or estilo) == "en" else "es", "lineas": al, "partes": [{k: v for k, v in p.items() if k != "prompts"} for p in pts], "bpm": bpm, "genero": genero(estilo), **({"_credito": credito} if credito else {})}
    with open(sal[:-4] + ".json", "w", encoding="utf-8") as f: json.dump(meta, f, ensure_ascii=False, indent=1)
    try: import kit_redes as KR; KR.miniatura_banda(sal, meta, sal[:-4] + "_miniatura.png", "9x16" if formato == "vertical" else "16x9")
    except Exception as e: print(f"banda_monitos: sin miniatura ({type(e).__name__}: {e})", file=sys.stderr, flush=True)
    return sal


if __name__ == "__main__":   # con una canción y escenarios de mentira: la banda toca, gira y canta en los dos formatos
    import subprocess, soundfile as sf, orquesta
    from PIL import Image
    letra = "[Verse 1]\nmi perro corre feliz\nbajo la luna redonda\n[Chorus]\ncorre perro valiente"; oidas = [("perro", 2.2, 2.6), ("corre", 2.6, 3.0), ("feliz", 3.0, 3.5), ("bajo", 4.0, 4.3), ("luna", 4.6, 5.0), ("redonda", 5.0, 5.6), ("corre", 8.0, 8.4), ("perro", 8.4, 8.8), ("valiente", 8.8, 9.5)]
    sr = 16000; t = np.arange(sr * 12) / sr; bombo = (np.sin(2 * np.pi * 60 * t) * np.exp(-18 * (t % .5))).astype(np.float32) * .5; voz = np.where(np.isin(t.astype(int), (2, 3, 4, 5, 8, 9)), .3 * np.sin(2 * np.pi * 220 * t), 0).astype(np.float32)
    ts, _ = ataques(bombo); assert 20 <= len(ts) <= 26 and set(clase_bateria(bombo, ts, np.ones(len(ts)))) == {"bombo"}, len(ts)
    assert genero("death metal") == "metal" and voz_de("female voice") == "mujer" and [round(a) for a, _ in cantos(envolvente_voz(voz))] == [2, 8]
    def falso(n, **k):
        if n == "separa_musica": return [{"vocals": voz, "drums": bombo}.get(k["fuente"], bombo * 0)]
        if n != "genera_imagen": raise KeyError(n)
        out = []
        for i, _ in enumerate(k["descripciones"]): out.append(f"{k['guarda']}/{i}.png"); Image.fromarray(np.full((512, 1536, 3), (60, 40 + 30 * i, 110), np.uint8)).save(out[-1])
        return out
    VM._llama = falso; VM.visuales = lambda s, e, vacio=False: ["a park"] * len(s); orquesta.registro = lambda: {"separa_musica": {}}
    with tempfile.TemporaryDirectory() as d:
        sf.write(f"{d}/a.wav", bombo + voz, sr)
        for fmt, tam in (("horizontal", "1280,720"), ("vertical", "720,1280")):
            usa(f"{d}/a.wav", letra, "energetic rock, female voice", f"{d}/v.mp4", "Música: ACE Music (acemusic.ai)", palabras=oidas, jaula=d, semilla=3, formato=fmt)
            v = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height:format=duration", "-of", "csv=p=0", f"{d}/v.mp4"], capture_output=True, text=True).stdout; assert tam in v and "aac" in v and 11.5 < float(v.split()[-1]) < 12.5, v
            if "--guarda" in sys.argv: import shutil; shutil.copy(f"{d}/v.mp4", f"{sys.argv[-1]}-{fmt}.mp4"); shutil.copy(f"{d}/v_miniatura.png", f"{sys.argv[-1]}-{fmt}.png")
    print("ok banda_monitos")
