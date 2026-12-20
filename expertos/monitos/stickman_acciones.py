# Biblioteca de acciones del monito. Lo que aprendimos del estilo B10 de stickman-video-director (MIT):
#  - poses completas (cadera, torso, cabeza, pies) y la MANO hacia un objetivo con IK (performance.aimed): si no alcanza, truena (no se estira);
#  - el objeto va amarrado a la mano mientras se sostiene; al soltarlo se queda en su apoyo (mesa, suelo, banca);
#  - cada accion = preparar -> contacto -> usar -> soltar -> volver, con pausas legibles; los pies no se deslizan.
# Una historia es una lista de acciones (lo que escribiria Bonsai): camina, voltea, recoge, mira, senala, saluda, sienta, levanta, deja,
# celebra, espera, corre, salta, cae, sienta_piso, levanta_piso, acuesta, duerme, despierta, empuja, lanza, atrapa, bebe, piensa, triste,
# sorpresa, enojo, asiente, niega, habla, rie, y entre dos: da, abraza, choca. Las coordenadas salen de aqui, nunca del modelo.
# Varios monitos comparten objetos: escena_objetos(monitos, t, lugares) junta los eventos de todos (el ultimo que toma, lo tiene).
import math
from stickman_base import caminar, cadera_y, pasos_tiempos, raiz, suave, V
from performance import aimed, pose, sample
from actor import THIGH, SHIN, TORSO
from poses import ik, polar


def alcanza(p):
    """baja la cadera lo justo para que los dos pies queden al alcance de la pierna (de pie con los pies abiertos, 671 no alcanza)"""
    hx, hy = p["hip"]; L = THIGH + SHIN - .6
    y = max([hy] + [f[1] - math.sqrt(max(0, L * L - (hx - f[0]) ** 2)) + .3 for f in p["feet"]])
    return p if y == hy else dict(p, hip=(hx, y))


def rodillas_adelante(s):
    """las rodillas siempre hacia adelante (en cuclillas el IK escogia la otra solucion y quedaban como de pajaro)"""
    for k, f in (("knee", "foot"), ("farknee", "farfoot")):
        a, b = ik(s["hip"], s[f], THIGH, SHIN, -1), ik(s["hip"], s[f], THIGH, SHIN, 1)
        s[k] = a if a[0] >= b[0] else b
    return s

SUELO = 816.0


def espejo(s, eje):
    """estado del esqueleto mirando a la izquierda: refleja las x alrededor del eje"""
    m = {k: ((2 * eje - v[0], v[1]) if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], (int, float)) else v) for k, v in s.items()}
    m["facing"] = -1
    for k in ("foot_pitch", "farfoot_pitch"):
        if k in m: m[k] = m[k]
    return m


def _duracion(t, dist, v):
    """duracion del recorrido con la rampa de arranque y frenado (que acorta lo andado)"""
    if dist < 1: return .5
    lo, hi = .3, dist / v * 2 + 2   # biseccion: lo andado crece con la duracion (la iteracion de antes divergia en tramos cortos)
    for _ in range(30):
        mid = (lo + hi) / 2
        if raiz(t + mid, t, t + mid, 0, v) < dist: lo = mid
        else: hi = mid
    return hi


def _cuerpo(p, cuerpo):
    """pose del caminar con brazos/torso fijos y la cadera mas baja (cuerpo['baja'], empujar)"""
    p = dict(p, **{k: v for k, v in cuerpo.items() if k != "baja"})
    if cuerpo.get("baja"): p["hip"] = (p["hip"][0], p["hip"][1] + cuerpo["baja"])
    return p


# ---------- correr: apoyos cortos alternados con fase de vuelo (los dos pies en el aire), torso inclinado, brazos doblados ----------
PC, AP = .62, .2   # ciclo de carrera (dos pasos) y duracion de cada apoyo


def apoyos(ta, tb, x0, v):
    """[(pie, t_medio_del_apoyo, x)] alternados; al final los dos pies se juntan bajo la cadera"""
    out = []; k = 0
    while ta + .3 + k * PC / 2 <= tb - .25:
        tm = ta + .3 + k * PC / 2; out.append((k % 2, tm, raiz(tm, ta, tb, x0, v) + 4)); k += 1
    xf = raiz(tb, ta, tb, x0, v)
    return out + [(k % 2, tb + .12, xf + 12), ((k + 1) % 2, tb + .3, xf - 12)]


def pie_carrera(t, pie, x, ap):
    lst = [(tm, xx) for p, tm, xx in ap if p == pie]; fin = lst[0][0] - AP / 2 - .25
    for tm, xx in lst:
        hit = tm - AP / 2
        if t < fin: return (x, SUELO)
        if t < hit:
            q = (t - fin) / max(1e-3, hit - fin); return (x + (xx - x) * suave(q), SUELO - 38 * math.sin(math.pi * q))
        x, fin = xx, tm + AP / 2
    return (x, SUELO)


def correr(t, ta, tb, x0, v, ini, ap):
    n, f = pie_carrera(t, 0, ini[0], ap), pie_carrera(t, 1, ini[1], ap)
    hx = raiz(t, ta, tb, x0, v); act = min(1, suave((t - ta) / .35), suave((tb - t) / .35)) if ta <= t <= tb else 0
    hy = max(671 + act * (12 + 7 * math.cos(2 * math.pi * (t - ta - .3) / (PC / 2))), cadera_y(hx, (n, f)))
    sw = act * math.sin(2 * math.pi * (t - ta - .3) / PC)
    reposo, carrera = (92, 98, 88, 100), (80 - 55 * sw, -15 - 45 * sw, 80 + 55 * sw, -15 + 45 * sw)
    p = pose((hx, hy), -90 + 14 * act, tuple(a + (b - a) * act for a, b in zip(reposo, carrera)), (n, f), head=4 * act)
    return sample(0, [(0, p)]), p


class Monito:
    """arma la linea de tiempo del monito: segmentos (t0, t1, f(t) -> estado canonico mirando a la derecha, sentido, eje)"""

    def __init__(self, x, sentido=1, nombre="Leo", estilo=None):
        self.t = 0.; self.sentido = sentido; self.eje = x; self.nombre = nombre
        self.p = pose((x, 671.), -90, (92, 98, 88, 100), ((x + 12, SUELO), (x - 12, SUELO)))
        self.segs = []; self.eventos = []; self.pasos = []
        self.iconos = []    # (t0, t1, simbolo) sobre la cabeza: ? ! # Z ja
        self.sonidos = []   # (t, nombre): golpe, aterriza, aplauso, tira, atrapa, motor
        self.tapado = []    # (t0, t1, (x0, x1, y)): cobija sobre el cuerpo acostado (el render la dibuja delante)
        self.niveles = [(0., 0.)]   # (t, altura del piso sobre el suelo): despues de una escalera todo se dibuja mas arriba
        self.estilo = estilo   # vestuario de stickman_figura.ESTILOS (dict) o None = silueta lisa
        self.caras = []        # (t0, t1, expresion): la ultima que cubre t gana
        self.voz = []          # (t0, envolvente a 100 Hz en [0, 1]): la boca abre con el volumen
        self.sigue = []
        self.estilos = [(0., estilo)]   # vestirse cambia el vestuario desde un tiempo
        self.fijos = None      # brazos fijos al caminar (carga algo con las dos manos)
        self.ingravido = None  # (t0, alto): en el espacio flota a 'alto' sobre el suelo, se mece y se ladea
        self.giros = []        # (t0, t1, vueltas): gira sobre su cadera (gravedad cero)

    # --- coordenadas: el mundo vs el espacio canonico (mirando a la derecha) ---
    def c(self, x): return x if self.sentido == 1 else 2 * self.eje - x
    def m(self, x): return self.c(x)   # el espejo es su propia inversa

    def _claves(self, claves):
        """claves = [(duracion, pose)]: pose completa en espacio canonico; interpola por angulos (performance.sample)"""
        ks = [(self.t, self.p)]; t = self.t
        for d, p in claves: t += d; ks.append((t, alcanza(p)))
        sent, eje = self.sentido, self.eje
        self.segs.append((self.t, t, lambda tt, ks=ks: sample(tt, ks), sent, eje)); self.t, self.p = t, ks[-1][1]
        return self

    def _con(self, **cambios):
        p = dict(self.p); p.update(cambios); return p

    def _mano(self, hip, torso, mano, otra=None, head=0, feet=None):
        """pose con la mano cercana en un objetivo (canonico); truena si no alcanza"""
        feet = feet or self.p["feet"]
        return aimed(hip, torso, mano, otra or self._mano_reposo(hip, torso), feet, head=head)

    @staticmethod
    def _mano_reposo(hip, torso):
        return (hip[0] - 2, hip[1] + 4)   # el brazo cuelga a un lado (con (-14, -4) quedaba la mano en la cadera, "en jarra")

    # --- acciones ---
    def espera(self, d):
        return self._claves([(d, self.p)])

    def camina(self, hasta, v=V, brazo=None, cuerpo=None):
        """camina hasta x (mundo); si esta detras, primero voltea. brazo=(sup, ante): brazo cercano fijo (sostiene algo);
        cuerpo=dict(arms=4 angulos, torso=..): brazos y torso fijos (empujar)"""
        if cuerpo: brazo = None
        elif brazo is None and self.fijos: cuerpo = dict(arms=self.fijos)
        if (hasta - self.p_x()) * self.sentido < 0: self.voltea()
        x0 = self.p["hip"][0]; ini = (self.p["feet"][0][0], self.p["feet"][1][0]); meta = self.c(hasta)
        ta, tb = self.t, self.t + _duracion(self.t, abs(meta - x0), v)

        def f(t, ta=ta, tb=tb, x0=x0, ini=ini, brazo=brazo):
            s, p = caminar(t, ta, tb, x0, v, ini=ini)
            if brazo or cuerpo:
                p = _cuerpo(p, cuerpo) if cuerpo else dict(p, arms=(*brazo, *p["arms"][2:])); s2 = sample(0, [(0, p)])
                s2["foot_pitch"], s2["farfoot_pitch"] = s["foot_pitch"], s["farfoot_pitch"]; s = s2
            return s
        fin = tb + .45
        self.segs.append((ta, fin, f, self.sentido, self.eje))
        self.pasos += [t for t in pasos_tiempos(ta, tb, x0, v, ini)]
        p = dict(caminar(fin, ta, tb, x0, v, ini=ini)[1])
        if brazo: p["arms"] = (*brazo, *p["arms"][2:])
        if cuerpo: p = _cuerpo(p, cuerpo)
        self.t, self.p = fin, p
        return self

    def p_x(self): return self.m(self.p["hip"][0])

    def voltea(self):
        """se da la vuelta: junta los brazos, cambia de sentido y los suelta; nada se mueve en el mundo (los pies quedan donde estaban)"""
        self._claves([(.18, self._con(arms=(92, 96, 88, 98), head=0, torso=-90))])
        hw = self.m(self.p["hip"][0]); pies = [self.m(f[0]) for f in self.p["feet"]]
        self.sentido *= -1; self.eje = hw
        self.p = dict(self.p, hip=(self.c(hw), self.p["hip"][1]), feet=tuple((self.c(x), SUELO) for x in pies))
        return self._claves([(.2, self._con(arms=(92, 98, 88, 100)))])

    def _agachado(self, mx, y, *otros):
        """cadera y torso con los que la mano alcanza (mx, y) y los demas puntos sin mover los pies (busca de lo mas erguido a lo mas bajo)"""
        hx = self.p["hip"][0]
        for hy in (748., 756., 764., 772.):
            for tor in (-40, -34, -28, -22, -16):
                for dx in (0, 8, 16, 24, -8):
                    try:
                        for yy in (y, *otros): self._mano((hx + dx, hy), tor, (mx, yy))
                        if all(math.dist((hx + dx, hy), f) > abs(THIGH - SHIN) + 2 for f in self.p["feet"]): return (hx + dx, hy), tor
                    except ValueError:
                        pass
        raise ValueError(f"no alcanza ({mx:.0f}, {y:.0f}) desde la cadera en x={hx:.0f}: acercate (~90 unidades delante)")

    def recoge(self, obj, x, y=SUELO - 6):
        """se agacha, toma el objeto (x, y en el mundo) con la mano cercana y se levanta con el"""
        hip = self.p["hip"]; mx = self.c(x)
        ag, tor = self._agachado(mx, y, y - 8, y - 14)
        self._claves([(.35, self._con(head=22, torso=-80)),
                      (.55, self._mano(ag, tor, (mx, y - 8), head=34)),
                      (.25, self._mano(ag, tor, (mx, y), head=34))])
        self.eventos.append((self.t, "toma", obj, "hand"))
        return self._claves([(.2, self._mano(ag, tor, (mx - 4, y - 14), head=30)),
                             (.6, self._mano((hip[0], 671.), -88, (hip[0] + 40, 640.), head=10))])

    def toma(self, obj, x, y):
        """toma un objeto al alcance sin agacharse (sentado a la mesa, de un estante): la mano va al objeto y regresa con el"""
        hip = self.p["hip"]; mx = self.c(x); sh = self._hombro(hip, -84)
        for tor in (-84, -74, -64, -54):   # algo a la altura de la mesa: se inclina lo justo para alcanzarlo
            try: p = self._mano(hip, tor, (mx, y), head=16); break
            except ValueError:
                if tor == -54: raise
        self._claves([(.5, p)])
        self.eventos.append((self.t, "toma", obj, "hand"))
        return self._claves([(.45, self._mano(hip, -90, (sh[0] + 40, sh[1] + 70), head=6))])

    def pon(self, obj, x, y):
        """pone lo que trae en (x, y) del mundo sin agacharse y regresa la mano"""
        hip = self.p["hip"]
        self._claves([(.5, self._mano(hip, -84, (self.c(x), y), head=16))])
        self.eventos.append((self.t, "deja", obj, (x, y - self.nivel())))
        return self._claves([(.45, dict(self._reposo(6), hip=hip, torso=self.p["torso"] if hip[1] > 700 else -90))])

    def mira(self, d=1.2):
        """acerca la mano (con lo que tenga) a la cara y la mira"""
        hip = self.p["hip"]; sh = (hip[0], hip[1] - 107)
        return self._claves([(.45, self._mano((hip[0] - 3, hip[1]), -93, (sh[0] + 58, sh[1] + 14), head=24)),
                             (d, self._mano((hip[0] - 3, hip[1]), -93, (sh[0] + 60, sh[1] + 10), head=27)),
                             (.4, self._mano(hip, -89, (hip[0] + 40, 640.), head=6))])

    def senala(self, x, y, d=1.0):
        """estira el brazo hacia un punto del mundo y lo mira"""
        hip = self.p["hip"]; sh = (hip[0] + 3, hip[1] - 107); dx, dy = self.c(x) - sh[0], y - sh[1]; L = math.hypot(dx, dy) or 1
        mano = (sh[0] + dx / L * 106, sh[1] + dy / L * 106); cab = max(-25, min(25, math.degrees(math.atan2(dy, dx))))
        return self._claves([(.35, self._mano(hip, -88, mano, head=cab)), (d, self._mano(hip, -88, mano, head=cab)),
                             (.4, self._mano(hip, -90, (hip[0] + 40, 640.), head=0))])

    def saluda(self, veces=3):
        """levanta el brazo y mueve la mano de lado a lado"""
        arr = dict(self.p); cl = [(.3, self._con(arms=(-75, -95, *self.p["arms"][2:]), head=-4))]
        for i in range(veces * 2): cl.append((.22, self._con(arms=(-75, -60 if i % 2 == 0 else -125, *self.p["arms"][2:]), head=-4)))
        cl.append((.35, arr))
        return self._claves(cl)

    def sienta(self, x_asiento, y_asiento):
        """se sienta: la cadera baja y va hacia atras al asiento; los pies NO se mueven (quedan adelante del asiento)"""
        hip = self.p["hip"]; asiento = (self.c(x_asiento), y_asiento - 4); pies = self.p["feet"]
        medio = ((hip[0] + asiento[0]) / 2, (hip[1] + asiento[1]) / 2 + 10)
        return self._claves([(.35, pose(medio, -72, (80, 60, 95, 70), pies, head=14)),
                             (.45, pose(asiento, -96, (78, 20, 84, 30), pies, head=4)),
                             (.3, pose(asiento, -97, (75, 18, 82, 28), pies, head=2))])

    def levanta(self):
        """se levanta del asiento: inclina el torso, empuja con las piernas y la cadera queda sobre sus pies (que no se mueven)"""
        pies = self.p["feet"]; x = (pies[0][0] + pies[1][0]) / 2
        return self._claves([(.35, self._con(torso=-62, head=18)),
                             (.5, pose((x - 6, 676.), -82, (95, 100, 88, 100), pies, head=8)),
                             (.3, pose((x - 2, 671.), -90, (92, 98, 88, 100), pies, head=0))])

    def levanta_objeto(self, d=1.2):
        """levanta lo que trae en la mano por encima de la cabeza (la linterna alumbra)"""
        hip = self.p["hip"]
        return self._claves([(.4, self._mano(hip, -92, (hip[0] + 40, hip[1] - 200), head=-16)), (d, self._mano(hip, -92, (hip[0] + 42, hip[1] - 203), head=-18)),
                             (.45, self._mano(hip, -89, (hip[0] + 40, 640.), head=4))])

    def deja(self, obj, x, y=SUELO - 6):
        """se agacha y deja el objeto en (x, y) del mundo; luego se levanta"""
        hip = self.p["hip"]; mx = self.c(x); ag, tor = self._agachado(mx, y - 4, y - 24)
        self._claves([(.6, self._mano(ag, tor, (mx, y - 4), head=30))])
        self.eventos.append((self.t, "deja", obj, (x, y - self.nivel())))
        return self._claves([(.25, self._mano(ag, tor, (mx - 8, y - 24), head=28)),
                             (.55, pose((hip[0], 671.), -90, (92, 98, 88, 100), self.p["feet"], head=0))])

    def guarda(self, obj):
        """se guarda el objeto en la bolsa de atras: la mano va a la cadera y regresa vacia"""
        hip = self.p["hip"]
        self._claves([(.45, self._mano(hip, -90, (hip[0] - 22, hip[1] - 6), head=14))])
        self.eventos.append((self.t, "guarda", obj, None))
        return self._claves([(.4, pose(hip, -90, (92, 98, 88, 100), self.p["feet"], head=0))])

    def celebra(self, d=1.6):
        """brazos en V hacia arriba"""
        return self._claves([(.3, self._con(head=-6)), (.5, self._con(arms=(-48, -58, -132, -122), head=-10, torso=-92)),
                             (d, self._con(arms=(-50, -60, -130, -120), head=-12, torso=-91))])

    def cara(self, expr, d=None):
        """pone una expresion desde ahora (d segundos, o hasta que otra la cambie) sin gastar tiempo: se combina con cualquier accion"""
        self.caras.append((self.t, self.t + d if d else 1e9, expr)); return self

    def dice(self, envolvente, gesto=True):
        """habla: la boca sigue la envolvente de su voz (100 Hz) y, si gesto, manotea mientras habla"""
        d = len(envolvente) / 100; self.voz.append((self.t, envolvente))
        return self.habla(d) if gesto else self.espera(d)

    def cara_en(self, t):
        """(expresion, apertura de la boca 0-1, ojo cerrado) en t"""
        expr = next((e for t0, t1, e in reversed(self.caras) if t0 <= t < t1), "neutro"); boca = 0.
        for t0, env in self.voz:
            k = int((t - t0) * 100)
            if 0 <= k < len(env): boca = float(env[k])
        per = 3.3 + (sum(map(ord, self.nombre)) % 100) / 90
        return expr, boca, (t + per * .37) % per < .13

    def espera_hasta(self, t):
        return self.espera(t - self.t) if t > self.t + 1e-6 else self

    def _hombro(self, hip=None, torso=-90):
        return polar(hip or self.p["hip"], TORSO, torso)

    def _reposo(self, head=0):
        hip = self.p["hip"]; return pose((hip[0], 671.), -90, (92, 98, 88, 100), self.p["feet"], head=head)

    def _icono(self, t0, t1, sim): self.iconos.append((t0, t1, sim))

    # --- moverse ---
    def corre(self, hasta, v=330.):
        """corre hasta x (mundo): apoyos cortos con fase de vuelo; frena y junta los pies"""
        if (hasta - self.p_x()) * self.sentido < 0: self.voltea()
        x0 = self.p["hip"][0]; ini = (self.p["feet"][0][0], self.p["feet"][1][0])
        ta = self.t; tb = ta + _duracion(ta, abs(self.c(hasta) - x0), v); ap = apoyos(ta, tb, x0, v)
        fin = tb + .45
        self.segs.append((ta, fin, lambda t: correr(t, ta, tb, x0, v, ini, ap)[0], self.sentido, self.eje))
        self.pasos += [tm - AP / 2 for _, tm, _ in ap]
        self.t, self.p = fin, correr(fin, ta, tb, x0, v, ini, ap)[1]
        return self

    def salta(self, dx=70., alto=80.):
        """se agacha (brazos atras), se impulsa, vuela en parabola con las piernas encogidas y aterriza amortiguando"""
        hx = self.p["hip"][0]; pies = self.p["feet"]
        self._claves([(.3, pose((hx - 4, 735.), -66, (130, 150, 125, 150), pies, head=14)),
                      (.12, pose((hx + 6, 676.), -84, (-40, -60, -50, -70), pies, head=-6))])
        t0, x0, T = self.t, hx + 6, .32 + alto / 400

        def vuelo(t, u=None):
            u = min(1, max(0, (t - t0) / T)); h = (x0 + dx * u, 676 - alto * 4 * u * (1 - u)); e = 22 * math.sin(math.pi * u)
            return pose(h, -84, (-40, -60, -50, -70), ((h[0] + 12 + e * .5, h[1] + 140 - e), (h[0] - 10 + e * .3, h[1] + 138 - e)), head=-4)
        self.segs.append((t0, t0 + T, lambda t: sample(0, [(0, vuelo(t))]), self.sentido, self.eje))
        self.t = t0 + T; x1 = x0 + dx; pies = ((x1 + 12, SUELO), (x1 - 10, SUELO)); self.p = dict(vuelo(self.t), feet=pies)
        self.sonidos.append((self.t, "aterriza")); self.pasos.append(self.t)
        return self._claves([(.16, pose((x1 - 2, 738.), -68, (60, 10, 70, 20), pies, head=10)),
                             (.35, pose((x1, 671.), -90, (92, 98, 88, 100), pies))])

    def _sentado(self, hx, pies, head=8, manos=True):
        """sentado en el piso: cadera en el suelo, rodillas arriba, manos en las rodillas"""
        hip = (hx, 792.); tor = -100; sh = self._hombro(hip, tor)
        if not manos: return pose(hip, tor, (92, 98, 88, 100), pies, head=head)
        return self._mano(hip, tor, (hip[0] + 64, 734.), (hip[0] + 56, 740.), head=head, feet=pies)

    def cae(self):
        """se resbala: un pie se le va adelante, manotea y cae sentado con las manos atras en el piso"""
        hx = self.p["hip"][0]; pies = self.p["feet"]
        self._claves([(.18, pose((hx - 6, 690.), -100, (-60, -30, -120, -90), ((hx + 40, SUELO - 10), pies[1]), head=-14))])
        hip = (hx - 30, 790.); pies = ((hx + 90, SUELO), (hx + 70, SUELO))
        self._claves([(.3, self._mano(hip, -112, (hx - 64, 800.), (hx - 70, 800.), head=6, feet=pies))])
        self.sonidos.append((self.t - .03, "golpe")); self._icono(self.t, self.t + 1.1, "!")
        return self._claves([(.6, self._mano(hip, -110, (hx - 62, 800.), (hx - 68, 800.), head=12, feet=pies))])

    def sienta_piso(self):
        """se agacha y se sienta en el piso; los pies no se mueven"""
        pies = self.p["feet"]; fx = (pies[0][0] + pies[1][0]) / 2
        return self._claves([(.45, pose((fx - 14, 748.), -55, (20, 0, 25, 5), pies, head=14)),
                             (.4, self._sentado(fx - 75, pies))])

    def levanta_piso(self):
        """del piso: junta los pies, se inclina adelante, pasa la cadera sobre los pies (en cuclillas) y se para"""
        hx = self.p["hip"][0]; pies = ((hx + 70, SUELO), (hx + 56, SUELO)); fx = hx + 63
        return self._claves([(.35, self._sentado(hx, pies)),
                             (.45, pose((hx + 20, 780.), -45, (60, 40, 70, 50), pies, head=16)),
                             (.4, pose((fx - 16, 748.), -50, (40, 20, 45, 25), pies, head=12)),
                             (.5, pose((fx - 2, 671.), -90, (92, 98, 88, 100), pies, head=0))])

    def acuesta(self):
        """se acuesta boca arriba (si esta de pie, primero se sienta en el piso): la cabeza atras, las piernas estiradas"""
        if self.p["hip"][1] < 770: self.sienta_piso()
        hx = self.p["hip"][0]
        return self._claves([(.6, pose((hx - 10, 795.), -150, (60, 20, 70, 30), ((hx + 110, SUELO), (hx + 100, SUELO)), head=10)),
                             (.5, pose((hx - 4, 801.), -180, (6, 4, 10, 6), ((hx + 135, 810.), (hx + 128, 812.)), head=0))])

    def duerme(self, d=2.):
        self._icono(self.t, self.t + d, "Z"); return self.espera(d)

    def despierta(self):
        """se incorpora sentado y se estira con los brazos arriba"""
        hx = self.p["hip"][0] + 4; pies = ((hx + 90, SUELO), (hx + 76, SUELO)); self._icono(self.t + .3, self.t + 1.2, "!")
        return self._claves([(.6, self._sentado(hx, pies, manos=False)),
                             (.4, pose((hx, 792.), -96, (-70, -80, -110, -100), pies, head=-12)), (.6, pose((hx, 792.), -95, (-72, -84, -108, -96), pies, head=-14)),
                             (.4, self._sentado(hx, pies))])

    # --- con objetos ---
    def empuja(self, obj, cara_x, hasta, v=70.):
        """se pone frente a la cara del objeto (cara_x, mundo), se inclina, apoya las manos y lo empuja hasta que la cara llega a 'hasta'"""
        d = 1 if hasta > cara_x else -1; DX = 102
        self.camina(cara_x - d * DX)
        if self.sentido != d: self.voltea()
        hip = (self.p["hip"][0], 721.); mx = self.c(cara_x)
        cont = self._mano(hip, -60, (mx, 728.), (mx - 4, 734.), head=8)
        self._claves([(.45, cont), (.25, cont)])
        self.eventos.append((self.t, "empuja", obj, None)); self.sonidos.append((self.t, "arrastra"))
        self.camina(hasta - d * DX, v=v, cuerpo=dict(arms=cont["arms"], torso=-60, head=8, baja=50))
        self.eventos.append((self.t, "suelta", obj, None))
        return self._claves([(.5, self._reposo())])

    def punto_atrapa(self):
        """donde estara la mano (mundo) cuando atrape: arriba y adelante"""
        hip = self.p["hip"]; return (self.m(hip[0] + 52), hip[1] - 150)

    def lanza(self, obj, dest, dur=.8, alto=120.):
        """echa el brazo atras y lanza lo que trae a dest (mundo) en parabola; self.llega = cuando llega"""
        hip = self.p["hip"]
        self._claves([(.35, self._mano(hip, -96, (hip[0] - 50, hip[1] - 130), head=-6)),
                      (.14, self._mano(hip, -84, (hip[0] + 70, hip[1] - 172), head=-10))])
        self.eventos.append((self.t, "lanza", obj, (dest, dur, alto))); self.sonidos.append((self.t, "tira")); self.llega = self.t + dur
        return self._claves([(.45, self._reposo())])

    def atrapa(self, obj, t_llega):
        """sube la mano a punto_atrapa() justo a tiempo, la atrapa y la baja"""
        hip = self.p["hip"]; mano = (hip[0] + 52, hip[1] - 150)
        if t_llega - .45 < self.t: raise ValueError(f"no le da tiempo de atrapar: ocupado hasta {self.t:.2f} s")
        self.espera_hasta(t_llega - .45)
        self._claves([(.45, self._mano(hip, -92, mano, head=-14))])
        self.eventos.append((self.t, "toma", obj, "hand")); self.sonidos.append((self.t, "atrapa"))
        return self._claves([(.25, self._mano(hip, -90, (mano[0] - 4, mano[1] + 12), head=-10)),
                             (.45, self._mano(hip, -89, (hip[0] + 40, 640.), head=4))])

    def bebe(self, d=1.4):
        """lleva el vaso (o lo que traiga) a la boca, echa la cabeza atras y lo baja"""
        hip = self.p["hip"]; sh = self._hombro(hip, -92)
        return self._claves([(.5, self._mano(hip, -92, (sh[0] + 26, sh[1] - 22), head=-14)),
                             (d, self._mano(hip, -93, (sh[0] + 24, sh[1] - 26), head=-22)),
                             (.45, self._mano(hip, -89, (hip[0] + 40, 640.), head=4))])

    # --- emociones y gestos (los pies no se mueven) ---
    def piensa(self, d=1.8):
        """mano en la barbilla, el otro brazo la sostiene, mira arriba"""
        hip = self.p["hip"]; sh = self._hombro(hip, -91); self._icono(self.t + .4, self.t + .4 + d, "?")
        return self._claves([(.45, self._mano(hip, -91, (sh[0] + 22, sh[1] - 24), (sh[0] + 16, sh[1] + 50), head=-10)),
                             (d, self._mano(hip, -91, (sh[0] + 21, sh[1] - 22), (sh[0] + 16, sh[1] + 50), head=-16)), (.4, self._reposo())])

    def triste(self, d=1.8):
        """hombros caidos, cabeza abajo, se encorva despacio"""
        hip = self.p["hip"]; b = pose((hip[0], 678.), -82, (96, 100, 92, 102), self.p["feet"], head=38)
        return self._claves([(.7, b), (d, dict(b, head=42)), (.6, self._reposo())])

    def sorpresa(self, d=1.):
        """brinquito hacia atras con las manos junto a la cara"""
        hx = self.p["hip"][0]; hip = (hx - 6, 671.); sh = self._hombro(hip, -98); self._icono(self.t, self.t + d + .2, "!")
        b = self._mano(hip, -98, (sh[0] + 30, sh[1] - 36), (sh[0] + 20, sh[1] - 40), head=-14)
        return self._claves([(.14, b), (d, dict(b, head=-10)), (.45, self._reposo())])

    def enojo(self, d=1.8):
        """manos en la cintura, inclinado adelante, la cabeza se sacude"""
        hip = self.p["hip"]; self._icono(self.t + .3, self.t + .3 + d, "#")
        b = self._mano(hip, -86, (hip[0] + 14, hip[1] - 8), (hip[0] - 8, hip[1] - 10), head=10)
        cl = [(.3, b)] + [(.2, dict(b, head=4 if i % 2 else 14)) for i in range(int(d / .2))]
        return self._claves(cl + [(.4, self._reposo())])

    def asiente(self, veces=2):
        b = self._con(); cl = [(.2, dict(b, head=22 if i % 2 == 0 else 0)) for i in range(veces * 2)]
        return self._claves(cl + [(.2, dict(b, head=0))])

    def niega(self, veces=3):
        """en perfil: la cabeza va de un lado a otro (adelante y atras) rapido"""
        b = self._con(); cl = [(.16, dict(b, head=12 if i % 2 == 0 else -10)) for i in range(veces * 2)]
        return self._claves(cl + [(.18, dict(b, head=0))])

    def habla(self, d=2.):
        """manotea al hablar: la mano cercana se abre adelante en dos alturas, la cabeza acompana"""
        hip = self.p["hip"]; sh = self._hombro(hip, -90)
        a = self._mano(hip, -90, (sh[0] + 56, sh[1] + 44), head=-4); b = self._mano(hip, -90, (sh[0] + 42, sh[1] + 70), head=2)
        cl = [(.45, a if i % 2 == 0 else b) for i in range(max(2, int(d / .45)))]
        return self._claves(cl + [(.35, self._reposo())])

    def rie(self, d=1.6):
        """mano en la panza, el cuerpo rebota y la cabeza se va atras"""
        hip = self.p["hip"]; self._icono(self.t + .2, self.t + .2 + d, "ja")
        cl = [(.18, self._mano(hip, -84 if i % 2 else -95, (hip[0] + 18, hip[1] - 45), head=-8 if i % 2 else -20)) for i in range(int(d / .18))]
        return self._claves(cl + [(.4, self._reposo())])

    # --- entre dos ---
    def _junta(self, otro):
        """los dos empiezan al mismo tiempo y se miran"""
        t = max(self.t, otro.t)
        for a, b in ((self, otro), (otro, self)):
            a.espera_hasta(t)
            if (b.p_x() - a.p_x()) * a.sentido < 0: a.voltea()
        t = max(self.t, otro.t); self.espera_hasta(t); otro.espera_hasta(t)
        return (self.p_x() + otro.p_x()) / 2, abs(self.p_x() - otro.p_x())

    def da(self, otro, obj):
        """le da a otro lo que trae: los dos estiran la mano al punto medio y pasa de una mano a la otra"""
        mid, D = self._junta(otro)
        if not 90 <= D <= 185: raise ValueError(f"para dar, separados 90-185 (estan a {D:.0f})")
        for a, dd in ((self, -5), (otro, 5)):
            hip = a.p["hip"]; dd *= 1 if otro.p_x() > self.p_x() else -1
            a._claves([(.55, a._mano(hip, -88, (a.c(mid + dd), 632.), head=10)), (.25, a._mano(hip, -88, (a.c(mid + dd), 632.), head=10))])
        otro.eventos.append((otro.t - .12, "toma", obj, "hand"))
        self._claves([(.45, self._reposo())]); hip = otro.p["hip"]
        otro._claves([(.45, otro._mano(hip, -89, (hip[0] + 40, 640.), head=4))])
        return self

    def abraza(self, otro, d=1.6):
        """se abrazan: se inclinan uno hacia el otro y los brazos rodean la espalda del otro"""
        mid, D = self._junta(otro)
        if not 55 <= D <= 95: raise ValueError(f"para abrazar, separados 55-95 (estan a {D:.0f}): acercalos con camina")
        for a in (self, otro):
            hip = a.p["hip"]; b = a._mano(hip, -80, (hip[0] + D * .85, hip[1] - 108), (hip[0] + D * .75, hip[1] - 100), head=14)
            a._claves([(.5, b), (d, dict(b, head=18)), (.5, a._reposo())])
        return self

    def choca(self, otro):
        """chocan las manos arriba en el punto medio (aplauso al contacto)"""
        mid, D = self._junta(otro)
        if not 90 <= D <= 140: raise ValueError(f"para chocar, separados 90-140 (estan a {D:.0f})")
        for a, dd in ((self, -4), (otro, 4)):
            hip = a.p["hip"]; dd *= 1 if otro.p_x() > self.p_x() else -1
            a._claves([(.25, a._mano(hip, -92, (a.c(mid + dd) - 20, 520.), head=-8)), (.12, a._mano(hip, -88, (a.c(mid + dd), 488.), head=-10)),
                       (.18, a._mano(hip, -88, (a.c(mid + dd), 490.), head=-10)), (.45, a._reposo())])
        self.sonidos.append((self.t - .63, "aplauso"))
        return self

    # --- vehiculos y muebles (capas: el render decide que tapa a quien por la profundidad z) ---
    def sube(self, obj, x_asiento, y_asiento):
        """se sube al vehiculo: llega a la puerta, mete la cadera al asiento (desde ahi se dibuja DENTRO: solo se ve por la ventana)
        y pone las manos en el volante"""
        self.camina(x_asiento + 6)
        if self.sentido != 1: self.voltea()
        hip = (self.c(x_asiento), y_asiento); pies = ((hip[0] + 78, y_asiento + 70), (hip[0] + 68, y_asiento + 72))
        self.eventos.append((self.t + .15, "sube", obj, None)); self.sonidos.append((self.t + .2, "puerta"))
        return self._claves([(.5, pose(((self.p["hip"][0] + hip[0]) / 2, y_asiento - 20), -80, (60, 40, 70, 50), self.p["feet"], head=10)),
                             (.4, self._volante(hip, pies))])

    def _volante(self, hip, pies, head=0):
        return self._mano(hip, -98, (hip[0] + 74, hip[1] - 78), (hip[0] + 70, hip[1] - 74), head=head, feet=pies)

    def maneja(self, obj, hasta, v=260.):
        """maneja hacia adelante: el vehiculo va pegado a la cadera (evento lleva) con arranque y frenado suaves"""
        x0 = self.p["hip"][0]; dist = self.c(hasta) - x0
        if dist <= 0: raise ValueError("maneja solo hacia adelante (voltea el vehiculo en la escena)")
        ta = self.t + .3; tb = ta + _duracion(ta, dist, v); base = self.p; self.sonidos.append((self.t, "motor"))
        self.eventos.append((ta, "lleva", obj, None))

        def f(t, ta=ta, tb=tb):
            dx = raiz(t, ta, tb, 0, v); b = math.sin(t * 23) * .8 * min(1, suave((t - ta) / .3), suave((tb - t) / .3))
            p = dict(base, hip=(base["hip"][0] + dx, base["hip"][1] + b), feet=tuple((fx + dx, fy + b) for fx, fy in base["feet"]),
                     head=base["head"] + 3 * min(1, suave((t - ta) / .4)) - 3 * suave((t - tb + .3) / .4))
            return sample(0, [(0, p)])
        self.segs.append((self.t, tb + .3, f, self.sentido, self.eje)); self.t = tb + .3
        self.eventos.append((self.t, "suelta", obj, None))
        dx = raiz(tb, ta, tb, 0, v); self.p = dict(base, hip=(base["hip"][0] + dx, base["hip"][1]), feet=tuple((fx + dx, fy) for fx, fy in base["feet"]))
        return self

    def baja(self, obj):
        """se baja: saca las piernas, se para junto a la puerta (desde ahi se dibuja fuera, delante del vehiculo)"""
        hx = self.p["hip"][0]; pies = ((hx + 16, SUELO), (hx - 6, SUELO))
        self._claves([(.4, pose((hx + 4, self.p["hip"][1]), -84, (60, 40, 70, 50), ((hx + 60, SUELO), (hx + 44, SUELO)), head=6))])
        self.eventos.append((self.t, "baja", obj, None)); self.sonidos.append((self.t + .3, "puerta"))
        return self._claves([(.5, pose((hx + 6, 700.), -70, (80, 60, 85, 70), pies, head=10)), (.45, pose((hx + 4, 671.), -90, (92, 98, 88, 100), pies))])

    def acuesta_cama(self, x_borde, y_colchon, cobija=True):
        """se sienta en la orilla de la cama (x_borde, y_colchon), sube las piernas y se acuesta boca arriba con la cabeza hacia
        atras (la cabecera va detras de el); cobija=True lo tapa hasta el pecho"""
        self.camina(x_borde + 6)
        self.sienta(x_borde, y_colchon + 4); hx = self.p["hip"][0]
        y = y_colchon - 9; pies = ((hx + 143, y_colchon - 7), (hx + 140, y_colchon - 5))   # piernas casi derechas (si no, la rodilla sube)
        self._claves([(.45, pose((hx, y), -110, (100, 80, 105, 85), ((hx + 90, y_colchon - 30), (hx + 80, y_colchon - 26)), head=6)),
                      (.55, pose((hx - 2, y), -178, (6, 4, 10, 6), pies, head=0))])
        if cobija: self.tapado.append([self.t, None, (self.m(hx - 75), self.m(hx + 145), y_colchon)])
        return self

    def levanta_cama(self):
        """se destapa, se sienta en la orilla con los pies al piso y se para"""
        if self.tapado and self.tapado[-1][1] is None: self.tapado[-1][1] = self.t + .25
        hx, y = self.p["hip"]; pies = ((hx + 64, SUELO), (hx + 50, SUELO))
        self._claves([(.55, pose((hx, y + 4), -100, (70, 50, 75, 55), ((hx + 100, y + 10), (hx + 92, y + 12)), head=8)),
                      (.45, pose((hx + 4, y + 8), -96, (80, 60, 85, 65), pies, head=6))])
        return self.levanta()

    # --- escaleras (el piso de arriba es un nivel: las acciones siguientes se escriben igual y se dibujan mas arriba) ---
    def nivel(self): return self.niveles[-1][1]

    def escalera(self, x_ini, n, huella=50., peralte=30., baja=False, paso=.42):
        """sube (o baja) n escalones que empiezan en x_ini (mundo, la orilla del primero) hacia donde mira: un pie por escalon,
        alternados, cadera que sube con ellos e inclinada; arriba (abajo) junta los pies y el nivel cambia"""
        if (x_ini - self.p_x()) * self.sentido < 0: self.voltea()
        self.camina(x_ini - self.sentido * 34)
        if (x_ini - self.p_x()) * self.sentido < 0: self.voltea()
        sg = -1 if baja else 1; x0 = self.c(x_ini); pies = [self.p["feet"][0], self.p["feet"][1]]
        objetivos = [(x0 + (i + .5) * huella, SUELO - sg * (i + 1) * peralte) for i in range(n)]
        fin = (x0 + n * huella + 22, SUELO - sg * n * peralte); objetivos += [fin, (fin[0] - 22, fin[1])]
        ta = self.t; T = paso * len(objetivos); hx0 = self.p["hip"][0]; hx1 = fin[0] - 10
        movs = []; act = [list(pies[0]), list(pies[1])]
        for k, o in enumerate(objetivos):
            pie = k % 2; movs.append((ta + k * paso, ta + (k + 1) * paso, pie, tuple(act[pie]), o)); act[pie] = list(o)

        def f(t):
            fe = [pies[0], pies[1]]
            for t0, t1, pie, a, b in movs:
                if t >= t1: fe[pie] = b
                elif t > t0:
                    q = suave((t - t0) / (t1 - t0)); alto = 16 + max(0., a[1] - b[1])
                    fe[pie] = (a[0] + (b[0] - a[0]) * q, a[1] + (b[1] - a[1]) * q - alto * math.sin(math.pi * q))
            hx = (fe[0][0] + fe[1][0]) / 2 + 6   # la cadera va entre los dos pies (si va por su cuenta se adelanta y no alcanza)
            hy = min(f_[1] for f_ in fe) - 144 if not baja else max(f_[1] for f_ in fe) - 150
            hy = max(hy, max(f_[1] - math.sqrt(max(0, (THIGH + SHIN - .6) ** 2 - (hx - f_[0]) ** 2)) for f_ in fe) + .3)
            sw = math.sin(math.pi * (t - ta) / paso)
            return sample(0, [(0, pose((hx, hy), -84 if not baja else -92, (90 - 14 * sw, 100 - 10 * sw, 90 + 14 * sw, 100 + 8 * sw), tuple(fe), head=6 if not baja else 14))])
        self.segs.append((ta, ta + T, f, self.sentido, self.eje)); self.pasos += [t1 for _, t1, *_ in movs]; self.t = ta + T
        dy = n * peralte * sg; self.niveles.append((self.t, self.nivel() + dy))
        pies_fin = ((fin[0], SUELO), (fin[0] - 22, SUELO))   # en el nivel nuevo, el piso vuelve a ser SUELO
        self.p = pose((hx1, 671.), -90, (92, 98, 88, 100), pies_fin)
        return self._claves([(.3, self.p)])

    # --- vehiculos: dar la vuelta y bicicleta ---
    def _gira_en(self, pivote_w):
        """voltea el cuerpo y lo refleja alrededor de pivote_w (mundo) sin pasar por poses: para cuando el vehiculo da la vuelta"""
        hw = 2 * pivote_w - self.m(self.p["hip"][0]); pies = [2 * pivote_w - self.m(f[0]) for f in self.p["feet"]]; ys = [f[1] for f in self.p["feet"]]
        self.sentido *= -1; self.eje = hw
        self.p = dict(self.p, hip=(self.c(hw), self.p["hip"][1]), feet=tuple((self.c(x), y) for x, y in zip(pies, ys)))

    def da_vuelta(self, obj, d=.9):
        """el vehiculo da la vuelta en U en su lugar (de perfil: se angosta, se voltea y se abre); el conductor queda del otro lado"""
        self.espera(d / 2); t = self.t; hw = self.p_x()
        self.eventos.append((t, "gira", obj, (hw, d))); self.sonidos.append((t - d / 2, "motor"))
        self._gira_en(hw)
        return self.espera(d / 2)

    def monta_bici(self, obj, x_sillin, y_sillin, x_manubrio, y_manubrio, pedal, r=24.):
        """se sube a la bici: pasa la pierna, se sienta en el sillin y pone las manos en el manubrio y los pies en los pedales
        (pedal = centro de los pedales, mundo)"""
        self.camina(x_sillin - self.sentido * 6)
        if self.sentido != 1: self.voltea()
        self._bici = (self.c(x_sillin) - self.c(x_sillin), y_sillin - 4, self.c(x_manubrio) - self.c(x_sillin), y_manubrio, self.c(pedal[0]) - self.c(x_sillin), pedal[1], r)
        hip = (self.c(x_sillin), y_sillin - 4)
        self.eventos.append((self.t + .3, "sube_bici", obj, None))
        self._claves([(.4, pose((hip[0] - 10, 700.), -70, (60, 30, 70, 40), self.p["feet"], head=6))])
        return self._claves([(.45, self._pose_bici(hip[0], 0.))])

    def _pose_bici(self, hx, fase):
        _, hy, mx, my, px, py, r = self._bici
        c = (hx + px, py); a = (c[0] + r * math.cos(fase), c[1] + r * math.sin(fase)); b = (c[0] - r * math.cos(fase), c[1] - r * math.sin(fase))
        return self._mano((hx, hy), -66, (hx + mx - 4, my + 2), (hx + mx - 8, my + 4), head=10, feet=(a, b))

    def pedalea(self, obj, hasta, v=240.):
        """pedalea hasta x (mundo, la cadera): la bici va pegada a la cadera y los pies giran con los pedales"""
        x0 = self.p["hip"][0]; dist = self.c(hasta) - x0
        if dist <= 0: raise ValueError("pedalea solo hacia adelante")
        ta = self.t; tb = ta + _duracion(ta, dist, v); self.eventos.append((ta, "lleva", obj, None))

        def f(t):
            dx = raiz(t, ta, tb, 0, v); return sample(0, [(0, self._pose_bici(x0 + dx, dx / 24.))])   # una vuelta de pedal por cada 2 pi r de avance
        self.segs.append((ta, tb, f, self.sentido, self.eje)); self.t = tb; self.eventos.append((tb, "suelta", obj, None))
        self.p = self._pose_bici(x0 + raiz(tb, ta, tb, 0, v), raiz(tb, ta, tb, 0, v) / 24.)
        return self

    def baja_bici(self, obj):
        """pone un pie en el suelo, pasa la pierna y se para junto a la bici"""
        hx = self.p["hip"][0]; pies = ((hx + 14, SUELO), (hx - 10, SUELO))
        self._claves([(.35, dict(self.p, feet=((hx + 30, SUELO), self.p["feet"][1])))])
        self.eventos.append((self.t, "baja_bici", obj, None))
        return self._claves([(.45, pose((hx + 2, 690.), -76, (70, 40, 75, 50), pies, head=6)), (.4, pose((hx + 2, 671.), -90, (92, 98, 88, 100), pies))])


    def estilo_en(self, t):
        return max((e for e in self.estilos if e[0] <= t), key=lambda e: e[0])[1]

    def _ciclo(self, d, periodo, f):
        """d segundos de un gesto ciclico: f(fase 0-1) -> pose canonica, 4 claves por ciclo"""
        cl = [(.35, f(0.))] + [(periodo / 4, f((k + 1) / 4 % 1)) for k in range(max(4, round(d / periodo * 4)))]
        return self._claves(cl)

    def _alcanza_punto(self, x, y, head=12, otra=None):
        """pose con la mano en (x, y) del mundo: de pie si alcanza; si no, agachado"""
        hip = self.p["hip"]; mx = self.c(x)
        for tor in (-88, -80, -70):
            try: return self._mano(hip, tor, (mx, y), otra, head=head)
            except ValueError: pass
        ag, tor = self._agachado(mx, y); return self._mano(ag, tor, (mx, y), head=30)

    def toca(self, obj, x, y, evento, d=.2):
        """estira la mano a (x, y) del mundo (boton, apagador, manija), registra el evento (prende, apaga) y regresa"""
        p0 = self.p; q = self._alcanza_punto(x, y)
        self._claves([(.45, q), (d, q)]); self.eventos.append((self.t, evento, obj, None)); self.sonidos.append((self.t, "clic"))
        return self._claves([(.4, p0)])

    def abre(self, obj, x, y, cierra=False):
        """toma la manija en (x, y) del mundo y jala (o empuja para cerrar): puerta, refrigerador, caja, cajon"""
        p0 = self.p; q = self._alcanza_punto(x, y, head=8)
        self._claves([(.45, q), (.12, q)]); self.eventos.append((self.t, "cierra" if cierra else "abre", obj, None)); self.sonidos.append((self.t, "puerta"))
        try: q2 = self._alcanza_punto(x - self.sentido * (-12 if cierra else 30), y, head=6)
        except ValueError: q2 = q
        return self._claves([(.3, q2), (.35, p0)])

    def mete(self, obj, x, y):
        """mete lo que trae en un contenedor (la boca en x, y del mundo): desaparece adentro"""
        p0 = self.p; self._claves([(.55, self._alcanza_punto(x, y, head=20))]); self.eventos.append((self.t, "guarda", obj, None))
        return self._claves([(.5, p0)])

    def saca(self, obj, x, y):
        """saca un objeto de un contenedor (x, y del mundo) y se queda con el en la mano"""
        p0 = self.p; self._claves([(.55, self._alcanza_punto(x, y, head=20))]); self.eventos.append((self.t, "toma", obj, "hand"))
        hip = p0["hip"]
        return self._claves([(.5, self._mano(hip, -89, (hip[0] + 40, 640.), head=4) if hip[1] < 700 else p0)])

    def carga(self, obj, x, y_centro):
        """se agacha, toma un objeto grande con las dos manos (por los lados, a media altura y_centro) y lo carga frente al pecho;
        camina con los brazos fijos hasta que lo deja (descarga)"""
        mx = self.c(x); hip = self.p["hip"]; ag, tor = self._agachado(mx, y_centro)
        try: q = self._mano(ag, tor, (mx - 6, y_centro), (mx + 6, y_centro), head=28)
        except ValueError: q = self._mano(ag, tor, (mx - 6, y_centro), head=28)
        self._claves([(.35, self._con(head=20, torso=-80)), (.5, q)])
        self.eventos.append((self.t, "toma", obj, "hand")); self.sonidos.append((self.t, "golpe_suave"))
        arriba = self._mano((hip[0], 674.), -90, (hip[0] + 48, 642.), (hip[0] + 54, 646.), head=4)
        self._claves([(.6, arriba)]); self.fijos = arriba["arms"]
        return self

    def descarga(self, obj, x, y_centro, y_suelo):
        """baja el objeto grande con las dos manos y lo deja en (x, y_suelo) del mundo"""
        mx = self.c(x); hip = self.p["hip"]; ag, tor = self._agachado(mx, y_centro)
        try: q = self._mano(ag, tor, (mx - 6, y_centro), (mx + 6, y_centro), head=26)
        except ValueError: q = self._mano(ag, tor, (mx - 6, y_centro), head=26)
        self._claves([(.6, q)])
        self.eventos.append((self.t, "deja", obj, (x, y_suelo - self.nivel()))); self.sonidos.append((self.t, "golpe_suave")); self.fijos = None
        return self._claves([(.55, pose((hip[0], 671.), -90, (92, 98, 88, 100), self.p["feet"], head=0))])

    def jala(self, obj, cara_x, hasta, v=80.):
        """se pone delante del objeto mirando al destino, lo toma por atras (cara_x = su orilla del lado del destino, mundo) y camina
        jalandolo hasta que esa orilla llega a 'hasta'"""
        d = 1 if hasta > cara_x else -1
        self.camina(cara_x + d * 48)
        if self.sentido != d: self.voltea()
        hip = self.p["hip"]; mano = (self.c(cara_x) + 6, 660.); agarre = self._mano((hip[0], 680.), -80, mano, head=-4)
        self._claves([(.4, self._con(head=-16)), (.4, agarre)])
        self.eventos.append((self.t, "empuja", obj, None)); self.sonidos.append((self.t, "arrastra"))
        self.camina(hasta + d * 48, v=v, cuerpo=dict(arms=agarre["arms"], torso=-80, head=-4, baja=9))
        self.eventos.append((self.t, "suelta", obj, None))
        return self._claves([(.5, self._reposo())])

    USOS = {   # mano cercana (centro rel. al hombro, amplitud x, y), mano lejana (o None = suelta), periodo, torso, cabeza
        "barrer": ((36, 90), (24, 0), (14, 60), (20, 0), .9, -78, 26), "teclear": ((60, 62), (3, 4), (54, 64), (3, -4), .26, -86, 18),
        "revolver": ((56, 62), (12, 8), None, None, .7, -84, 22), "lavar": ((55, 64), (12, 8), (50, 66), (-12, 8), .6, -80, 24),
        "guitarra": ((22, 70), (0, 12), (80, 44), (0, 3), .36, -90, 14), "cepillarse": ((26, -10), (8, 0), None, None, .26, -92, -4),
        "pintar": ((72, 12), (0, 30), None, None, .8, -90, 0), "martillar": ((60, 44), (0, -36), (56, 60), (0, 0), .45, -84, 20),
        "escribir": ((58, 66), (6, 3), (50, 70), (0, 0), .5, -84, 24), "aplaudir": ((44, 40), (10, 0), (50, 40), (-4, 0), .3, -90, -4),
    }

    def usa(self, modo, d=2.4):
        """gesto ciclico de uso de un objeto (USOS: barrer, teclear, revolver, lavar, guitarra, cepillarse, pintar, martillar,
        escribir, aplaudir): las manos dan vueltas o van y vienen alrededor de un punto; vale de pie o sentado"""
        c1, a1, c2, a2, per, tor, head = self.USOS[modo]; hip = self.p["hip"]; sh = self._hombro(hip, tor); p0 = self.p

        def f(q):
            w = 2 * math.pi * q; m1 = (sh[0] + c1[0] + a1[0] * math.cos(w), sh[1] + c1[1] + a1[1] * math.sin(w))
            m2 = None if c2 is None else (sh[0] + c2[0] + a2[0] * math.cos(w), sh[1] + c2[1] + a2[1] * math.sin(w))
            return self._mano(hip, tor, m1, m2, head=head)
        if modo == "aplaudir": self.sonidos.append((self.t + .5, "aplauso"))
        self._ciclo(d, per, f); return self._claves([(.35, p0)])

    def _gesto(self, cl, fin=.4):
        p0 = self.p; self._claves(cl); return self._claves([(fin, p0)])

    def lee(self, d=2.):
        """sostiene lo que trae (libro, carta) frente a la cara y mira abajo"""
        hip = self.p["hip"]; sh = self._hombro(hip, -90)
        a = self._mano(hip, -90, (sh[0] + 50, sh[1] + 34), (sh[0] + 46, sh[1] + 38), head=26)
        return self._gesto([(.45, a), (d, dict(a, head=30))])

    def telefono(self, d=2.):
        """se lleva el telefono a la oreja"""
        hip = self.p["hip"]; sh = self._hombro(hip, -91); a = self._mano(hip, -91, (sh[0] + 8, sh[1] - 38), head=4)
        return self._gesto([(.45, a), (d, dict(a, head=8))])

    def foto(self):
        """sube la camara a la cara con las dos manos, flash, y la baja"""
        hip = self.p["hip"]; sh = self._hombro(hip, -90); a = self._mano(hip, -90, (sh[0] + 46, sh[1] - 24), (sh[0] + 42, sh[1] - 20), head=0)
        self._claves([(.45, a), (.4, a)]); self._icono(self.t, self.t + .35, "flash"); self.sonidos.append((self.t, "clic"))
        return self._gesto([(.4, a)])

    def come(self, mordidas=3):
        """lleva la comida a la boca y mastica (mordidas veces)"""
        hip = self.p["hip"]; sh = self._hombro(hip, -91); boca = self._mano(hip, -91, (sh[0] + 24, sh[1] - 16), head=-4)
        baja = self._mano(hip, -91, (sh[0] + 40, sh[1] + 30), head=6); cl = []
        for _ in range(mordidas): cl += [(.4, boca), (.15, dict(boca, head=0)), (.45, baja), (.15, dict(baja, head=10))]
        return self._gesto(cl)

    def arrodilla(self, d=1.5):
        """se hinca en una rodilla (la de atras en el piso) y se vuelve a parar"""
        hx = self.p["hip"][0]; pies = ((hx + 52, SUELO), (hx - 78, SUELO - 3))
        b = pose((hx - 4, SUELO - 66), -86, (95, 80, 90, 85), pies, head=12)
        return self._gesto([(.5, b), (d, dict(b, head=16))], .55)

    def agacha(self, d=1.2):
        """en cuclillas: la cadera baja, el torso adelante y los brazos sobre las rodillas"""
        hx = self.p["hip"][0]; b = pose((hx - 16, 758.), -58, (60, 30, 66, 36), self.p["feet"], head=6)
        return self._gesto([(.45, b), (d, dict(b, head=12))], .45)

    def recarga(self, d=2.):
        """se recarga hacia atras (en una pared o un poste detras), cruza los brazos y un pie"""
        hx = self.p["hip"][0]; pies = ((hx + 34, SUELO), (hx + 58, SUELO)); sh = polar((hx, 676.), TORSO, -100)
        b = self._mano((hx, 676.), -100, (sh[0] + 22, sh[1] + 40), (sh[0] + 18, sh[1] + 34), head=-4, feet=pies)
        return self._gesto([(.5, b), (d, dict(b, head=-2))], .5)

    def gatea(self, hasta, v=70.):
        """gatea hasta x (mundo): manos y rodillas en el piso, avanzan alternadas"""
        if (hasta - self.p_x()) * self.sentido < 0: self.voltea()
        x0 = self.p["hip"][0] - 40; dist = abs(self.c(hasta) - x0)
        self._claves([(.4, pose((x0 + 20, 760.), -40, (80, 70, 85, 75), self.p["feet"], head=10)), (.45, self._pose_gatea(x0, 0.))])
        ta = self.t; tb = ta + dist / v; per = .7

        def f(t):
            return sample(0, [(0, self._pose_gatea(x0 + v * (min(t, tb) - ta), (t - ta) / per))])
        self.segs.append((ta, tb, f, self.sentido, self.eje)); self.t = tb; self.p = self._pose_gatea(x0 + dist, 0.)
        self.pasos += [ta + k * per / 2 for k in range(int((tb - ta) / per * 2))]
        hx = x0 + dist
        return self._claves([(.45, pose((hx + 30, 760.), -40, (80, 70, 85, 75), ((hx + 60, SUELO), (hx + 40, SUELO)), head=10)),
                             (.45, pose((hx + 50, 671.), -90, (92, 98, 88, 100), ((hx + 60, SUELO), (hx + 40, SUELO))))])

    def _pose_gatea(self, hx, fase):
        hip = (hx, 742.); w = 2 * math.pi * fase; e1, e2 = 14 * math.sin(w), -14 * math.sin(w); l1, l2 = max(0, 8 * math.cos(w)), max(0, -8 * math.cos(w))
        manos = ((hx + 106 + e1, SUELO - 2 - l1), (hx + 100 + e2, SUELO - 2 - l2))
        rod = ((hx - 70 + e2, SUELO - 4 - l2), (hx - 76 + e1, SUELO - 4 - l1))   # pies atras (la espinilla en el piso)
        return self._mano(hip, -14, manos[0], manos[1], head=-50, feet=rod)

    def trepa(self, x, n, peldano=36., baja=False):
        """sube (o baja) n peldanos de una escalera de mano parada en x (mundo, delante de el): pies en los peldanos, manos en los
        largueros; arriba se queda agarrado hasta bajar"""
        mx_w = x
        if not baja:
            if (x - self.p_x()) * self.sentido < 0: self.voltea()
            self.camina(x - self.sentido * 50)
            if (x - self.p_x()) * self.sentido < 0: self.voltea()
        mx = self.c(mx_w)

        def en(k):   # pose con el pie cercano en el peldano k (0 = piso) y el otro en k-1
            y1, y0 = SUELO - k * peldano, SUELO - max(0, k - 1) * peldano; hip = (mx - 46, y1 - 128)
            return self._mano(hip, -82, (mx - 8, hip[1] - 96), (mx - 6, hip[1] - 66), head=-8, feet=((mx - 14, y1), (mx - 18, y0)))
        ks = list(range(1, n + 1)) if not baja else list(range(n - 1, -1, -1))
        cl = [(.42, en(k)) for k in ks]
        if baja: cl.append((.4, pose((mx - 50, 671.), -90, (92, 98, 88, 100), ((mx - 40, SUELO), (mx - 62, SUELO)))))
        self.pasos += [self.t + .42 * (i + 1) for i in range(len(ks))]
        return self._claves(cl)

    # gestos que no mueven los pies
    def alto(self, d=1.2):
        """la palma al frente con el brazo estirado: ¡alto!"""
        hip = self.p["hip"]; sh = self._hombro(hip, -91); a = self._mano(hip, -91, (sh[0] + 104, sh[1] - 6), head=-2)
        return self._gesto([(.3, a), (d, a)])

    def llama(self, veces=3):
        """llama con la mano: la mano adelante se dobla hacia el una y otra vez"""
        hip = self.p["hip"]; sh = self._hombro(hip, -90)
        a = self._mano(hip, -90, (sh[0] + 84, sh[1] + 8), head=-4); b = self._mano(hip, -90, (sh[0] + 52, sh[1] - 22), head=-4)
        return self._gesto([(.3, a)] + [(.22, b if i % 2 == 0 else a) for i in range(veces * 2)])

    def grita(self, d=1.2):
        """las manos a los lados de la boca, inclinado adelante"""
        hip = self.p["hip"]; sh = self._hombro(hip, -82); self._icono(self.t + .3, self.t + .3 + d, "!")
        a = self._mano(hip, -82, (sh[0] + 26, sh[1] - 26), (sh[0] + 22, sh[1] - 22), head=-10)
        return self._gesto([(.3, a), (d, dict(a, head=-14))])

    def tiembla(self, d=1.6):
        """se abraza a si mismo y tiembla (la cadera vibra)"""
        hip = self.p["hip"]; sh = self._hombro(hip, -86)
        cl = [(.07, self._mano((hip[0] + (3 if i % 2 else -3), hip[1] + 4), -86, (sh[0] + 12, sh[1] + 22), (sh[0] + 16, sh[1] + 18), head=14)) for i in range(int(d / .07))]
        return self._gesto([(.3, cl[0][1])] + cl)

    def bosteza(self):
        """estira los brazos arriba con la boca abierta"""
        b = self._con(arms=(-70, -84, -110, -96), head=-16, torso=-93)
        return self._gesto([(.6, b), (1.2, dict(b, head=-20))], .6)

    def baila(self, d=3.):
        """se mece de lado a lado con los brazos arriba alternados (los pies en su lugar)"""
        hip = self.p["hip"]; pies = self.p["feet"]

        def f(q):
            w = math.sin(2 * math.pi * q); c = math.cos(2 * math.pi * q)
            return pose((hip[0] + 8 * w, 678. + 6 * abs(c)), -90 + 6 * w, (-40 - 60 * max(0, w), -80 + 40 * w, -40 - 60 * max(0, -w), -80 - 40 * w), pies, head=-8 * w)
        p0 = self.p; self._ciclo(d, .9, f); return self._claves([(.4, p0)])

    def viste(self, estilo):
        """se cambia de ropa: gira en su lugar y a la mitad del giro ya trae el vestuario nuevo (un destello lo tapa)"""
        self._icono(self.t + .1, self.t + .7, "flash"); self.voltea(); self.estilos.append((self.t, estilo))
        return self.voltea()

    # entre dos
    def da_mano(self, otro, veces=3):
        """se dan la mano: las manos cercanas se juntan en medio y suben y bajan"""
        mid, D = self._junta(otro)
        if not 90 <= D <= 150: raise ValueError(f"para darse la mano, separados 90-150 (estan a {D:.0f})")
        for a, dd in ((self, -3), (otro, 3)):
            hip = a.p["hip"]; dd *= 1 if otro.p_x() > self.p_x() else -1; x = a.c(mid + dd)
            cl = [(.45, a._mano(hip, -88, (x, 640.), head=8))] + [(.16, a._mano(hip, -88, (x, 640. + (10 if i % 2 == 0 else -6)), head=8)) for i in range(veces * 2)]
            a._gesto(cl)
        return self

    def de_la_mano(self, otro, hasta):
        """caminan juntos de la mano hacia x (mundo): otro va detras a 106, su mano cercana adelante y la lejana de self atras"""
        d = 1 if hasta > self.p_x() else -1; t = max(self.t, otro.t); self.espera_hasta(t); otro.espera_hasta(t)
        if abs(otro.p_x() - (self.p_x() - d * 106)) > 8: otro.camina(self.p_x() - d * 106)
        for a in (self, otro):
            if a.sentido != d: a.voltea()
        t = max(self.t, otro.t); self.espera_hasta(t); otro.espera_hasta(t)
        self.camina(hasta, cuerpo=dict(arms=(92, 98, 122, 112))); otro.camina(hasta - d * 106, brazo=(58, 68))
        t = max(self.t, otro.t); self.espera_hasta(t); otro.espera_hasta(t)
        return self

    def _colocado(self, rel, ancla, dx, dy):
        """f(t) -> estado del mundo: la pose rel (canonica, cadera en 0,0) puesta en la cadera de ancla(t) + (dx, dy), volteada como el"""
        def f(t):
            L = ancla.estado(t); fc = L["facing"]; hx, hy = L["hip"]
            out = {k: ((hx + fc * (dx + v[0]), hy + dy + v[1]) if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], (int, float)) else v) for k, v in rel.items()}
            out["facing"] = fc; return out
        return f

    def carga_a(self, otro):
        """carga a otro en la espalda: se agacha, el otro se sube (queda pegado a su espalda) y camina con los brazos atras"""
        t = max(self.t, otro.t); self.espera_hasta(t); otro.espera_hasta(t)
        if abs(otro.p_x() - (self.p_x() - self.sentido * 70)) > 8: otro.camina(self.p_x() - self.sentido * 70)
        if otro.sentido != self.sentido: otro.voltea()
        t = max(self.t, otro.t); self.espera_hasta(t); otro.espera_hasta(t)
        hx = self.p["hip"][0]; self._claves([(.63, pose((hx, 712.), -66, (100, 40, 105, 45), self.p["feet"], head=10))])
        otro.salta(30, 40)   # a los .63 s va en lo alto del salto: ahi queda pegado a la espalda
        rel = rodillas_adelante(dict(sample(0, [(0, aimed((0., 0.), -76, (60., -40.), (54., -36.), ((66., 78.), (58., 84.)), head=6))])))
        otro.sigue.append([self.t, None, self._colocado(rel, self, -40, -64)]); otro.cargado_por = self
        self.fijos = (110, 40, 115, 45)
        return self._claves([(.45, pose((hx, 676.), -84, self.fijos, self.p["feet"], head=4))])

    def baja_a(self, otro):
        """baja al que carga: se agacha, el otro se desliza al piso detras de el"""
        hx = self.p["hip"][0]; self._claves([(.45, pose((hx, 712.), -66, (100, 40, 105, 45), self.p["feet"], head=10))])
        t = self.t; otro.sigue[-1][1] = t; self.fijos = None
        xw = self.p_x() - self.sentido * 70; otro.t = t; otro.sentido = self.sentido; otro.eje = xw
        otro.p = pose((xw, 700.), -80, (80, 60, 85, 65), ((xw + 10, SUELO), (xw - 12, SUELO)), head=8)
        otro.segs.append((t, t, lambda tt, s=sample(0, [(0, otro.p)]): s, otro.sentido, otro.eje)); otro.pasos.append(t)
        otro._claves([(.4, pose((xw, 671.), -90, (92, 98, 88, 100), otro.p["feet"]))])
        return self._claves([(.45, self._reposo())])

    def sube_pasajero(self, conductor, obj, x_asiento, y_asiento):
        """se sube al vehiculo (en el que ya va el conductor) en el asiento x_asiento (mundo) y viaja con el sin manejar"""
        self.camina(x_asiento - conductor.sentido * 6)
        if self.sentido != conductor.sentido: self.voltea()
        t = max(self.t, conductor.t); self.espera_hasta(t)
        L = conductor.estado(self.t); dx = (x_asiento - L["hip"][0]) * L["facing"]; dy = y_asiento - L["hip"][1]
        self.eventos.append((self.t + .15, "sube", obj, None)); self.sonidos.append((self.t + .2, "puerta"))
        hip = self.p["hip"]; self._claves([(.5, pose((hip[0], y_asiento - 20), -80, (60, 40, 70, 50), self.p["feet"], head=10))])
        rel = rodillas_adelante(dict(sample(0, [(0, aimed((0., 0.), -97, (48., -22.), (44., -18.), ((78., 70.), (68., 72.)), head=2))])))
        self.sigue.append([self.t, None, self._colocado(rel, conductor, dx, dy)]); self.conductor = conductor
        return self

    def baja_pasajero(self, obj):
        """se baja del vehiculo donde va de pasajero (cuando el vehiculo ya se detuvo)"""
        t = max(self.t, self.conductor.t); self.espera_hasta(t); s = self.estado(t); self.sigue[-1][1] = t
        xw = s["hip"][0]; self.sentido = s["facing"]; self.eje = xw
        self.p = pose((xw, s["hip"][1]), -97, (60, 40, 70, 50), ((xw + 78, s["hip"][1] + 70), (xw + 68, s["hip"][1] + 72)))
        self.segs.append((t, t, lambda tt, q=sample(0, [(0, self.p)]): q, self.sentido, self.eje))
        return self.baja(obj)


    def _pose_nada(self, hx, ys, fase):
        """crol de perfil: el cuerpo acostado en la superficie, un brazo da la vuelta completa y el otro va al reves, patadas cortas"""
        hy = ys + 18 + 2.5 * math.sin(math.pi * fase); a1 = -10 + 360 * (fase % 1); a2 = a1 + 180; w = 2 * math.pi * fase
        pies = ((hx - 138, hy + 12 + 10 * math.sin(3 * w)), (hx - 136, hy + 12 - 10 * math.sin(3 * w)))
        return pose((hx, hy), -6, (a1, a1 - 18, a2, a2 - 18), pies, head=-24)

    def _pose_vertical(self, hx, ys, fase=0.):
        """en el agua parado o pataleando: la cabeza afuera, los brazos abiertos moviendose bajo el agua"""
        hy = ys + 128 + 3 * math.sin(2 * math.pi * fase); b = 14 * math.sin(2 * math.pi * fase)
        return pose((hx, hy), -90, (30 + b, 10 + b, 150 - b, 170 - b), ((hx + 10, hy + 138), (hx - 8, hy + 142)), head=-6)

    def nada(self, hasta, ys, v=120.):
        """nada de crol hasta x (mundo) por la superficie ys; si venia parado en el agua, primero se acuesta"""
        if (hasta - self.p_x()) * self.sentido < 0: self.voltea()
        x0 = self.p["hip"][0]; dist = abs(self.c(hasta) - x0)
        self._claves([(.6, self._pose_nada(x0, ys, 0.))])
        ta = self.t; tb = ta + dist / v; per = 1.1

        def f(t):
            return sample(0, [(0, self._pose_nada(x0 + v * (min(t, tb) - ta), ys, (t - ta) / per))])
        self.segs.append((ta, tb, f, self.sentido, self.eje)); self.t = tb; self.p = self._pose_nada(x0 + dist, ys, (tb - ta) / per)
        self.sonidos += [(ta + k * per / 2, "brazada") for k in range(int((tb - ta) / per * 2))]
        return self

    def flota(self, ys, d=2.5):
        """flota boca arriba: acostado en la superficie, se mece"""
        hx = self.p["hip"][0]
        def b(k): return pose((hx, ys + 10 + 3 * (k % 2)), -3, (-150, -165, 150, 165), ((hx - 136, ys + 12 + 3 * (k % 2)), (hx - 130, ys + 16)), head=-30)   # brazos abiertos
        return self._claves([(.8, b(0))] + [(.7, b(k)) for k in range(1, max(2, int(d / .7)))])

    def patalea(self, ys, d=1.5):
        """se queda en el agua parado, pataleando (la cabeza afuera)"""
        hx = self.p["hip"][0]
        return self._claves([(.6, self._pose_vertical(hx, ys))] + [(.35, self._pose_vertical(hx, ys, k * .25)) for k in range(1, max(2, int(d / .35)))])

    def clavado(self, x_borde, ys, hondo):
        """se para en la orilla, sube los brazos, se impulsa y entra de cabeza (salpica); sale a nadar a la superficie"""
        s = 1 if x_borde >= self.p_x() else -1
        self.camina(x_borde - s * 34)
        if self.sentido != s: self.voltea()
        hx = self.p["hip"][0]; pies = self.p["feet"]
        self._claves([(.35, pose((hx, 671.), -90, (-82, -88, -98, -92), pies, head=-6)), (.25, pose((hx - 4, 712.), -74, (-60, -66, -70, -74), pies, head=10))])
        t0, x0, T = self.t, hx, .75

        def vuelo(t, u=None):
            L = THIGH + SHIN - 6; y0 = SUELO - L * math.sin(math.radians(80))   # arranca con los pies en el piso (con 700 fijo se hundian 22 px)
            u = min(1., max(0., (t - t0) / T)); tor = -80 + 150 * u; h = (x0 + 230 * u, y0 - 70 * 4 * u * (1 - u) + u * u * (ys + 20 - y0))
            tr = math.radians(tor); pie = lambda da: (h[0] - L * math.cos(tr + da), h[1] - L * math.sin(tr + da))
            return pose(h, tor, (tor, tor, tor + 4, tor + 4), (pie(0), pie(.05)), head=0)
        self.segs.append((t0, t0 + T, lambda t: sample(0, [(0, vuelo(t))]), self.sentido, self.eje)); self.t = t0 + T; self.p = vuelo(self.t)
        self.eventos.append((self.t - .08, "salpica", None, (self.m(x0 + 230), ys))); self.sonidos.append((self.t - .08, "chapuzon"))
        hx = x0 + 230; abajo = pose((hx + 60, min(ys + hondo - 160, ys + 150)), 10, (10, 10, 14, 14), ((hx - 80, ys + 170), (hx - 84, ys + 176)), head=0)
        self._claves([(.5, abajo)])
        return self._claves([(.6, self._pose_nada(hx + 120, ys, 0.))])

    def entra_orilla(self, x_borde, ys):
        """se sienta en la orilla de la alberca con los pies en el agua y se desliza adentro (queda pataleando)"""
        s = 1 if x_borde >= self.p_x() else -1
        self.camina(x_borde - s * 40)
        if self.sentido != s: self.voltea()
        hx = self.c(x_borde) - 30; pies = ((hx + 96, ys + 70), (hx + 88, ys + 74))
        self._claves([(.45, pose((hx + 10, 740.), -60, (80, 60, 85, 65), self.p["feet"], head=14)),
                      (.35, pose((hx, SUELO - 6), -98, (100, 70, 104, 74), ((hx + 60, SUELO - 30), (hx + 52, SUELO - 26)), head=8)),   # los pies pasan sobre la orilla
                      (.4, pose((hx, SUELO - 6), -98, (100, 70, 104, 74), pies, head=8))])   # sentado en la orilla, las manos en los muslos
        self.eventos.append((self.t + .3, "salpica", None, (self.m(hx + 70), ys))); self.sonidos.append((self.t + .3, "chapuzon"))
        return self._claves([(.7, self._pose_vertical(hx + 175, ys))])   # se impulsa lejos de la pared: al nadar, los pies quedan atras

    def sale_orilla(self, x_borde, ys):
        """nada a la orilla, pone las manos en el borde, se impulsa, sube una rodilla y se para afuera"""
        s = 1 if x_borde >= self.p_x() else -1
        if self.sentido != s: self.voltea()
        xe = self.c(x_borde); vert = self._pose_vertical(xe - 50, ys)
        self._claves([(.6, self._mano(vert["hip"], -84, (xe + 14, SUELO - 2), (xe + 8, SUELO - 2), head=-4, feet=vert["feet"]))])
        self._claves([(.5, self._mano((xe - 30, SUELO + 10), -66, (xe + 14, SUELO - 2), (xe + 8, SUELO - 2), head=6, feet=((xe - 34, SUELO + 148), (xe - 44, SUELO + 150))))])
        self.eventos.append((self.t, "salpica", None, (self.m(xe - 40), ys)))
        self._claves([(.35, self._mano((xe - 30, SUELO + 30), -60, (xe + 14, SUELO - 2), (xe + 8, SUELO - 2), head=8, feet=((xe - 20, SUELO + 12), (xe - 28, SUELO + 16))))])   # los pies salen sin cruzar la pared
        self._claves([(.5, pose((xe + 26, 740.), -60, (70, 50, 75, 55), ((xe + 70, SUELO), (xe + 12, SUELO - 4)), head=12))])
        return self._claves([(.5, pose((xe + 60, 671.), -90, (92, 98, 88, 100), ((xe + 72, SUELO), (xe + 50, SUELO))))])

    def camina_fondo(self, hasta, fondo, v=None):
        """camina hasta x (mundo) por un fondo inclinado (arena que entra al mar): el cuerpo baja o sube con fondo(x) (mundo)"""
        dy0 = self.p["feet"][0][1] - SUELO   # si ya estaba en el agua, la pose esta corrida
        if dy0:
            self.p = dict(self.p, hip=(self.p["hip"][0], self.p["hip"][1] - dy0), feet=tuple((fx, fy - dy0) for fx, fy in self.p["feet"]))
        self.camina(hasta, v=v or 90.)
        ta, tb, f, sent, eje = self.segs.pop()
        def g(t, f=f, sent=sent, eje=eje):
            st = f(t); w = lambda x: x if sent == 1 else 2 * eje - x   # cada pie pisa la arena en su x; el cuerpo baja con el pie mas alto
            df = {k: fondo(w(st[k][0])) - SUELO for k in ("foot", "farfoot")}; dy = min(df.values())
            out = {k: ((v[0], v[1] + dy) if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], (int, float)) else v) for k, v in st.items()}
            for k in df: out[k] = (st[k][0], st[k][1] + df[k])
            if "feet" in st: out["feet"] = tuple((x, y + fondo(w(x)) - SUELO) for x, y in st["feet"])
            return out
        self.segs.append((ta, tb, g, sent, eje)); dy = fondo(self.p_x()) - SUELO
        self.p = dict(self.p, hip=(self.p["hip"][0], self.p["hip"][1] + dy), feet=tuple((fx, fy + dy) for fx, fy in self.p["feet"]))
        return self

    def se_para_en_agua(self, fondo):
        """de nadando a parado sobre el fondo (donde ya toca)"""
        hx = self.p["hip"][0]; fy = fondo(self.p_x())
        return self._claves([(.7, pose((hx, fy - 145), -90, (60, 40, 120, 140), ((hx + 10, fy), (hx - 12, fy)), head=0))])

    # --- consulta ---
    def estado(self, t, sigue=True):
        """estado del esqueleto en el MUNDO en el tiempo t (sigue=False: sin lo que lo lleva, su propio movimiento)"""
        for t0, t1, f in (self.sigue if sigue else ()):
            if t0 <= t and (t1 is None or t < t1): return f(t)
        for t0, t1, f, sent, eje in self.segs:
            if t <= t1: s = f(max(t, t0)); break
        else:
            if self.segs: t0, t1, f, sent, eje = self.segs[-1]; s = f(t1)
            else: s, sent, eje, t0 = sample(0, [(0, alcanza(self.p))]), self.sentido, self.eje, 0.   # sin acciones: parado
        s = rodillas_adelante(dict(s)); s["facing"] = 1
        dy = max((n for n in self.niveles if n[0] <= t0 + 1e-9), key=lambda n: n[0])[1] if self.segs else self.niveles[-1][1]
        if dy: s = {k: ((v[0], v[1] - dy) if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], (int, float)) else v) for k, v in s.items()}
        s = espejo(s, eje) if sent == -1 else s
        if self.ingravido and t >= self.ingravido[0]: s = self._flotando(s, t)
        return s

    def _flotando(self, s, t):
        """gravedad cero: todo el cuerpo sube 'alto', se mece despacio y se ladea; los giros dan vueltas completas"""
        alto = self.ingravido[1]; f = len(self.nombre or "") * .9; hx, hy = s["hip"]
        ang = 7 * math.sin(t * .7 + f) + sum(360 * n * suave(min(1., max(0., (t - a) / (b - a)))) for a, b, n in self.giros if t >= a)
        dy = -alto + 10 * math.sin(t * 1.3 + f); a = math.radians(ang); c, sn = math.cos(a), math.sin(a)
        def g(v): return (hx + (v[0] - hx) * c - (v[1] - hy) * sn, hy + dy + (v[0] - hx) * sn + (v[1] - hy) * c)
        return {k: (g(v) if isinstance(v, tuple) and len(v) == 2 and isinstance(v[0], (int, float)) else v) for k, v in s.items()}

    def gira(self, vueltas=1, d=2.4):
        """gravedad cero: da vueltas completas sobre su cadera (encogido)"""
        hx = self.p["hip"][0]; self.giros.append((self.t + .3, self.t + d - .3, vueltas))
        bola = pose((hx, 700.), -70, (40, 60, 50, 70), ((hx + 40, 760.), (hx + 30, 766.)), head=20)
        return self._claves([(.3, bola), (d - .6, bola), (.3, pose((hx, 671.), -90, (60, 40, 120, 140), self.p["feet"]))])

    def vuela(self, hasta, v=110.):
        """gravedad cero: se desliza hasta x con el cuerpo inclinado y los brazos al frente, como nadando en el aire"""
        if (hasta - self.p_x()) * self.sentido < 0: self.voltea()
        x0 = self.p["hip"][0]; dist = abs(self.c(hasta) - x0)
        def p_(x, k=0.): return pose((x, 690.), -40, (-30 + 8 * math.sin(k), -40, -20 - 8 * math.sin(k), -30), ((x - 110, 760.), (x - 120, 750.)), head=-10)
        self._claves([(.5, p_(x0))]); ta = self.t; tb = ta + dist / v
        self.segs.append((ta, tb, lambda t: sample(0, [(0, p_(x0 + dist * suave((t - ta) / (tb - ta)), t * 3))]), self.sentido, self.eje))
        self.t = tb; self.p = p_(x0 + dist)
        return self._claves([(.6, pose((x0 + dist, 671.), -90, (60, 40, 120, 140), ((x0 + dist + 12, SUELO), (x0 + dist - 12, SUELO))))])

    def brinca_luna(self, hasta, paso=150., alto=70., T=1.):
        """en la Luna se camina a saltitos lentos: los dos pies juntos, parabola larga, aterriza suave"""
        if (hasta - self.p_x()) * self.sentido < 0: self.voltea()
        x0 = self.p["hip"][0]; dist = abs(self.c(hasta) - x0); n = max(1, round(dist / paso)); dx = dist / n
        self._claves([(.25, pose((x0, 700.), -80, (110, 130, 100, 120), self.p["feet"], head=8))]); ta = self.t

        def f(t):
            k = min(n - 1, int((t - ta) / T)); u = min(1., (t - ta) / T - k); x = x0 + dx * (k + u); h = alto * 4 * u * (1 - u)
            hip = (x, 690. - h); pies = ((x + 14, SUELO - h - 4 * math.sin(math.pi * u)), (x - 10, SUELO - h))
            return sample(0, [(0, pose(hip, -84, (40, 70, 140, 110), pies, head=-4))])
        self.segs.append((ta, ta + n * T, f, self.sentido, self.eje)); self.t = ta + n * T
        self.pasos += [ta + (k + 1) * T for k in range(n)]; x1 = x0 + dist
        self.p = pose((x1, 690.), -84, (40, 70, 140, 110), ((x1 + 14, SUELO), (x1 - 10, SUELO)))
        return self._claves([(.4, pose((x1, 671.), -90, (92, 98, 88, 100), ((x1 + 12, SUELO), (x1 - 10, SUELO))))])

    def objetos(self, t, lugares):
        """donde esta cada objeto en t (un solo monito): ver escena_objetos"""
        objs, ests = escena_objetos([self], t, lugares); return objs, ests[0]


# expresion automatica de cada accion (la cara cambia de verdad con la emocion; no una sola cara toda la pelicula)
AUTO_CARA = {"piensa": "piensa", "triste": "triste", "sorpresa": "sorpresa", "enojo": "enojo", "rie": "risa", "celebra": "feliz",
             "saluda": "feliz", "duerme": "dormido", "cae": "dolor", "abraza": "feliz", "choca": "feliz", "bebe": "feliz", "acuesta": "dormido",
             "grita": "enojo", "tiembla": "miedo", "bosteza": "sorpresa", "baila": "risa", "come": "feliz", "da_mano": "feliz", "llama": "feliz",
             "lee": "piensa", "alto": "enojo", "foto": "feliz", "carga_a": "risa",
             "clavado": "feliz", "flota": "feliz", "nada": "neutro", "gira": "risa", "brinca_luna": "feliz"}


def _con_cara(nombre, expr):
    f = getattr(Monito, nombre)

    def g(self, *a, **k):
        t0 = self.t; r = f(self, *a, **k); self.caras.append((t0, self.t, expr)); return r
    g.__doc__ = f.__doc__; return g


for _n, _e in AUTO_CARA.items(): setattr(Monito, _n, _con_cara(_n, _e))


def envolvente(audio, sr):
    """apertura de la boca a 100 Hz desde la voz: RMS de 10 ms, normalizado al percentil 95 y suavizado (B5: heuristica de volumen)"""
    import numpy as np
    v = sr // 100; n = len(audio) // v; e = np.sqrt((np.asarray(audio[:n * v], np.float32).reshape(n, v) ** 2).mean(1))
    e = np.clip(e / max(1e-6, np.percentile(e, 95)), 0, 1); e = np.convolve(e, np.ones(3) / 3, "same")
    return np.where(e < .12, 0, e)


def escena_objetos(monitos, t, lugares):
    """donde esta cada objeto en t con los eventos de TODOS los monitos en orden: ('mano', punto) | ('suelo', (x, y)) | ('vuelo', (x, y)).
    toma: a la mano de quien lo tomo (el ultimo gana: asi se pasa de mano en mano); deja: al suelo; guarda: desaparece;
    lanza: parabola de la mano a dest (si nadie lo atrapa, queda en dest); empuja/suelta: va pegado a la mano con la distancia del contacto."""
    ests = [m.estado(t) for m in monitos]; donde = {k: ("suelo", v) for k, v in lugares.items()}
    evs = sorted(((te, i, tipo, obj, arg) for i, m in enumerate(monitos) for te, tipo, obj, arg in m.eventos), key=lambda e: (e[0], e[1]))

    def pos(q, a, tt):
        if q == "suelo": return a
        if q == "mano": return monitos[a].estado(tt)["hand"]
        if q == "empuja": return (monitos[a[0]].estado(tt)[a[3]][0] + a[1], a[2])
        p0, p1, te, dur, alto = a; u = min(1., max(0., (tt - te) / dur))
        return (p0[0] + (p1[0] - p0[0]) * u, p0[1] + (p1[1] - p0[1]) * u - alto * 4 * u * (1 - u))
    for te, i, tipo, obj, arg in evs:
        if te > t: break
        q, a = donde.get(obj, ("guardado", None))
        if tipo == "toma": donde[obj] = ("mano", i)
        elif tipo == "deja": donde[obj] = ("suelo", arg)
        elif tipo == "guarda": donde[obj] = ("guardado", None)
        elif tipo == "lanza": donde[obj] = ("vuelo", (monitos[i].estado(te)["hand"], arg[0], te, arg[1], arg[2]))
        elif tipo in ("empuja", "lleva"):
            parte = "hand" if tipo == "empuja" else "hip"
            x, y = pos(q, a, te); donde[obj] = ("empuja", (i, x - monitos[i].estado(te)[parte][0], y, parte))
        elif tipo == "suelta": donde[obj] = ("suelo", pos(q, a, te))
        elif tipo == "gira":   # vuelta en U alrededor del conductor
            x, y = pos(q, a, te); donde[obj] = ("suelo", (2 * arg[0] - x, y))
    out = {}
    for k, (q, a) in donde.items():
        if q == "guardado": continue
        p = pos(q, a, t)
        out[k] = ("mano" if q == "mano" else "vuelo" if q == "vuelo" and t < a[2] + a[3] else "suelo", p)
    return out, ests


def orientacion(monitos, t):
    """{objeto: (volteado, ancho 0-1)} por las vueltas en U (eventos gira): se angosta hasta 0 a la mitad y se abre volteado"""
    out = {}
    for m in monitos:
        for te, tipo, obj, arg in m.eventos:
            if tipo != "gira": continue
            v, _ = out.get(obj, (False, 1.)); d = arg[1]
            if t >= te: v = not v
            w = abs(math.cos(math.pi * (t - te + d / 2) / d)) if abs(t - te) < d / 2 else 1.
            out[obj] = (v, min(out.get(obj, (0, 1.))[1], w) if abs(t - te) < d / 2 else w)
    return out


def dentro(monitos, t):
    """{indice del monito: vehiculo} de los que estan dentro de un vehiculo en t (eventos sube/baja)"""
    out = {}
    for i, m in enumerate(monitos):
        for te, tipo, obj, _ in sorted(m.eventos, key=lambda e: e[0]):
            if te > t: break
            if tipo == "sube": out[i] = obj
            elif tipo == "baja": out.pop(i, None)
    return out


def estados(monitos, t):
    """{objeto: {'abierto': bool, 'prendido': bool}} en t por los eventos abre/cierra/prende/apaga de todos los monitos"""
    out = {}
    for te, tipo, obj, _ in sorted((e for m in monitos for e in m.eventos), key=lambda e: e[0]):
        if te > t: break
        if tipo in ("abre", "cierra"): out.setdefault(obj, {})["abierto"] = tipo == "abre"
        elif tipo in ("prende", "apaga"): out.setdefault(obj, {})["prendido"] = tipo == "prende"
    return out
