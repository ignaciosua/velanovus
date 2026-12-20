import functools, math
import numpy as np
from PIL import Image, ImageDraw
from stickman_acciones import SUELO

MARGEN = 160   # px alrededor de la capa para que al girar no se corte


def avion(x0, vuelo=False):
    """avion de pasajeros con la cola en x0 y la nariz a la derecha; piso de la cabina 180 sobre el suelo; escalerilla a la puerta"""
    piso = SUELO - 180.; puerta = x0 + 1225.; n = 6
    return dict(tipo="avion", x0=x0, piso=piso, puerta=puerta, vuelo=vuelo, arriba=SUELO - 900., pivote=(x0 + 800., SUELO),
                asientos=[x0 + 470. + 150 * k for k in range(5)], asiento_y=piso - 82.,
                escalera=dict(x=puerta - 60 - n * 50., n=n, huella=50., peralte=(SUELO - piso) / n), mov=[])


def cohete(x0):
    """cohete con torre de servicio: la escalera de la torre sube 400 hacia la derecha desde x0 y un puente lleva a la capsula"""
    piso = SUELO - 400.; n = 13; xc = x0 + 900.
    return dict(tipo="cohete", x0=x0, xc=xc, piso=piso, puerta=xc - 150., arriba=SUELO - 980., pivote=(xc, SUELO),
                asientos=[xc - 60., xc + 70.], asiento_y=piso - 82.,
                escalera=dict(x=x0 + 40., n=n, huella=50., peralte=(SUELO - piso) / n), mov=[])


# --- movimiento: mov = [(t0, 'despega' | 'aterriza')] ---
DUR = {("avion", "despega"): 8., ("avion", "aterriza"): 8., ("cohete", "despega"): 9.}


def transforma(v, t):
    """(dx, dy, angulo en grados; negativo = nariz arriba) de la nave en t"""
    dx = dy = ang = 0.
    for t0, que in v["mov"]:
        T = DUR[(v["tipo"], que)]; u = t - t0
        if que == "aterriza":
            if u >= T: continue
            s = max(0., u / T); p = 1 - (1 - s) ** 2; q = max(0., 1 - s / .7)
            return -2600 * (1 - p), -560 * q * q, -5 * max(0., 1 - s / .8)
        if u < 0: continue
        if v["tipo"] == "avion":   # rueda acelerando 4 s, levanta la nariz y sube
            if u < 4: dx = 45 * u * u
            else: w = u - 4; dx = 720 + 360 * w + 40 * w * w; dy = -(26 * w * w + 30 * w); ang = -min(12., 8 * w)
        else:   # cohete: cuenta 3 s, enciende y tiembla, y sube acelerando
            if 2.5 <= u < 4.5: dx = 3 * math.sin(u * 70); dy = 2 * math.sin(u * 53)
            if u >= 4: w = u - 4; dy = -90 * w * w; dx = 2 * math.sin(u * 70) * max(0., 1 - w)
    return dx, dy, ang


def mueve(v, t, x, y):
    """punto del mundo de la nave en reposo -> donde esta en t"""
    dx, dy, ang = transforma(v, t)
    if ang:
        px, py = v["pivote"]; a = math.radians(ang); c, s = math.cos(a), math.sin(a)
        x, y = px + (x - px) * c - (y - py) * s, py + (x - px) * s + (y - py) * c
    return x + dx, y + dy


def mueve_estado(v, t, st):
    """estado del esqueleto movido con la nave (pasajeros)"""
    return {k: (mueve(v, t, *val) if isinstance(val, tuple) and len(val) == 2 and isinstance(val[0], (int, float)) else val) for k, val in st.items()}


def en_reposo(v, t):
    return transforma(v, t) == (0., 0., 0.)


def ida(v, t):
    """ya se fue (despego y salio de cuadro)"""
    return any(q == "despega" and t > t0 + DUR[(v["tipo"], q)] for t0, q in v["mov"])


# --- dibujo: capas cacheadas en px (escala K) con origen en el mundo esquina(v) ---
def esquina(v):
    return (v["x0"] - 60., v["arriba"] - 20.)


def capas(v, K):
    return _capas(v["tipo"], v["x0"], v.get("vuelo", False), K)


@functools.lru_cache(maxsize=8)
def _capas(tipo, x0, vuelo, K):
    v = avion(x0, vuelo) if tipo == "avion" else cohete(x0)
    X, Y = esquina(v); ancho = (1800 if tipo == "avion" else 1300) * K + 2 * MARGEN; alto = (SUELO + 40 - Y) * K + 2 * MARGEN
    inter = Image.new("RGBA", (round(ancho), round(alto)), (0, 0, 0, 0)); fach = inter.copy()
    P = lambda x, y: ((x - X) * K + MARGEN, (y - Y) * K + MARGEN)
    R = lambda x0_, y0, x1, y1: (*P(x0_, y0), *P(x1, y1))
    di, df = ImageDraw.Draw(inter), ImageDraw.Draw(fach)
    (_avion if tipo == "avion" else _cohete)(v, di, df, P, R, K)
    return inter, fach


BLANCO, GRIS, AZUL, VIDRIO, CABINA = (244, 246, 250), (150, 156, 168), (36, 92, 180), (150, 200, 236), (226, 228, 234)


def _asiento(d, P, x, piso, K, col=(52, 86, 150)):
    """asiento de perfil mirando a la derecha: respaldo atras (izquierda), cojin a la altura del asiento"""
    d.rounded_rectangle((*P(x - 62, piso - 245), *P(x - 30, piso - 70)), radius=round(10 * K), fill=col)
    d.rounded_rectangle((*P(x - 60, piso - 92), *P(x + 46, piso - 66)), radius=round(8 * K), fill=col)
    d.rectangle((*P(x - 14, piso - 66), *P(x + 2, piso)), fill=(90, 94, 104))


def _avion(v, di, df, P, R, K):
    x0, piso = v["x0"], v["piso"]; top, bot = piso - 380, piso + 36; xa, xb = x0 + 170, x0 + 1420
    if not v["vuelo"]:   # tren de aterrizaje
        for xr in (x0 + 800, x0 + 1300):
            di.rectangle(R(xr - 8, bot, xr + 8, SUELO - 30), fill=GRIS)
            di.ellipse(R(xr - 32, SUELO - 62, xr + 32, SUELO), fill=(40, 40, 46)); di.ellipse(R(xr - 12, SUELO - 42, xr + 12, SUELO - 20), fill=GRIS)
    di.polygon([P(x0, top - 300), P(x0 + 110, top - 300), P(xa + 200, top), P(x0 + 60, bot - 60)], fill=BLANCO)   # cola
    di.polygon([P(x0 + 6, top - 290), P(x0 + 100, top - 290), P(x0 + 150, top - 200), P(x0 + 30, top - 200)], fill=AZUL)
    di.rounded_rectangle(R(xa - 60, top, xb, bot + 40), radius=round(180 * K), fill=BLANCO)   # fuselaje (panza redonda)
    di.pieslice(R(xb - 260, top, xb + 260, bot + 40), -90, 90, fill=BLANCO)   # nariz
    di.polygon([P(xb + 120, top + 70), P(xb + 205, top + 120), P(xb + 150, top + 140), P(xb + 80, top + 130)], fill=(40, 60, 90))   # parabrisas
    di.rectangle(R(xa, top + 26, xb + 10, piso), fill=CABINA)   # interior de la cabina
    for xw in range(int(xa + 80), int(xb - 120), 150): di.rounded_rectangle(R(xw, piso - 240, xw + 54, piso - 160), radius=round(20 * K), fill=VIDRIO)
    di.rectangle(R(xa, top + 26, xb + 10, top + 70), fill=(205, 208, 216)); di.rectangle(R(xa, piso - 6, xb + 10, piso + 4), fill=(120, 110, 100))
    for xs in v["asientos"]: _asiento(di, P, xs, piso, K)
    di.polygon([P(x0 + 560, bot - 30), P(x0 + 1020, bot - 40), P(x0 + 960, bot + 20), P(x0 + 520, bot + 10)], fill=(200, 204, 212))   # ala
    di.rounded_rectangle(R(x0 + 700, bot + 14, x0 + 960, bot + 84), radius=round(34 * K), fill=GRIS)   # motor
    di.ellipse(R(x0 + 930, bot + 16, x0 + 970, bot + 82), fill=(60, 64, 74))
    # costado (se quita al entrar): el mismo corte con ventanillas, franja azul y la puerta
    df.rectangle(R(xa, top + 26, xb + 10, piso + 4), fill=BLANCO)
    df.rectangle(R(xa, piso - 60, xb + 10, piso - 36), fill=AZUL)
    for xw in range(int(xa + 80), int(xb - 120), 150):
        if not v["puerta"] - 80 < xw < v["puerta"] + 40: df.rounded_rectangle(R(xw, piso - 240, xw + 54, piso - 160), radius=round(20 * K), fill=VIDRIO)
    df.rounded_rectangle(R(v["puerta"] - 52, piso - 300, v["puerta"] + 52, piso), radius=round(16 * K), outline=GRIS, width=max(2, round(4 * K)))


def _cohete(v, di, df, P, R, K):
    x0, xc, piso = v["x0"], v["xc"], v["piso"]; w = 150
    e = v["escalera"]; xt = e["x"] + e["n"] * e["huella"]   # torre: armazon, escalera y puente a la puerta
    for xx in (x0 + 10, xt + 20):
        di.rectangle(R(xx, piso - 420, xx + 16, SUELO), fill=(190, 70, 50))
    for k in range(9):
        y = SUELO - k * 60; di.line((*P(x0 + 18, y), *P(xt + 28, y - 60)), fill=(190, 70, 50), width=max(2, round(5 * K)))
    di.rectangle(R(xt, piso - 4, xc - w, piso + 14), fill=(120, 124, 134))   # puente
    di.line((*P(xt, piso - 100), *P(xc - w, piso - 100)), fill=(60, 52, 48), width=max(2, round(5 * K)))
    di.rectangle(R(xc - w, piso + 14, xc + w, SUELO - 70), fill=BLANCO)   # cuerpo
    for yy in (piso + 140, piso + 300): di.rectangle(R(xc - w, yy, xc + w, yy + 22), fill=(40, 44, 54))
    for s in (-1, 1):   # aletas
        di.polygon([P(xc + s * w, SUELO - 300), P(xc + s * (w + 110), SUELO - 120), P(xc + s * (w + 110), SUELO - 30), P(xc + s * w, SUELO - 90)], fill=(200, 50, 50))
    di.polygon([P(xc - 90, SUELO - 70), P(xc + 90, SUELO - 70), P(xc + 120, SUELO - 10), P(xc - 120, SUELO - 10)], fill=(70, 72, 82))   # tobera
    di.polygon([P(xc - w, piso - 330), P(xc + w, piso - 330), P(xc, piso - 560)], fill=(200, 50, 50))   # punta
    di.rectangle(R(xc - w, piso - 330, xc + w, piso + 14), fill=CABINA)   # capsula por dentro
    di.ellipse(R(xc + 40, piso - 250, xc + 120, piso - 170), fill=(20, 24, 50))
    di.rectangle(R(xc - w, piso - 6, xc + w, piso + 14), fill=(120, 110, 100))
    for xs in v["asientos"]: _asiento(di, P, xs, piso, K, col=(70, 70, 80))
    df.rectangle(R(xc - w, piso - 330, xc + w, piso + 14), fill=BLANCO)
    df.ellipse(R(xc - 40, piso - 250, xc + 40, piso - 170), fill=VIDRIO, outline=GRIS, width=max(2, round(6 * K)))
    df.rounded_rectangle(R(xc - w + 6, piso - 300, xc - w + 70, piso), radius=round(12 * K), outline=GRIS, width=max(2, round(4 * K)))


def pega(im, capa, esc, v, t, camc, K):
    """pega una capa de la nave movida (traslada y gira alrededor del pivote)"""
    X, Y = esquina(v); dx, dy, ang = transforma(v, t)
    px, py = esc.pant(X + dx, Y + dy, 1000., camc); ox, oy = round(px - MARGEN), round(py - MARGEN)
    if ang:
        pv = ((v["pivote"][0] - X) * K + MARGEN, (v["pivote"][1] - Y) * K + MARGEN)
        capa = capa.rotate(-ang, resample=Image.BICUBIC, center=pv)
    im.paste(capa, (ox, oy), capa)


def humo(d, esc, v, t, camc):
    """cohete: fuego bajo la tobera y nubes de humo que crecen en la plataforma; cuenta regresiva aparte (iconos)"""
    for t0, q in v["mov"]:
        if q != "despega" or v["tipo"] != "cohete": continue
        u = t - t0
        if u < 2.5 or u > 12: continue
        xc = v["xc"]; bx, by = mueve(v, t, xc, SUELO - 10)
        if u < 9.5:   # fuego
            L = 120 + 40 * math.sin(u * 40) + min(200, 60 * max(0, u - 4))
            for k, (col, f) in enumerate((((255, 140, 30), 1.), ((255, 230, 120), .6))):
                pts = [esc.pant(bx - 90 * f, by, 1000., camc), esc.pant(bx + 90 * f, by, 1000., camc), esc.pant(bx, by + L * f, 1000., camc)]
                d.polygon(pts, fill=(*col, 230))
        rng = np.random.default_rng(3)
        for k in range(26):   # humo en la plataforma: sale a los lados y crece
            ts = 2.5 + k * .12; a = u - ts
            if a < 0: continue
            s = 1 if k % 2 else -1; x = xc + s * (60 + 260 * (1 - math.exp(-a * .8)) * rng.uniform(.6, 1.4)); y = SUELO - 30 - 60 * rng.uniform(0, 1) - 12 * a
            r = 40 + 50 * min(a, 2.5) * rng.uniform(.7, 1.2); g = round(235 - 25 * rng.uniform(0, 1)); al = round(230 * max(0., min(1., 1.6 - a / 7)))
            q0, q1 = esc.pant(x - r, y - r, 1000., camc), esc.pant(x + r, y + r, 1000., camc)
            d.ellipse((*q0, *q1), fill=(g, g, g, al))


def noche(v, t):
    """0..1: el cielo que se oscurece mientras el cohete sube (paso al espacio)"""
    for t0, q in v["mov"]:
        if q == "despega" and v["tipo"] == "cohete": return max(0., min(1., (t - t0 - 5.5) / 3.))
    return 0.
