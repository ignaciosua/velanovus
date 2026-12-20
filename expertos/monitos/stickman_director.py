import numpy as np

DOS = {"abraza", "da", "lanza", "choca", "da_mano", "de_la_mano", "persigue", "empuja", "carga_a"}   # verbos entre dos: plano de dos
REACCION = {"asiente", "niega", "rie", "sorpresa", "enojo", "triste", "siente", "celebra", "aplaude", "mira", "piensa", "abraza", "choca", "da_mano", "dice"}
ENTERAS = {"dice", "lanza", "clavado", "salta", "choca", "atrapa", "cae", "maroma", "aterriza"}   # lo que se ve entero (el momento clave va en medio)
ANDA = {"camina", "corre", "maneja", "sube", "baja", "nada", "vuela", "despega", "entra", "sale", "gatea", "trepa", "escalera", "aborda"}


def duracion(e):
    """lo mismo que dura la escena en el video (stickman_guion.video)"""
    fin = max([m.t for m in e["monitos"]] + [0.]) + .6
    voz = max([b for _, b, *_ in e["dialogos"]] + [e["t_narr"] + .7 if e.get("narracion") else 0.])
    hecho = max([b for a, b, _, v, _ in e.get("acts", []) if v not in REACCION] + [0.])
    return max(voz, min(fin, max(voz + 1.5, hecho + .6)))


def ritmo(escenas):
    """{s: duracion, voz: s con alguien hablando, quieto: s sin voz y sin nadie haciendo algo, sin_voz: parte del video en silencios de voz
    de mas de 1.5 s, lineas, lineas_min, palabras_min}"""
    T = voz = quieto = Tv = sin_voz = 0.; lineas = palabras = 0
    for e in escenas:
        d = duracion(e); n = int(d * 10) + 1; habla = np.zeros(n, bool); hace = np.zeros(n, bool)
        if e.get("narracion"): habla[:int(e["t_narr"] * 10)] = True; palabras += len(e["narracion"].split())
        for a, b, _, tx, _ in e["dialogos"]: habla[int(a * 10):int(b * 10) + 1] = True; lineas += 1; palabras += len(tx.split())
        for a, b, _, v, _ in e.get("acts", []):
            if v not in ("espera",) and b - a > .05: hace[int(a * 10):int(b * 10) + 1] = True
        T += d; voz += habla.sum() / 10; quieto += (~habla & ~hace).sum() / 10
        v = np.delete(habla, [k for a, b in elipsis(e, d) for k in range(int(a * 10), min(n, int(b * 10)))]); Tv += len(v) / 10; k = 0
        for x in list(v) + [True]:   # aire sin voz: tramos de mas de 1.5 s ya en el video (sin lo que corta la elipsis)
            if x: sin_voz += k / 10 if k > 15 else 0; k = 0
            else: k += 1
    return dict(s=round(T, 1), voz=round(voz / max(T, 1e-6), 2), quieto=round(quieto / max(T, 1e-6), 2), sin_voz=round(sin_voz / max(Tv, 1e-6), 2), lineas=lineas,
                lineas_min=round(lineas / max(T, 1e-6) * 60, 1), palabras_min=round(palabras / max(T, 1e-6) * 60))


# ---------- camara: lista de tomas y su encuadre ----------
MIN_TOMA, ABRE = 1.6, 1.6   # ninguna toma dura menos (salvo la ultima); la escena abre con toma abierta (establece el lugar)
ALTO = {"medio": .95, "dos": 1.3, "accion": 1.45}   # alto del cuadro / estatura en pantalla: medio corta a la altura de las rodillas


def tomas(e, T=None, cortes=(), cerca=700, minimo=None):
    """[(t0, t1, tipo, (nombres...))] que cubren la escena: «abierta» (el grupo), «medio» (quien habla), «dos» (entre dos), «accion»
    (lo que hace uno). Prioridad: dialogo > entre dos > accion de uno > abierta; cortes secos; tomas de al menos MIN_TOMA s.
    cerca: distancia maxima para un plano de dos con quien escucha (en vertical, 320: no caben mas separados)"""
    MIN_TOMA = minimo or globals()["MIN_TOMA"]
    T = T or duracion(e); n = int(T * 10) + 1; quiere = [("abierta", ())] * n; prio = [0] * n
    varios = len(e["monitos"]) > 1

    def pon(a, b, p, toma):
        for k in range(max(0, int(a * 10)), min(n, int(b * 10) + 1)):
            if p >= prio[k]: quiere[k], prio[k] = toma, p
    for a, b, q, v, otro in e.get("acts", []):
        if b - a < .6: continue
        if v in DOS and otro: pon(a, b, 2, ("dos", tuple(sorted((q, otro)))))
        elif v not in ANDA and v != "dice" and varios: pon(a, b, 1, ("accion", (q,)))
    ms = {m.nombre: m for m in e["monitos"]}
    for k, (a, b, q, *_) in enumerate(e["dialogos"]):   # cada tercera linea, plano de dos con quien escucha (variedad, como en una conversacion filmada)
        otros = sorted((abs(m.estado(a)["hip"][0] - ms[q].estado(a)["hip"][0]), n) for n, m in ms.items() if n != q and m.postura != "ido") if q in ms else []
        toma = ("dos", tuple(sorted((q, otros[0][1])))) if k % 3 == 2 and otros and otros[0][0] < cerca else ("medio", (q,))
        pon(a - .15, b + .3, 3, toma)
    for k in range(min(n, int(ABRE * 10))): quiere[k] = ("abierta", ())
    out = []
    for k in range(n):
        if out and tuple(out[-1][2:]) == quiere[k]: out[-1][1] = (k + 1) / 10
        else: out.append([k / 10, (k + 1) / 10, *quiere[k]])
    limpio = []   # una toma demasiado corta se une a la anterior (o a la siguiente si es la primera)
    for x in out:
        if limpio and x[1] - x[0] < MIN_TOMA and x[2] in ("medio", "dos") and limpio[-1][1] - limpio[-1][0] >= 2 * MIN_TOMA - (x[1] - x[0]):
            limpio[-1][1] = x[0] = x[1] - MIN_TOMA; limpio.append(list(x))   # le quita tiempo a la toma larga de antes (unida a ella se veia al otro mientras hablaba)
        elif limpio and x[1] - x[0] < MIN_TOMA: limpio[-1][1] = x[1]
        elif limpio and limpio[-1][1] - limpio[-1][0] < MIN_TOMA and len(limpio) > 1: limpio[-1][1] = x[1]
        else: limpio.append(list(x))
    for a, b in zip(limpio, limpio[1:]):
        if a[2:] == b[2:]: b[0] = a[0]; a[1] = a[0]
    limpio = [x for x in limpio if x[1] > x[0]]
    for a, b in cortes:   # la elipsis siempre es corte: la toma que la cruza se parte y despues se ve llegar a quien caminaba
        q = next((q for c, d, q, v, _ in e.get("acts", []) if c <= a < d and v in ANDA), None) or next((q for c, d, q in caminatas(e) if c <= a < d), None)
        for j, x in enumerate(limpio):
            if x[0] < a and x[1] > b:
                limpio[j:j + 1] = [[x[0], a, *x[2:]], [b, x[1], *(("accion", (q,)) if x[2] == "abierta" and q else ("abierta", ()))]]; break
    limpio[-1][1] = T
    return [tuple(x) for x in limpio]


def caja(esc, ests, camc, toma, u, nombres, ar=None, sal=None):
    """(izq, arriba, ancho, alto) del recorte del cuadro W x H para la toma; u = avance 0..1 dentro de la toma (acercamiento lento).
    ar: ancho/alto del recorte (None = el del cuadro; 9/16 en vertical: el recorte mas alto que cabe, centrado en quien sale);
    sal: alto en pixeles del video (el acercamiento se limita para no ampliar mas de 2.4x)"""
    from stickman_escena import W, H
    ar = ar or W / H; Hm = min(H, W / ar)   # el recorte mas grande con esa proporcion
    tipo, quienes = toma[2], toma[3]
    idx = [nombres.index(q) for q in quienes if q in nombres]
    if tipo == "abierta" or not idx:
        z = 1. + .05 * u; ch = Hm / z; cw = ch * ar
        hs = [esc.pant_v(*s["hip"], 1000., camc)[0] for s in ests]; cx = (min(hs) + max(hs)) / 2 if hs and cw < W - 1 else W / 2
        return min(max(0, cx - cw / 2), W - cw), (H - ch) * .6, cw, ch
    pts = [esc.pant_v(*ests[i][k], 1000., camc) for i in idx for k in ("head", "hip", "foot")]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    alto = max(ys) - min(ys) + 80 * esc.alejar   # estatura en pantalla (de los pies a la coronilla)
    z = Hm / (alto * ALTO[tipo]) * (1 + .04 * u); z = max(1., min(z, 2.4 / min(1., esc.alejar) * Hm / (sal or H), Hm * ar / (max(xs) - min(xs) + (360 if ar > 1 else 120))))   # medio: hasta las rodillas; ampliar el lienzo mas de 2.4x se ve borroso
    ch = Hm / z; cw = ch * ar; cx = (min(xs) + max(xs)) / 2
    if len(idx) == 1: cx += cw * .12 * (ests[idx[0]].get("facing", 1) or 1)   # aire hacia donde mira: la cara no queda pegada al borde
    l = min(max(0, cx - cw / 2), W - cw)
    cabezas = [esc.pant_v(*e["head"], 1000., camc) for e in ests]   # quien quede dentro del cuadro tampoco pierde la cabeza (Leo de pie junto a Ana sentada)
    ys += [y for x, y in cabezas if l - 40 < x < l + cw + 40]   # aunque solo asome en el borde
    top = min(ys) - ch * .10 - 80 * esc.alejar
    return l, min(max(0, top), H - ch), cw, ch


def cabe(esc, ests, camc, toma, nombres, l, cw, margen=40):
    """si los de la toma (todos en la abierta) quedan dentro del recorte [l, l+cw] a lo ancho"""
    idx = [nombres.index(q) for q in toma[3] if q in nombres] if toma[2] != "abierta" else range(len(ests))
    xs = [esc.pant_v(*ests[i][k], 1000., camc)[0] for i in idx for k in ("head", "hip", "foot")]
    return not xs or (min(xs) - margen >= l and max(xs) + margen <= l + cw)


def ritmo_camara(lista):
    """{tomas, s_por_toma, cerca: fraccion del tiempo en medio/dos/accion}"""
    T = sum(b - a for a, b, *_ in lista); cerca = sum(b - a for a, b, t, _ in lista if t != "abierta")
    return dict(tomas=len(lista), s_por_toma=round(T / max(1, len(lista)), 2), cerca=round(cerca / max(T, 1e-6), 2))


# ---------- elipsis: el tramo de en medio de una caminata larga se corta (se ve salir y llegar) ----------
def caminatas(e, hueco=.8):
    """[(a, b, nombre)] tramos en que alguien va dando pasos seguidos (tambien la caminata dentro de toma, mete, da...)"""
    out = []
    for m in e["monitos"]:
        ps = sorted(m.pasos); a = None
        for p, q in zip(ps, ps[1:] + [None]):
            a = p if a is None else a
            if q is None or q - p > hueco: out.append((a, p, m.nombre)); a = None
    return out


def elipsis(e, T=None, deja=.8, minimo=1.0):
    """[(a, b)] tramos de la escena que no se ven: el centro de cada caminata o viaje de mas de 2*deja+minimo s, si en ese tramo
    nadie habla (ni el narrador) y nadie mas hace otra cosa que andar (tambien el andar dentro de toma, mete, da...)"""
    T = T or duracion(e); voz = [(0., e["t_narr"] if e.get("narracion") else 0.)] + [(a - .3, b + .3) for a, b, *_ in e["dialogos"]]
    raros = {"despega", "aborda", "escalera", "sube", "baja", "entra", "sale"}
    tramos = [(a, b, q) for a, b, q, v, _ in e.get("acts", []) if v not in raros | ENTERAS] + caminatas(e)
    out = []
    for a, b, q in sorted(tramos):
        if b - a < 2 * deja + minimo: continue
        x0, x1 = a + deja, b - deja
        ocupado = voz + [(c, d) for c, d, r, v, _ in e.get("acts", []) if v in raros | ENTERAS or (v not in ANDA and r != q)]
        for c, d in sorted(ocupado):   # recorta lo que choca con alguien hablando o haciendo algo
            if c < x1 and d > x0:
                if c - x0 >= minimo: x1 = c
                else: x0 = max(x0, d)
        if x1 - x0 >= minimo and not any(x0 < d_ and x1 > c_ for c_, d_ in out): out.append((x0, x1))
    return sorted(out)


def a_escena(tau, cortes):
    """tiempo del video -> tiempo de la escena, brincando los cortes"""
    for a, b in cortes:
        if tau >= a: tau += b - a
        else: break
    return tau


def a_video(t, cortes):
    """tiempo de la escena -> tiempo del video (None si cae dentro de un corte)"""
    s = 0.
    for a, b in cortes:
        if a <= t < b: return None
        if t >= b: s += b - a
    return t - s
