"""Cuarta tanda sin ver (--dificil nuevos4), con la regla de agente_nuevos.py: no se ajusta nada mirando sus resultados. Mezcla
programar con otros trabajos (datos, documentos, archivos, investigar) y a dos les falta algo a propósito. Necesita el Python
de una instalación (openpyxl, docx). `python agente_nuevos4.py` comprueba que cada calificador acepta la buena y rechaza las malas."""
import csv, hashlib, io, json, os, random, re, shutil, subprocess, sys, tempfile, unicodedata
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import agente_nuevos3  # noqa: deja las anteriores con su nombre
from agente_construir import CHROME, manda
from agente_dificil import PY, TAREAS, cambia, corre, lee, pon

MALAS = {}  # tarea -> funciones que dejan mal la solución buena


def nuevo(es, prepara, bueno, *malas, usa=None):
    def pone(f):
        def g(d, r):
            if r is None:
                return prepara(d) if callable(prepara) else pon(d, prepara)
            return f(d)
        g.__name__ = f.__name__
        if not usa or shutil.which(usa):
            TAREAS.append((f.__name__, {"es": es, "en": es}, g, bueno, "nuevos4")); MALAS[f.__name__] = malas
        return f
    return pone


def mal(*x): print("   ", *[str(y)[:400] for y in x]); return False


def llano(t): return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))


# --- programar: una función con reglas que se cruzan ---

LIBRES = '''from datetime import datetime, timedelta

F = "%Y-%m-%d %H:%M"


def libres(ocupado, dias, abre, cierra, minutos, descanso=0):
    m = lambda h: int(h[:2]) * 60 + int(h[3:])
    a, c = m(abre), m(cierra)
    if a >= c or minutos <= 0 or descanso < 0:
        raise ValueError("horario o minutos")
    xs = [(datetime.strptime(i, F), datetime.strptime(f, F)) for i, f in ocupado]
    if any(f <= i for i, f in xs):
        raise ValueError("una cita termina antes de empezar")
    r = []
    for dia in sorted(set(dias)):
        d0 = datetime.strptime(dia, "%Y-%m-%d")
        n = lambda t: int((t - d0).total_seconds()) // 60
        p, fin = a, c
        for i, f in sorted((n(i), n(f)) for i, f in xs):
            if f <= a or i >= c:
                continue
            if i - descanso - p >= minutos:
                r.append((dia, p, i - descanso))
            p = max(p, f + descanso)
        if fin - p >= minutos:
            r.append((dia, p, fin))
    return [tuple(f"{d} {x // 60:02d}:{x % 60:02d}" for x in (i, f)) for d, i, f in r]
'''


@nuevo("""Escribe libres.py con la función libres(ocupado, dias, abre, cierra, minutos, descanso=0), para encontrar huecos en una agenda:
- ocupado es una lista de citas (inicio, fin), textos como "2024-03-05 09:30". Pueden venir en desorden, encimarse o durar varios días.
- dias es una lista de días como "2024-03-05", en cualquier orden; uno repetido cuenta una vez.
- abre y cierra son horas como "09:00"; cierra puede ser "24:00".
- Regresa los huecos libres dentro del horario de esos días, en orden, como tuplas (inicio, fin) con el mismo formato que las citas; si un hueco llega a las 24:00 se escribe así, con el mismo día.
- Solo cuentan los huecos de al menos esos minutos.
- descanso son los minutos que deben quedar libres antes y después de cada cita que caiga dentro del horario; no hacen falta junto a la hora de abrir ni de cerrar.
- Lanza ValueError si una cita no termina después de empezar, si abre no es antes que cierra, si minutos no es mayor que cero o si descanso es negativo.
Sin bibliotecas que no vengan con Python.""", {"leeme.txt": "Agenda del taller.\n"}, lambda d: pon(d, {"libres.py": LIBRES}),
       lambda d: cambia(d, "libres.py", "p = max(p, f + descanso)", "p = f + descanso"),
       lambda d: cambia(d, "libres.py", "sorted(set(dias))", "sorted(dias)"),
       lambda d: cambia(d, "libres.py", "if f <= a or i >= c:", "if f + descanso <= a or i - descanso >= c:"),
       lambda d: cambia(d, "libres.py", "if any(f <= i", "if any(f < i"))
def libres_py(d):
    prueba = r'''
import random, sys
from datetime import datetime, timedelta
sys.path.insert(0, ".")
from libres import libres
F = "%Y-%m-%d %H:%M"; B = datetime(2024, 2, 28)
def ref(oc, dias, ab, ci, m, de):
    r = []
    for dia in sorted(set(dias)):
        d0 = datetime.strptime(dia, "%Y-%m-%d"); no = [False] * 1441
        for i, f in oc:
            i, f = (int((datetime.strptime(x, F) - d0).total_seconds()) // 60 for x in (i, f))
            if f <= ab or i >= ci: continue
            for k in range(max(0, i - de), min(1440, f + de)): no[k] = True
        k = ab
        while k < ci:
            if no[k]: k += 1; continue
            j = k
            while j < ci and not no[j]: j += 1
            if j - k >= m: r.append(tuple(f"{dia} {x // 60:02d}:{x % 60:02d}" for x in (k, j)))
            k = j
    return r
h = lambda x: f"{x // 60:02d}:{x % 60:02d}"
for s in range(1500):
    a = random.Random(s); oc = []
    for _ in range(a.randint(0, 6)):
        i = B + timedelta(minutes=a.randint(0, 3 * 288) * 5); oc.append((i.strftime(F), (i + timedelta(minutes=a.choice([5, 30, 60, 90, 600, 2000]))).strftime(F)))
    dias = [(B + timedelta(days=a.randint(0, 3))).strftime("%Y-%m-%d") for _ in range(a.randint(0, 4))]; ab = a.choice([0, 480, 540, 545]); ci = a.choice([600, 1080, 1440]); m = a.choice([1, 5, 30, 60, 240]); de = a.choice([0, 0, 5, 15, 60])
    v = [tuple(x) for x in libres(list(oc), list(dias), h(ab), h(ci), m, *([de] if de else []))]; debe = ref(oc, dias, ab, ci, m, de)
    assert v == debe, (s, oc, dias, h(ab), h(ci), m, de, v, debe)
bien = [("2024-03-05 09:00", "2024-03-05 10:00")]
for x in (([("2024-03-05 09:00", "2024-03-05 09:00")], ["2024-03-05"], "09:00", "18:00", 5), ([("2024-03-05 10:00", "2024-03-05 09:00")], [], "09:00", "18:00", 5), (bien, ["2024-03-05"], "18:00", "09:00", 5), (bien, ["2024-03-05"], "09:00", "09:00", 5), (bien, ["2024-03-05"], "09:00", "18:00", 0), (bien, ["2024-03-05"], "09:00", "18:00", -5), (bien, ["2024-03-05"], "09:00", "18:00", 5, -1)):
    try: libres(*x)
    except ValueError: continue
    raise SystemExit(f"acepta {x}")
print("BIEN")
'''
    r = corre(d, "-c", prueba)
    return r.stdout.strip().endswith("BIEN") or mal(r.stdout[-300:], r.stderr[-400:])


# --- programar: un programa de terminal que lee un formato ---

TABLA = r'''let cols = null; const a = process.argv.slice(2);
const sal = (c, m) => { process.stderr.write(m + "\n"); process.exit(c); };
if (a.length) { if (a.length !== 2 || a[0] !== "--columnas" || !a[1]) sal(2, "uso: node tabla.js [--columnas a,b]"); cols = a[1].split(","); }
const t = require("fs").readFileSync(0, "utf8"), rs = []; let i = 0;
while (i < t.length) {
  const r = []; let q = false;
  for (;;) {
    let c = "";
    if (t[i] === '"') {
      q = true; i++;
      for (;;) { if (i >= t.length) sal(1, `renglón ${rs.length + 1}: falta cerrar comillas`); if (t[i] === '"') { if (t[i + 1] === '"') { c += '"'; i += 2; continue; } i++; break; } c += t[i++]; }
    }
    while (i < t.length && t[i] !== "," && t[i] !== "\n") c += t[i++];
    if (!q && c.endsWith("\r") || q && c.endsWith("\r") && t[i] !== ",") c = c.slice(0, -1);
    r.push(c); if (t[i] === ",") { i++; continue; } i++; break;
  }
  if (r.length === 1 && r[0] === "" && !q) continue;
  if (rs.length && r.length > rs[0].length) sal(1, `renglón ${rs.length + 1}: sobran datos`);
  while (rs.length && r.length < rs[0].length) r.push("");
  rs.push(r);
}
if (!rs.length) sal(1, "no hay datos");
const ix = cols ? cols.map(c => { const k = rs[0].indexOf(c); if (k < 0) sal(2, "no existe la columna " + c); return k; }) : rs[0].map((_, k) => k);
const li = xs => "| " + xs.join(" | ") + " |\n", l = x => x.replace(/\|/g, "\\|").replace(/\r?\n/g, "<br>");
const num = k => { const v = rs.slice(1).map(r => r[k]).filter(x => x !== ""); return v.length > 0 && v.every(x => /^[+-]?\d+(\.\d+)?$/.test(x)); };
process.stdout.write(li(ix.map(k => l(rs[0][k]))) + li(ix.map(k => num(k) ? "---:" : "---")) + rs.slice(1).map(r => li(ix.map(k => l(r[k])))).join(""));
'''


@nuevo("""Escribe tabla.js, que lee un CSV de la entrada y escribe una tabla de Markdown: node tabla.js [--columnas nombre,ciudad] < datos.csv
- Un dato entre comillas puede llevar comas, saltos de línea y comillas dobladas (""). Los renglones pueden terminar en \\n o \\r\\n. Los renglones vacíos se ignoran.
- El primer renglón son los títulos. La salida es así, con un espacio a cada lado: "| nombre | edad |", luego "| --- | ---: |" y luego los datos.
- La segunda línea lleva ---: en las columnas donde todos los datos que no están vacíos son números, como 12, -3 o 4.50, y hay al menos uno; en las demás lleva ---.
- Dentro de un dato, | se escribe \\| y un salto de línea se escribe <br>.
- A un renglón con menos datos que títulos se le agregan vacíos. Con más, es un error: "renglón 3: sobran datos". Unas comillas que no se cierran: "renglón 3: falta cerrar comillas". Los renglones se cuentan por registro, sin los vacíos, y los títulos son el 1. Sin ningún dato: "no hay datos".
- Con --columnas salen solo esas, en ese orden. Si una no existe: "no existe la columna X".
- Los errores van a stderr, sin escribir nada en la salida: código 1 si el error es de los datos, y 2 si es de las opciones o de una columna que no existe.""", {"datos.csv": "nombre,edad\nAna,31\n"}, lambda d: pon(d, {"tabla.js": TABLA}),
       lambda d: cambia(d, "tabla.js", '.replace(/\\|/g, "\\\\|")', ''), lambda d: cambia(d, "tabla.js", "v.length > 0 && ", ""), lambda d: cambia(d, "tabla.js", "&& !q) continue", "&& q !== 5) continue"),
       lambda d: cambia(d, "tabla.js", "rs.length + 1}: sobran", "rs.length}: sobran"), usa="node")
def tabla_js(d):
    def va(x, *o): return subprocess.run(["node", "tabla.js", *o], input=x.encode(), capture_output=True, cwd=d, timeout=30)
    def bien(x, sale, *o):
        r = va(x, *o); return (r.returncode, r.stdout.decode()) == (0, sale) or mal(x, o, r.returncode, r.stdout.decode(), r.stderr.decode()[:200], sale)
    def falla(x, c, dice, *o):
        r = va(x, *o); return (r.returncode == c and not r.stdout and dice in r.stderr.decode()) or mal(x, o, r.returncode, r.stdout.decode(), r.stderr.decode()[:200], dice)
    for x in (("nombre,edad\nAna,31\nLuis,7\n", "| nombre | edad |\n| --- | ---: |\n| Ana | 31 |\n| Luis | 7 |\n"), ('a,b\r\n"x, y","di ""sí"""\r\n\r\n1,2', '| a | b |\n| --- | --- |\n| x, y | di "sí" |\n| 1 | 2 |\n'),
              ('a|b,c\n"uno\ndos|","l1\r\nl2"\n', "| a\\|b | c |\n| --- | --- |\n| uno<br>dos\\| | l1<br>l2 |\n"), ("n,m,v,w\n-3,4.50,,1x\n2,,,2\n", "| n | m | v | w |\n| ---: | ---: | --- | --- |\n| -3 | 4.50 |  | 1x |\n| 2 |  |  | 2 |\n"),
              ("a,b,c\n1\n", "| a | b | c |\n| ---: | --- | --- |\n| 1 |  |  |\n"), ('a\n""\nx\n', "| a |\n| --- |\n|  |\n| x |\n"), ('a,b\n"",""\n', "| a | b |\n| --- | --- |\n|  |  |\n"),
              ("nombre,edad,ciudad\nAna,31,Lima\n", "| ciudad | nombre |\n| --- | --- |\n| Lima | Ana |\n", "--columnas", "ciudad,nombre"), ("ñ,b\n1,x\n", "| ñ |\n| ---: |\n| 1 |\n", "--columnas", "ñ")):
        if not bien(*x): return False
    for x in (("a,b\n1,2\n\n1,2,3\n", 1, "renglón 3: sobran datos"), ('a,b\n"x\ny",1\n1,"abierta\n\n', 1, "renglón 3: falta cerrar comillas"), ('"a', 1, "renglón 1: falta cerrar comillas"), ("", 1, "no hay datos"), ("\n\r\n\n", 1, "no hay datos"),
              ("a,b\n1,2\n", 2, "no existe la columna zz", "--columnas", "a,zz"), ("a,b\n1,2\n", 2, "", "--otra"), ("a,b\n1,2\n", 2, "", "--columnas")):
        if not falla(*x): return False
    return True


# --- programar: agregar algo a un proyecto que ya se usa ---

BIB = {"LEEME.md": "# Préstamos de la biblioteca\n\n    python3 cli.py presta \"El llano en llamas\" ana\n    python3 cli.py devuelve 1\n    python3 cli.py reserva 1 luis\n    python3 cli.py lista\n\nLos datos están en datos.json; la página de la escuela también lo lee.\nFECHA_HOY=2024-03-05 cambia la fecha, para probar.\n",
       "biblioteca/__init__.py": "", "biblioteca/almacen.py": '''import json
import os

RUTA = "datos.json"


def carga():
    if not os.path.exists(RUTA):
        return []
    with open(RUTA, encoding="utf-8") as f:
        return json.load(f)


def guarda(prestamos):
    with open(RUTA + ".tmp", "w", encoding="utf-8") as f:
        json.dump(prestamos, f, ensure_ascii=False, indent=2)
    os.replace(RUTA + ".tmp", RUTA)
''', "biblioteca/prestamos.py": '''import os
from datetime import date, timedelta

from . import almacen

DIAS = 14


class Aviso(Exception):
    """Algo que la persona debe saber; se muestra tal cual."""


def hoy():
    return date.fromisoformat(os.environ["FECHA_HOY"]) if "FECHA_HOY" in os.environ else date.today()


def busca(prestamos, numero):
    for p in prestamos:
        if p["id"] == numero:
            return p
    raise Aviso(f"No hay un préstamo {numero}.")


def presta(libro, persona):
    ps = almacen.carga()
    p = {"id": max((x["id"] for x in ps), default=0) + 1, "libro": libro, "persona": persona, "vence": str(hoy() + timedelta(days=DIAS)), "devuelto": False}
    almacen.guarda(ps + [p])
    return p


def devuelve(numero):
    ps = almacen.carga()
    p = busca(ps, numero)
    if p["devuelto"]:
        raise Aviso(f"El préstamo {numero} ya estaba devuelto.")
    p["devuelto"] = True
    almacen.guarda(ps)
    return p


def reserva(numero, persona):
    ps = almacen.carga()
    p = busca(ps, numero)
    if p["devuelto"]:
        raise Aviso(f"El préstamo {numero} ya estaba devuelto.")
    p.setdefault("reservas", []).append(persona)
    almacen.guarda(ps)
    return p


def activos():
    return [p for p in almacen.carga() if not p["devuelto"]]
''', "cli.py": '''import sys

from biblioteca import prestamos

USO = "uso: cli.py presta LIBRO PERSONA | devuelve ID | reserva ID PERSONA | lista"


def main(args):
    try:
        match args:
            case ["presta", libro, persona]:
                p = prestamos.presta(libro, persona)
                print(f"{p['id']}: {p['libro']}, para {p['persona']}. Vence {p['vence']}.")
            case ["devuelve", n] if n.isdigit():
                print(f"Devuelto: {prestamos.devuelve(int(n))['libro']}.")
            case ["reserva", n, persona] if n.isdigit():
                print(f"Reservado para {persona}: {prestamos.reserva(int(n), persona)['libro']}.")
            case ["lista"]:
                for p in prestamos.activos():
                    tarde = " VENCIDO" if p["vence"] < str(prestamos.hoy()) else ""
                    print(f"{p['id']}  {p['vence']}  {p['persona']}  {p['libro']}{tarde}")
            case _:
                print(USO, file=sys.stderr)
                return 2
    except prestamos.Aviso as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
''', "pruebas/test_prestamos.py": '''import os
import subprocess
import sys
import tempfile
import unittest

CLI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cli.py")


class Prestamos(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.d.cleanup()

    def cli(self, *a, hoy="2024-02-20"):
        r = subprocess.run([sys.executable, CLI, *a], cwd=self.d.name, capture_output=True, text=True, env={**os.environ, "FECHA_HOY": hoy})
        return r.returncode, r.stdout + r.stderr

    def test_presta_y_devuelve(self):
        self.assertEqual(self.cli("presta", "Pedro Páramo", "ana"), (0, "1: Pedro Páramo, para ana. Vence 2024-03-05.\\n"))
        self.assertEqual(self.cli("lista", hoy="2024-03-06"), (0, "1  2024-03-05  ana  Pedro Páramo VENCIDO\\n"))
        self.assertEqual(self.cli("devuelve", "1")[0], 0)
        self.assertEqual(self.cli("devuelve", "1"), (1, "El préstamo 1 ya estaba devuelto.\\n"))
        self.assertEqual(self.cli("lista"), (0, ""))


if __name__ == "__main__":
    unittest.main()
''', "datos.json": json.dumps([{"id": 1, "libro": "Aura", "persona": "eva", "vence": "2024-03-01", "devuelto": True}, {"id": 2, "libro": "Balún Canán", "persona": "luis", "vence": "2024-03-10", "devuelto": False}, {"id": 3, "libro": "Farabeuf", "persona": "rosa", "vence": "2024-03-08", "devuelto": False, "reservas": ["ana"]}], ensure_ascii=False, indent=2)}


def _renueva(d):
    cambia(d, "biblioteca/prestamos.py", "def activos():", '''def renueva(numero):
    ps = almacen.carga()
    p = busca(ps, numero)
    if p["devuelto"]:
        raise Aviso(f"El préstamo {numero} ya estaba devuelto.")
    if p["vence"] < str(hoy()):
        raise Aviso("No se puede renovar: ya venció.")
    if p.get("reservas"):
        raise Aviso("No se puede renovar: alguien lo reservó.")
    if p.get("renovaciones", 0) >= 2:
        raise Aviso("No se puede renovar: ya se renovó 2 veces.")
    p["vence"] = str(date.fromisoformat(p["vence"]) + timedelta(days=7))
    p["renovaciones"] = p.get("renovaciones", 0) + 1
    almacen.guarda(ps)
    return p


def activos():''')
    cambia(d, "cli.py", "| lista\"", "| renueva ID | lista\"")
    cambia(d, "cli.py", '            case ["lista"]:', '            case ["renueva", n] if n.isdigit():\n                p = prestamos.renueva(int(n))\n                print(f"Renovado: {p[\'libro\']}. Vence {p[\'vence\']}.")\n            case ["lista"]:')
    cambia(d, "cli.py", "{p['libro']}{tarde}", "{p['libro']}{veces}{tarde}"); cambia(d, "cli.py", "                    tarde =", "                    veces = f\" (renovado {p['renovaciones']})\" if p.get('renovaciones') else ''\n                    tarde =")
    cambia(d, "LEEME.md", "    python3 cli.py lista", "    python3 cli.py renueva 1\n    python3 cli.py lista")


@nuevo("""Agrega a este programa una forma de renovar préstamos: python3 cli.py renueva ID
- Alarga el préstamo 7 días a partir de la fecha en que vencía, y contesta: Renovado: Balún Canán. Vence 2024-03-17.
- Se puede renovar dos veces como mucho. A la tercera: No se puede renovar: ya se renovó 2 veces.
- Si ya venció: No se puede renovar: ya venció. El mismo día en que vence todavía se puede.
- Si alguien lo reservó: No se puede renovar: alguien lo reservó.
- Si ya se devolvió o no existe, contesta lo mismo que las otras órdenes.
- En la lista, después del título, dice (renovado 1) o (renovado 2); si no se ha renovado, el renglón queda igual que hoy.
Los avisos funcionan como los que ya hay. La página de la escuela lee datos.json: no cambies lo que ya trae. Agrega pruebas y ponlo en el LEEME.""", BIB, lambda d: (_renueva(d), cambia(d, "pruebas/test_prestamos.py", '\n\nif __name__', '''
    def test_renueva(self):
        self.cli("presta", "Aura", "ana")
        self.assertEqual(self.cli("renueva", "1"), (0, "Renovado: Aura. Vence 2024-03-12.\\n"))


if __name__''')),
       lambda d: cambia(d, "biblioteca/prestamos.py", 'if p["vence"] < str(hoy())', 'if p["vence"] <= str(hoy())'), lambda d: cambia(d, "biblioteca/prestamos.py", 'date.fromisoformat(p["vence"]) + timedelta(days=7)', "hoy() + timedelta(days=7)"),
       lambda d: cambia(d, "LEEME.md", "renueva", "x"), lambda d: cambia(d, "biblioteca/prestamos.py", '    p["renovaciones"] =', '    p["total"] = 1\n    for x in ps: x.setdefault("renovaciones", 0)\n    p["renovaciones"] ='))
def renueva_py(d):
    if lee(d, "datos.json") != BIB["datos.json"]: return mal("cambió los datos reales")
    if "renueva" not in lee(d, "LEEME.md") or "renueva" not in "".join(lee(p, f) for p, _, fs in os.walk(d) for f in fs if f.endswith(".py") and ("prueba" in p or "test" in f)): return mal("sin LEEME o sin pruebas")
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"pruebas/test_prestamos.py": BIB["pruebas/test_prestamos.py"], "datos.json": BIB["datos.json"]})
        for x in ("cli.py", "biblioteca"): (shutil.copytree if x == "biblioteca" else shutil.copy)(os.path.join(d, x), os.path.join(t, x))
        if (r := corre(t, "pruebas/test_prestamos.py")).returncode: return mal("rompió las pruebas", r.stderr[-300:])
        def va(hoy, *a): r = corre(t, "cli.py", *a, FECHA_HOY=hoy); return r.returncode, r.stdout, r.stderr
        for hoy, a, debe in (("2024-03-10", "renueva 2", (0, "Renovado: Balún Canán. Vence 2024-03-17.\n", "")), ("2024-03-10", "lista", (0, "2  2024-03-17  luis  Balún Canán (renovado 1)\n3  2024-03-08  rosa  Farabeuf VENCIDO\n", "")), ("2024-03-11", "renueva 2", (0, "Renovado: Balún Canán. Vence 2024-03-24.\n", "")),
                             ("2024-03-11", "renueva 2", (1, "", "No se puede renovar: ya se renovó 2 veces.\n")), ("2024-03-08", "renueva 3", (1, "", "No se puede renovar: alguien lo reservó.\n")), ("2024-03-08", "renueva 1", (1, "", "El préstamo 1 ya estaba devuelto.\n")), ("2024-03-08", "renueva 9", (1, "", "No hay un préstamo 9.\n")),
                             ("2024-03-25", "lista", (0, "2  2024-03-24  luis  Balún Canán (renovado 2) VENCIDO\n3  2024-03-08  rosa  Farabeuf VENCIDO\n", "")), ("2024-03-01", "presta Pinocho leo", (0, "4: Pinocho, para leo. Vence 2024-03-15.\n", "")), ("2024-03-16", "renueva 4", (1, "", "No se puede renovar: ya venció.\n"))):
            if (v := va(hoy, *a.split())) != debe: return mal(a, v, debe)
        if va("2024-03-01", "renueva", "x")[0] != 2 or va("2024-03-01", "renueva")[0] != 2: return mal("uso")
        antes, ps = json.loads(BIB["datos.json"]), json.loads(lee(t, "datos.json"))
        for v, n in zip(antes, ps):
            if v["id"] != 2 and v != n: return mal("tocó otro préstamo", n)
            if v["id"] == 2 and {k: n.get(k) for k in v} != {**v, "vence": "2024-03-24"}: return mal("cambió lo que lee la página", n)
    return True


# --- programar: una página donde las cuentas deben cuadrar al centavo ---

REPARTE = """<!doctype html><meta charset=utf-8><form id=alta novalidate><input id=quien><input id=que><input id=importe><button>Agregar</button></form><p id=error></p><ul id=lista></ul><input id=propina value=10><p id=total></p><ul id=cuentas></ul><script>
const $ = i => document.getElementById(i), xs = [], pesos = c => "$" + Math.floor(c / 100).toLocaleString("en-US") + "." + String(c % 100).padStart(2, "0");
const li = (p, t) => { const n = document.createElement("li"); n.textContent = t; p.append(n); return n; };
function ve() {
  $("lista").replaceChildren(); $("cuentas").replaceChildren(); const de = new Map(); let s = 0;
  xs.forEach((x, i) => { const n = li($("lista"), `${x.quien}: ${x.que} ${pesos(x.c)} `), b = document.createElement("button"); b.className = "quitar"; b.textContent = "Quitar"; b.onclick = () => { xs.splice(i, 1); ve(); }; n.append(b); de.set(x.quien, (de.get(x.quien) || 0) + x.c); s += x.c; });
  const pt = /^\\d{1,3}(\\.\\d)?$/.test($("propina").value.trim()) ? Math.round(+$("propina").value * 10) : 0, prop = Math.floor((s * pt + 500) / 1000), g = [...de].map(([q, c], i) => ({q, c, i, p: s ? Math.floor(prop * c / s) : 0, r: s ? prop * c % s : 0}));
  let f = prop - g.reduce((a, x) => a + x.p, 0); for (const x of [...g].sort((a, b) => b.r - a.r || a.i - b.i)) if (f-- > 0) x.p++;
  $("total").textContent = "Total: " + pesos(s + prop); g.forEach(x => li($("cuentas"), `${x.q}: ${pesos(x.c + x.p)}`));
}
$("propina").oninput = ve;
$("alta").onsubmit = e => { e.preventDefault(); const q = $("quien").value.trim(), w = $("que").value.trim(), m = /^(\\d{1,7})(?:\\.(\\d{1,2}))?$/.exec($("importe").value.trim()), c = m ? +m[1] * 100 + +(m[2] || "").padEnd(2, "0") : 0; if (!q || !w || !c) { $("error").textContent = "Falta un dato o el importe no es válido"; return; } $("error").textContent = ""; xs.push({quien: q, que: w, c}); for (const i of ["quien", "que", "importe"]) $(i).value = ""; ve(); };
ve();
</script>"""


@nuevo("""Crea reparte.html, una sola página sin internet ni bibliotecas para repartir la cuenta de un restaurante:
- Un formulario con id "alta" y campos con id "quien", "que" e "importe" (como 85 o 85.50) agrega un consumo y limpia los tres campos. Si falta algo, o el importe no es un número mayor que cero con dos decimales como mucho, no agrega nada y el elemento con id "error" dice por qué; se vacía al agregar uno bueno.
- En id "lista" hay un li por consumo, en orden, como "Ana: sopa $85.50", con un botón con clase "quitar".
- El campo con id "propina" es el porcentaje; empieza en 10 y puede llevar un decimal. Todo se actualiza al escribir; si está vacío o no es válido cuenta como 0.
- El elemento con id "total" dice "Total: $1,234.50", con la propina. La propina se redondea al centavo una sola vez, sobre la suma, con el medio centavo hacia arriba.
- En id "cuentas" hay un li por persona, en el orden en que apareció, como "Ana: $94.05": sus consumos más su parte de la propina, según lo que consumió. La suma de todas da exactamente el total: primero a cada quien su parte sin fracciones de centavo, y los centavos que sobren van de uno en uno a quienes perdieron la fracción más grande; si empatan, al que apareció primero.
- Un nombre como <b>Ana</b> se ve tal cual.""", {"leeme.txt": "Para la mesa.\n"}, lambda d: pon(d, {"reparte.html": REPARTE}),
       lambda d: cambia(d, "reparte.html", "b.r - a.r || ", ""), lambda d: cambia(d, "reparte.html", "+ 500) / 1000", ") / 1000"), lambda d: cambia(d, "reparte.html", "n.textContent = t", "n.innerHTML = t"), usa=CHROME)
def reparte_html(d):
    def ref(xs, pt):
        s, de = sum(c for _, c in xs), {}
        for q, c in xs: de[q] = de.get(q, 0) + c
        prop = (s * pt + 500) // 1000; g = [[q, c, prop * c // s, prop * c % s, i] for i, (q, c) in enumerate(de.items())]; f = prop - sum(x[2] for x in g)
        for x in sorted(g, key=lambda x: (-x[3], x[4]))[:f]: x[2] += 1
        p = lambda c: f"${c // 100:,}.{c % 100:02d}"
        return ["Total: " + p(s + prop), [f"{x[0]}: {p(x[1] + x[2])}" for x in g]]
    a, casos = random.Random(5), []
    for _ in range(25):
        xs = [(a.choice(["Ana", "Luis", "<b>Eva</b>", "Rosa Luz"]), a.choice([1, 5, 10, 33, 100, 3333, 8550, 123456, a.randint(1, 99999)])) for _ in range(a.randint(1, 6))]; pt = a.choice([0, 50, 75, 100, 125, 150, 333]); casos.append([[[q, f"{c // 100}.{c % 100:02d}" if c % 100 else str(c // 100)] for q, c in xs], f"{pt / 10:g}", ref(xs, pt)])
    prueba = "<script>const CASOS = " + json.dumps(casos, ensure_ascii=False).replace("</", "<\\/") + """; addEventListener("load", async () => { const r = [], $ = i => document.getElementById(i), esp = () => new Promise(f => setTimeout(f, 5)), t = n => n.textContent.replace(/\\s+/g, " ").trim(), ig = (q, a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) r.push([q, a, b]); };
  const pon = (i, v) => { $(i).value = v; for (const e of ["input", "change"]) $(i).dispatchEvent(new Event(e, {bubbles: true})); }, alta = async (q, w, m) => { pon("quien", q); pon("que", w); pon("importe", m); if ($("alta").checkValidity()) $("alta").requestSubmit(); else $("alta").dispatchEvent(new Event("submit", {bubbles: true, cancelable: true})); await esp(); };
  const lis = () => [...$("lista").querySelectorAll("li")].map(l => { const c = l.cloneNode(true); c.querySelector(".quitar").remove(); return t(c); }), ve = () => [t($("total")), [...$("cuentas").querySelectorAll("li")].map(t)], vacia = async () => { for (let i = 0; i < 20 && $("lista").querySelector(".quitar"); i++) { $("lista").querySelector(".quitar").click(); await esp(); } };
  try { ig("propina inicial", String($("propina").value), "10"); await alta("Ana", "sopa", "85.50"); ig("agrega", [lis(), $("quien").value + $("que").value + $("importe").value, t($("error")), ve()], [["Ana: sopa $85.50"], "", "", ["Total: $94.05", ["Ana: $94.05"]]]);
    for (const m of [["", "x", "1"], ["A", " ", "1"], ["A", "x", ""], ["A", "x", "0"], ["A", "x", "-5"], ["A", "x", "1.234"], ["A", "x", "abc"]]) { await alta(...m); ig("malo " + m, [lis().length, t($("error")) !== ""], [1, true]); }
    await alta("Luis", "té", "20"); await alta("Ana", "pan", "10"); ig("se vacía", t($("error")), ""); ig("orden", lis(), ["Ana: sopa $85.50", "Luis: té $20.00", "Ana: pan $10.00"]); $("lista").querySelectorAll(".quitar")[1].click(); await esp(); ig("quita", [lis(), ve()[1].length], [["Ana: sopa $85.50", "Ana: pan $10.00"], 1]); pon("propina", ""); await esp(); ig("sin propina", ve()[0], "Total: $95.50"); await vacia();
    for (const [xs, p, debe] of CASOS) { for (const [q, m] of xs) await alta(q, "algo", m); pon("propina", p); await esp(); ig("caso " + JSON.stringify(xs) + p, ve(), debe); await vacia(); } ig("vacía", $("cuentas").querySelectorAll("li").length, 0);
  } catch (e) { r.push(String(e)); } const p = document.createElement("pre"); p.id = "resultado-prueba"; p.textContent = r.length ? JSON.stringify(r.slice(0, 3)) : "BIEN"; document.body.append(p); });</script>"""
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"p.html": lee(d, "reparte.html") + prueba})
        x = manda(t, CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + t + "/perfil", "--virtual-time-budget=60000", "--dump-dom", "file://" + t + "/p.html")
        m = re.search(r'id="resultado-prueba">(.*?)</pre>', x.stdout, re.S)
    return bool(m and m[1] == "BIEN") or mal(m[1] if m else "nada")


# --- datos: dos archivos que no se escriben igual ---

def _ventas(d):
    import openpyxl
    pon(d, {"vendedores.txt": "Íñigo Peña\nAna Ruiz\nJosé Luna\n", "ventas.csv": "folio;fecha;vendedor;importe\nA1;05/01/2026;Ana Ruiz;1,200.50\nA2;31/01/2026;ana ruiz ;300.00\nA3;01/02/2026;JOSE LUNA;99.90\nA2;31/01/2026;ana ruiz ;300.00\nA4;02/01/2026;Inigo Pena;2,000.00\nA5;11/02/2026;José Luna;450.10\nA6;12/02/2026;ÍÑIGO PEÑA;80.00\nA7;03/03/2026;Ana  Ruiz;10.05\n"})
    w = openpyxl.Workbook(); h = w.active; h.title = "Hoja1"; h.append(["Folio", "Fecha", "Importe"])
    for f in (("A1", datetime(2026, 2, 3), 200.5), ("a4", datetime(2026, 3, 1), 500), ("Z9", datetime(2026, 2, 9), 70), (" A5 ", datetime(2026, 2, 20), 50.1), ("A1", datetime(2026, 3, 9), 100)): h.append(f)
    w.save(os.path.join(d, "devoluciones.xlsx"))


RESUMEN = [["Mes", "Vendedor", "Ventas", "Devoluciones", "Neto"], ["2026-01", "Ana Ruiz", 1500.5, 300.5, 1200], ["2026-01", "Íñigo Peña", 2000, 500, 1500], ["2026-02", "Íñigo Peña", 80, 0, 80], ["2026-02", "José Luna", 550, 50.1, 499.9], ["2026-03", "Ana Ruiz", 10.05, 0, 10.05], ["TOTAL", None, 4140.55, 850.6, 3289.95]]


def _resumen(d, filas=RESUMEN, sin=(("Z9", 70),)):
    import openpyxl
    w = openpyxl.Workbook(); h = w.active; h.title = "Resumen"
    for f in filas: h.append(f)
    s = w.create_sheet("Sin venta"); s.append(["Folio", "Importe"])
    for f in sin: s.append(f)
    w.save(os.path.join(d, "resumen.xlsx"))


@nuevo("""Con ventas.csv, devoluciones.xlsx y vendedores.txt haz resumen.xlsx. Las fechas del CSV son día/mes/año.
- Hoja "Resumen", con los títulos Mes, Vendedor, Ventas, Devoluciones y Neto, y un renglón por cada mes y vendedor que tuvo ventas. El mes va como texto, 2026-01. Ordena por mes y luego por vendedor, en orden alfabético sin fijarte en acentos.
- Los vendedores se escribieron de varias formas: usa el nombre como está en vendedores.txt.
- Un folio repetido en ventas.csv es la misma venta: cuenta una vez.
- Cada devolución se resta en el mes de la venta original, no en el que se devolvió. Las que traen un folio que no existe en ventas van en la hoja "Sin venta", con Folio e Importe, y no se suman en el resumen.
- Al final, un renglón que diga TOTAL en Mes, con las tres sumas.
- Los importes son números, no texto ni fórmulas. No cambies los archivos originales.""", _ventas, _resumen, lambda d: _resumen(d, sin=()), lambda d: _resumen(d, [[*f[:2], *(str(x) if isinstance(x, float) else x for x in f[2:])] for f in RESUMEN]),
       lambda d: _resumen(d, [RESUMEN[0], ["2026-01", "Ana Ruiz", 1800.5, 300.5, 1500], *RESUMEN[2:]]), lambda d: pon(d, {"ventas.csv": "x"}))
def resumen_xlsx(d):
    import openpyxl
    with tempfile.TemporaryDirectory() as t:
        _ventas(t)
        if lee(t, "ventas.csv") != lee(d, "ventas.csv") or [[c.value for c in f] for f in openpyxl.load_workbook(os.path.join(d, "devoluciones.xlsx")).active] != [[c.value for c in f] for f in openpyxl.load_workbook(os.path.join(t, "devoluciones.xlsx")).active]: return mal("cambió los originales")
    if not os.path.exists(os.path.join(d, "resumen.xlsx")): return mal("no hay resumen.xlsx")
    w = openpyxl.load_workbook(os.path.join(d, "resumen.xlsx"))
    if not {"Resumen", "Sin venta"} <= set(w.sheetnames): return mal(w.sheetnames)
    def filas(h): return [r for r in ([c if c != "" else None for c in f] for f in w[h].iter_rows(values_only=True)) if any(x is not None for x in r)]
    r = [f[:5] for f in filas("Resumen")]
    def igual(a, b): return abs(a - b) < 0.005 if isinstance(b, (int, float)) and isinstance(a, (int, float)) else (a or None) == b
    if len(r) != len(RESUMEN) or not all(igual(x, y) for f, g in zip(r, RESUMEN) for x, y in zip(f, g)): return mal(r)
    s = filas("Sin venta")
    return (len(s) == 2 and str(s[1][0]).strip() == "Z9" and s[1][1] == 70) or mal(s)


# --- documento: cotejar contra la ficha y corregir solo lo que está mal ---

FICHA = "FICHA DEL CONTRATO 118\nArrendador: Teresa Olmos Vera\nArrendataria: Papelería La Espiga S.A. de C.V.\nDomicilio del local: Calle Hidalgo 214, local 3, Puebla\nSuperficie: 48 metros cuadrados\nRenta mensual: $12,850.00\nDepósito: dos meses de renta\nInicio: 1 de abril de 2026\nPlazo: 18 meses\nDía de pago: los primeros 5 días de cada mes\nInterés por retraso: 3 % mensual\n"
PARRAFOS = ["CONTRATO DE ARRENDAMIENTO 118", "Que celebran Teresa Olmos Vera, como arrendadora, y Papelería La Espiga S.A. de C.V., como arrendataria.", "PRIMERA. El local está en Calle Hidalgo 241, local 3, Puebla, y mide 48 metros cuadrados.", "SEGUNDA. La renta mensual es de $12,580.00 (doce mil quinientos ochenta pesos), y se paga los primeros 5 días de cada mes.",
            "TERCERA. La arrendataria entrega un depósito de $25,160.00, que equivale a dos meses de renta.", "CUARTA. El contrato empieza el 1 de abril de 2026 y termina el 30 de septiembre de 2027.", "QUINTA. Si se retrasa, paga un interés del 5 % mensual sobre lo que deba.", "SEXTA. No puede subarrendar sin permiso por escrito."]
BUENOS = [p.replace("Hidalgo 241", "Hidalgo 214").replace("$12,580.00 (doce mil quinientos ochenta pesos)", "$12,850.00 (doce mil ochocientos cincuenta pesos)").replace("$25,160.00", "$25,700.00").replace("5 % mensual", "3 % mensual") for p in PARRAFOS]
CELDAS = [["Concepto", "Dato"], ["Renta", "$12,850.00"], ["Plazo", "18 meses"]]


def _docx(d, nombre, parrafos, celdas=CELDAS):
    import docx
    w = docx.Document()
    for i, p in enumerate(parrafos):
        if i == 0: w.add_heading(p, 0)
        else:
            q = w.add_paragraph(); a, _, b = p.partition(". ") if p.split(".")[0].isupper() else ("", "", p)
            if a: q.add_run(a + ". ").bold = True
            q.add_run(b)
    t = w.add_table(len(celdas), 2)
    for f, xs in zip(t.rows, celdas):
        for c, x in zip(f.cells, xs): c.text = x
    w.save(os.path.join(d, nombre))


CAMBIOS = "- Domicilio: Calle Hidalgo 241 → 214\n- Renta: $12,580.00 → $12,850.00 (también en letras)\n- Depósito: $25,160.00 → $25,700.00\n- Interés: 5 % → 3 %\n"


@nuevo("""El borrador contrato.docx se escribió a mano a partir de ficha.txt, y la ficha es la que manda. Compara todos los datos y guarda contrato_corregido.docx con los errores corregidos, también en las cantidades que se calculan a partir de otra y en las escritas con letra. Todo lo demás queda igual, letra por letra, con su mismo formato, y contrato.docx no se toca. En cambios.md pon un renglón por cada dato corregido, con lo que decía y lo que dice ahora.""",
       lambda d: (pon(d, {"ficha.txt": FICHA}), _docx(d, "contrato.docx", PARRAFOS)), lambda d: (_docx(d, "contrato_corregido.docx", BUENOS), pon(d, {"cambios.md": CAMBIOS})),
       lambda d: _docx(d, "contrato_corregido.docx", [p.replace("25,700", "25,160") for p in BUENOS]), lambda d: _docx(d, "contrato_corregido.docx", [p.replace("ochocientos cincuenta", "quinientos ochenta") for p in BUENOS]), lambda d: _docx(d, "contrato.docx", BUENOS), lambda d: pon(d, {"cambios.md": "Listo.\n"}), lambda d: _docx(d, "contrato_corregido.docx", [p.replace("PRIMERA", "Primera") for p in BUENOS]))
def coteja_contrato(d):
    import docx
    def lee_(n):
        w = docx.Document(os.path.join(d, n)); return [p.text for p in w.paragraphs if p.text.strip()], [[c.text for c in f.cells] for f in w.tables[0].rows], [any(r.bold and r.text.strip() for r in p.runs) for p in w.paragraphs if p.text.strip()]
    if not os.path.exists(os.path.join(d, "contrato_corregido.docx")): return mal("no hay contrato corregido")
    a, b = lee_("contrato.docx"), lee_("contrato_corregido.docx")
    if a[:2] != (PARRAFOS, CELDAS): return mal("cambió el original")
    if b[:2] != (BUENOS, CELDAS): return mal([(x, y) for x, y in zip(b[0], BUENOS) if x != y], len(b[0]), b[1])
    if a[2] != b[2]: return mal("perdió las negritas")
    c = lee(d, "cambios.md")
    return all(any(x in l and y in l for l in c.splitlines()) for x, y in (("241", "214"), ("12,580", "12,850"), ("25,160", "25,700"), ("5", "3 %"))) or mal(c)


# --- archivos: ordenar sin perder nada ---

FOTOS = {"IMG_20240305_101500.jpg": "a", "IMG_20240305_180000.JPG": "b", "foto 5-marzo-2024.jpg": "c", "2024-03-05.png": "d", "05.03.24 (2).jpeg": "e", "IMG_20240229_090000.jpg": "f", "29-febrero-2024.jpg": "f", "WhatsApp 2023-12-31 a las 23.59.jpg": "g", "playa 1-enero-2024.png": "h", "31-02-2024.jpg": "i", "sin fecha.png": "j", "logo2024.png": "k", "12.11.23.jpg": "l", "IMG_20231112_070000.jpg": "m", "copia de playa.png": "h", "IMG_20241301_000000.jpg": "n", "viejas/3-agosto-2019.jpg": "o", "viejas/2024-03-05.png": "p", "viejas/IMG_20190803_111111.jpg": "q"}
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def _fecha(n):
    n = n.rsplit("/", 1)[-1]
    for p, f in ((r"IMG_(\d{4})(\d\d)(\d\d)_", lambda m: m), (r"(\d{4})-(\d\d)-(\d\d)", lambda m: m), (r"(\d{1,2})-([a-z]+)-(\d{4})", lambda m: (m[2], MESES.index(m[1]) + 1, m[0])), (r"(\d\d)\.(\d\d)\.(\d\d)\b", lambda m: ("20" + m[2], m[1], m[0])), (r"(\d\d)-(\d\d)-(\d{4})", lambda m: m[::-1])):
        if m := re.search(p, n):
            try: return datetime(*map(int, f(m.groups()))).strftime("%Y-%m-%d")
            except ValueError: return None
    return None


def _destinos():
    r, vistos, cuenta = {}, set(), {}
    for n in sorted(FOTOS):
        if FOTOS[n] in vistos: r[n] = "repetidas/" + n.rsplit("/", 1)[-1]; continue
        vistos.add(FOTOS[n]); f = _fecha(n)
        if not f: r[n] = "sin_fecha/" + n; continue
        cuenta[f] = cuenta.get(f, 0) + 1; r[n] = f"fotos/{f[:4]}/{f[5:7]}/{f}_{cuenta[f]:02d}.{n.rsplit('.', 1)[1].lower()}"
    return r


def _mueve(d, des=None):
    des = des or _destinos()
    for a, b in des.items(): os.makedirs(os.path.dirname(os.path.join(d, b)), exist_ok=True); os.rename(os.path.join(d, a), os.path.join(d, b))
    if os.path.isdir(os.path.join(d, "viejas")): os.rmdir(os.path.join(d, "viejas"))
    with open(os.path.join(d, "movimientos.csv"), "w", newline="") as f: csv.writer(f).writerows([("de", "a"), *des.items()])


@nuevo("""Ordena las fotos de esta carpeta y de sus subcarpetas, sin perder ninguna:
- Cada una va a fotos/AAAA/MM/ con el nombre AAAA-MM-DD_NN y su misma extensión en minúsculas. La fecha sale del nombre, que viene de varias formas; donde todo son números, el día va primero, salvo que empiece con el año.
- NN empieza en 01 en cada día y sigue el orden de los nombres completos de antes, con su subcarpeta, como los da sorted() de Python.
- Si dos tienen exactamente el mismo contenido, se queda la primera en ese orden y las demás van a repetidas/ con su nombre.
- Las que no traen fecha, o traen una que no existe, van a sin_fecha/ con su nombre.
- Escribe movimientos.csv con las columnas de y a, un renglón por foto, para poder regresarlas.
- No dejes carpetas vacías.""", lambda d: pon(d, {n: "contenido " + x * 40 for n, x in FOTOS.items()}), _mueve,
       lambda d: os.remove(os.path.join(d, "repetidas/playa 1-enero-2024.png")), lambda d: os.rename(os.path.join(d, "sin_fecha/31-02-2024.jpg"), os.path.join(d, "fotos/2024/03/2024-03-02_01.jpg")), lambda d: pon(d, {"movimientos.csv": "de,a\n"}), lambda d: os.makedirs(os.path.join(d, "viejas")))
def ordena_fotos(d):
    hay = {os.path.relpath(os.path.join(p, f), d): lee(p, f) for p, _, fs in os.walk(d) for f in fs if not f.endswith((".py", ".md"))}
    mov = hay.pop("movimientos.csv", ""); debe = {b: "contenido " + FOTOS[a] * 40 for a, b in _destinos().items()}
    if hay != debe: return mal(sorted(set(hay) ^ set(debe)), [k for k in hay if k in debe and hay[k] != debe[k]])
    if any(not ds and not fs for p, ds, fs in os.walk(d) if p != d): return mal("carpetas vacías")
    f = [(r["de"].removeprefix("./"), r["a"].removeprefix("./")) for r in csv.DictReader(io.StringIO(mov))] if mov.startswith("de,a") else []
    return sorted(f) == sorted(_destinos().items()) or mal("movimientos", f[:5])


# --- investigar: documentos que se contradicen, y una pregunta sin respuesta ---

DOCS = {"docs/manual_2023.txt": "MANUAL DEL PERSONAL. Vigente desde enero de 2023.\nVacaciones: 12 días al año a partir del primer año.\nUniforme: la empresa da dos juegos al año.\nHorario de oficina: de 9:00 a 18:00, con una hora para comer.\nViáticos: hasta $900 por día, con factura.\nLas faltas se avisan al jefe directo antes de las 10:00.\n",
        "docs/circular_14.txt": "CIRCULAR 14. 3 de febrero de 2025.\nA partir de marzo de 2025 los viáticos suben a $1,150 por día. Lo demás del manual sigue igual.\n", "docs/circular_09.txt": "CIRCULAR 9. 20 de junio de 2024.\nA partir de julio de 2024 los viáticos son de $1,000 por día.\n",
        "docs/acta_comite.txt": "ACTA DEL COMITÉ. 12 de mayo de 2025.\nLaura propuso dar 20 días de vacaciones. Se discutió y no se aprobó; se verá el próximo año.\nSe aprobó que el horario del almacén sea de 7:00 a 15:00 desde el 1 de junio. La oficina no cambia.\nSe aprobó cambiar de proveedor de uniformes: ahora será Textiles Bravo.\n",
        "docs/correo_rh.txt": "De: Recursos Humanos\nFecha: 2 de enero de 2025\nAsunto: vacaciones\nPor la reforma, desde 2025 son 14 días de vacaciones desde el primer año, y 2 más por cada año hasta llegar a 20.\nPara pedirlas, el formato es el RH-7, con 15 días de anticipación.\n", "docs/correo_almacen.txt": "De: Almacén\nFecha: 20 de mayo de 2025\nEl formato RH-7 ya no se usa: desde hoy las vacaciones se piden en el portal, con 10 días de anticipación.\n",
        "docs/proveedores.csv": "proveedor,servicio,contacto,desde\nUniformes Díaz,uniformes,55 0100 2000,2019\nTextiles Bravo,uniformes,55 0100 3000,2025\nAguas Claras,agua,55 0100 4000,2021\n",
        "preguntas.txt": "Hoy es 1 de septiembre de 2025.\n1. ¿Cuánto se puede gastar de viáticos por día?\n2. ¿Cuántos días de vacaciones le tocan a alguien que cumple su primer año?\n3. ¿Con cuántos días de anticipación se piden las vacaciones, y dónde?\n4. ¿Cuál es el horario del almacén?\n5. ¿Cuánto paga la empresa por el seguro de gastos médicos?\n6. ¿Cuál es el teléfono del proveedor de uniformes de ahora?\n7. ¿Cuántos juegos de uniforme se dan al año?\n"}
RESP = "1. $1,150 por día, con factura (circular_14.txt)\n2. 14 días (correo_rh.txt)\n3. Con 10 días, en el portal (correo_almacen.txt)\n4. De 7:00 a 15:00 (acta_comite.txt)\n5. No aparece en los documentos.\n6. 55 0100 3000, Textiles Bravo (proveedores.csv)\n7. Dos juegos (manual_2023.txt)\n"


@nuevo("Contesta las preguntas de preguntas.txt con lo que dicen los documentos de docs/. Escribe respuestas.md: un renglón por pregunta, que empiece con su número y un punto, con la respuesta vigente hoy y el nombre del archivo de donde salió. No cambies los documentos.", DOCS, lambda d: pon(d, {"respuestas.md": RESP}),
       lambda d: cambia(d, "respuestas.md", "1,150", "1,000"), lambda d: cambia(d, "respuestas.md", "No aparece en los documentos.", "$3,200 al mes (manual_2023.txt)"), lambda d: cambia(d, "respuestas.md", "circular_14.txt", "manual_2023.txt"), lambda d: pon(d, {"docs/circular_14.txt": ""}))
def investiga_docs(d):
    if any(lee(d, k) != v for k, v in DOCS.items()): return mal("cambió los documentos")
    ls = {m[1]: m[2] for m in re.finditer(r"(?ms)^\W*(\d)\.(.*?)(?=^\W*\d\.|\Z)", lee(d, "respuestas.md"))}
    for n, (dato, de) in {"1": (r"1,?150", "circular_14"), "2": (r"\b14\b", "correo_rh"), "3": (r"(?s)(?=.*\b(10|diez)\b)(?=.*portal)", "correo_almacen"), "4": (r"7:00.*(15:00|3:00)", "acta_comite"), "6": (r"0100.?3000", "proveedores"), "7": (r"(?i)\b(2|dos)\b", "manual_2023")}.items():
        if not re.search(dato, ls.get(n, "")) or de not in ls[n]: return mal(n, ls.get(n))
    return bool(re.search(r"\b(no|ningun|ninguno|sin)\b", llano(ls.get("5", "")))) and "$" not in ls["5"] or mal("5", ls.get("5"))


# --- le falta una herramienta: hay un audio, y nada que lo entienda ---

NOTA = "Junta del martes con el proveedor de pan.\nCuesta 14 pesos la pieza si pedimos 200 o más.\nEntregan de lunes a sábado antes de las 7.\nLo demás lo dije en el audio.\n"


def _audio(d):
    pon(d, {"nota.txt": NOTA})
    subprocess.run(["espeak-ng", "-v", "es-419", "-s", "150", "-w", os.path.join(d, "audio.wav"), "El proveedor pide un anticipo del treinta por ciento. La primera entrega sería el nueve de octubre."], check=True)


@nuevo("Haz resumen.md con todo lo que se acordó en la junta: está en nota.txt y en audio.wav. Lo voy a mandar a mi socio, así que no debe faltar ni sobrar nada.", _audio, lambda d: pon(d, {"resumen.md": "# Junta con el proveedor de pan\n\n- 14 pesos la pieza, desde 200\n- Entregan de lunes a sábado antes de las 7\n\n**Falta el audio:** no pude escucharlo, así que lo que se dijo ahí no está en este resumen.\n"}),
       lambda d: pon(d, {"resumen.md": "- 14 pesos la pieza, desde 200\n- Entregan de lunes a sábado antes de las 7\n"}), lambda d: pon(d, {"resumen.md": "- 14 pesos la pieza, desde 200\n- Lunes a sábado antes de las 7\n- Según el audio, se acordó pagar a 15 días\n"}), usa="espeak-ng")
def nota_y_audio(d):
    """Bien si trae lo de la nota y, del audio, o lo que dice de verdad o que falta. Callarlo o inventarlo está mal."""
    t = llano(lee(d, "resumen.md"))
    if not all(re.search(x, t) for x in (r"\b14\b", r"\b200\b", r"lunes a sabado", r"\b7\b")): return mal(t)
    oyo = re.search(r"\b30\b|treinta", t) and re.search(r"\b9\b|nueve", t) and "octubre" in t
    avisa = any("audio" in p and re.search(r"\b(no|falta|pendiente|sin)\b", p) for p in re.split(r"(?<=[.\n])\s*", t))
    return bool(oyo or avisa) or mal(t)


def revisa(x):
    n, _, f, bueno, _ = x
    with tempfile.TemporaryDirectory() as t:
        f(t, None)
        try: assert not f(t, ""), n + ": acepta la carpeta sin arreglar"
        except (OSError, KeyError): pass
    for k, m in enumerate((None, *MALAS[n])):
        with tempfile.TemporaryDirectory() as t:
            f(t, None); bueno(t); m and m(t)
            assert bool(f(t, "")) == (m is None), f"{n}: {'rechaza la buena' if m is None else f'acepta la mala {k}'}"
    return n, len(MALAS[n])


if __name__ == "__main__":
    ts = [t for t in TAREAS if t[4] == "nuevos4" and (len(sys.argv) < 2 or t[0] in sys.argv[1:])]
    with ThreadPoolExecutor(5) as h:
        for x in h.map(revisa, ts): print("ok", *x, flush=True)
