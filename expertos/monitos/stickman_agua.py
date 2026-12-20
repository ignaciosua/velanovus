import math
import numpy as np
from stickman_acciones import SUELO
from stickman_base import K


def alberca(xa, xb, prof=300.):
    """alberca de xa a xb (mundo) con el agua a ras del borde y fondo plano a 'prof' bajo el piso"""
    return dict(tipo="alberca", xa=xa, xb=xb, prof=prof, ys=SUELO + 16.)


def mar(xo, pend=.32, prof=340.):
    """mar que empieza en la orilla xo (mundo) y se hace hondo hacia la derecha con pendiente 'pend'"""
    return dict(tipo="mar", xo=xo, pend=pend, prof=prof, ys=SUELO + 8.)


def fondo_y(a, x):
    """y del fondo (o del piso, fuera del agua) en x"""
    if a["tipo"] == "alberca": return SUELO + a["prof"] if a["xa"] <= x <= a["xb"] else SUELO
    return SUELO + min(a["prof"], max(0., x - a["xo"]) * a["pend"])


def superficie(a, x, t):
    """y de la superficie del agua en x y t (olas suaves en la alberca, mas grandes en el mar)"""
    if a["tipo"] == "alberca": return a["ys"] + 2.2 * math.sin(x * .03 + t * 2.4)
    return a["ys"] + 5 * math.sin(x * .012 - t * 1.6) + 2.5 * math.sin(x * .031 + t * 2.9)


def hay_agua(a, x):
    return fondo_y(a, x) > a["ys"] + 2


def x_hondo(a, prof):
    """primer x (hacia lo hondo) donde el agua tiene 'prof' de hondo: ahi se deja de caminar y se nada"""
    if a["tipo"] == "alberca": return a["xa"] + 40
    return a["xo"] + (a["ys"] - SUELO + prof) / a["pend"]


def borde(a, lado):
    """x de la orilla por donde se entra o se sale ('izq' o 'der' en la alberca; el mar solo tiene la de la izquierda)"""
    if a["tipo"] == "mar": return a["xo"]
    return a["xa"] if lado == "izq" else a["xb"]


AZUL, AZUL2, ESPUMA = (34, 120, 196), (18, 72, 140), (236, 246, 255)
ARENA, ARENA2, PIEDRA, TIERRA, AZULEJO = (230, 200, 140), (206, 172, 112), (214, 210, 200), (128, 98, 70), (150, 206, 232)


def dibuja(im, d, a, esc, camc, t, capa, salpicas=()):
    """capa 'atras' (corte del suelo, paredes, agua honda) o 'frente' (agua translucida, superficie, salpicaduras)"""
    from PIL import Image, ImageDraw
    x0, x1 = (camc - esc.Wc / 2) / K - 40, (camc + esc.Wc / 2) / K + 40; xs = np.arange(x0, x1 + 20, 20.)
    P = lambda x, y: esc.pant(x, y, 1000., camc); abajo = (esc.Hc - esc.oy) / K + SUELO + 400   # y del mundo bajo el borde del cuadro
    agua = [x for x in xs if hay_agua(a, x)]
    if capa == "atras":
        if a["tipo"] == "alberca":
            d.polygon([P(x0, SUELO), P(x1, SUELO), P(x1, abajo), P(x0, abajo)], fill=TIERRA)
            for xa, xb in ((x0, a["xa"]), (a["xb"], x1)):   # piso de piedra a los lados
                if xb <= xa: continue
                d.rectangle((*P(xa, SUELO), *P(xb, SUELO + 26)), fill=PIEDRA); d.line((*P(xa, SUELO), *P(xb, SUELO)), fill=(250, 250, 246), width=3)
            fy = SUELO + a["prof"]; d.rectangle((*P(a["xa"] - 18, SUELO), *P(a["xb"] + 18, fy + 18)), fill=(240, 244, 248))
            d.rectangle((*P(a["xa"], SUELO), *P(a["xb"], fy)), fill=AZULEJO)
            for yy in np.arange(SUELO + 40, fy, 40): d.line((*P(a["xa"], yy), *P(a["xb"], yy)), fill=(130, 190, 220), width=1)
            for xx in np.arange(a["xa"] + 40, a["xb"], 40): d.line((*P(xx, SUELO), *P(xx, fy)), fill=(130, 190, 220), width=1)
            d.line((*P(a["xa"] + 60, fy - 4), *P(a["xb"] - 60, fy - 4)), fill=(40, 70, 140), width=4)   # carril del fondo
        else:
            fondo = [P(x, fondo_y(a, x)) for x in xs]
            d.polygon(fondo + [P(x1, abajo), P(x0, abajo)], fill=ARENA2); d.line(fondo, fill=ARENA, width=4)
            d.polygon([P(x0, SUELO), P(a["xo"], SUELO), P(a["xo"], SUELO + 30), P(x0, SUELO + 30)], fill=ARENA)
        if agua:
            sup = [P(x, superficie(a, x, t)) for x in agua]; fon = [P(x, fondo_y(a, x) - (2 if a["tipo"] == "mar" else 0)) for x in agua[::-1]]
            d.polygon(sup + fon, fill=AZUL2 + (255,))
        return
    if not agua: return
    sup = [P(x, superficie(a, x, t)) for x in agua]; fon = [P(x, fondo_y(a, x)) for x in agua[::-1]]
    capa_a = Image.new("RGBA", im.size, (0, 0, 0, 0)); c = ImageDraw.Draw(capa_a)
    c.polygon(sup + fon, fill=AZUL + (120,))   # agua delante: lo sumergido se ve azul
    c.line(sup, fill=ESPUMA + (230,), width=3)
    for k, x in enumerate(agua[::3]):   # brillos que se mueven
        y = superficie(a, x, t) + 18 + 10 * math.sin(k * 1.7 + t)
        if fondo_y(a, x) > y + 20: q = P(x + 10 * math.sin(t + k), y); c.line((q[0], q[1], q[0] + 22, q[1]), fill=(200, 230, 255, 90), width=2)
    if a["tipo"] == "mar":   # espuma en la orilla
        xo = a["xo"] + (a["ys"] - SUELO) / a["pend"]; e = 8 + 6 * math.sin(t * 1.6)
        q0, q1 = P(xo - e, a["ys"] - 2), P(xo + 40 + e, a["ys"] + 4); c.ellipse((q0[0], q0[1], q1[0], q1[1]), fill=ESPUMA + (180,))
    for ts, (x, y) in salpicas:   # gotas en parabola y anillos que se abren
        u = t - ts
        if not 0 <= u < 1.2: continue
        rng = np.random.default_rng(int(x) * 7 + int(ts * 10))
        for _ in range(16):
            vx, vy = rng.uniform(-160, 160), rng.uniform(-420, -200); gx, gy = x + vx * u, y + vy * u + 900 * u * u
            if gy < superficie(a, gx, t) + 4 and u < .9: q = P(gx, gy); r = 5 * (1 - u); c.ellipse((q[0] - r, q[1] - r, q[0] + r, q[1] + r), fill=ESPUMA + (220,))
        for k in range(2):
            r = 40 + 160 * (u - .15 * k); q = P(x, superficie(a, x, t))
            if r > 0: c.ellipse((q[0] - r, q[1] - r * .12, q[0] + r, q[1] + r * .12), outline=ESPUMA + (round(200 * max(0, 1 - u)),), width=2)
    im.paste(capa_a, (0, 0), capa_a)


def salpicas(monitos):
    """[(t, (x, y))] de los eventos 'salpica' de todos (clavado, brinco, entrar corriendo)"""
    return [(te, arg) for m in monitos for te, tipo, _, arg in m.eventos if tipo == "salpica"]


def toalla_png(ruta):
    """sprite de la toalla tendida (vista de lado: una franja delgada a rayas); se dibuja por codigo la primera vez"""
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (520, 40), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for k in range(13): d.rectangle((k * 40, 8, k * 40 + 40, 36), fill=[(230, 70, 80), (250, 240, 225), (60, 140, 220)][k % 3])
    d.rectangle((0, 8, 519, 36), outline=(120, 60, 60), width=2); im.save(ruta)


def zona_seca(a, x, margen=130.):
    """x fuera del agua mas cercano (para poner gente y cosas): la orilla mas proxima con un margen"""
    if not hay_agua(a, x) and (a["tipo"] == "mar" or not a["xa"] - margen < x < a["xb"] + margen): return x
    if a["tipo"] == "mar": return a["xo"] - margen
    return a["xa"] - margen if x - a["xa"] < a["xb"] - x else a["xb"] + margen


def en_agua(a, x, margen=170.):
    """x dentro del agua donde se puede nadar (lejos de las paredes; en el mar, ya donde no se toca)"""
    if a["tipo"] == "mar": return max(x, x_hondo(a, 290) + 20)   # pataleando parado los pies llegan a ~280 bajo la superficie
    return min(max(x, a["xa"] + margen), a["xb"] - margen)
