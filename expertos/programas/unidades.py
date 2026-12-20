# Experto PROGRAMA unidades: convierte cantidades entre unidades (longitud, masa, volumen, area, tiempo, velocidad, datos y temperatura).
# Exacto: factor a la unidad base de cada magnitud (temperatura: formula afin). Monedas NO (cambian cada dia; necesitarian un servicio externo).
import numpy as np
DESCRIPCION = "Conversion de unidades: convierte cantidades entre unidades de longitud, peso, volumen, area, tiempo, velocidad, datos (MB, GB) y temperatura (C, F, K). Exacto."
ENTRADA = {"x": "cantidades (lista de numeros)", "de": "unidad de origen (p. ej. 'km', 'lb', 'F')", "a": "unidad destino (p. ej. 'mi', 'kg', 'C')"}
SALIDA = "las cantidades convertidas"
PERFIL = "paralelo-datos"
EJEMPLOS = ["convierte 5 km a millas", "cuantos grados centigrados son 98 F", "pasa 3 libras a kilos", "cuantos GB son 2048 MB"]
F = {
    "mm": ("L", 1e-3), "cm": ("L", 1e-2), "m": ("L", 1.0), "km": ("L", 1e3), "in": ("L", 0.0254), "ft": ("L", 0.3048), "yd": ("L", 0.9144), "mi": ("L", 1609.344),
    "mg": ("M", 1e-6), "g": ("M", 1e-3), "kg": ("M", 1.0), "t": ("M", 1e3), "oz": ("M", 0.028349523125), "lb": ("M", 0.45359237),
    "ml": ("V", 1e-3), "l": ("V", 1.0), "m3": ("V", 1e3), "gal": ("V", 3.785411784), "cup": ("V", 0.2365882365),
    "m2": ("A", 1.0), "km2": ("A", 1e6), "ha": ("A", 1e4), "ft2": ("A", 0.09290304), "acre": ("A", 4046.8564224),
    "s": ("T", 1.0), "min": ("T", 60.0), "h": ("T", 3600.0), "dia": ("T", 86400.0), "semana": ("T", 604800.0),
    "m/s": ("S", 1.0), "km/h": ("S", 1 / 3.6), "mph": ("S", 0.44704), "nudo": ("S", 1852 / 3600),
    "B": ("D", 1.0), "KB": ("D", 1e3), "MB": ("D", 1e6), "GB": ("D", 1e9), "TB": ("D", 1e12), "KiB": ("D", 1024.0), "MiB": ("D", 1024.0 ** 2), "GiB": ("D", 1024.0 ** 3)}
ALIAS = {"millas": "mi", "milla": "mi", "kilometros": "km", "metros": "m", "pies": "ft", "pulgadas": "in", "libras": "lb", "kilos": "kg", "gramos": "g", "litros": "l",
         "galones": "gal", "horas": "h", "minutos": "min", "segundos": "s", "dias": "dia", "celsius": "C", "centigrados": "C", "fahrenheit": "F", "kelvin": "K"}
TEMP = {"C": (1.0, 0.0), "F": (5 / 9, -32 * 5 / 9), "K": (1.0, -273.15)}   # a Celsius: c = x * a + b
def _u(u): u = str(u).strip(); return ALIAS.get(u.lower(), u)
def factores(de, a):
    de, a = _u(de), _u(a)
    if de in TEMP and a in TEMP: (a1, b1), (a2, b2) = TEMP[de], TEMP[a]; return a1 / a2, (b1 - b2) / a2
    if de not in F or a not in F or F[de][0] != F[a][0]: raise ValueError(f"no se puede convertir {de} a {a}")
    return F[de][1] / F[a][1], 0.0
def cpu_python(x, de, a): m, s = factores(de, a); return [v * m + s for v in x]
def cpu_numpy(x, de, a): m, s = factores(de, a); return np.asarray(x, np.float64) * m + s
VARIANTES = {"cpu-python": cpu_python, "cpu-numpy": cpu_numpy}
def ejemplos(n, semilla=0):
    g = np.random.default_rng(semilla); de, a = [("km", "mi"), ("lb", "kg"), ("F", "C"), ("MB", "GiB")][semilla % 4]; return dict(x=g.uniform(-100, 1000, n), de=de, a=a)
def chequea(salida, x, de, a):   # referencia independiente: pasar por la unidad base con divisiones explicitas
    x = np.asarray(x, np.float64)
    if _u(de) in TEMP: c = {"C": x, "F": (x - 32) / 1.8, "K": x - 273.15}[_u(de)]; ref = {"C": c, "F": c * 1.8 + 32, "K": c + 273.15}[_u(a)]
    else: ref = x * F[_u(de)][1] / F[_u(a)][1]
    return bool(np.allclose(np.asarray(salida, np.float64), ref, rtol=1e-9, atol=1e-9))
if __name__ == "__main__":
    assert abs(cpu_python([5], "km", "millas")[0] - 3.10686) < 1e-4 and abs(cpu_python([98.6], "F", "C")[0] - 37) < 1e-9 and abs(cpu_python([0], "C", "K")[0] - 273.15) < 1e-9
    for s in range(4): p = ejemplos(1000, s); assert chequea(cpu_numpy(**p), **p) and chequea(cpu_python(**p), **p)
    try: factores("km", "kg"); raise AssertionError
    except ValueError: pass
    print("OK unidades")
