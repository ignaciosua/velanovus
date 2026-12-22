# Experto PROGRAMA calcula: expresiones matematicas en texto, exactas (sympy) o numericas: aritmetica, porcentajes, potencias, raices,
# trigonometria, ecuaciones (resolver x), derivadas, integrales y estadistica (media, mediana, desviacion). Nombres en espanol o en ingles.
# Seguro: no usa eval de Python sobre el texto; solo caracteres permitidos y nombres de una lista blanca (sympy.parse_expr con diccionario cerrado).
import sys, os, re, math, ast, operator as op, statistics as st
from concurrent.futures import ThreadPoolExecutor
import numpy as np
DESCRIPCION = "Calculadora: resuelve expresiones y operaciones matematicas escritas como texto: porcentajes, IVA, potencias, raices, fracciones, ecuaciones (despejar x), derivadas, integrales, media, mediana y desviacion."
ENTRADA = {"expresiones": "operacion(es) en texto, p. ej. '15% de 2340', '(3+4)^2/7', 'x^2-4=0', 'derivada(x^3)', 'mediana(3,9,1)' (str o lista de str)"}
SALIDA = "el resultado de cada expresion (numero, o texto con la solucion exacta)"
PERFIL = "divergente"
LOTES, REPETICIONES = (1, 100, 1000), 5
EJEMPLOS = ["cuanto es el 15 % de 2340", "resuelve x^2 - 5x + 6 = 0", "calcula la raiz cuadrada de 2 por pi"]
FUN = {"raiz": "sqrt", "sqrt": "sqrt", "seno": "sin", "sen": "sin", "sin": "sin", "coseno": "cos", "cos": "cos", "tangente": "tan", "tan": "tan", "ln": "log", "log": "log",
       "exp": "exp", "abs": "Abs", "factorial": "factorial", "derivada": "diff", "deriva": "diff", "diff": "diff", "integral": "integrate", "integra": "integrate",
       "integrate": "integrate", "media": "media", "promedio": "media", "mean": "media", "mediana": "mediana", "median": "mediana", "desviacion": "desviacion",
       "std": "desviacion", "suma": "suma", "sum": "suma", "max": "Max", "min": "Min", "redondea": "round", "redondear": "round", "round": "round", "pi": "pi", "e": "E", "x": "x", "y": "y", "z": "z", "n": "n"}
PERMITIDO = re.compile(r"^[0-9a-z_+\-*/^().,=%! ]*$")
def _limpia(s):
    s = s.lower().strip().rstrip("?.").replace("×", "*").replace("÷", "/").replace("·", "*").replace("−", "-").replace("**", "^")
    s = re.sub(r"\b(cuanto es|calcula|resuelve|el|la|de la|del)\b", " ", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*(?:de|of)\s*", r"(\1/100)*", s)
    s = re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", s)
    s = re.sub(r"(\d)\s*,\s*(\d{3})(?!\d)", r"\1\2", s) if not re.search(r"\w\(", s) else s
    s = re.sub(r"\b(mas|más)\b", "+", s); s = re.sub(r"\bmenos\b", "-", s); s = re.sub(r"\b(por|veces)\b", "*", s); s = re.sub(r"\b(entre|dividido)\b", "/", s)
    s = re.sub(r"\bal cuadrado\b", "^2", s); s = re.sub(r"\bal cubo\b", "^3", s)
    s = re.sub(r"(?<![a-z0-9_])([a-z])([2-9])(?![0-9a-z_(])", r"\1^\2", s)
    return re.sub(r"\s+", " ", s).strip()
def _dec(a):
    a = float(a); return a.is_integer() and 0 <= a <= 10
def _sympy(s):
    import sympy as sp
    from sympy.parsing.sympy_parser import parse_expr, standard_transformations, implicit_multiplication_application, convert_xor, factorial_notation
    lista = lambda *a: list(a[0]) if len(a) == 1 and isinstance(a[0], (list, tuple)) else list(a)
    loc = {k: getattr(sp, v) for k, v in FUN.items() if hasattr(sp, v)} | {"x": sp.Symbol("x"), "y": sp.Symbol("y"), "z": sp.Symbol("z"), "n": sp.Symbol("n"),
           "media": lambda *a: sp.Rational(sum(map(sp.nsimplify, lista(*a))), len(lista(*a))), "mediana": lambda *a: sp.nsimplify(st.median(lista(*a))),
           "desviacion": lambda *a: sp.sqrt(sp.nsimplify(st.pvariance([sp.nsimplify(v) for v in lista(*a)]))), "suma": lambda *a: sum(lista(*a)), "round": lambda v, d=0: round(float(d), int(v)) if _dec(v) and not _dec(d) else round(float(v), int(d)), "log2": lambda v: sp.log(v, 2), "log10": lambda v: sp.log(v, 10)}
    loc |= {k: loc[v] for k, v in FUN.items() if k not in loc and v in loc}
    for w in re.findall(r"[a-z_]+[0-9]*(?=\()|[a-z_]+", s):   # log2( cuenta como nombre (si no, sympy lo leia como l*o*g*2)
        if w not in loc: raise ValueError(f"nombre no permitido: {w}")
    tr = standard_transformations + (implicit_multiplication_application, convert_xor, factorial_notation)
    p = lambda t: parse_expr(t, local_dict=loc, global_dict={"__builtins__": {}, "Integer": sp.Integer, "Float": sp.Float, "Rational": sp.Rational, "Symbol": sp.Symbol, "Number": sp.Number}, transformations=tr)
    if "=" in s:
        a, b = s.split("=", 1); e = p(a) - p(b); v = sorted(e.free_symbols, key=str) or [sp.Symbol("x")]
        return [sp.nsimplify(r) for r in sp.solve(e, v[0])]
    return p(s)
def _fmt(r):
    import sympy as sp
    if isinstance(r, list): return [_fmt(x) for x in r]
    if isinstance(r, (int, float)): return r
    r = sp.simplify(r)
    if r.free_symbols: return str(r).replace("**", "^")
    if r.is_Integer: return int(r)
    if r.is_real: return float(f"{float(r.evalf(15)):.12g}")
    return str(r.evalf(15))
OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv, ast.Pow: op.pow, ast.USub: op.neg, ast.UAdd: op.pos}
def _rapido(s):   # aritmetica pura: arbol ast con solo numeros y + - * / ^ (sin sympy: ~100x mas rapido)
    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            a, b = ev(n.left), ev(n.right)
            if isinstance(n.op, ast.Pow) and abs(b) > 1000: raise ValueError("potencia grande")
            return OPS[type(n.op)](a, b)
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS: return OPS[type(n.op)](ev(n.operand))
        raise ValueError
    r = ev(ast.parse(s.replace("^", "**"), mode="eval").body); r = float(f"{r:.12g}") if isinstance(r, float) else r; return int(r) if isinstance(r, float) and r.is_integer() and abs(r) < 1e15 else r
def uno(e, rapido=True):
    s = _limpia(str(e))
    if not PERMITIDO.match(s): return f"error: caracteres no permitidos en {e!r}"
    if rapido and re.fullmatch(r"[0-9+\-*/^(). ]+", s):
        try: return _rapido(s)
        except Exception: pass
    try: return _con_limite(s)
    except Exception as x: return f"error: {type(x).__name__}: {x}"
LIMITE_S = 3
def _hijo(s, b):
    try: b.send(_fmt(_sympy(s)))
    except Exception as x: b.send(x)
def _aparte(s):   # Windows no tiene fork: otro Python, que tarda más en arrancar
    import json, subprocess, sys
    try: r = subprocess.run([sys.executable, "-X", "utf8", os.path.abspath(__file__), "--una"], input=s, capture_output=True, encoding="utf-8", timeout=LIMITE_S + 12, creationflags=0x08000000)
    except subprocess.TimeoutExpired: raise TimeoutError(f"la operacion tarda mas de {LIMITE_S} s") from None
    r = json.loads(r.stdout)
    if "tipo" in r: raise type(r["tipo"], (Exception,), {})(r["error"])   # el mismo nombre que verá la persona
    return r["r"]
def _una():
    import json, sys
    try: r = {"r": _fmt(_sympy(sys.stdin.read()))}
    except Exception as x: r = {"tipo": type(x).__name__, "error": str(x)}
    print(json.dumps(r))
def _con_limite(s):
    if os.name == "nt": return _aparte(s)
    import multiprocessing as mp, sympy   # sympy importado antes del fork: el hijo no toma el candado de importacion
    ctx = mp.get_context("fork"); a, b = ctx.Pipe(False); h = ctx.Process(target=_hijo, args=(s, b), daemon=True); h.start()
    try:
        if not a.poll(LIMITE_S): raise TimeoutError(f"la operacion tarda mas de {LIMITE_S} s")
        r = a.recv()
    finally: h.kill(); h.join(); a.close(); b.close()
    if isinstance(r, Exception): raise r
    return r
def _l(v): return [v] if isinstance(v, str) else list(v)
def cpu_sympy(expresiones): return [uno(e, False) for e in _l(expresiones)]
def cpu_rapido(expresiones): return [uno(e) for e in _l(expresiones)]
VARIANTES = {"cpu-sympy": cpu_sympy, "cpu-rapido": cpu_rapido}
def ejemplos(n, semilla=0):   # aritmetica aleatoria con la respuesta exacta calculable aparte (fracciones)
    g = np.random.default_rng(semilla); ex = []
    for _ in range(n):
        a, b, c = g.integers(1, 1000, 3); o1, o2 = g.choice(list("+-*"), 2); ex.append(f"({a} {o1} {b}) {o2} {c}" if semilla % 2 else f"{a}% de {b * 10}")
    return dict(expresiones=ex)
def chequea(salida, expresiones):
    from fractions import Fraction
    for s, e in zip(salida, expresiones):
        m = re.fullmatch(r"(\d+)% de (\d+)", e); ref = Fraction(int(m[1]), 100) * int(m[2]) if m else eval(e, {"__builtins__": {}})   # ponytail: e generado por ejemplos(), solo digitos y +-*()
        if not isinstance(s, (int, float)) or abs(s - float(ref)) > 1e-9 * max(1, abs(float(ref))): return False
    return len(salida) == len(expresiones)
if __name__ == "__main__":
    if sys.argv[1:] == ["--una"]: _una(); sys.exit()
    for s in range(4): p = ejemplos(50 if os.name != "nt" else 3, s); assert chequea(cpu_sympy(**p), **p) and chequea(cpu_rapido(**p), **p), s
    casos = {"15% de 2340": 351, "2340 * 1.16": 2714.4, "0.1 + 0.2": 0.3, "(3+4)^2/7": 7, "x^2-5x+6=0": [2, 3], "2x + 3 = 11": [4], "derivada(x^3)": "3*x^2", "raiz(16)": 4,
             "media(2, 4, 9)": 5, "mediana(3, 9, 1)": 3, "factorial(5)": 120, "5!": 120, "seno(pi/2)": 1, "integral(2x)": "x^2", "10 entre 4": 2.5, "3 al cuadrado mas 1": 10,
             "2,340 + 10": 2350}
    for e, v in casos.items(): r = uno(e); print(f"{e!r} -> {r!r}"); assert r == v or (isinstance(v, float) and abs(r - v) < 1e-9), (e, r, v)
    assert uno("__import__('os').system('ls')").startswith("error") and uno("open('x')").startswith("error")
    print("OK calcula")
