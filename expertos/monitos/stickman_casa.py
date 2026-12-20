import functools, math
import numpy as np
from PIL import Image, ImageDraw
from stickman_acciones import SUELO

ALTO_PISO, LOSA, TECHO = 400., 16., 170.


def casa(x0, ancho=1300., huella=40., escalones=13):
    """geometria de la casa con su orilla izquierda en x0: puerta, escalera interior, hueco de la escalera y zonas por piso"""
    xe = x0 + 160.; xt = xe + escalones * huella   # la escalera sube hacia la derecha desde la sala
    return dict(tipo="casa", x0=x0, ancho=ancho, puerta=x0 + 90., z=1002.,
                escalera=dict(x=xe, n=escalones, huella=huella, peralte=ALTO_PISO / escalones, arriba=xt),
                hueco=(xe + 110., xt), cuartos=[("sala", x0, xt + 40, 0), ("cocina", xt + 40, x0 + ancho, 0), ("pasillo", x0, xt + 10, 1),
                                                ("recamara", xt + 10, x0 + ancho, 1)],
                zonas={"sala": (x0 + 60, xt, 0), "cocina": (xt + 80, x0 + ancho - 60, 0), "recamara": (xt + 60, x0 + ancho - 60, 1)})


def zona_en(c, x, piso):
    """nombre de la zona de la casa en x y piso (o None)"""
    for n, (a, b, p) in c["zonas"].items():
        if p == piso and a - 80 <= x <= b + 80: return n
    return None


COLORES = {"sala": ((233, 214, 178), (216, 190, 150)), "cocina": ((206, 226, 214), (255, 255, 255)), "pasillo": ((214, 208, 228), (196, 188, 214)),
           "recamara": ((246, 214, 214), (232, 190, 196))}
MADERA, MADERA2, PARED = (150, 102, 62), (122, 80, 46), (96, 72, 58)


def _origen(c):
    return c["x0"] - 50., SUELO - 2 * ALTO_PISO - TECHO - 30.


def _dibuja(c, K):
    """(interior, fachada) RGBA en px de z 1000 para la casa"""
    X, Y = _origen(c); W = c["ancho"]
    w, h = round((W + 100) * K), round((SUELO + 40 - Y) * K)
    def P(x, y): return ((x - X) * K, (y - Y) * K)
    inter = Image.new("RGBA", (w, h)); d = ImageDraw.Draw(inter)
    for nom, a, b, piso in c["cuartos"]:   # pared de fondo de cada cuarto con su patron
        yb = SUELO - piso * ALTO_PISO; yt = yb - ALTO_PISO + LOSA; c1, c2 = COLORES[nom]
        d.rectangle((*P(a, yt), *P(b, yb)), fill=c1)
        if nom == "cocina":   # azulejo hasta media pared
            for xx in np.arange(a, b - 39, 40):
                for yy in np.arange(yb - 160, yb, 40): d.rectangle((*P(xx + 2, yy + 2), *P(xx + 38, yy + 38)), fill=c2)
        else:
            for xx in np.arange(a + 20, b, 60): d.line((*P(xx, yt), *P(xx, yb)), fill=c2, width=max(1, round(6 * K)))
        d.rectangle((*P(a, yb - 18), *P(b, yb)), fill=(250, 248, 240))   # zoclo
        for xv in ([(a + b) / 2] if b - a > 300 else []):   # ventana de fondo
            d.rectangle((*P(xv - 70, yt + 70), *P(xv + 70, yt + 220)), fill=(250, 248, 240)); d.rectangle((*P(xv - 58, yt + 82), *P(xv + 58, yt + 208)), fill=(150, 196, 236))
            d.line((*P(xv, yt + 82), *P(xv, yt + 208)), fill=(250, 248, 240), width=max(2, round(8 * K)))
    d.line((*P(c["cuartos"][1][1], SUELO - ALTO_PISO + LOSA), *P(c["cuartos"][1][1], SUELO - 18)), fill=PARED, width=max(2, round(6 * K)))   # marco entre sala y cocina
    e = c["escalera"]; pts = [(e["x"], SUELO)]   # escalera de madera (los mismos escalones que pisa Monito.escalera)
    for i in range(e["n"]): pts += [(e["x"] + i * e["huella"], SUELO - (i + 1) * e["peralte"]), (e["x"] + (i + 1) * e["huella"], SUELO - (i + 1) * e["peralte"])]
    pts += [(e["arriba"], SUELO)]
    d.polygon([P(*q) for q in pts], fill=MADERA); d.line([P(*q) for q in pts[:-1]], fill=MADERA2, width=max(2, round(4 * K)))
    for i in range(e["n"]):
        q0, q1 = P(e["x"] + i * e["huella"], SUELO - (i + 1) * e["peralte"] + 5), P(e["x"] + (i + 1) * e["huella"], SUELO - (i + 1) * e["peralte"] + 5)
        d.line((q0, q1), fill=MADERA2, width=2)
    bar = [P(e["x"] + (i + .5) * e["huella"], SUELO - (i + 1) * e["peralte"] - 100) for i in range(e["n"])]
    d.line(bar, fill=MADERA2, width=max(2, round(6 * K)))
    for i in range(0, e["n"], 2):
        d.line((P(e["x"] + (i + .5) * e["huella"], SUELO - (i + 1) * e["peralte"]), bar[i]), fill=MADERA2, width=max(1, round(3 * K)))
    ys = SUELO - ALTO_PISO; h0, h1 = c["hueco"]   # losa del piso de arriba con el hueco de la escalera y su barandal
    for a, b in ((c["x0"], h0), (h1, c["x0"] + W)): d.rectangle((*P(a, ys), *P(b, ys + LOSA)), fill=MADERA)
    d.line((*P(h0, ys - 100), *P(h0, ys)), fill=MADERA2, width=max(2, round(5 * K))); d.line((*P(c["x0"], ys - 100), *P(h0, ys - 100)), fill=MADERA2, width=max(2, round(6 * K)))
    d.rectangle((*P(c["x0"] - 50, SUELO), *P(c["x0"] + W + 50, SUELO + 18)), fill=MADERA2)   # piso de abajo
    for xm in (c["x0"], c["x0"] + W):   # muros de los lados y techo (corte)
        d.rectangle((*P(xm - 14, SUELO - 2 * ALTO_PISO), *P(xm + 14, SUELO)), fill=PARED)
    d.rectangle((*P(c["x0"] - 14, SUELO - 2 * ALTO_PISO - LOSA), *P(c["x0"] + W + 14, SUELO - 2 * ALTO_PISO)), fill=PARED)
    techo = [P(c["x0"] - 50, SUELO - 2 * ALTO_PISO - LOSA), P(c["x0"] + W / 2, SUELO - 2 * ALTO_PISO - TECHO), P(c["x0"] + W + 50, SUELO - 2 * ALTO_PISO - LOSA)]
    d.polygon(techo, fill=(150, 64, 56))

    fach = Image.new("RGBA", (w, h)); f = ImageDraw.Draw(fach)   # fachada: muro con tablas, ventanas con cortina, techo de tejas
    f.rectangle((*P(c["x0"] - 14, SUELO - 2 * ALTO_PISO - LOSA), *P(c["x0"] + W + 14, SUELO)), fill=(238, 224, 196))
    for yy in np.arange(SUELO - 2 * ALTO_PISO, SUELO, 26): f.line((*P(c["x0"] - 14, yy), *P(c["x0"] + W + 14, yy)), fill=(220, 202, 170), width=2)
    f.rectangle((*P(c["x0"] - 14, SUELO - ALTO_PISO - 6), *P(c["x0"] + W + 14, SUELO - ALTO_PISO + 10)), fill=(250, 248, 240))
    vents = [(x, SUELO - 300) for x in np.linspace(c["puerta"] + 330, c["x0"] + W - 160, 3)] + [(x, SUELO - ALTO_PISO - 300) for x in np.linspace(c["x0"] + 200, c["x0"] + W - 200, 4)]
    for xv, yv in vents:
        f.rectangle((*P(xv - 80, yv - 10), *P(xv + 80, yv + 180)), fill=(250, 248, 240)); f.rectangle((*P(xv - 66, yv + 4), *P(xv + 66, yv + 166)), fill=(126, 170, 214))
        f.polygon([P(xv - 66, yv + 4), P(xv - 10, yv + 4), P(xv - 40, yv + 166), P(xv - 66, yv + 166)], fill=(222, 120, 110))
        f.polygon([P(xv + 66, yv + 4), P(xv + 10, yv + 4), P(xv + 40, yv + 166), P(xv + 66, yv + 166)], fill=(222, 120, 110))
        f.rectangle((*P(xv - 90, yv + 176), *P(xv + 90, yv + 192)), fill=(250, 248, 240))
    f.polygon(techo, fill=(150, 64, 56))
    for k in range(1, 6):   # tejas
        q = k / 6; ya = SUELO - 2 * ALTO_PISO - LOSA - (TECHO - LOSA) * (1 - q) + 2
        f.line((P(c["x0"] - 50 + (W / 2 + 50) * (1 - q), ya), P(c["x0"] + W + 50 - (W / 2 + 50) * (1 - q), ya)), fill=(120, 48, 42), width=3)
    f.rectangle((*P(c["puerta"] - 76, SUELO - 380), *P(c["puerta"] + 76, SUELO)), fill=(250, 248, 240))   # marco de la puerta
    return inter, fach


def capas(c, K):
    """(interior, fachada) cacheadas: la casa no cambia"""
    return _capas_de(c["x0"], c["ancho"], K)


@functools.lru_cache(maxsize=8)
def _capas_de(x0, ancho, K):
    return _dibuja(casa(x0, ancho), K)


def esquina(c):
    """punto del mundo de la esquina superior izquierda de las capas"""
    return _origen(c)


def adentro(m, t):
    """True si el monito esta dentro de una casa en t (eventos entra / sale)"""
    r = False
    for te, tipo, _, _ in sorted(m.eventos, key=lambda e: e[0]):
        if te > t: break
        if tipo in ("entra", "sale"): r = tipo == "entra"
    return r


def fachada_alfa(monitos, t, dur=.6):
    """1 = fachada opaca; baja a 0 mientras alguien esta adentro (transicion de dur segundos al entrar y al salir)"""
    v, ult, dentro = 1., None, 0
    for te, tipo in sorted((te, tipo) for m in monitos for te, tipo, _, _ in m.eventos if tipo in ("entra", "sale")):
        if te > t: break
        dentro += 1 if tipo == "entra" else -1; nv = 0. if dentro > 0 else 1.
        if nv != v: v, ult = nv, te   # solo cuenta el cambio (un segundo que entra no la vuelve a mostrar)
    if ult is None: return 1.
    q = min(1., (t - ult) / dur)
    return (1 - q) if v == 0. else q


def activo(m, t):
    """se mueve o habla en t (la cadera o la mano se mueven, o su voz suena)"""
    a, b = m.estado(max(0., t - .15)), m.estado(t + .15)
    if abs(a["hip"][0] - b["hip"][0]) + abs(a["hip"][1] - b["hip"][1]) + abs(a["hand"][0] - b["hand"][0]) + abs(a["hand"][1] - b["hand"][1]) > 3: return True
    return any(t0 <= t < t0 + len(env) / 100 for t0, env in m.voz)


def fachada_serie(monitos, T, dt=.1, dur=.6):
    """opacidad de la fachada cada dt segundos: se quita (corte) si alguno de los que se mueven o hablan esta adentro, vuelve si todos los
    activos estan afuera; si nadie hace nada se queda como estaba. Cambia en 'dur' segundos."""
    obj, a, out = 1., 1., []
    for k in range(int(T / dt) + 2):
        t = k * dt; act = [m for m in monitos if activo(m, t)]
        if act: obj = 0. if any(adentro(m, t) for m in act) else 1.
        a += max(-dt / dur, min(dt / dur, obj - a)); out.append(a)
    return out
