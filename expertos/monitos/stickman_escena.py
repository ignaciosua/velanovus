import functools, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stickman_base as E
import stickman_casa as C
import stickman_agua as A
import stickman_vuelo as V
import stickman_figura as F
from stickman_acciones import SUELO, escena_objetos, dentro, orientacion, estados
W, H, K = E.W, E.H, E.K
Z_ACTOR = 1000.

# alto (unidades a z 1000), ancla (punto de apoyo/agarre, fraccion del sprite), espejo (voltear el sprite), ventana (fraccion x0,y0,x1,y1)
OBJ = {"mapa": dict(alto=72, ancla=(.5, .5)), "linterna": dict(alto=78, ancla=(.5, .04)), "banca": dict(alto=150, ancla=(.5, 1.)),
       "caja": dict(alto=130, ancla=(.5, 1.)), "pelota": dict(alto=44, ancla=(.5, .5)), "vaso": dict(alto=56, ancla=(.5, .6)),
       "auto": dict(alto=270, ancla=(.5, 1.), espejo=True, ventana=(.22, .08, .71, .40)),
       "cama": dict(alto=200, ancla=(.5, 1.), colchon=.55, almohada=.3), "mesa": dict(alto=130, ancla=(.5, 1.)), "silla": dict(alto=170, ancla=(.5, 1.), asiento=.52),
       "bici": dict(alto=190, ancla=(.5, 1.), sillin=(.34, .11), manubrio=(.63, .06), pedal=(.45, .70))}
HORIZONTE = {"ciudad": .64, "cruce": .62, "bosque": .66, "cima": .6, "recamara": .55, "alberca": .66, "playa": .56, "aeropuerto": .62, "cielo": .55, "plataforma": .62, "espacio": .6, "luna": .62, "estudio": .55, "salon": .55, "oficina": .55, "mercado": .62, "consultorio": .55, "jardin": .5}
DESLIZA = {"cielo": 320.}   # px/s: el fondo pasa (vuelo); se repite en espejo para que no haya costura
SUELOS = {"ciudad": .835, "cruce": .915, "bosque": .945, "cima": .955, "recamara": .82, "alberca": .77, "playa": .77, "aeropuerto": .84, "cielo": .97, "plataforma": .86, "espacio": .97, "luna": .92, "estudio": .86, "salon": .86, "oficina": .9, "mercado": .9, "consultorio": .86, "jardin": .86}


def archivo(nombre):
    """png del objeto: el suyo, o el de su tipo (OBJ[nombre]['sprite']) para objetos con nombre propio ('vaso de Ana' -> vaso)"""
    return E.dibujo(f"obj_{OBJ.get(nombre, {}).get('sprite', nombre)}")


DIBUJOS = {}   # objetos dibujados con código, en memoria (banda_monitos)
@functools.lru_cache(maxsize=64)
def sprite(nombre, px):
    im = DIBUJOS[nombre] if nombre in DIBUJOS else Image.open(archivo(nombre)).convert("RGBA"); h = max(4, round(px))
    if OBJ.get(nombre, {}).get("espejo"): im = im.transpose(Image.FLIP_LEFT_RIGHT)
    return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)


def ancho(nombre):
    """ancho del objeto en unidades a z 1000"""
    im = Image.open(archivo(nombre)); return OBJ[nombre]["alto"] * im.width / im.height


def punto(nombre, x, frac):
    """punto del mundo de un objeto apoyado en el suelo con su centro en x: frac = (fraccion del ancho, fraccion del alto desde arriba)"""
    w = ancho(nombre); return (x - w / 2 + frac[0] * w, SUELO + 2 - OBJ[nombre]["alto"] * (1 - frac[1]))


def puntos_bici(x):
    """argumentos de Monito.monta_bici para la bici en x: sillin, manubrio y centro de los pedales"""
    o = OBJ["bici"]; (sx, sy), (mx, my), pd = punto("bici", x, o["sillin"]), punto("bici", x, o["manubrio"]), punto("bici", x, o["pedal"])
    return sx, sy, mx, my, pd


class Escena:
    """fondo + actores [(monito, z, tinte)] + objetos en reposo {nombre: (x, y)} con su z en zs (por omision 1000)
    + fijos [(nombre, x, z)] + moviles [(nombre, z, f(t) -> x, espejo)] (autos que pasan, sin conductor visible)"""

    def __init__(self, fondo, actores, lugares=None, zs=None, fijos=(), moviles=(), estructuras=(), alejar=None):
        self.fondo, self.actores, self.lugares = fondo, actores, dict(lugares or {})
        self.zs, self.fijos, self.moviles = dict(zs or {}), list(fijos), list(moviles)
        self.estructuras = list(estructuras)   # dict(tipo="escalera", x, n, huella, peralte, plataforma, baja, z, color)
        self.gy = SUELOS[fondo] * H; self.hy = HORIZONTE[fondo] * H
        if alejar is None:   # una casa de dos pisos no cabe: la camara se aleja lo justo (lienzo mas alto con el cielo extendido)
            alto = max([2 * C.ALTO_PISO + C.LOSA + C.TECHO + 30 for e in self.estructuras if e["tipo"] == "casa"] or [0]) * K + (H - self.gy) + 12
            alto = max([alto] + [(SUELO - e["arriba"]) * K + (H - self.gy) + 12 for e in self.estructuras if e["tipo"] in ("avion", "cohete")])
            hondo = max([e["prof"] + 40 for e in self.estructuras if e["tipo"] in ("alberca", "mar")] or [0]) * K + self.gy   # y el fondo del agua
            alto = max(alto, hondo); alejar = min(1., H / alto) if alto > H else 1.
        self.abajo = any(e["tipo"] in ("alberca", "mar") for e in self.estructuras)   # el agua crece hacia abajo (el corte tapa lo que falte)
        self.alejar = alejar; self.Wc, self.Hc = round(W / alejar), round(H / alejar); self.oy = 0 if self.abajo else self.Hc - H; self._fach = None

    def esc(self, z): return Z_ACTOR / z
    def gy_z(self, z): return self.hy + (self.gy - self.hy) * self.esc(z)

    def pant(self, x, y, z, camc):
        """punto del mundo (unidades) a la pantalla para la profundidad z (camc = centro de la camara en px de z 1000)"""
        e = self.esc(z); return self.Wc / 2 + (x * K - camc) * e, self.oy + self.gy_z(z) - (SUELO - y) * K * e

    def pant_v(self, x, y, z, camc):
        """como pant pero en el cuadro final (despues de alejar)"""
        px, py = self.pant(x, y, z, camc); return px * self.alejar, py * self.alejar

    def orden(self, t):
        """lista de (z, sub, tipo, datos) de atras hacia adelante: lo que pinta el cuadro (sirve para probar el orden sin dibujar)"""
        ms = [a[0] for a in self.actores]; objs, ests = escena_objetos(ms, t, self.lugares); den = dentro(ms, t); capas = []
        for nom, x, z in self.fijos: capas.append((z, 0, "objeto", (nom, x, SUELO + 2)))
        for es in self.estructuras:
            if es["tipo"] == "casa": capas += [(1006., 0, "casa_int", es), (1002., 0, "casa_fach", es)]   # quien esta adentro va entre las dos
            elif es["tipo"] in ("avion", "cohete"):
                capas += [(1006., 0, "nave_int", es), (1002., 0, "nave_ext", es)] + ([(999., 6, "humo", es)] if es["tipo"] == "cohete" else [])
            elif es.get("visible") and not es["visible"](t): continue   # escalerilla retirada
            elif es["tipo"] in ("alberca", "mar"): capas += [(1006.5, 0, "agua_atras", es), (999., 5, "agua_frente", es)]   # el agua envuelve al actor
            else: capas.append((es.get("z", 1004.), 0, "estructura", es))
        for nom, z, f, esp in self.moviles: capas.append((z, 0, "movil", (nom, f(t), esp)))
        quien = {}
        for i, (m, z, tinte) in enumerate(self.actores):
            zz = self.zs.get(den[i], z) + .5 if i in den else (1003. if C.adentro(m, t) else z); quien[i] = zz
            if i in den: capas.append((zz - 1, 3, "ventana", (i, ests[i], tinte, den[i])))   # dentro: solo lo que se ve por el vidrio
            else: capas.append((zz, 1, "actor", (i, ests[i], tinte)))
            for t0, t1, (x0, x1, y) in m.tapado:
                if t0 <= t and (t1 is None or t < t1): capas.append((zz, 4, "cobija", (x0, x1, y, min(1, (t - t0) / .4))))
        for nom, (q, (x, y)) in objs.items():
            if q == "mano":   # justo delante de quien lo sostiene
                i = next(j for j, s in enumerate(ests) if s["hand"] == (x, y)); capas.append((quien[i], 2, "objeto", (nom, x, y, True, ests[i]["facing"])))
            else: capas.append((self.zs.get(nom, Z_ACTOR) if q == "suelo" else Z_ACTOR - 1, 0 if q == "suelo" else 2, "objeto", (nom, x, y)))
        return sorted(capas, key=lambda c: (-c[0], c[1])), ests

    def cuadro(self, t, foco=0, recorte=None, tam=None):
        """dibuja el cuadro; la camara sigue al actor 'foco' (o a un x fijo si foco es numero con decimales).
        recorte = (izq, arriba, ancho, alto) en el cuadro W x H: acercamiento tomado del lienzo antes de reducirlo (mas nitido si la camara se alejo);
        tam = (ancho, alto) del cuadro que sale (720 x 1280 en vertical)"""
        capas, ests = self.orden(t); bg = E.fondo(self.fondo); camc = self.camara(t, foco, ests); izq = int(camc - self.Wc / 2)
        if self.alejar < 1 and self.abajo:
            im = Image.new("RGB", (self.Wc, self.Hc)); im.paste(Image.fromarray(self.franja(bg, izq, self.Wc, t)), (0, 0))
        elif self.alejar < 1:   # lienzo mas grande: el fondo abajo y arriba el cielo extendido (degradado desde su primera fila)
            im = Image.new("RGB", (self.Wc, self.Hc)); im.paste(Image.fromarray(self.franja(bg, izq, self.Wc, t)), (0, self.oy))
            c0 = bg[:8, izq:izq + self.Wc].reshape(-1, 3).mean(0); g = np.linspace(.85, 1., self.oy)[:, None] * c0
            im.paste(Image.fromarray(np.repeat(g[:, None, :], self.Wc, 1).astype(np.uint8)), (0, 0))
        else: im = Image.fromarray(self.franja(bg, izq, W, t))
        noche = max([V.noche(e_, t) for e_ in self.estructuras if e_["tipo"] == "cohete"] or [0.])
        if noche > 0:   # el cielo se oscurece y salen estrellas mientras el cohete sube
            im = Image.blend(im, Image.new("RGB", im.size, (6, 8, 26)), .88 * noche); dn = ImageDraw.Draw(im); rng = np.random.default_rng(5)
            for _ in range(120):
                x, y, r = rng.uniform(0, im.width), rng.uniform(0, im.height * .8), rng.uniform(1, 2.6); c = round(255 * noche)
                dn.ellipse((x - r, y - r, x + r, y + r), fill=(c, c, c))
        d = ImageDraw.Draw(im, "RGBA")
        ori = orientacion([a[0] for a in self.actores], t); est = estados([a[0] for a in self.actores], t)
        for z, sub, tipo, dat in capas:
            e = self.esc(z)
            if tipo == "estructura": self.estructura(d, dat, camc); continue
            if tipo in ("casa_int", "casa_fach"): self.casa(im, dat, camc, tipo, t); continue
            if tipo in ("nave_int", "nave_ext"): self.nave(im, dat, camc, tipo, t); continue
            if tipo == "humo": V.humo(d, self, dat, t, camc); continue
            if tipo in ("agua_atras", "agua_frente"):
                A.dibuja(im, d, dat, self, camc, t, tipo[5:], A.salpicas([a[0] for a in self.actores])); continue
            if tipo in ("objeto", "movil"):
                if tipo == "objeto": nom, x, y = dat[:3]; esp = False; en_mano = len(dat) > 3 and dat[3]
                else: nom, x, esp = dat; y = SUELO + 2; en_mano = False
                eo = est.get(nom, {}); base = nom
                if eo.get("abierto") and OBJ[nom].get("abierto"):   # el sprite del objeto abierto (puerta, refri, caja)
                    nom = nom + "@abierto"; OBJ.setdefault(nom, dict(OBJ[base], sprite=OBJ[base]["abierto"]))
                spr = self.sprite_t(nom, e, ori)
                if esp: spr = spr.transpose(Image.FLIP_LEFT_RIGHT)
                if en_mano and OBJ[nom].get("giro_mano"):   # se sostiene inclinado (guitarra): el centro queda en la mano
                    spr = spr.rotate(-OBJ[nom]["giro_mano"] * dat[4], expand=True, resample=Image.BICUBIC)
                px, py = self.pant(x, y, z, camc); a = OBJ[nom].get("ancla_mano", OBJ[nom]["ancla"]) if en_mano else OBJ[nom]["ancla"]
                if en_mano and OBJ[nom].get("giro_mano"): a = (.5, .5)
                elif en_mano and a != OBJ[nom]["ancla"]: pass
                elif OBJ[nom]["ancla"][1] == 1. and en_mano: a = (.5, .6)
                if OBJ[nom]["ancla"][1] == 1. and not en_mano: d.ellipse((px - spr.width * .45, py - 5 * e, px + spr.width * .45, py + 6 * e), fill=(10, 10, 20, 60))
                im.paste(spr, (round(px - spr.width * a[0]), round(py - spr.height * a[1])), spr)
                if z > 1150: velo(im, (round(px - spr.width * a[0]), round(py - spr.height * a[1])), spr, z)
                if eo.get("prendido"): prendido(im, d, OBJ[base], (px - spr.width * a[0], py - spr.height * a[1]), spr.size, t)
            elif tipo == "actor":
                i, s, tinte = dat; capa, esq = self.actor(s, z, camc, tinte, self.actores[i][0], t)
                m = self.actores[i][0]; piso = SUELO - max((n for n in m.niveles if n[0] <= t), key=lambda n: n[0])[1]
                en_agua = any(A.hay_agua(e_, s["hip"][0]) for e_ in self.estructuras if e_["tipo"] in ("alberca", "mar"))
                if max(s["foot"][1], s["farfoot"][1]) >= piso - 30 and not en_agua:   # sombra en el piso donde esta (suelo o plataforma)
                    px, gz = self.pant(s["hip"][0], piso, z, camc); d.ellipse((px - 44 * e, gz - 6 * e, px + 48 * e, gz + 7 * e), fill=(10, 10, 20, 70))
                im.paste(capa, esq, capa)
            elif tipo == "ventana":   # el ocupante otra vez, solo dentro del vidrio (detras del vidrio: un poco azulado)
                i, s, tinte, veh = dat; vol, ancho_ = ori.get(veh, (False, 1.))
                if ancho_ < .97: continue   # dando la vuelta: el vidrio se ve de canto
                capa, (ax, ay) = self.actor(s, z + 1, camc, tinte, self.actores[i][0], t)
                vx, vy = self.lugar_obj(veh, t); spr = self.sprite_t(veh, self.esc(self.zs.get(veh, 1000)), ori)
                px, py = self.pant(vx, vy, self.zs.get(veh, 1000), camc); a = OBJ[veh]["ancla"]; x0, y0, x1, y1 = OBJ[veh]["ventana"]
                if vol: x0, x1 = 1 - x1, 1 - x0
                l, tp = px - spr.width * a[0], py - spr.height * a[1]
                caja = (round(l + spr.width * x0), round(tp + spr.height * y0), round(l + spr.width * x1), round(tp + spr.height * y1))
                vid = np.asarray(spr)[round(spr.height * y0):round(spr.height * y1), round(spr.width * x0):round(spr.width * x1), 3] > 200
                capa = capa.crop((caja[0] - ax, caja[1] - ay, caja[2] - ax, caja[3] - ay)); arr = np.asarray(capa).copy()
                vid = np.asarray(Image.fromarray(vid.astype(np.uint8) * 255).resize(capa.size)) > 127
                arr[..., 3] = (arr[..., 3] * .95 * vid).astype(np.uint8)
                capa = Image.fromarray(arr); im.paste(capa, caja[:2], capa)
            elif tipo == "cobija":
                x0, x1, y, q = dat; a = self.pant(x0, y - 30, z, camc); b = self.pant(x1, y + 24, z, camc)   # cuelga sobre el costado del colchon
                d.rounded_rectangle((min(a[0], b[0]), a[1], max(a[0], b[0]), b[1]), radius=round(14 * e), fill=(70, 110, 170, round(255 * q)), outline=(40, 60, 100, round(255 * q)), width=3)
                for k in range(1, 4): xx = a[0] + (b[0] - a[0]) * k / 4; d.line((xx, a[1] + 8, xx + 10, b[1] - 6), fill=(50, 80, 130, round(160 * q)), width=2)
        if recorte and (recorte[2] < W - .5 or tam):
            a = min(1., self.alejar); l, tp, cw, ch = recorte
            x0, y0 = max(0., l / a), max(0., tp / a)
            return im.resize(tam or (W, H), Image.LANCZOS, box=(x0, y0, max(x0 + 1, min(im.width, (l + cw) / a)), max(y0 + 1, min(im.height, (tp + ch) / a))))
        return im.resize((W, H), Image.LANCZOS) if self.alejar < 1 else im

    def principales(self):
        return [i for i, (m, z, _) in enumerate(self.actores) if not m.nombre.startswith("extra")]

    def camara(self, t, foco=None, ests=None):
        """centro de la camara (px de z 1000): foco = indice de actor, x fijo (float) o None = el grupo de principales (todos dentro)"""
        ests = ests or self.orden(t)[1]; bg = E.fondo(self.fondo)
        if isinstance(foco, int): fx = ests[foco]["hip"][0] * K
        elif foco is None: xs = [ests[i]["hip"][0] for i in self.principales()]; fx = (min(xs) + max(xs)) / 2 * K
        else: fx = foco * K
        return min(max(self.Wc / 2, fx), bg.shape[1] - self.Wc / 2)

    def encuadre(self, t, zoom, alto_mira, ests=None):
        """caja (l, arriba, ancho, alto) del acercamiento centrado en el grupo; baja el zoom si alguien quedaria fuera"""
        ests = ests or self.orden(t)[1]; camc = self.camara(t, None, ests); idx = self.principales()
        xs = [self.pant(ests[i]["hip"][0], SUELO, self.actores[i][1], camc)[0] for i in idx]
        zoom = max(1., min(zoom, W / (max(xs) - min(xs) + 260)))
        cx = (min(xs) + max(xs)) / 2; cy = self.pant(0, alto_mira, Z_ACTOR, camc)[1]; cw, ch = W / zoom, H / zoom
        return min(max(0, cx - cw / 2), W - cw), min(max(0, cy - ch / 2), H - ch), cw, ch

    def sprite_t(self, nom, e, ori):
        """sprite a su escala, volteado y angostado si el objeto esta dando la vuelta"""
        spr = sprite(nom, OBJ[nom]["alto"] * K * e); vol, w = ori.get(nom, (False, 1.))
        if vol: spr = spr.transpose(Image.FLIP_LEFT_RIGHT)
        if w < .999: spr = spr.resize((max(1, round(spr.width * max(.04, w))), spr.height))
        return spr

    def estructura(self, d, es, camc):
        """escalera (y plataforma, y bajada) dibujada con los mismos escalones que pisan los pies (Monito.escalera)"""
        x, n, h, p, z = es["x"], es["n"], es.get("huella", 50.), es.get("peralte", 30.), es.get("z", 1004.)
        col = es.get("color", (128, 130, 142)); pts = [(x, 0.)]
        for i in range(n): pts += [(x + i * h, (i + 1) * p), (x + (i + 1) * h, (i + 1) * p)]
        xd = x + n * h + es.get("plataforma", 300.); pts += [(xd, n * p)]
        if es.get("baja", True):
            for i in range(n - 1): pts += [(xd + i * h, (n - 1 - i) * p), (xd + (i + 1) * h, (n - 1 - i) * p)]
            pts += [(xd + (n - 1) * h, 0.)]
        else: pts += [(xd, 0.)]
        pp = [self.pant(a, SUELO - b, z, camc) for a, b in pts]; e = self.esc(z)
        d.polygon(pp, fill=(*col, 255)); d.line(pp, fill=tuple(min(255, c + 60) for c in col) + (255,), width=max(2, round(4 * e)))
        for k in range(1, 6):   # juntas de piedra (textura)
            yk = SUELO - n * p * k / 6
            for a, b in zip(pts, pts[1:]):
                if b[1] == a[1] and a[1] >= n * p * k / 6 + 8:
                    q0, q1 = self.pant(a[0] + 4, yk, z, camc), self.pant(b[0] - 4, yk, z, camc); d.line((q0, q1), fill=tuple(round(c * .82) for c in col) + (200,), width=2)
        baran = [(a + (h / 2 if i % 2 else 0), b) for i, (a, b) in enumerate(pts[1:-1])]   # barandal a ~1 m sobre cada huella
        bar = [self.pant(a, SUELO - b - 105, z, camc) for a, b in baran[::2]]
        d.line(bar, fill=(60, 52, 48, 255), width=max(2, round(5 * e)))
        for (a, b) in baran[::2]: d.line((self.pant(a, SUELO - b, z, camc), self.pant(a, SUELO - b - 105, z, camc)), fill=(60, 52, 48, 255), width=max(2, round(3 * e)))
        for i in range(len(pts) - 1):   # sombra bajo cada huella
            (a, b), (c, e2) = pts[i], pts[i + 1]
            if b == e2 and b > 0:
                q0, q1 = self.pant(a, SUELO - b + 6, z, camc), self.pant(c, SUELO - b + 6, z, camc); d.line((q0, q1), fill=tuple(round(c_ * .75) for c_ in col) + (255,), width=4)

    def casa(self, im, c, camc, tipo, t):
        """pega el interior o la fachada de la casa; la fachada (con su puerta) se desvanece mientras alguien esta adentro"""
        inter, fach = C.capas(c, K); X, Y = C.esquina(c); px, py = self.pant(X, Y, 1000., camc); esq = (round(px), round(py))
        if tipo == "casa_int": im.paste(inter, esq, inter); return
        if self._fach is None: self._fach = C.fachada_serie([a[0] for a in self.actores], max(a[0].t for a in self.actores) + 3)
        al = self._fach[min(len(self._fach) - 1, max(0, int(t / .1)))]
        if al <= .01: return
        capa = fach.copy()
        nom = "puerta_casa" + ("@abierto" if estados([a[0] for a in self.actores], t).get("puerta_casa", {}).get("abierto") else "")
        if nom in OBJ:
            spr = sprite(nom, OBJ[nom]["alto"] * K); dx, dy = self.pant(c["puerta"], SUELO, 1000., camc)
            capa.paste(spr, (round(dx - px - spr.width / 2), round(dy - py - spr.height)), spr)
        if al < .99: a = np.asarray(capa).copy(); a[..., 3] = (a[..., 3] * al).astype(np.uint8); capa = Image.fromarray(a)
        im.paste(capa, esq, capa)

    def nave(self, im, v, camc, tipo, t):
        """avion o cohete: interior detras de los pasajeros, costado delante (se quita como la fachada de la casa); todo movido"""
        if V.ida(v, t): return
        inter, fach = V.capas(v, K)
        if tipo == "nave_int": return V.pega(im, inter, self, v, t, camc, K)
        if self._fach is None: self._fach = C.fachada_serie([a[0] for a in self.actores], max(a[0].t for a in self.actores) + 3)
        al = self._fach[min(len(self._fach) - 1, max(0, int(t / .1)))]
        if al <= .01: return
        if al < .99: a = np.asarray(fach).copy(); a[..., 3] = (a[..., 3] * al).astype(np.uint8); fach = Image.fromarray(a)
        V.pega(im, fach, self, v, t, camc, K)

    def franja(self, bg, izq, ancho, t):
        """columnas del fondo de izq a izq+ancho; si el fondo pasa (vuelo), se corre con t y se repite en espejo"""
        if self.fondo not in DESLIZA: return np.ascontiguousarray(bg[:, izq:izq + ancho])
        n = bg.shape[1]; c = (np.arange(ancho) + izq + int(t * DESLIZA[self.fondo])) % (2 * n); c = np.where(c < n, c, 2 * n - 1 - c)
        return np.ascontiguousarray(bg[:, c])

    def lugar_obj(self, nom, t):
        objs, _ = escena_objetos([a[0] for a in self.actores], t, self.lugares); return objs[nom][1]

    def actor(self, s, z, camc, tinte, m=None, t=0.):
        """capa del monito (con su ropa y su cara si tiene estilo) escalada a su profundidad, con tinte y velo si esta lejos"""
        e = self.esc(z); px, py = self.pant(s["hip"][0], SUELO, z, camc)
        capa, (cx, cy) = F.actor(s, 0, 0, m.estilo_en(t) if m is not None else None, m.cara_en(t) if m is not None else ("neutro", 0., False), t)
        ox, oy = cx + round(270 * K), cy + round(SUELO * K)   # donde empieza el recorte dentro del lienzo completo
        if abs(e - 1) > .01: capa = capa.resize((max(1, round(capa.width * e)), max(1, round(capa.height * e))), Image.LANCZOS)
        if tinte or z > 1150:
            a = np.asarray(capa).astype(np.float32)
            if tinte: a[..., :3] *= np.array(tinte, np.float32) / 255
            if z > 1150: v = min(.45, (z - 1000) / 1500); a[..., :3] = a[..., :3] * (1 - v) + np.array([150, 160, 185]) * v
            capa = Image.fromarray(a.clip(0, 255).astype(np.uint8))
        return capa, (round(px - 270 * K * e + ox * e), round(py - SUELO * K * e + oy * e))


def velo(im, esq, spr, z):
    """velo atmosferico sobre un objeto lejano (lo azula un poco, como el fondo)"""
    v = min(.4, (z - 1000) / 1500); cap = Image.new("RGBA", spr.size, (150, 160, 185, 0))
    a = np.asarray(spr)[..., 3].astype(np.float32) * v; cap.putalpha(Image.fromarray(a.astype(np.uint8))); im.paste(cap, esq, cap)


def prendido(im, d, o, esq, tam, t):
    """lo que se ve prendido: 'luz' (fraccion del sprite) = halo calido; 'pantalla' (caja en fracciones) = pantalla encendida"""
    (x0, y0), (w, h) = esq, tam
    if "luz" in o:
        cx, cy = x0 + o["luz"][0] * w, y0 + o["luz"][1] * h; hl = halo(max(8, round(w * 1.6)))
        im.paste(hl, (round(cx - hl.width / 2), round(cy - hl.height / 2)), hl)
    if "pantalla" in o:
        a, b, c, e = o["pantalla"]; q = .5 + .5 * math.sin(t * 3)
        d.rectangle((x0 + a * w, y0 + b * h, x0 + c * w, y0 + e * h), fill=(round(90 + 60 * q), round(150 + 40 * q), 235, 235))


@functools.lru_cache(maxsize=16)
def halo(r):
    """luz calida difuminada de radio r px (se cachea: un desenfoque por tamano)"""
    from PIL import ImageFilter
    im = Image.new("RGBA", (4 * r, 4 * r), (255, 214, 140, 0)); a = Image.new("L", im.size, 0)
    ImageDraw.Draw(a).ellipse((r, r, 3 * r, 3 * r), fill=120); im.putalpha(a.filter(ImageFilter.GaussianBlur(r * .5))); return im
