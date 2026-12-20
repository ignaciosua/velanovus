# Experto PROGRAMA fechas: sumar/restar dias, dias entre dos fechas y dia de la semana. Exacto (calendario gregoriano).
import datetime as dt, numpy as np
DESCRIPCION = "Calculo con fechas: suma o resta dias a una fecha, cuenta los dias entre dos fechas y dice el dia de la semana. Fechas en formato AAAA-MM-DD. Exacto."
ENTRADA = {"fechas": "fechas 'AAAA-MM-DD' (lista)", "op": "'suma' (con dias), 'entre' (con hasta) o 'semana'", "dias": "dias a sumar (negativo resta), uno o por fecha", "hasta": "fechas finales para 'entre' (tambien 'navidad', 'año nuevo')"}
SALIDA = "fechas 'AAAA-MM-DD' (suma), numeros de dias (entre) o nombres del dia (semana)"
PERFIL = "paralelo-datos"
EJEMPLOS = ["que fecha es 90 dias despues del 2026-11-15", "cuantos dias faltan del 2026-11-15 al 2026-12-25", "que dia de la semana fue el 1810-09-16"]
DIAS = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"]
def _lista(v, n): return list(v) if np.ndim(v) else [v] * n
RELATIVAS = {"hoy": 0, "today": 0, "manana": 1, "mañana": 1, "tomorrow": 1, "ayer": -1, "yesterday": -1, "pasado manana": 2, "pasado mañana": 2, "antier": -2, "anteayer": -2}
FIESTAS = {"navidad": (12, 25), "christmas": (12, 25), "nochebuena": (12, 24), "christmas eve": (12, 24), "ano nuevo": (1, 1), "año nuevo": (1, 1), "new year": (1, 1), "nochevieja": (12, 31), "fin de ano": (12, 31), "fin de año": (12, 31),
           "reyes": (1, 6), "dia de muertos": (11, 2), "halloween": (10, 31), "san valentin": (2, 14), "valentine's day": (2, 14)}
def _iso(x, desde=None):   # "navidad": la siguiente a partir de `desde` (o de hoy)
    if (f := FIESTAS.get(str(x).strip().lower())):
        d = dt.date.fromisoformat(desde) if desde else dt.date.today(); r = dt.date(d.year, *f); return (r if r >= d else dt.date(d.year + 1, *f)).isoformat()
    return _iso_dia(x)
def _iso_dia(x):   # 'AAAA-MM-DD', o una fecha relativa ("hoy": en una conversacion real truena fromisoformat)
    k = str(x).strip().lower()
    return (dt.date.today() + dt.timedelta(days=RELATIVAS[k])).isoformat() if k in RELATIVAS else str(x)
def _isos(v, desde=None): return [_iso(x, desde and desde[min(i, len(desde) - 1)]) for i, x in enumerate(v)] if np.ndim(v) else _iso(v, desde and desde[0])
def cpu_python(fechas, op, dias=0, hasta=None):
    fechas = _isos(fechas); hasta = _isos(hasta, fechas if np.ndim(fechas) else [fechas]) if hasta is not None else None
    f = [dt.date.fromisoformat(str(x)) for x in fechas]
    if op == "suma": return [(a + dt.timedelta(days=int(d))).isoformat() for a, d in zip(f, _lista(dias, len(f)))]
    if op == "entre": return [(dt.date.fromisoformat(str(b)) - a).days for a, b in zip(f, _lista(hasta, len(f)))]
    if op == "semana": return [DIAS[a.weekday()] for a in f]
    raise ValueError(op)
def cpu_numpy(fechas, op, dias=0, hasta=None):
    fechas = _isos(fechas); hasta = _isos(hasta, fechas if np.ndim(fechas) else [fechas]) if hasta is not None else None
    f = np.asarray(fechas, "datetime64[D]")
    if op == "suma": return (f + np.asarray(dias, "timedelta64[D]")).astype(str).tolist()
    if op == "entre": return (np.asarray(hasta, "datetime64[D]") - f).astype(int).tolist()
    if op == "semana": return np.asarray(DIAS)[(f.astype(int) + 3) % 7].tolist()   # 1970-01-01 fue jueves (3)
    raise ValueError(op)
VARIANTES = {"cpu-python": cpu_python, "cpu-numpy": cpu_numpy}
def _al(g, n): return (np.datetime64("1900-01-01") + g.integers(0, 73000, n).astype("timedelta64[D]")).astype(str)
def ejemplos(n, semilla=0):
    g = np.random.default_rng(semilla); op = ["suma", "entre", "semana"][semilla % 3]; p = dict(fechas=_al(g, n), op=op)
    if op == "suma": p["dias"] = g.integers(-5000, 5000, n)
    if op == "entre": p["hasta"] = _al(g, n)
    return p
def chequea(salida, fechas, op, dias=0, hasta=None):   # referencia independiente: numero de dia juliano con aritmetica entera (Fliegel-Van Flandern)
    def jd(s): y, m, d = map(int, str(s).split("-")); a = (14 - m) // 12; y, m = y + 4800 - a, m + 12 * a - 3; return d + (153 * m + 2) // 5 + 365 * y + y // 4 - y // 100 + y // 400 - 32045
    if op == "suma": return [jd(s) for s in salida] == [jd(f) + int(d) for f, d in zip(fechas, _lista(dias, len(fechas)))]
    if op == "entre": return list(salida) == [jd(b) - jd(a) for a, b in zip(fechas, _lista(hasta, len(fechas)))]
    return list(salida) == [DIAS[jd(f) % 7] for f in fechas]
if __name__ == "__main__":
    assert cpu_python(["2026-11-15"], "suma", 90) == ["2027-02-13"] and cpu_numpy(["2026-11-15"], "entre", hasta=["2026-12-25"]) == [40]
    assert cpu_numpy(["1810-09-16"], "semana") == cpu_python(["1810-09-16"], "semana") == ["domingo"] and cpu_python(["2024-02-28"], "suma", 1) == ["2024-02-29"]
    assert cpu_python(["2026-12-19"], "entre", hasta=["navidad"]) == [6] and cpu_numpy(["2026-12-26"], "entre", hasta=["Navidad"]) == [364] and cpu_python(["2026-12-19"], "entre", hasta="año nuevo") == [13]
    for s in range(6):
        p = ejemplos(500, s); assert chequea(cpu_python(**p), **p) and chequea(cpu_numpy(**p), **p)
    print("OK fechas")
