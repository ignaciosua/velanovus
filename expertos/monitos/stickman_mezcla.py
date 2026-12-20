import zlib
import re
from concurrent.futures import CancelledError
import numpy as np

AMBIENTE = {
    "ciudad": ("kresiek-amb-outside/amb_outdoor1_loop.ogg", .08), "cruce": ("kresiek-amb-outside/amb_outdoor1_loop.ogg", .09),
    "bosque": ("antoine-nature/Nature Sounds Pack/Ambient/AmbientNatureOutside.wav", .10), "cima": ("isaiah-birds/birds-isaiah658_0.ogg", .07), "jardin": ("isaiah-birds/birds-isaiah658_0.ogg", .06),
    "alberca": ("rubberduck-water-40/loop_water_01.ogg", .05), "playa": ("rubberduck-water-40/loop_water_02.ogg", .09),
    "recamara": ("the-shop/TheShopCollection_convenience_store_drinks_fridge_drone.wav", .04), "aeropuerto": ("starninjas-crowd/crowd_shouting_0.ogg", .025),
    "cielo": ("the-shop/TheShopCollection_convenience_store_drinks_fridge_drone_2.wav", .06), "plataforma": ("kresiek-amb-outside/amb_outdoor1_loop.ogg", .05),
    "espacio": ("the-shop/TheShopCollection_convenience_store_drinks_fridge_drone_2.wav", .025), "luna": ("the-shop/TheShopCollection_convenience_store_drinks_fridge_drone_2.wav", .02),
    "casa": ("the-shop/TheShopCollection_convenience_store_drinks_fridge_drone.wav", .04),
    "estudio": ("the-shop/TheShopCollection_convenience_store_drinks_fridge_drone_2.wav", .03), "salon": ("the-shop/TheShopCollection_convenience_store_drinks_fridge_drone.wav", .04),
    "oficina": ("the-shop/TheShopCollection_convenience_store_drinks_fridge_drone.wav", .05), "mercado": ("starninjas-crowd/crowd_shouting_0.ogg", .03),
    "consultorio": ("the-shop/TheShopCollection_convenience_store_drinks_fridge_drone_2.wav", .03)}

MUSICA = {
    "alegre": ["carefree", "fluffing-a-duck", "monkeys-spinning-monkeys", "easy-lemon", "merry-go", "jaunty-gumption"],
    "comico": ["quirky-dog", "meatball-parade", "fluffing-a-duck", "monkeys-spinning-monkeys"],
    "tenso": ["scheming-weasel-faster", "sneaky-snitch", "marty-gots-a-plan", "volatile-reaction"],
    "triste": ["heartbreaking", "morning"],
    "misterio": ["investigations", "cipher", "sneaky-adventure"],
    "miedo": ["classic-horror-1", "darkest-child"],
    "epico": ["five-armies", "impact-moderato", "temple-of-the-manes"],
    "reflexivo": ["ambler", "teller-of-the-tales", "decisions", "bossabossa"]}
TITULO = {"fluffing-a-duck": "Fluffing a Duck", "monkeys-spinning-monkeys": "Monkeys Spinning Monkeys", "scheming-weasel-faster": "Scheming Weasel (faster version)",
          "classic-horror-1": "Classic Horror 1", "local-forecast-elevator": "Local Forecast - Elevator", "marty-gots-a-plan": "Marty Gots a Plan", "bossabossa": "BossaBossa"}
REMATE = {"alegre": "jingles_PIZZI00", "comico": "jingles_PIZZI03", "tenso": "jingles_HIT02", "epico": "jingles_STEEL00"}   # triste, misterio, miedo y reflexivo cierran sin remate
POR_EMOCION = {"risa": "comico", "feliz": "alegre", "sorpresa": "comico", "enojo": "tenso", "miedo": "miedo", "triste": "triste", "dolor": "triste", "piensa": "reflexivo"}


def tono(guion):
    """el tono que dijo el guion ("tono") o el de las emociones que mas aparecen; alegre si no hay"""
    t = str(guion.get("tono") or "").lower()
    if t in MUSICA: return t
    cuenta = {}
    for e in guion.get("escenas", []):
        for a in e.get("acciones", []):
            k = POR_EMOCION.get(str(a.get("emocion") or "").lower())
            if k: cuenta[k] = cuenta.get(k, 0) + 1
    return max(cuenta, key=lambda k: (cuenta[k], k)) if cuenta else "alegre"


def pista(guion):
    """(tono, nombre de la pista); la eleccion depende del texto del guion, no del azar (el mismo guion suena igual)"""
    t = tono(guion); ps = MUSICA[t]
    return t, ps[zlib.crc32(repr(guion.get("escenas", "")).encode()) % len(ps)]


def credito(nombre):
    return f"Música: «{TITULO.get(nombre, nombre.replace('-', ' ').title())}» Kevin MacLeod (incompetech.com), CC BY 4.0"


def credito_ambiente(fondos):   # de los sonidos de lugar, el único que pide crédito (los demás son CC0)
    return "Ambiente: «Nature Sounds Pack» Antoine Goumain (opengameart.org), CC BY 4.0" if any(AMBIENTE.get(f, ("",))[0].startswith("antoine") for f in fondos) else ""


def banda(guion, duraciones, segundos, sr, proveedor):
    """Devuelve audio original, nombre, crédito y aviso. None conserva la biblioteca y False pide silencio musical."""
    if proveedor is None:
        _, nombre = pista(guion)
        return None, nombre, credito(nombre), ""
    if proveedor is False:
        return None, "", "", ""
    try:
        escenas = [(e.get("fondo", ""), t) for e, t in zip(guion.get("escenas", []), duraciones)]
        audio, nombre, autor = proveedor(tono=tono(guion), escenas=escenas, segundos=segundos, sr=sr)
        audio = np.asarray(audio, dtype=np.float32)
        if audio.ndim != 1 or len(audio) < sr // 4 or not np.isfinite(audio).all() or np.std(audio) < 1e-5:
            raise ValueError("Se esperaba una pista mono con sonido")
        if not isinstance(nombre, str) or not nombre or not isinstance(autor, str):
            raise ValueError("Faltan los datos de la pista")
        return audio, nombre, autor, ""
    except CancelledError:
        raise
    except Exception:
        __import__("traceback").print_exc()
        aviso = ("The soundtrack could not be generated. Your video is ready without music."
                 if guion.get("idioma") == "en" else
                 "No se pudo generar la pista. Tu video está listo sin música.")
        return None, "", "", aviso


def ajusta_pista(audio, n, sr, voces):
    """Ajusta la duración del instrumental con cruces suaves y reserva espacio para los diálogos."""
    x = np.asarray(audio, dtype=np.float32)
    if n < 1 or x.ndim != 1 or len(x) < 2:
        raise ValueError("Duración o pista inválida")
    y = np.empty(n, dtype=np.float32)
    fin = min(n, len(x))
    y[:fin] = x[:fin]
    cruce = min(round(sr * .12), len(x) // 4)
    while fin < n:
        inicio = fin - cruce
        if cruce:
            q = np.sin(np.linspace(0, np.pi / 2, cruce)) ** 2
            y[inicio:fin] = (1 - q) * y[inicio:fin] + q * x[:cruce]
        hasta = min(n, inicio + len(x))
        y[fin:hasta] = x[cruce:hasta - inicio]
        fin = hasta
    y -= y.mean()
    y *= min(.18 / max(1e-6, np.std(y)), .9 / max(1e-6, np.max(np.abs(y))))
    for tramo in (y[:round(sr * .3)], y[::-1][:round(sr * .85)]):
        tramo *= np.sin(np.linspace(0, np.pi / 2, len(tramo))) ** 2
    return y * ducking(n, voces, sr)


TONO = {"nino": 1.19, "mayor": .89}   # factor de tono (misma duracion)
EDAD = (re.compile(r"\b(nin[oa]s?|hij[oa]s?|bebe|chiquit|kid|boy|girl|child|son|daughter)"), re.compile(r"\b(abuel[oa]s?|ancian[oa]s?|viejit|grand(pa|ma|father|mother)|old)"))


def edad(p):
    """nino, mayor o "" segun vestuario, nombre y papel del personaje"""
    t = " ".join(str(p.get(k) or "") for k in ("vestuario", "nombre", "papel", "edad")).lower().replace("ñ", "n")
    return "nino" if p.get("vestuario") == "nina" or EDAD[0].search(t) else "mayor" if p.get("vestuario") == "abuelo" or EDAD[1].search(t) else ""


def tonos(personajes, generos):
    """{nombre: factor de tono}: solo hay una voz de mujer y una de hombre; la edad la sube o la baja, y los demas del mismo genero se separan un poco"""
    out, usados = {}, {}
    for p in personajes:
        n = p.get("nombre")
        if not n: continue
        u = usados.setdefault("mujer" if generos.get(n) == "mujer" else "hombre", set()); b = TONO.get(edad(p), 1.)
        f = next((round(b * x, 3) for x in (1., .94, 1.06, .9, 1.1) if round(b * x, 3) not in u), b); u.add(f); out[n] = f
    return out


def cambia_tono(a, f, sr=16000):
    """sube (f > 1) o baja el tono sin cambiar la duracion (ffmpeg asetrate + atempo)"""
    if f == 1 or a is None or not len(a): return a
    import subprocess
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-", "-af", f"asetrate={sr * f:.0f},aresample={sr},atempo={1 / f:.4f}", "-f", "f32le", "-"],
                       input=np.asarray(a, np.float32).tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def recorta(a, sr=16000, umbral=.02, deja=.04):
    """quita el silencio de antes y despues de la voz (Kokoro deja ~0.18 s y ~0.16 s), dejando `deja` s de aire"""
    if a is None or not len(a): return a
    sobre = np.flatnonzero(np.abs(a) > umbral * max(1e-6, np.abs(a).max()))
    if not len(sobre): return a
    d = int(deja * sr); return a[max(0, sobre[0] - d):sobre[-1] + d + 1]


def ducking(n, tramos, sr, baja=.3, ataque=.15, suelta=.5):
    """ganancia 0..1 de largo n: `baja` mientras alguien habla (tramos en s), sube despacio al callarse (suelta) y baja rapido (ataque)"""
    g = np.ones(n, np.float32)
    for a, b in tramos: g[max(0, int(a * sr)):max(0, int(b * sr))] = baja
    # suavizado de un polo, distinto al bajar y al subir; a 100 Hz para que sea rapido y luego se interpola
    k = max(1, sr // 100); c = g[::k].copy(); out = np.empty_like(c); v = 1.
    ka, ks = 1 - np.exp(-1 / (ataque * 100)), 1 - np.exp(-1 / (suelta * 100))
    for i, x in enumerate(c): v += (x - v) * (ka if x < v else ks); out[i] = v
    return np.interp(np.arange(n), np.arange(len(out)) * k, out).astype(np.float32)


def loudnorm(wav, I=-16., TP=-1.5, LRA=11.):
    """filtro de ffmpeg para dejar el audio en I LUFS: dos pasadas (la de una sola se queda ~2 LU abajo en videos cortos)"""
    import json, re, subprocess
    comp = "acompressor=threshold=-20dB:ratio=3:attack=5:release=120:makeup=2,"   # compresor suave de dialogo: baja los picos para poder subir el volumen
    f = comp + f"loudnorm=I={I}:TP={TP}:LRA={LRA}"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", wav, "-af", f + ":print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(re.findall(r"\{[^{}]*\}", r)[-1])
    return (f + f":measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}"
            f":offset={m['target_offset']}:linear=true")
