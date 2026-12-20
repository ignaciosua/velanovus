import functools, math, os, sys, zlib
from PIL import Image, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stickman_base as E   # noqa: F401
from drawing import Painter
from poses import limb, point

TINTA = "#1d1d24"
EXPRESIONES = ("neutro", "feliz", "risa", "triste", "enojo", "sorpresa", "miedo", "piensa", "dormido", "dolor")
# vestuarios listos (Bonsai elegiria uno o cambiaria colores): piel, camisa, manga (corta/larga/sin), rayas, pantalon (largo/corto/None),
# falda (color o None), zapatos, cabello (estilo, color), gorra (color o None), lentes
ESTILOS = {
    "leo": dict(piel="#f3d9c4", camisa="#3b7fc4", manga="corta", pantalon="#2f3b4c", zapatos="#6b4226", cabello=("corto", "#3a2a1a")),
    "ana": dict(piel="#e9c3a3", camisa="#e2607e", manga="larga", pantalon=None, falda="#6c4aa0", zapatos="#2a2a2a", cabello=("coleta", "#7a3b1e")),
    "abuelo": dict(piel="#f0d2b8", camisa="#8a9a5b", manga="larga", pantalon="#5b4636", zapatos="#2a2a2a", cabello=("calvo", "#dcdcdc"), lentes=True),
    "nina": dict(piel="#8d5b3e", camisa="#f2c230", manga="corta", rayas="#e07b22", pantalon="#3c6ea8", pantalon_largo=False, zapatos="#d0d0d0", cabello=("largo", "#1b120c")),
    "deportista": dict(piel="#c58c64", camisa="#d23c3c", manga="sin", pantalon="#222222", pantalon_largo=False, zapatos="#f4f4f4", cabello=("corto", "#111111"), gorra="#d23c3c"),
    "silueta": None,
    "robot": dict(piel="#c3cad3", camisa="#e3e8ee", manga="larga", pantalon="#a7b0ba", zapatos="#6a7380", cabello=None, robot=True),
}
METAL_OSC, OJO, OJO_BRILLO = "#5f6873", "#33d2ff", "#e8fbff"


def _tornillos(p, pts):   # tornillos oscuros en las articulaciones del robot
    for x, y in pts: p.ellipse((x - 5.2, y - 5.2, x + 5.2, y + 5.2), METAL_OSC); p.ellipse((x - 2.2, y - 2.2, x + 2.2, y + 2.2), "#d9dee4")


def _nucleo(p, c, t, boca):   # nucleo del pecho: late con la voz
    r = 7 + 3 * boca; p.ellipse((c[0] - r - 3, c[1] - r - 3, c[0] + r + 3, c[1] + r + 3), METAL_OSC); p.ellipse((c[0] - r, c[1] - r, c[0] + r, c[1] + r), OJO)
    p.ellipse((c[0] - r * .45, c[1] - r * .45, c[0] + r * .45, c[1] + r * .45), OJO_BRILLO)


def _cabeza_robot(p, x, y, cara, ancho=1., perfil=None):   # perfil: s (vista de lado; la cara mira a 'adelante'); None: de frente
    expr, boca, cerrado = cara
    for sg in ((-1, 1) if perfil is None else (0,)):   # antenas
        if perfil is None: a, b = (x + 16 * sg, y - 30), (x + 24 * sg, y - 62)
        else: a, b = _loc(perfil, -4, 32), _loc(perfil, -12, 66)
        p.line([a, b], METAL_OSC, width=3.2); p.ellipse((b[0] - 5, b[1] - 5, b[0] + 5, b[1] + 5), OJO)
    if perfil is None:
        for sg in (-1, 1): p.ellipse((x + 33 * sg - 9, y - 13, x + 33 * sg + 9, y + 13), METAL_OSC)   # audifonos
        ojos = [(x + 14 * sg * ancho, y - 5) for sg in (-1, 1)]; bx, by, bw = x, y + 17, 13 * ancho
    else:
        c = _loc(perfil, -8, 2); p.ellipse((c[0] - 11, c[1] - 13, c[0] + 11, c[1] + 13), METAL_OSC)   # audifono del lado que se ve
        ojos = [_loc(perfil, 16, 6)]; bx, by = _loc(perfil, 22, -15); bw = 9
    for ox, oy in ojos:
        if cerrado: p.line([(ox - 7, oy), (ox + 7, oy)], OJO, width=3.2); continue
        r = 8.5 if expr in ("sorpresa", "miedo") else 7.5
        p.ellipse((ox - r - 2.5, oy - r - 2.5, ox + r + 2.5, oy + r + 2.5), METAL_OSC); p.ellipse((ox - r, oy - r, ox + r, oy + r), OJO); p.ellipse((ox - r * .4 - 1.5, oy - r * .4 - 1.5, ox + r * .2, oy + r * .2), OJO_BRILLO)
    a = 2.5 + 8 * boca   # boca de LEDs: rejilla que abre con la voz
    p.poly([(bx - bw - 2, by - a - 2), (bx + bw + 2, by - a - 2), (bx + bw + 2, by + a + 2), (bx - bw - 2, by + a + 2)], METAL_OSC)
    for k in range(-2, 3): p.line([(bx + k * bw / 2.6, by - a), (bx + k * bw / 2.6, by + a)], OJO if boca > .05 else "#3c8fb0", width=2.2)


def ojo_cerrado(t, nombre):
    """parpadeo: cada ~3.3-4.4 s (distinto por personaje) se cierra 0.13 s"""
    per = 3.3 + (zlib.crc32(nombre.encode()) % 100) / 90; return (t + per * .37) % per < .13


def _marco(s):
    """centro de la cabeza y sus ejes: arriba (cuello->cabeza) y adelante (hacia donde mira)"""
    h = s["head"]; sh = s["shoulder"]; ux, uy = h[0] - sh[0], h[1] - sh[1]; n = math.hypot(ux, uy) or 1; ux, uy = ux / n, uy / n
    f = s.get("facing", 1); fw = (-uy * f, ux * f)
    return h, (ux, uy), fw


def _loc(s, a, b):
    """punto de la cabeza en coordenadas locales: a hacia adelante, b hacia arriba"""
    h, u, fw = _marco(s); return (h[0] + a * fw[0] + b * u[0], h[1] + a * fw[1] + b * u[1])


def _arco(s, r, a0, a1, n=14, dx=0, dy=0):
    """puntos de un arco de radio r alrededor del centro de la cabeza; angulos en grados medidos desde 'adelante' hacia 'arriba'"""
    return [_loc(s, dx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)), dy + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def _oscurece(c, q=.78):
    c = c.lstrip("#"); c = "".join(ch * 2 for ch in c) if len(c) == 3 else c; return "#" + "".join(f"{round(int(c[i:i + 2], 16) * q):02x}" for i in (0, 2, 4))


def capa_figura(s, est, cara=("neutro", 0., False), t=0.):
    """capa RGBA del monito en el lienzo de actor.py (540 x 960 unidades por el factor del Painter), lista para composite"""
    from stickman_base import K
    ss = 2; desp = 270 - s["hip"][0]
    s2 = {k: ((v[0] + desp, v[1]) if isinstance(v, tuple) and len(v) == 2 else v) for k, v in s.items()}
    im = Image.new("RGBA", (round(540 * K * ss), round(960 * K * ss)), (0, 0, 0, 0)); p = Painter(im); _cuerpo(p, s2, est, cara, t)
    return im


def _cuerpo(p, s, est, cara, t):
    if s.get("vista") == "frente": return _cuerpo_frente(p, s, est, cara, t)
    piel = est["piel"]; cam = est.get("camisa"); pan = est.get("pantalon"); largo = est.get("pantalon_largo", True)
    lejos = _oscurece(piel, .88)

    def brazo(c, sh, el, ha, cpiel, cmanga):
        limb(p, [sh, el, ha], [7.45, 7.45, 6.6], cpiel)
        if cmanga and est.get("manga") == "corta": limb(p, [sh, point(sh, el, .72)], [10, 9.6], cmanga)
        elif cmanga and est.get("manga") == "larga": limb(p, [sh, el, point(el, ha, .82)], [10, 9.4, 8.6], cmanga)

    def pierna(hip, kn, ft, r, cpiel, cpan):
        limb(p, [hip, kn, ft], r, cpiel)
        if cpan and largo: limb(p, [hip, kn, point(kn, ft, .9)], [r[0] + 2.6, r[1] + 2.4, r[2] + 2.6], cpan)
        elif cpan: limb(p, [hip, point(hip, kn, .78)], [r[0] + 2.6, r[1] + 2.8], cpan)

    brazo(0, s["farshoulder"], s["farelbow"], s["farhand"], lejos, cam and _oscurece(cam, .85))
    pierna(s["hip"], s["farknee"], s["farfoot"], [10.6, 8.9, 7.98], lejos, pan and _oscurece(pan, .85))
    pierna(s["hip"], s["knee"], s["foot"], [11.34, 9.55, 8.4], piel, pan)
    for (x, y), pitch, c in ((s["farfoot"], s.get("farfoot_pitch", 0), _oscurece(est.get("zapatos", piel), .85)), (s["foot"], s.get("foot_pitch", 0), est.get("zapatos", piel))):
        sg = s.get("facing", 1); a = math.radians(pitch)
        def tr(dx, dy): return x + dx * sg * math.cos(a) - dy * math.sin(a), y + dx * sg * math.sin(a) + dy * math.cos(a)
        p.path([("M", *tr(-8, -4)), ("Q", *tr(3, -4), *tr(8, -1)), ("Q", *tr(19, 0), *tr(19, 7)), ("Q", *tr(19, 10), *tr(15, 10)), ("L", *tr(-8, 10)), ("Q", *tr(-12, 5), *tr(-8, -4))], c)
    limb(p, [s["neck"], s["shoulder"], s["hip"]], [9.2, 11.0, 11.34], piel, rounding=.18)
    if cam:
        limb(p, [point(s["shoulder"], s["neck"], .35), s["shoulder"], point(s["shoulder"], s["hip"], 1.06)], [12, 14.2, 14.6], cam, rounding=.18)
        if est.get("rayas"):
            for q in (.3, .5, .7, .9):
                c0 = point(s["shoulder"], s["hip"], q); dx, dy = s["hip"][0] - s["shoulder"][0], s["hip"][1] - s["shoulder"][1]; n = math.hypot(dx, dy) or 1
                p.line([(c0[0] + dy / n * 13, c0[1] - dx / n * 13), (c0[0] - dy / n * 13, c0[1] + dx / n * 13)], est["rayas"], width=3.4)
    if est.get("falda"):
        hip = s["hip"]; mk = point(s["knee"], s["farknee"], .5); top = point(hip, s["shoulder"], .14); dx, dy = mk[0] - hip[0], mk[1] - hip[1]; n = math.hypot(dx, dy) or 1
        bot = (hip[0] + dx / n * 62, hip[1] + dy / n * 62); nx, ny = -dy / n, dx / n
        p.poly([(top[0] + nx * 14, top[1] + ny * 14), (bot[0] + nx * 30, bot[1] + ny * 30), (bot[0] - nx * 30, bot[1] - ny * 30), (top[0] - nx * 14, top[1] - ny * 14)], est["falda"])
    brazo(1, s["shoulder"], s["elbow"], s["hand"], piel, cam)
    x, y = s["head"]; p.ellipse((x - 35.2, y - 35.2, x + 35.2, y + 35.2), piel)
    pelo = est if not (est.get("casco") and est.get("cabello")) else {**est, "cabello": ("corto", est["cabello"][1])}   # el casco recoge el pelo
    if est.get("robot"):
        _tornillos(p, [s["elbow"], s["knee"], s["shoulder"]]); _nucleo(p, point(s["shoulder"], s["hip"], .3), t, cara[1]); _cabeza_robot(p, x, y, cara, perfil=s); return
    _cabello(p, s, pelo); _cara(p, s, est, cara, t)
    if est.get("casco"):   # casco de astronauta: burbuja de vidrio con aro
        g = Image.new("RGBA", p.im.size, (0, 0, 0, 0)); q = p.clone(g)   # el vidrio va en su capa: dibujar RGBA sobre RGBA reemplaza, no mezcla
        q.ellipse((x - 54, y - 54, x + 54, y + 54), "#cfe6ff", a=.22)
        q.d.ellipse((*q.p((x - 54, y - 54)), *q.p((x + 54, y + 54))), outline=(233, 238, 245, 245), width=max(2, round(7 * q.scale)))
        q.poly(_arco(s, 46, 20, 70) + _arco(s, 40, 70, 20), "#ffffff", a=.5); p.im.alpha_composite(g)
    if est.get("gorra"):
        p.poly(_arco(s, 38.5, -8, 182, dy=3) + [_loc(s, -36, 4), _loc(s, 36, 4)], est["gorra"])
        p.poly([_loc(s, 26, 6), _loc(s, 56, 3), _loc(s, 56, 0), _loc(s, 26, 0)], _oscurece(est["gorra"], .8))


def _cabello(p, s, est):
    estilo, c = est.get("cabello") or ("calvo", None)
    if estilo == "calvo":
        if c: p.poly(_arco(s, 37.5, 150, 215) + _arco(s, 30, 215, 150, n=8), c)   # canas a los lados
        return
    p.poly(_arco(s, 38.5, 40, 215) + _arco(s, 27, 215, 120, n=8, dy=6) + [_loc(s, 18, 30)], c)
    if estilo == "largo":
        p.poly(_arco(s, 38, 150, 250) + [_loc(s, -34, -50), _loc(s, -16, -54), _loc(s, -12, -20)], c)
    if estilo == "coleta":
        a, b = _loc(s, -40, 14), _loc(s, -52, -18); p.ellipse((a[0] - 10, a[1] - 10, a[0] + 10, a[1] + 10), _oscurece(c, .8))
        limb(p, [a, point(a, b, .5), b], [9, 10, 6], c)


def _cara(p, s, est, cara, t):
    expr, boca, cerrado = cara
    ojo = _loc(s, 13, 6)
    if cerrado or expr == "dormido": p.line([_loc(s, 8, 6), _loc(s, 18, 5)], TINTA, width=2.6)
    elif expr == "risa": p.line([_loc(s, 8, 4), _loc(s, 13, 9), _loc(s, 18, 4)], TINTA, width=2.6)   # ojo en ^
    else:
        r = 6.4 if expr in ("sorpresa", "miedo") else 5.2; p.ellipse((ojo[0] - r * .7, ojo[1] - r, ojo[0] + r * .7, ojo[1] + r), TINTA)
    if est.get("lentes"):
        p.d.ellipse((*p.p((ojo[0] - 9, ojo[1] - 8)), *p.p((ojo[0] + 9, ojo[1] + 8))), outline=TINTA, width=max(1, round(2.2 * p.scale))); p.line([_loc(s, 4, 7), _loc(s, -20, 9)], TINTA, width=2)
    ceja = {"enojo": ((5, 19), (20, 13)), "triste": ((5, 14), (20, 18)), "miedo": ((5, 16), (20, 21)), "sorpresa": ((5, 23), (20, 24)),
            "piensa": ((5, 20), (20, 17)), "dolor": ((5, 14), (20, 19))}.get(expr, ((5, 17), (20, 17)))
    p.line([_loc(s, *ceja[0]), _loc(s, *ceja[1])], TINTA, width=3)
    m = (24, -14)
    if boca > .05:   # hablando: ovalo que abre con el volumen
        c = _loc(s, *m); a = 3 + 8 * boca; p.ellipse((c[0] - 5, c[1] - a, c[0] + 5, c[1] + a), TINTA)
    elif expr in ("feliz", "risa"):
        pts = [_loc(s, 15 + k, -12 - 6 * math.sin(math.pi * k / 12)) for k in range(13)]
        if expr == "risa": p.poly(pts, TINTA)
        else: p.line(pts, TINTA, width=2.8)
    elif expr in ("triste", "dolor"): p.line([_loc(s, 16 + k, -17 + 4 * math.sin(math.pi * k / 12)) for k in range(13)], TINTA, width=2.8)
    elif expr in ("sorpresa", "miedo"): c = _loc(s, *m); p.ellipse((c[0] - 5, c[1] - 7, c[0] + 5, c[1] + 7), TINTA)
    elif expr == "enojo": p.line([_loc(s, 16, -16), _loc(s, 28, -13)], TINTA, width=3)
    elif expr == "piensa": p.line([_loc(s, 17, -14), _loc(s, 27, -16)], TINTA, width=2.6)
    else: p.line([_loc(s, 17, -14), _loc(s, 27, -14)], TINTA, width=2.6)
    if expr == "triste":   # lagrima que baja
        q = (t * .8) % 1; c = _loc(s, 12, -2 - 26 * q); p.ellipse((c[0] - 3, c[1] - 4, c[0] + 3, c[1] + 4), "#6fb2e8")
    if expr in ("feliz", "risa"): c = _loc(s, 10, -8); p.ellipse((c[0] - 7, c[1] - 4, c[0] + 7, c[1] + 4), "#f08a8a", a=.55)
    if expr in ("miedo", "dolor"): c = _loc(s, -6, 26); p.ellipse((c[0] - 3.5, c[1] - 5, c[0] + 3.5, c[1] + 5), "#9fd3f5")


def compone(lienzo, halo=(28, 32, 44), fuerza=.9):
    """el halo de composite_actor aplicado a nuestra capa: brillo suave alrededor para separarlo del fondo"""
    box = lienzo.getbbox()
    if not box: return lienzo
    pad = round(lienzo.width / 540 * 21); box = (max(0, box[0] - pad), max(0, box[1] - pad), min(lienzo.width, box[2] + pad), min(lienzo.height, box[3] + pad))
    out = Image.new("RGBA", lienzo.size); crop = lienzo.crop(box); mask = crop.getchannel("A")
    for r, al in ((9, .12), (3.5, .24)):
        glow = mask.filter(ImageFilter.GaussianBlur(r * lienzo.width / 540)).point(lambda v: round(v * al * fuerza))
        out.paste(Image.new("RGBA", crop.size, (*halo, 255)), box[:2], glow)
    out.alpha_composite(crop, box[:2]); return out


def actor(s, sx, gy, est, cara=("neutro", 0., False), t=0.):
    """como stickman_base.actor pero con ropa y cara: capa RGBA a escala K + esquina en pantalla.
    Se recorta al contenido ANTES de reducir el supermuestreo (reducir el lienzo entero era 2/3 del tiempo del cuadro)."""
    from stickman_base import K, SUELO
    from actor import composite_actor
    if est is None:
        ss = 2; desp = 270 - s["hip"][0]
        s2 = {k: ((v[0] + desp, v[1]) if isinstance(v, tuple) and len(v) == 2 else v) for k, v in s.items()}
        lienzo = Image.new("RGBA", (round(540 * K * ss), round(960 * K * ss)), (0, 0, 0, 0)); composite_actor(lienzo, s2, halo=(28, 32, 44), strength=.9)
    else: lienzo = compone(capa_figura(s, est, cara, t))
    b = lienzo.getbbox() or (0, 0, 2, 2); b = (b[0] // 2 * 2, b[1] // 2 * 2, -(-b[2] // 2) * 2, -(-b[3] // 2) * 2)
    capa = lienzo.crop(b); capa = capa.resize((max(1, capa.width // 2), max(1, capa.height // 2)), Image.LANCZOS)
    return capa, (round(sx - 270 * K) + b[0] // 2, round(gy - SUELO * K) + b[1] // 2)


def _pt(x, y, r, ang): return (x + r * math.cos(math.radians(ang)), y - r * math.sin(math.radians(ang)))   # angulo en grados, arriba positivo


def _cuerpo_frente(p, s, est, cara, t):
    piel = est["piel"]; cam = est.get("camisa"); pan = est.get("pantalon"); largo = est.get("pantalon_largo", True)
    def brazo(sh, el, ha):   # con borde: de frente el brazo pasa sobre la camisa (manga larga del mismo color = no se veia)
        hueso = lambda pts, rr, c: [limb(p, [pts[k], pts[k + 1]], [rr[k], rr[k + 1]], c) for k in range(len(pts) - 1)]
        larga = cam and est.get("manga") == "larga"; c = cam if larga else piel; borde = "#8a8a8a" if _oscurece(c, 1.) < "#404040" else _oscurece(c, .6)   # oscuro: borde gris
        hueso([sh, el, point(el, ha, .82) if larga else ha], [12.4, 11.8, 11] if larga else [10.4, 10.4, 9.4], borde)
        hueso([sh, el, ha], [7.45, 7.45, 6.6], piel)
        if cam and est.get("manga") == "corta": limb(p, [sh, point(sh, el, .72)], [10, 9.6], cam)
        elif larga: hueso([sh, el, point(el, ha, .82)], [10, 9.4, 8.6], cam)
    if s.get("solo_brazos"):
        brazo(s["shoulder_r"], s["elbow_r"], s["hand_r"])
        return
    x, y = s["head"]; estilo, cpelo = est.get("cabello") or ("calvo", None)
    if estilo == "largo" and cpelo: p.poly([_pt(x, y, 39, a) for a in range(0, 181, 15)] + [(x - 40, y + 58), (x + 40, y + 58)], _oscurece(cpelo, .85))   # pelo largo detras
    for k, sg in (("r", -1), ("l", 1)):
        hip, kn, ft = s[f"hip_{k}"], s[f"knee_{k}"], s[f"foot_{k}"]; limb(p, [hip, kn, ft], [11.34, 9.55, 8.4], piel)
        if pan and largo: limb(p, [hip, kn, point(kn, ft, .9)], [13.9, 11.9, 11], pan)
        elif pan: limb(p, [hip, point(hip, kn, .78)], [13.9, 12.3], pan)
        fx, fy = ft; p.ellipse((fx - 12 + 4 * sg, fy - 5, fx + 12 + 4 * sg, fy + 10), est.get("zapatos", piel))
    pel = s["pelvis"]; pecho = point(s["shoulder_r"], s["shoulder_l"], .5); pecho = (pecho[0], pecho[1] + 8)
    limb(p, [s["neck"], pecho, pel], [9.2, 20, 17], piel, rounding=.18)
    if cam:
        limb(p, [point(pecho, s["neck"], .55), pecho, point(pecho, pel, 1.06)], [13, 24, 21], cam, rounding=.18)
        if est.get("rayas"):
            for q in (.3, .5, .7, .9): c0 = point(pecho, pel, q); p.line([(c0[0] - 21, c0[1]), (c0[0] + 21, c0[1])], est["rayas"], width=3.4)
    if est.get("falda"): p.poly([(pel[0] - 18, pel[1] - 10), (pel[0] + 18, pel[1] - 10), (pel[0] + 36, pel[1] + 54), (pel[0] - 36, pel[1] + 54)], est["falda"])
    for k in ("l", "r"): brazo(s[f"shoulder_{k}"], s[f"elbow_{k}"], s[f"hand_{k}"])   # el derecho encima: es el cercano a la camara al girar (el de lado) y el que rasguea o lleva el micro
    p.ellipse((x - 35.2, y - 35.2, x + 35.2, y + 35.2), piel)
    if est.get("robot"):
        _tornillos(p, [s["elbow_r"], s["elbow_l"], s["knee_r"], s["knee_l"]]); _nucleo(p, point(pecho, pel, .25), t, cara[1])
        g = s.get("giro_cara", 0.); _cabeza_robot(p, x + 14 * g, y, cara, 1 - .35 * abs(g)); return
    if cpelo and estilo != "calvo":   # gorro de pelo con fleco
        p.poly([_pt(x, y, 38.5, a) for a in range(195, -16, -15)] + [_pt(x, y + 9, 31, a) for a in range(-10, 191, 20)], cpelo)
        if estilo == "coleta": p.ellipse((x + 30, y - 30, x + 52, y - 8), _oscurece(cpelo, .8))
    elif cpelo:   # calvo con canas a los lados
        for sg in (-1, 1): p.ellipse((x + sg * 34 - 6, y - 8, x + sg * 34 + 6, y + 10), cpelo)
    g = s.get("giro_cara", 0.); _cara_frente(p, x + 14 * g, y, est, cara, t, 1 - .35 * abs(g))   # tres cuartos: la cara se corre hacia donde mira
    if est.get("gorra"):
        p.poly([_pt(x, y, 39, a) for a in range(185, -6, -10)] + [(x + 38, y - 12), (x - 38, y - 12)], est["gorra"])
        p.ellipse((x - 34, y - 20, x + 34, y - 8), _oscurece(est["gorra"], .8))


def _cara_frente(p, x, y, est, cara, t, ancho=1.):   # ancho < 1: la cara girada (ojos mas juntos)
    expr, boca, cerrado = cara
    for sg in (-1, 1):
        ox, oy = x + 12 * sg * ancho, y - 4
        if cerrado or expr == "dormido": p.line([(ox - 5, oy), (ox + 5, oy)], TINTA, width=2.6)
        else: r = 6.4 if expr in ("sorpresa", "miedo") else 5.2; p.ellipse((ox - r * .7, oy - r, ox + r * .7, oy + r), TINTA)
        if est.get("lentes"): p.d.ellipse((*p.p((ox - 9, oy - 8)), *p.p((ox + 9, oy + 8))), outline=TINTA, width=max(1, round(2.2 * p.scale)))
        dy = {"enojo": (-3, 3), "triste": (3, -3), "sorpresa": (-6, -6)}.get(expr, (0, 0))
        p.line([(x + sg * 5, y - 15 + dy[0]), (x + sg * 19, y - 15 + dy[1])], TINTA, width=3)
    if est.get("lentes"): p.line([(x - 3, y - 4), (x + 3, y - 4)], TINTA, width=2)
    my = y + 15
    if boca > .05: a = 3 + 8 * boca; p.ellipse((x - 6, my - a, x + 6, my + a), TINTA)   # canta / habla: abre con la voz
    elif expr in ("feliz", "risa"): p.line([(x - 9 + k * 1.5, my + 4 * math.sin(math.pi * k / 12) - 2) for k in range(13)], TINTA, width=2.8)
    elif expr in ("sorpresa", "miedo"): p.ellipse((x - 5, my - 7, x + 5, my + 7), TINTA)
    else: p.line([(x - 6, my), (x + 6, my)], TINTA, width=2.6)
