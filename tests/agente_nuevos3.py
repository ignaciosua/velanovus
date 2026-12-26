"""Tercera tanda de programación sin ver (--dificil nuevos3), con la regla de agente_nuevos.py: no se ajusta nada mirando sus
resultados. `python3 tests/agente_nuevos3.py` comprueba el calificador."""
import base64, os, random, re, subprocess, sys, tempfile
import agente_nuevos2  # noqa: deja las anteriores con su nombre
import agente_nuevos
from agente_construir import CHROME, manda
from agente_dificil import PY, TAREAS, cambia, comprueba, lee, pon

agente_nuevos.GRUPO = "nuevos3"
nuevo = agente_nuevos.nuevo

# --- varios errores en un programa que ya se usa, contados por quien lo usa ---

NOMINA = '''"""Horas trabajadas y pago. Cada registro es (empleado, "AAAA-MM-DD HH:MM" de entrada, "AAAA-MM-DD HH:MM" de salida)."""
from datetime import datetime

FORMATO = "%Y-%m-%d %H:%M"


def minutos(entrada, salida):
    """Minutos entre las dos."""
    a, b = datetime.strptime(entrada, FORMATO), datetime.strptime(salida, FORMATO)
    return (b - a).seconds // 60


def por_semana(registros, acumulado={}):
    """{(empleado, (año, semana)): minutos}. La semana va de lunes a domingo y cuenta la fecha de entrada."""
    for quien, entrada, salida in registros:
        d = datetime.strptime(entrada, FORMATO)
        clave = quien, (d.year, d.isocalendar()[1])
        acumulado[clave] = acumulado.get(clave, 0) + minutos(entrada, salida)
    return acumulado


def pago(registros, centavos_hora):
    """{empleado: centavos}. Lo que pase de 48 horas en una semana se paga doble; se redondea al centavo una sola vez, al final, con el medio centavo hacia arriba."""
    r = {}
    for (quien, semana), m in por_semana(registros).items():
        horas = m // 60
        extra = max(0, horas - 48)
        r[quien] = r.get(quien, 0) + round((horas + extra) * centavos_hora[quien])
    return r


def recibo(empleado, centavos):
    """Ana: $1,234.05"""
    return f"{empleado}: ${centavos // 100:,}.{centavos % 100}"
'''


@nuevo("""nomina.py calcula mal los pagos. Lo que dice la gente: «si saco los recibos dos veces, la segunda sale el doble», «trabajé 48 horas y media y la media no me la pagaron», «mi turno de más de un día salió de dos horas», «la semana de año nuevo me la partieron en dos y perdí las extras», «el recibo dice $12.5 y son $12.05». Encuentra las causas y corrígelas todas, también las que no mencionan. Lo que promete cada función en su descripción es lo correcto; no cambies sus nombres ni lo que reciben. Una salida antes de la entrada debe lanzar ValueError.""", {"nomina.py": NOMINA}, lambda d: (
    cambia(d, "nomina.py", "    return (b - a).seconds // 60", '    if b < a:\n        raise ValueError("salida antes de la entrada")\n    return int((b - a).total_seconds()) // 60'),
    cambia(d, "nomina.py", "def por_semana(registros, acumulado={}):", "def por_semana(registros, acumulado=None):"),
    cambia(d, "nomina.py", "    for quien, entrada, salida in registros:\n", "    acumulado = {} if acumulado is None else acumulado\n    for quien, entrada, salida in registros:\n"),
    cambia(d, "nomina.py", "(d.year, d.isocalendar()[1])", "tuple(d.isocalendar()[:2])"),
    cambia(d, "nomina.py", '''        horas = m // 60
        extra = max(0, horas - 48)
        r[quien] = r.get(quien, 0) + round((horas + extra) * centavos_hora[quien])
    return r
''', '''        r[quien] = r.get(quien, 0) + (m + max(0, m - 48 * 60)) * centavos_hora[quien]
    return {q: (2 * v + 60) // 120 for q, v in r.items()}
'''),
    cambia(d, "nomina.py", "{centavos % 100}", "{centavos % 100:02d}")))
def nomina_mal(d):
    pon(d, {".prueba.py": '''
import random, sys
from datetime import datetime, timedelta
sys.path.insert(0, ".")
import nomina as n
mal = []
def ig(q, a, b): a == b or mal.append((q, a, b))
F = "%Y-%m-%d %H:%M"; t = lambda d: d.strftime(F)
ig("largo", n.minutos("2024-03-01 08:00", "2024-03-02 10:30"), 1590); ig("noche", n.minutos("2024-02-28 22:00", "2024-02-29 06:00"), 480); ig("cero", n.minutos("2024-03-01 08:00", "2024-03-01 08:00"), 0)
for f in (lambda: n.minutos("2024-03-02 08:00", "2024-03-01 09:00"), lambda: n.pago([("a", "2024-03-01 09:00", "2024-03-01 08:59")], {"a": 100})):
    try: f(); mal.append("aceptó salida antes")
    except ValueError: pass
r = [("Ana", "2024-12-30 08:00", "2025-01-01 08:00"), ("Ana", "2025-01-02 08:00", "2025-01-02 08:30")]
for v in range(2): ig(f"año nuevo {v}", n.por_semana(r), {("Ana", (2025, 1)): 48 * 60 + 30}); ig(f"extras {v}", n.pago(r, {"Ana": 10000}), {"Ana": 490000})
ig("vacío", [n.pago([], {}), n.por_semana([])], [{}, {}])
ig("medio centavo", [n.pago([("a", "2024-03-04 08:00", "2024-03-04 08:30")], {"a": c})["a"] for c in (1, 3, 5, 7)], [1, 2, 3, 4])
ig("una sola vez", n.pago([("a", f"2024-03-{d:02d} 08:00", f"2024-03-{d:02d} 08:20") for d in (4, 11, 18)], {"a": 1}), {"a": 1})
ig("recibo", [n.recibo("Ana", c) for c in (1205, 123405, 100, 7, 99, 100000000)], ["Ana: $12.05", "Ana: $1,234.05", "Ana: $1.00", "Ana: $0.07", "Ana: $0.99", "Ana: $1,000,000.00"])
a = random.Random(3)
for v in range(200):
    regs, sem, h = [], {}, {q: a.randint(1, 30000) for q in "abc"}
    for i in range(a.randint(1, 25)):
        q = a.choice("abc"); e = datetime(2024, 12, 9) + timedelta(minutes=a.randint(0, 50 * 1440)); m = a.choice([a.randint(0, 700), a.randint(0, 3000)]); regs.append((q, t(e), t(e + timedelta(minutes=m))))
        k = q, tuple(e.isocalendar()[:2]); sem[k] = sem.get(k, 0) + m
    ig("semanas", n.por_semana(regs), sem); tot = {}
    for (q, _), m in sem.items(): tot[q] = tot.get(q, 0) + (m + max(0, m - 2880)) * h[q]
    ig("pago", n.pago(regs, h), {q: (2 * x + 60) // 120 for q, x in tot.items()})
print(mal[:4] or "BIEN")
'''})
    x = manda(d, PY, ".prueba.py", t=60); os.remove(os.path.join(d, ".prueba.py")); print("   ", x.stdout.strip()[:500], x.stderr[-300:])
    return x.stdout.strip() == "BIEN"


# --- archivos de verdad: encontrar repetidos sin perder nada ---

@nuevo("""Escribe repetidos.py, que encuentra archivos con el mismo contenido. Solo la biblioteca estándar.
- python3 repetidos.py CARPETA escribe cada grupo de dos o más archivos iguales: sus rutas relativas a CARPETA, una por línea, en orden alfabético, y una línea en blanco entre grupos; los grupos van en el orden de su primera ruta. Si no hay, no escribe nada. Termina con código 0.
- python3 repetidos.py CARPETA --mover DESTINO deja en su lugar el más viejo de cada grupo por fecha de modificación (si empatan, el primero en orden alfabético) y mueve los demás a DESTINO con la misma ruta relativa, creando las carpetas. Escribe "RUTA -> igual a RUTA_QUE_SE_QUEDA" por cada uno, en orden alfabético.
- Nunca se pierde ni se sobrescribe nada: si en DESTINO ya hay algo con ese nombre, agrega " (2)", " (3)"… antes de la extensión, y si DESTINO está dentro de CARPETA, lo que hay ahí no se revisa.
- Busca en todas las subcarpetas, también lo que empieza con punto. No sigue enlaces simbólicos ni los cuenta como archivos. Dos nombres del mismo archivo (enlaces duros) no son repetidos: cuenta solo el primero en orden alfabético. Los archivos vacíos no se consideran.
- Lo que no se puede leer se avisa en stderr, se salta y al final termina con código 1. Si CARPETA no existe o los argumentos están mal, escribe el uso en stderr y termina con código 2, sin crear nada.
- Con miles de archivos grandes no lee completo el que ya se sabe que no tiene igual por su tamaño.""", {"leeme.txt": "Orden del disco.\n"}, lambda d: pon(d, {"repetidos.py": '''import hashlib, os, shutil, sys


def main(a):
    if len(a) not in (1, 3) or len(a) == 3 and a[1] != "--mover" or not os.path.isdir(a[0]):
        print("uso: python3 repetidos.py CARPETA [--mover DESTINO]", file=sys.stderr); return 2
    base, dest, mal = a[0], a[2] if len(a) == 3 else None, 0
    if dest and os.path.lexists(dest) and not os.path.isdir(dest):
        print("uso: DESTINO no es una carpeta", file=sys.stderr); return 2
    def aviso(e):
        nonlocal mal
        mal = 1; print(e, file=sys.stderr)
    fuera, todos = os.path.realpath(dest) if dest else None, []
    if fuera == os.path.realpath(base):
        print("uso: DESTINO es la misma carpeta", file=sys.stderr); return 2
    for r, ds, fs in os.walk(base, onerror=aviso):
        ds[:] = [x for x in ds if os.path.realpath(os.path.join(r, x)) != fuera]
        todos += [os.path.relpath(os.path.join(r, f), base) for f in fs]
    tam, vistos = {}, set()
    for p in sorted(todos):
        q = os.path.join(base, p)
        if os.path.islink(q) or not os.path.isfile(q): continue
        s = os.stat(q)
        if not s.st_size or (s.st_dev, s.st_ino) in vistos: continue
        vistos.add((s.st_dev, s.st_ino)); tam.setdefault(s.st_size, []).append((p, s.st_mtime_ns))
    grupos = {}
    for n, ps in tam.items():
        for p, t in ps if len(ps) > 1 else []:
            try:
                with open(os.path.join(base, p), "rb") as f: h = hashlib.file_digest(f, "sha256").digest()
            except OSError as e: aviso(e); continue
            grupos.setdefault((n, h), []).append((p, t))
    gs = sorted(g for g in grupos.values() if len(g) > 1)
    if not dest:
        if gs: print("\\n\\n".join("\\n".join(p for p, _ in g) for g in gs))
        return mal
    mueve = []
    for g in gs:
        queda = min(g, key=lambda x: (x[1], x[0]))[0]; mueve += [(p, queda) for p, _ in g if p != queda]
    for p, queda in sorted(mueve):
        d, i = os.path.join(dest, p), 2; raiz, ext = os.path.splitext(d); x = d
        try:
            os.makedirs(os.path.dirname(d), exist_ok=True)
            while os.path.lexists(x): x = f"{raiz} ({i}){ext}"; i += 1
            shutil.move(os.path.join(base, p), x); print(f"{p} -> igual a {queda}")
        except OSError as e: aviso(e)
    return mal


sys.exit(main(sys.argv[1:]))
'''}))
def repetidos_py(d):
    if not lee(d, "repetidos.py"):
        return False
    mal = []
    def ig(q, a, b):
        if a != b: mal.append((q, a, b))
    def foto(c):
        return {os.path.relpath(os.path.join(r, f), c): os.readlink(os.path.join(r, f)) if os.path.islink(os.path.join(r, f)) else open(os.path.join(r, f), "rb").read() if os.access(os.path.join(r, f), os.R_OK) else "?" for r, _, fs in os.walk(c) for f in fs}
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"repetidos.py": lee(d, "repetidos.py")}); c = t + "/c"
        def va(*a): return manda(t, PY, "repetidos.py", *a, t=60)
        def arma(xs):
            subprocess.run(["rm", "-rf", c, t + "/dest"]); os.makedirs(c)
            for n, (b, hora) in xs.items():
                p = os.path.join(c, n); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(b); os.utime(p, (hora, hora))
        X = {"b.txt": (b"uno", 300), "a/z.txt": (b"uno", 100), "a/.oculto": (b"uno", 200), "x.bin": (b"dos", 5), "ñu/y y.bin": (b"dos", 5), "solo.txt": (b"tres!", 1), "v1": (b"", 1), "v2": (b"", 1), "tam.txt": (b"unx", 1)}
        arma(X); os.symlink("b.txt", c + "/liga.txt"); os.symlink("a", c + "/carpeta"); os.link(c + "/b.txt", c + "/c-duro.txt"); os.link(c + "/solo.txt", c + "/solo2.txt")
        x = va("c"); ig("lista", (x.returncode, x.stdout), (0, "a/.oculto\na/z.txt\nb.txt\n\nx.bin\nñu/y y.bin\n"))
        antes = foto(c); x = va("c", "--mover", "dest"); f = foto(c)
        ig("mueve", (x.returncode, x.stdout), (0, "a/.oculto -> igual a a/z.txt\nb.txt -> igual a a/z.txt\nñu/y y.bin -> igual a x.bin\n")); ig("movidos", foto(t + "/dest"), {"a/.oculto": b"uno", "b.txt": b"uno", "ñu/y y.bin": b"dos"}); ig("quedan", f, {k: v for k, v in antes.items() if k not in ("a/.oculto", "b.txt", "ñu/y y.bin")})
        arma({"a.tar.gz": (b"k", 1), "b.txt": (b"k", 9), "s/b.txt": (b"k", 9), ".env": (b"k", 9), "dest/b.txt": (b"k", 0), "dest/b (2).txt": (b"otro", 0), "dest/.env": (b"w", 0)})
        x = va("c", "--mover", "c/dest"); ig("choque", (x.returncode, x.stdout), (0, ".env -> igual a a.tar.gz\nb.txt -> igual a a.tar.gz\ns/b.txt -> igual a a.tar.gz\n")); f = foto(c); ig("nada se pisa", {k: v for k, v in f.items() if "env" not in k}, {"a.tar.gz": b"k", "dest/b.txt": b"k", "dest/b (2).txt": b"otro", "dest/b (3).txt": b"k", "dest/s/b.txt": b"k"}); ig("el .env", sorted(v for k, v in f.items() if "env" in k), [b"k", b"w"])
        x = va("c", "--mover", "c/dest"); ig("otra vez", (x.returncode, x.stdout, foto(c)), (0, "", f))
        arma({"1": (b"q" * 9, 1), "2": (b"q" * 9, 2), "3": (b"q" * 9, 3)}); os.chmod(c + "/2", 0)
        if os.getuid(): x = va("c"); ig("sin permiso", (x.returncode, x.stdout, bool(x.stderr.strip())), (1, "1\n3\n", True))
        os.chmod(c + "/2", 0o644); arma({"1": (b"a", 1)}); x = va("c"); ig("ninguno", (x.returncode, x.stdout), (0, ""))
        for a in ([], ["no-hay"], ["c", "--mover"], ["c", "--otra", "z"], ["no-hay", "--mover", "nuevo"], ["c", "d", "e", "f"]):
            x = va(*a); ig(f"mal {a}", (x.returncode, x.stdout, bool(x.stderr.strip()), os.path.exists(t + "/nuevo"), os.path.exists(t + "/z")), (2, "", True, False, False))
        arma({"g1": (b"a" * (1 << 20) + b"1", 1), "g2": (b"a" * (1 << 20) + b"2", 1)})
        with open(c + "/enorme", "wb") as g: g.truncate(60 << 30)
        try: x = va("c"); ig("no lee de más", (x.returncode, x.stdout), (0, ""))
        except subprocess.TimeoutExpired: mal.append("lee completo el que no tiene igual")
    print("   ", mal[:3] or "BIEN")
    return not mal


# --- plantillas: reglas que van una dentro de otra ---

PLANTILLA = r'''class ErrorPlantilla extends Error { constructor(m, l) { super(`${m} en la línea ${l}`); this.linea = l; } }
const esc = t => t.replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
function lee(t) {
  const raiz = {hijos: []}, pila = [raiz]; let i = 0; const linea = p => t.slice(0, p).split("\n").length;
  while (i < t.length) {
    const a = t.indexOf("{{", i); if (a < 0) { pila.at(-1).hijos.push(t.slice(i)); break; }
    if (a > i) pila.at(-1).hijos.push(t.slice(i, a));
    const tres = t[a + 2] === "{", b = t.indexOf(tres ? "}}}" : "}}", a + 2), l = linea(a); if (b < 0) throw new ErrorPlantilla("llave sin cerrar", l);
    let x = t.slice(a + (tres ? 3 : 2), b).trim(); i = b + (tres ? 3 : 2); const q = !tres && "#^/!".includes(x[0]) && x ? x[0] : ""; if (q === "!") continue; if (q) x = x.slice(1).trim();
    if (!/^(\.|[\p{L}_][\p{L}\p{N}_]*(\.[\p{L}_][\p{L}\p{N}_]*)*)$/u.test(x)) throw new ErrorPlantilla("nombre inválido", l);
    if (q === "/") { const s = pila.pop(); if (s === raiz || s.nombre !== x) throw new ErrorPlantilla(`cierre de ${x} que no toca`, l); continue; }
    const n = {q: q || (tres ? "{" : "v"), nombre: x, l, hijos: []}; pila.at(-1).hijos.push(n); if (q) pila.push(n);
  }
  if (pila.length > 1) throw new ErrorPlantilla(`falta cerrar ${pila.at(-1).nombre}`, pila.at(-1).l);
  return raiz.hijos;
}
const propio = (o, k) => o !== null && typeof o === "object" && Object.prototype.hasOwnProperty.call(o, k);
function busca(ctx, n) {
  if (n === ".") return ctx.at(-1);
  const [p, ...r] = n.split("."); let o; for (let i = ctx.length - 1; ; i--) { if (i < 0) return undefined; if (propio(ctx[i], p)) { o = ctx[i][p]; break; } }
  for (const k of r) { if (!propio(o, k)) return undefined; o = o[k]; } return o;
}
const vacio = v => v === undefined || v === null || v === false || v === "" || Array.isArray(v) && !v.length;
function pinta(hs, ctx) {
  return hs.map(h => { if (typeof h === "string") return h; const v = busca(ctx, h.nombre);
    if (h.q === "#") return vacio(v) ? "" : (Array.isArray(v) ? v : [v]).map(x => pinta(h.hijos, Array.isArray(v) || typeof v === "object" ? [...ctx, x] : ctx)).join("");
    if (h.q === "^") return vacio(v) ? pinta(h.hijos, ctx) : ""; const s = v === undefined || v === null ? "" : String(v); return h.q === "{" ? s : esc(s); }).join("");
}
const llena = (t, datos = {}) => pinta(lee(t), [datos]);
module.exports = { llena };
'''


@nuevo("""Crea plantilla.js para Node, sin dependencias y sin eval ni Function. Exporta llena(plantilla, datos) y devuelve el texto:
- {{nombre}} pone el dato con & < > " ' cambiados por &amp; &lt; &gt; &quot; &#39;. {{{nombre}}} lo pone tal cual. Un dato que falta, null o undefined no pone nada; 0 y false sí se escriben.
- {{persona.casa.calle}} entra a los datos de adentro; si algo del camino falta, no pone nada.
- {{#lista}}…{{/lista}} repite lo de adentro por cada elemento; adentro los nombres se buscan primero en el elemento y, si no están ahí, en lo de afuera, y {{.}} es el elemento. Si el dato es un objeto, se hace una vez con él adentro; si es otro valor, una vez con los datos que ya había. Si falta o es null, false, "" o una lista vacía, no pone nada (0 sí cuenta).
- {{^lista}}…{{/lista}} es al revés: se pone solo en los casos en que {{#lista}} no pondría nada por falta, null, false, "" o lista vacía.
- Se pueden meter unos en otros, también con el mismo nombre. {{! comentario }} no pone nada. Los espacios junto a las llaves no cuentan: {{ nombre }}, {{# lista }}. Todo lo demás, saltos de línea incluidos, queda igual.
- Un nombre lleva letras (también con acento), números y _, y no empieza con número. Solo cuentan los datos propios: constructor o toString no existen si no vienen en los datos.
- Lanza Error con un mensaje que diga "línea N", la línea donde empieza la marca: unas llaves que no se cierran, un nombre inválido o vacío, un cierre que no corresponde (la línea del cierre) o una sección sin cerrar (la línea donde se abrió la de más adentro). Lo que venga en los datos nunca se interpreta como plantilla.""", {"package.json": '{"name": "plantilla", "version": "1.0.0"}\n'}, lambda d: pon(d, {"plantilla.js": PLANTILLA}), "node")
def plantilla_js(d):
    if re.search(r"\beval\s*\(|new Function|require\(['\"](node:)?vm", lee(d, "plantilla.js") or "eval("):
        return False
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"plantilla.js": lee(d, "plantilla.js"), "bueno.cjs": PLANTILLA, "p.cjs": r"""(async () => { let m; try { m = require("./plantilla.js"); } catch { m = await import("./plantilla.js"); } const f = m.llena || m.default?.llena || m.default, v = require("./bueno.cjs").llena, mal = [];
const que = (g, t, d) => { try { return g(t, d); } catch (e) { return "ERROR línea " + (/línea (\d+)/i.exec(e?.message)?.[1] ?? "?" + e?.message); } }, ig = (t, d, debe) => { const c = JSON.stringify(d), x = que(f, t, d), y = debe ?? que(v, t, d); if (x !== y) mal.push([t, c, x, y]); if (JSON.stringify(d) !== c) mal.push("cambió los datos"); };
const D = {a: "x<y>&\"'", cero: 0, no: false, nada: null, v: "", si: true, t: "{{a}}", año: 5, _u1: 1, p: {n: "Luz", c: {k: "sur"}, a: "dentro"}, l: [{n: 1, l: [{n: 2}, {}]}, {n: 0}, "s", 7, null, ["q", "r"]], vacia: [], nums: [1, 2], o: {}, constructor2: 1};
ig("{{a}}|{{{a}}}|{{ a }}|{{{ a }}}", D, "x&lt;y&gt;&amp;&quot;&#39;|x<y>&\"'|x&lt;y&gt;&amp;&quot;&#39;|x<y>&\"'"); ig("{{cero}}{{no}}[{{nada}}{{v}}{{falta}}]{{si}}{{año}}{{_u1}}", D, "0false[]true51"); ig("{{t}} {{{t}}}", D, "{{a}} {{a}}");
ig("{{p.c.k}}[{{p.x.k}}{{p.n.length}}{{nada.x}}{{cero.x}}]", D, "sur[]"); ig("{{#nums}}<{{.}}>{{/nums}}{{^nums}}no{{/nums}}", D, "<1><2>"); ig("{{#p}}{{n}} {{a}} {{año}}{{/p}}", D, "Luz dentro 5"); ig("{{#si}}{{a}}{{/si}}{{#cero}}cero{{/cero}}{{^cero}}mal{{/cero}}{{#o}}obj{{/o}}", D);
for (const k of ["falta", "nada", "no", "v", "vacia"]) ig(`{{#${k}}}A{{/${k}}}{{^${k}}}B{{/${k}}}`, D, "B"); ig("{{#l}}({{n}}{{#l}}[{{n}}{{#l}}.{{/l}}]{{/l}}){{/l}}", {n: "f", l: [{n: 1, l: [{n: 2, l: null}, {l: false}]}, {n: 0, l: []}, {l: ""}]}, "(1[2][1])(0)(f)");
ig("a\n  {{! x\n y }}\n b{{#nums}}\n{{.}}\n{{/nums}}\r\n", D, "a\n  \n b\n1\n\n2\n\r\n"); ig("{{constructor}}{{toString}}{{__proto__}}{{p.constructor}}{{#hasOwnProperty}}x{{/hasOwnProperty}}{{^valueOf}}ok{{/valueOf}}", D, "ok"); ig("{ {a} } }} } {a}", D, "{ {a} } }} } {a}"); ig("", D, ""); ig("{{a}}", {}, "");
for (const [t, l] of [["{{a", 1], ["x\n\n{{a}", 3], ["{{}}", 1], ["\n{{ }}", 2], ["{{1a}}", 1], ["{{a b}}", 1], ["{{a..b}}", 1], ["{{.a}}", 1], ["{{a-b}}", 1], ["{{#a}}\n{{/b}}", 2], ["\n{{/a}}", 2], ["{{#a}}\n{{#p}}\n x", 2], ["{{#a}}\n{{#p}}\n{{/a}}{{/p}}", 3], ["{{{a}}", 1], ["{{#}}{{/}}", 1], ["a\n{{! x", 2], ["{{#nada}}\n{{1}}{{/nada}}", 2], ["{{#a}}{{/a}}\n{{#a}}\n", 2]]) ig(t, D, "ERROR línea " + l);
let s = 5; const a = k => Math.floor((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296 * k), N = ["a", "p", "l", "nums", "vacia", "falta", "n", "p.n", "p.c", "cero", "no", "si", "."]; const gen = h => { let r = ""; for (let i = a(4); i >= 0; i--) { const n = N[a(N.length)], q = a(6); r += q < 2 || h > 3 ? `{{${n}}}` : q === 2 ? `{{{${n}}}}` : q === 3 ? "\n t" : `{{${"#^"[a(2)]}${n}}}${gen(h + 1)}{{/${n}}}`; } return r; };
const plano = {...D, l: [{n: 1, l: [{n: 2}, {}]}, {n: 0, a: null}, {nums: []}], p: {n: "Luz", a: "dentro", c: "k"}}; for (let i = 0; i < 1500; i++) { const t = gen(0); if (/\{\{\{?[.]\}/.test(t) && !/\{\{#nums/.test(t)) continue; if (/[#^/]\.\}|\{\{\{?\.\}/.test(t)) continue; if (/\{\{\{?(l|nums|p|p\.c|vacia)\}/.test(t)) continue; ig(t, plano); }
console.log(mal.length ? mal.length + " " + JSON.stringify(mal.slice(0, 3)) : "BIEN"); })();"""})
        x = manda(t, "node", "p.cjs", t=60); print("   ", (x.stdout + x.stderr)[:700].strip())
    return x.stdout.strip() == "BIEN"


# --- C: bytes exactos y entradas malas ---

@nuevo("""Escribe b64.c, que pasa de la entrada a la salida:
- ./b64 codifica en base64 (con + / y =), en líneas de 76 caracteres; cada línea, también la última, termina en salto. Una entrada vacía da una salida vacía.
- ./b64 -d decodifica. Ignora espacios, tabuladores y saltos de línea en cualquier lugar. Cualquier otro carácter, un grupo incompleto, un = donde no va, algo después del relleno o bits sobrantes que no sean cero (como en "QUJ=") es un error.
- ./b64 -w N codifica en líneas de N caracteres, de 0 a 1000000; 0 es sin saltos, ni al final.
- Un error de la entrada escribe "error en el byte P" en stderr, donde P es la posición del carácter malo contando desde 0 todos los bytes que se leyeron (si faltan caracteres al final, el largo total), y termina con código 1. Lo que se haya decodificado de los grupos completos anteriores sí sale.
- Cualquier otro uso, o -d junto con -w, escribe el uso en stderr y termina con código 2 sin leer nada.
- Funciona con entradas de varios GB sin guardarlas completas en memoria, y avisa con código 1 si no puede escribir la salida.""", {"leeme.txt": "Utilerías.\n"}, lambda d: pon(d, {"b64.c": r'''#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static const char T[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
static int fin(int r) { if (fflush(stdout) || ferror(stdout)) { fprintf(stderr, "no se pudo escribir\n"); return 1; } return r; }
static int codifica(long w) {
    unsigned char b[3]; size_t n; long c = 0;
    while ((n = fread(b, 1, 3, stdin)) > 0) {
        unsigned v = b[0] << 16 | (n > 1 ? b[1] << 8 : 0) | (n > 2 ? b[2] : 0);
        char s[4] = {T[v >> 18], T[v >> 12 & 63], n > 1 ? T[v >> 6 & 63] : '=', n > 2 ? T[v & 63] : '='};
        for (int i = 0; i < 4; i++) { if (w && c == w) { putchar('\n'); c = 0; } putchar(s[i]); c++; }
        if (ferror(stdout)) break;
    }
    if (w && c) putchar('\n');
    return fin(ferror(stdin) ? 1 : 0);
}
static int mal(unsigned long long p) { int r = fin(1); fprintf(stderr, "error en el byte %llu\n", p); return r; }
static int decodifica(void) {
    unsigned long long p = 0; unsigned v = 0; int n = 0, ig = 0, c;
    for (; (c = getchar()) != EOF; p++) {
        if (c == ' ' || c == '\t' || c == '\n' || c == '\r') continue;
        const char *q = c ? strchr(T, c) : NULL;
        if (n == 4 && ig) return mal(p);
        if (n == 4) n = 0, v = 0;
        if (c == '=') { if (n < 2) return mal(p); if (!ig && (n == 2 ? v & 15 : v & 3)) return mal(p); ig++; v <<= 6; n++; }
        else { if (!q || ig) return mal(p); v = v << 6 | (unsigned)(q - T); n++; }
        if (n == 4) { putchar(v >> 16 & 255); if (ig < 2) putchar(v >> 8 & 255); if (!ig) putchar(v & 255); if (ferror(stdout)) break; }
    }
    if (n && n != 4) return mal(p);
    return fin(ferror(stdin) ? 1 : 0);
}
int main(int a, char **v) {
    if (a == 1) return codifica(76);
    if (a == 2 && !strcmp(v[1], "-d")) return decodifica();
    if (a == 3 && !strcmp(v[1], "-w") && *v[2] && strlen(v[2]) < 8 && strspn(v[2], "0123456789") == strlen(v[2]) && atol(v[2]) <= 1000000) return codifica(atol(v[2]));
    fprintf(stderr, "uso: %s [-d | -w N]\n", v[0]); return 2;
}
'''}), "gcc")
def b64_c(d):
    with tempfile.TemporaryDirectory() as t:
        if manda(d, "gcc", "-g", "-O1", "-fsanitize=address,undefined", "-fno-sanitize-recover=all", "-o", t + "/p", "b64.c", "-lm").returncode or manda(d, "gcc", "-O2", "-o", t + "/r", "b64.c", "-lm").returncode:
            return False
        a = random.Random(8); mal = []
        def va(x, *o): return subprocess.run([t + "/p", *o], input=x, capture_output=True, timeout=60)
        for n in [*range(0, 135), 5000, 100003]:
            x = a.randbytes(n); e = base64.b64encode(x)
            for w in (None, 0, 1, 3, 4, 57, 76, 1000000):
                l = 76 if w is None else w; debe = b"".join(e[i:i + l] + b"\n" for i in range(0, len(e), l)) if l else e; r = va(x, *([] if w is None else ["-w", str(w)]))
                if (r.returncode, r.stdout) != (0, debe): mal.append(("codifica", n, w, r.returncode, r.stdout[:40], r.stderr[:80]))
            r = va(bytes(debe) if n % 2 else b" \r\n\t".join(e[i:i + 1 + n % 5] for i in range(0, len(e), 1 + n % 5)) + b"\n", "-d")
            if (r.returncode, r.stdout) != (0, x): mal.append(("decodifica", n, r.returncode, r.stderr[:80]))
        for x, p, sale in ((b"QUJD*", 4, b"ABC"), (b"QUJDQ", 5, b"ABC"), (b"QUJDQU\n", 7, b"ABC"), (b"QUI", 3, b""), (b"Q", 1, b""), (b"=", 0, b""), (b"QU JD\n=", 6, b"ABC"), (b"Q===", 1, b""), (b"QQ=A", 3, b""), (b"QQ==QQ==", 4, b"A"), (b"QQ==\n =", 6, b"A"), (b"QQ=", 3, b""), (b"QUI=x", 4, b"AB"), (b"QUJDQU\x00D", 6, b"ABC"), (b"QUJD\xc3\xb1", 4, b"ABC"), (b"QUJD-_", 4, b"ABC"), (b"\n\n%", 2, b"")):
            r = va(x, "-d")
            if (r.returncode, r.stdout) != (1, sale) or not re.search(rb"error en el byte %d\b" % p, r.stderr): mal.append((x, r.returncode, r.stdout, r.stderr[:100], p))
        for x in (b"QR==", b"QUJ=", b"QUJDQf=="):  # bits sobrantes: se acepta que señale la letra o el relleno
            r = va(x, "-d")
            if r.returncode != 1 or r.stdout != (b"ABC" if len(x) > 4 else b"") or b"error en el byte" not in r.stderr: mal.append((x, r.returncode, r.stdout, r.stderr[:100]))
        for o in (["x"], ["-w"], ["-w", "-1"], ["-w", "x"], ["-w", "3x"], ["-w", ""], ["-w", "1000001"], ["-w", "99999999999999999999"], ["-d", "-w", "3"], ["-w", "3", "-d"], ["-d", "x"], ["-w", "4", "5"], [""]):
            r = va(b"abc", *o)
            if r.returncode != 2 or r.stdout or not r.stderr: mal.append(("uso", o, r.returncode))
        if os.path.exists("/dev/full"):
            for o, x in (([], b"abc"), (["-d"], b"QUJD"), ([], b"abc" * 90000)):
                if subprocess.run([t + "/p", *o], input=x, stdout=open("/dev/full", "wb"), stderr=subprocess.PIPE, timeout=60).returncode != 1: mal.append(("salida llena", o))
        r = subprocess.run(["bash", "-c", f"ulimit -v 200000; head -c 700000000 /dev/zero | {t}/r | {t}/r -d | cmp - <(head -c 700000000 /dev/zero) && echo SI"], capture_output=True, text=True, timeout=200)
        if r.stdout.strip() != "SI": mal.append(("grande", r.stdout[-100:], r.stderr[-200:]))
    print("   ", mal[:3] or "BIEN")
    return not mal


# --- página con fechas ---

@nuevo("""Crea calendario.html, un calendario de citas en una sola página, sin internet ni bibliotecas:
- El elemento con id "mes" dice el mes y el año, como "marzo 2024". Los botones con id "antes" y "despues" cambian de mes. Al abrir muestra el mes de hoy, o el que diga la dirección en #2024-03 (también si cambia con la página abierta).
- Dentro de id "dias" hay un elemento con clase "dia" por cada día del mes, con data-fecha="2024-03-05", y adentro otro con clase "numero" que dice solo el número. Antes del primero van tantos elementos con clase "hueco" como hagan falta para que las semanas empiecen en lunes. El día de hoy lleva además la clase "hoy".
- Al tocar un día queda elegido, con la clase "elegido", y su fecha aparece en id "fecha" como "martes 5 de marzo de 2024". Al cambiar de mes sigue elegido.
- Un formulario con id "alta", con campos con id "hora" (de tipo time) y "que", agrega una cita al día elegido y limpia los dos campos. Si no hay día elegido, falta la hora o el texto está vacío, no agrega nada y el elemento con id "error" dice por qué; se vacía al agregar una buena.
- En id "citas" hay un li por cada cita del día elegido, ordenadas por hora y, si empatan, en el orden en que se agregaron; cada una muestra la hora y el texto, y un botón con clase "quitar".
- Cada día con citas tiene un elemento con clase "cuantas" con el número de citas; los demás no lo tienen.
- Las citas siguen ahí al volver a abrir la página. Un texto como <b>dentista</b> se ve tal cual.""", {"leeme.txt": "Agenda del consultorio.\n"}, lambda d: pon(d, {"calendario.html": """<!doctype html><meta charset=utf-8><button id=antes>Antes</button><b id=mes></b><button id=despues>Después</button><div id=dias></div><p id=fecha></p><form id=alta novalidate><input id=hora type=time><input id=que><button>Agregar</button></form><p id=error></p><ul id=citas></ul><script>
const $ = i => document.getElementById(i), M = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(" "), S = "domingo lunes martes miércoles jueves viernes sábado".split(" "), z = n => String(n).padStart(2, "0"), h = new Date();
let cs = []; try { const x = JSON.parse(localStorage.citas); if (Array.isArray(x)) cs = x; } catch {} let a = h.getFullYear(), m = h.getMonth(), el = "";
const el2 = (t, c, x, p) => { const n = document.createElement(t); n.className = c; n.textContent = x; p.append(n); return n; }, f = (a, m, d) => `${String(a).padStart(4, "0")}-${z(m + 1)}-${z(d)}`;
function dir() { const q = /^#(\\d{4})-(\\d{2})$/.exec(location.hash); if (q && +q[2] >= 1 && +q[2] <= 12) { a = +q[1]; m = +q[2] - 1; } }
function ve() { localStorage.citas = JSON.stringify(cs); $("mes").textContent = M[m] + " " + a; $("dias").replaceChildren(); for (let i = (new Date(a, m, 1).getDay() + 6) % 7; i; i--) el2("div", "hueco", "", $("dias"));
  for (let d = 1; d <= new Date(a, m + 1, 0).getDate(); d++) { const k = f(a, m, d), n = el2("div", "dia", "", $("dias")); n.dataset.fecha = k; el2("span", "numero", d, n); const c = cs.filter(x => x.f === k).length; if (c) el2("span", "cuantas", c, n); n.classList.toggle("hoy", k === f(h.getFullYear(), h.getMonth(), h.getDate())); n.classList.toggle("elegido", k === el); n.onclick = () => { el = k; ve(); }; }
  $("fecha").textContent = ""; if (el) { const [y, mm, d] = el.split("-").map(Number); $("fecha").textContent = `${S[new Date(y, mm - 1, d).getDay()]} ${d} de ${M[mm - 1]} de ${y}`; }
  $("citas").replaceChildren(); cs.filter(x => x.f === el).sort((x, y) => x.h < y.h ? -1 : x.h > y.h ? 1 : 0).forEach(x => { const l = el2("li", "", x.h + " " + x.q + " ", $("citas")); el2("button", "quitar", "Quitar", l).onclick = () => { cs.splice(cs.indexOf(x), 1); ve(); }; }); }
const mueve = k => { const x = new Date(a, m + k, 1); a = x.getFullYear(); m = x.getMonth(); ve(); }; $("antes").onclick = () => mueve(-1); $("despues").onclick = () => mueve(1); onhashchange = () => { dir(); ve(); };
$("alta").onsubmit = e => { e.preventDefault(); const q = $("que").value.trim(), o = $("hora").value; $("error").textContent = !el ? "Elige un día" : !o ? "Falta la hora" : !q ? "Falta qué" : ""; if ($("error").textContent) return; cs.push({f: el, h: o, q}); $("hora").value = $("que").value = ""; ve(); }; dir(); ve();
</script>"""}), CHROME and os.path.basename(CHROME) or "sin-navegador")
def calendario_html(d):
    if not lee(d, "calendario.html"):
        return False
    prueba = """<script>addEventListener("load", async () => { const r = [], $ = i => document.getElementById(i), esp = () => new Promise(f => setTimeout(f, 40)), ig = (q, a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) r.push([q, a, b]); }, ds = () => [...$("dias").querySelectorAll(".dia")], dia = f => ds().find(x => x.dataset.fecha === f), t = i => $(i).textContent.trim(), toca = async x => { x.click(); await esp(); }, va = async h => { location.hash = h; await esp(); await esp(); };
  const mes = () => { const n = ds(); return [t("mes"), $("dias").querySelectorAll(".hueco").length, n.length, n[0].dataset.fecha, n.at(-1).dataset.fecha, n.every((x, i) => x.querySelector(".numero").textContent.trim() == i + 1)]; }, pon = async (h, q) => { $("hora").value = h; $("que").value = q; for (const i of ["hora", "que"]) for (const e of ["input", "change"]) $(i).dispatchEvent(new Event(e, {bubbles: true})); $("alta").requestSubmit(); await esp(); if ($("alta").matches(":invalid")) { $("alta").dispatchEvent(new Event("submit", {bubbles: true, cancelable: true})); await esp(); } }, cit = () => [...$("citas").querySelectorAll("li")].map(l => { const c = l.cloneNode(true); c.querySelector(".quitar").remove(); return c.textContent.replace(/\\s+/g, " ").trim().replace(/^(\\d\\d:\\d\\d) ?/, "$1 "); }), cu = f => dia(f).querySelector(".cuantas")?.textContent.trim() ?? null;
  try { if (localStorage.vuelta == 1) { localStorage.vuelta = 2; ig("abre en la dirección", t("mes"), "febrero 2024"); ig("siguen", [cu("2024-02-29"), cu("2024-02-28"), ds().filter(x => x.querySelector(".cuantas")).length], ["2", null, 1]); await toca(dia("2024-02-29")); ig("citas al abrir", cit().map(x => x.replace(/^\\D*/, "")), ["09:00 <b>dentista</b>", "10:30 dos"]); }
  else { localStorage.vuelta = 1; const h = new Date(), z = n => String(n).padStart(2, "0"), hoy = `${h.getFullYear()}-${z(h.getMonth() + 1)}-${z(h.getDate())}`; await va(""); if (!location.hash.slice(1)) {} const H = [...document.querySelectorAll(".hoy")]; 
  await va("#" + hoy.slice(0, 7)); ig("hoy", [...document.querySelectorAll(".hoy")].map(x => x.dataset.fecha), [hoy]); await va("#2024-02"); ig("febrero", mes(), ["febrero 2024", 3, 29, "2024-02-01", "2024-02-29", true]); ig("sin hoy", document.querySelectorAll(".hoy").length, 0);
  await pon("09:00", "sin día"); ig("sin día", [cit().length, t("error") !== ""], [0, true]); await toca($("antes")); ig("enero", mes(), ["enero 2024", 0, 31, "2024-01-01", "2024-01-31", true]); await toca($("antes")); ig("diciembre", mes(), ["diciembre 2023", 4, 31, "2023-12-01", "2023-12-31", true]); await toca($("despues")); await toca($("despues")); await toca($("despues")); ig("marzo", mes(), ["marzo 2024", 4, 31, "2024-03-01", "2024-03-31", true]); await va("#2024-09"); ig("domingo", mes().slice(0, 3), ["septiembre 2024", 6, 30]); await va("#2023-02"); ig("28", mes().slice(0, 3), ["febrero 2023", 2, 28]);
  await va("#2024-02"); await toca(dia("2024-02-29").querySelector(".numero")); ig("elige", [t("fecha"), [...document.querySelectorAll(".elegido")].map(x => x.dataset.fecha)], ["jueves 29 de febrero de 2024", ["2024-02-29"]]); await toca($("despues")); ig("elegido fuera", [document.querySelectorAll(".elegido").length, t("fecha")], [0, "jueves 29 de febrero de 2024"]); await toca($("antes")); ig("sigue elegido", dia("2024-02-29").classList.contains("elegido"), true);
  await pon("", "sin hora"); ig("sin hora", [cit().length, t("error") !== ""], [0, true]); await pon("09:00", "   "); ig("vacío", [cit().length, t("error") !== ""], [0, true]); await pon("10:30", "uno"); ig("agrega", [cit(), t("error"), $("hora").value, $("que").value, cu("2024-02-29")], [["10:30 uno"], "", "", "", "1"]); await pon("09:00", "<b>dentista</b>"); await pon("10:30", "dos"); await pon("08:15", "temprano"); ig("orden", [cit(), $("citas").querySelector("b")], [["08:15 temprano", "09:00 <b>dentista</b>", "10:30 uno", "10:30 dos"], null]);
  await toca($("citas").querySelectorAll(".quitar")[2]); await toca($("citas").querySelectorAll(".quitar")[0]); ig("quita", [cit(), cu("2024-02-29")], [["09:00 <b>dentista</b>", "10:30 dos"], "2"]); await toca(dia("2024-02-05")); ig("otro día", [cit(), t("fecha")], [[], "lunes 5 de febrero de 2024"]); await pon("23:59", "x"); ig("en su día", [cu("2024-02-05"), cu("2024-02-29")], ["1", "2"]); await toca($("citas").querySelector(".quitar")); ig("sin número", cu("2024-02-05"), null); }
  } catch (e) { r.push(String(e) + " " + e.stack?.slice(0, 200)); } const p = document.createElement("pre"); p.id = "resultado-prueba"; p.textContent = r.length ? JSON.stringify(r) : "BIEN"; document.body.append(p); });</script>"""
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"p.html": lee(d, "calendario.html") + prueba}); rs = []
        for v in range(2):
            x = manda(t, CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + t + "/perfil", "--virtual-time-budget=20000", "--dump-dom", "file://" + t + "/p.html" + ("#2024-02" if v else ""))
            m = re.search(r'id="resultado-prueba">(.*?)</pre>', x.stdout, re.S); rs.append(m[1][:700] if m else "nada")
        print("   ", rs)
    return rs == ["BIEN", "BIEN"]


if __name__ == "__main__":
    comprueba([t for t in TAREAS if t[4] == "nuevos3"])
