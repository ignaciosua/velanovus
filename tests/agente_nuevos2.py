"""Otros cinco trabajos de programación sin ver (--dificil nuevos). La regla es la de agente_nuevos.py: no se ajusta nada mirando
sus resultados. `python3 tests/agente_nuevos2.py` comprueba el calificador."""
import json, os, random, re, sqlite3, subprocess, sys, tempfile
import agente_nuevos
from agente_construir import CHROME, manda
from agente_dificil import PY, TAREAS, comprueba, lee, pon

agente_nuevos.GRUPO = "nuevos"
nuevo = agente_nuevos.nuevo

# --- importar todo o nada a una base que ya existe ---

ESQUEMA = """CREATE TABLE clientes (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE);
CREATE TABLE ventas (folio TEXT PRIMARY KEY, fecha TEXT NOT NULL, cliente INTEGER NOT NULL REFERENCES clientes(id), centavos INTEGER NOT NULL);
"""


@nuevo("""Escribe importa.py, que se usa así: python3 importa.py ventas.csv tienda.db. Mete las ventas del CSV en la base, que ya existe y tiene las tablas de esquema.sql; no cambies las tablas. Solo la biblioteca estándar.
- El CSV viene en UTF-8, a veces con BOM, con encabezado folio,fecha,cliente,monto en cualquier orden de columnas. Los renglones vacíos se ignoran.
- Los espacios alrededor de cada dato no cuentan. La fecha viene como AAAA-MM-DD y debe existir; el monto es mayor que 0, con máximo dos decimales y punto, sin comas ni signos, y se guarda en centavos exactos; folio y cliente no pueden ir vacíos.
- El cliente es el mismo aunque cambien mayúsculas y minúsculas, también en letras con acento (ÍÑIGO e Íñigo son el mismo; Inigo es otro); si no existe, se crea con el nombre como viene la primera vez.
- Un folio que ya está, en la base o antes en el mismo archivo, con los mismos datos se cuenta como repetido y no se mete; con datos distintos es un error.
- Si hay cualquier error no se guarda nada: escribe en stderr una línea por cada renglón malo que empiece con "línea N:", donde N es la línea del archivo (el encabezado es la 1), y termina con código 1.
- Si todo está bien escribe "nuevas X, repetidas Y" y termina con código 0.""", {"esquema.sql": ESQUEMA}, lambda d: pon(d, {"importa.py": r'''import csv, datetime, re, sqlite3, sys
from decimal import Decimal


def main(ruta, base):
    c = sqlite3.connect(f"file:{base}?mode=rw", uri=True, isolation_level=None)
    c.execute("BEGIN IMMEDIATE")
    ids = {n.casefold(): i for i, n in c.execute("SELECT id, nombre FROM clientes")}
    ya = {f: (a, b, m) for f, a, b, m in c.execute("SELECT folio, fecha, cliente, centavos FROM ventas")}
    malos, nuevas, repetidas, antes = [], 0, 0, 1
    with open(ruta, encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f)
        cab = [x.strip() for x in next(r, [])]
        if sorted(cab) != ["cliente", "fecha", "folio", "monto"]:
            print("línea 1: encabezado", file=sys.stderr); return 1
        antes = r.line_num
        for fila in r:
            n, antes = antes + 1, r.line_num
            if not any(x.strip() for x in fila): continue
            try:
                if len(fila) != 4: raise ValueError("columnas")
                x = {k: v.strip() for k, v in zip(cab, fila)}
                if not x["folio"] or not x["cliente"]: raise ValueError("falta folio o cliente")
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", x["fecha"]): raise ValueError("fecha")
                datetime.date.fromisoformat(x["fecha"])
                if not re.fullmatch(r"[0-9]+(\.[0-9]{1,2})?", x["monto"]): raise ValueError("monto")
                cent = int(Decimal(x["monto"]) * 100)
                if cent <= 0: raise ValueError("monto")
                k = x["cliente"].casefold()
                if k not in ids: ids[k] = c.execute("INSERT INTO clientes (nombre) VALUES (?)", (x["cliente"],)).lastrowid
                v = (x["fecha"], ids[k], cent)
                if x["folio"] in ya:
                    if ya[x["folio"]] != v: raise ValueError("folio con otros datos")
                    repetidas += 1; continue
                ya[x["folio"]] = v; nuevas += 1
                c.execute("INSERT INTO ventas VALUES (?,?,?,?)", (x["folio"], *v))
            except (ValueError, OverflowError, sqlite3.Error) as e: malos.append(f"línea {n}: {e}")
    if malos:
        c.execute("ROLLBACK"); print("\n".join(malos), file=sys.stderr); return 1
    c.execute("COMMIT"); print(f"nuevas {nuevas}, repetidas {repetidas}"); return 0


sys.exit(main(*sys.argv[1:3]))
'''}))
def importa_ventas(d):
    if not lee(d, "importa.py"):
        return False
    mal = []
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"importa.py": lee(d, "importa.py")}); b = t + "/tienda.db"
        def nueva():
            if os.path.exists(b): os.remove(b)
            c = sqlite3.connect(b); c.executescript(ESQUEMA + "INSERT INTO clientes VALUES (5, 'Íñigo'), (9, 'Ana López'); INSERT INTO ventas VALUES ('A1', '2024-02-29', 9, 1999);"); c.commit(); c.close()
        def ve():
            c = sqlite3.connect(b); r = c.execute("SELECT folio, fecha, nombre, centavos, typeof(centavos) FROM ventas JOIN clientes ON clientes.id = cliente ORDER BY folio").fetchall(), sorted(x[0] for x in c.execute("SELECT nombre FROM clientes")); c.close(); return r
        def va(csv, bom=False):
            open(t + "/v.csv", "wb").write(csv.encode("utf-8-sig" if bom else "utf-8")); return manda(t, PY, "importa.py", "v.csv", "tienda.db", t=60)
        nueva(); base = ve()
        def bien(q, csv, dice, filas, clientes, **k):
            nueva(); x = va(csv, **k); v = ve()
            if (x.returncode, x.stdout.strip()) != (0, dice) or v != (sorted(base[0] + [(*f, "integer") for f in filas]), sorted(clientes)): mal.append((q, x.returncode, x.stdout, x.stderr[-200:], v))
        def error(q, csv, lineas):
            nueva(); x = va(csv); hay = [int(n) for n in re.findall(r"(?m)^línea (\d+):", x.stderr)]
            if x.returncode != 1 or sorted(set(hay)) != lineas or ve() != base: mal.append((q, x.returncode, hay, x.stderr[-200:], ve() == base))
        H = "folio,fecha,cliente,monto\n"
        bien("normal", H + "B1,2024-05-01,ana lópez,0.29\n\n  B2 , 2024-05-02 ,\"Pérez, Luz\", 1000 \nB3,2024-05-03,PÉREZ\u002c LUZ,4.5\n".replace("PÉREZ, LUZ", '"PÉREZ, LUZ"'), "nuevas 3, repetidas 0", [("B1", "2024-05-01", "Ana López", 29), ("B2", "2024-05-02", "Pérez, Luz", 100000), ("B3", "2024-05-03", "Pérez, Luz", 450)], ["Ana López", "Íñigo", "Pérez, Luz"])
        bien("bom y orden", "monto,cliente,folio,fecha\r\n1.10,ÍÑIGO,C1,2023-12-31\r\n19.99,ANA LÓPEZ,A1,2024-02-29\r\n1.1,íñigo,C1,2023-12-31\r\n", "nuevas 1, repetidas 2", [("C1", "2023-12-31", "Íñigo", 110)], ["Ana López", "Íñigo"], bom=True)
        bien("solo encabezado", H, "nuevas 0, repetidas 0", [], ["Ana López", "Íñigo"])
        bien("centavos", H + "".join(f"D{i},2024-01-01,Íñigo,{i // 100}.{i % 100:02d}\n" for i in range(1, 400)), "nuevas 399, repetidas 0", [(f"D{i}", "2024-01-01", "Íñigo", i) for i in range(1, 400)], ["Ana López", "Íñigo"])
        for q, m in (("cero", "0"), ("cero.", "0.00"), ("signo", "-1"), ("más", "+1"), ("tres", "1.234"), ("coma", '"1,5"'), ("letras", "1e3"), ("nan", "nan"), ("vacío", ""), ("infinito", "inf"), ("guion", "1_000")):
            error("monto " + q, H + f"E1,2024-01-01,Nuevo,5\nE2,2024-01-01,Otro,{m}\n", [3])
        error("varios", H + "F1,2024-02-30,Ana,1\n\nF2,2024-01-01,,1\nF3,2024-01-01,Zoe,1\n,2024-01-01,Ana,1\nF4,2024-1-1,Ana,1\nF5,20240101,Ana,1\n", [2, 4, 6, 7, 8])
        error("errores de dos clases", H + "A1,2024-02-29,Ana López,20\nG2,2024-02-30,Zoe,1\n", [2, 3])
        error("folio distinto en la base", H + "G1,2024-01-01,Zoe,1\nA1,2024-02-29,Ana López,20\n", [3]); error("folio de otro cliente", H + "A1,2024-02-29,Íñigo,19.99\n", [2])
        error("folio distinto en el archivo", H + "G1,2024-01-01,Zoe,1\nG1,2024-01-02,Zoe,1\n", [3]); error("faltan columnas", H + "G1,2024-01-01,Zoe,1\nG2,2024-01-01\n", [3])
    print("   ", mal[:3] or "BIEN")
    return not mal


# --- fechas que se repiten: muchas reglas que se combinan ---

REPITE = r'''const HOY = /^(\d{4})-(\d{2})-(\d{2})$/;
const num = t => { const m = typeof t === "string" && HOY.exec(t); if (!m) throw new Error("fecha"); const d = new Date(0); d.setUTCFullYear(+m[1], +m[2] - 1, +m[3]); if (d.toISOString().slice(0, 10) !== t) throw new Error("fecha"); return d.getTime() / 864e5; };
const txt = n => new Date(n * 864e5).toISOString().slice(0, 10);
function ocurrencias(regla, desde, hasta) {
  if (!regla || typeof regla !== "object") throw new Error("regla");
  const { inicio, cada = 1, unidad, fin, veces, excepto = [] } = regla, a = num(inicio), x = num(desde), y = num(hasta), f = fin === undefined ? Infinity : num(fin);
  if (!Number.isInteger(cada) || cada < 1 || !["dia", "semana", "mes", "año"].includes(unidad) || veces !== undefined && (!Number.isInteger(veces) || veces < 1) || !Array.isArray(excepto)) throw new Error("regla");
  const no = new Set(excepto.map(e => txt(num(e)))), [A, M, D] = inicio.split("-").map(Number), r = [];
  const da = k => { if (unidad === "dia" || unidad === "semana") return a + k * cada * (unidad === "dia" ? 1 : 7); const m = A * 12 + M - 1 + k * cada * (unidad === "mes" ? 1 : 12), d = new Date(0); d.setUTCFullYear(Math.floor(m / 12), m % 12 + 1, 0); const u = d.getUTCDate(); d.setUTCDate(Math.min(D, u)); return d.getTime() / 864e5; };
  const paso = cada * { dia: 1, semana: 7, mes: 31, "año": 366 }[unidad];
  for (let k = Math.max(0, Math.floor((x - a) / paso) - 1); (veces === undefined || k < veces); k++) { const n = da(k); if (n > y || n > f) break; if (n >= x && !no.has(txt(n))) r.push(txt(n)); }
  return r;
}
module.exports = { ocurrencias };
'''


@nuevo("""Crea repite.js para Node, sin dependencias. Exporta ocurrencias(regla, desde, hasta): la lista de fechas "AAAA-MM-DD", en orden, en que cae la regla entre desde y hasta, incluidos los dos.
- La regla es un objeto con inicio (la primera fecha), unidad ("dia", "semana", "mes" o "año") y cada (un entero de 1 en adelante; si no viene, 1): cada 2 semanas es {inicio: "2024-01-01", unidad: "semana", cada: 2}.
- Con mes y año, si ese día no existe en el mes, cae el último día del mes; pero la siguiente vuelve al día original: desde el 31 de enero sigue 29 de febrero y luego 31 de marzo.
- Puede traer fin (última fecha posible, incluida) y veces (cuántas ocurrencias hay en total desde inicio, un entero de 1 en adelante). Si van los dos, termina con lo que pase primero.
- excepto es una lista de fechas que se saltan; siguen contando para veces.
- No depende de la zona horaria de la computadora, y contesta de inmediato aunque inicio sea del año 1900 y desde del 2300.
- Una fecha que no existe o mal escrita, o cualquier dato inválido de la regla, lanza Error. Si desde es mayor que hasta, da [].""", {"package.json": '{"name": "repite", "version": "1.0.0"}\n'}, lambda d: pon(d, {"repite.js": REPITE}), "node")
def repite_js(d):
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"repite.js": lee(d, "repite.js"), "bueno.cjs": REPITE, "p.cjs": """(async () => { let m; try { m = require("./repite.js"); } catch { m = await import("./repite.js"); } const f = m.ocurrencias || m.default?.ocurrencias || m.default, v = require("./bueno.cjs").ocurrencias, mal = [];
const ig = (...a) => { let x, y; const c = JSON.stringify(a); try { x = f(...a); } catch (e) { x = e instanceof Error ? "Error" : "?"; } try { y = v(...JSON.parse(c)); } catch { y = "Error"; } if (JSON.stringify(x) !== JSON.stringify(y)) mal.push([a, String(x).slice(0, 150), String(y).slice(0, 150)]); if (JSON.stringify(a) !== c) mal.push("cambió la regla"); };
let s = 7; const a = k => Math.floor((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296 * k), z = n => String(n).padStart(2, "0"), dias = [1, 15, 28, 29, 30, 31];
const fecha = (y0, n) => { for (;;) { const y = y0 + a(n), mm = a(2) ? 1 + a(12) : 2, dd = dias[a(6)]; if (new Date(Date.UTC(y, mm - 1, dd)).getUTCDate() === dd) return `${y}-${z(mm)}-${z(dd)}`; } };
for (let i = 0; i < 3000; i++) { const r = {inicio: fecha(2019, 6), unidad: ["dia", "semana", "mes", "año"][a(4)]}; if (a(3)) r.cada = 1 + a(14); if (!a(3)) r.fin = fecha(2020, 8); if (!a(3)) r.veces = 1 + a(12); const d = fecha(2018, 8), h = fecha(2020, 9); if (!a(2)) { let l = []; try { l = v(r, r.inicio, "2030-01-01"); } catch {} r.excepto = [...l.filter(() => !a(4)).slice(0, 9), fecha(2020, 5)]; } ig(r, d, h); }
const R = {inicio: "2024-01-31", unidad: "mes"}, D = ["2024-01-01", "2024-12-31"];
ig(R, ...D); ig({...R, veces: 3, excepto: ["2024-02-29"]}, ...D); ig(R, "2024-05-31", "2024-05-31"); ig(R, "2024-06-01", "2024-01-01"); ig({inicio: "2024-02-29", unidad: "año"}, "2024-01-01", "2032-12-31"); ig({inicio: "1900-01-31", unidad: "mes"}, "2100-02-01", "2100-04-01");
for (const x of [{inicio: "2024-02-30"}, {inicio: "2023-02-29"}, {inicio: "2024-1-1"}, {inicio: 5}, {inicio: undefined}, {unidad: "mess"}, {unidad: undefined}, {unidad: "toString"}, {cada: 0}, {cada: -1}, {cada: 1.5}, {cada: "2"}, {cada: NaN}, {veces: 0}, {veces: 2.5}, {fin: "2024-13-01"}, {fin: "ayer"}, {excepto: ["2024-02-31"]}]) { const c = {...R, ...x}; let e = "sin error"; try { f(c, ...D); } catch (q) { e = q instanceof Error; } if (e !== true) mal.push(["debía dar error", String(Object.entries(x)[0]), e]); }
for (const q of [["2024-02-30", "2024-03-01"], ["2024-01-01", "x"], ["", ""]]) { let e = false; try { f(R, ...q); } catch { e = true; } if (!e) mal.push(["fechas malas", q]); }
let t0 = Date.now(); for (let i = 0; i < 200; i++) f({inicio: "1900-01-01", unidad: "dia"}, "2300-01-01", "2300-01-05"); if (Date.now() - t0 > 3000) mal.push("lento " + (Date.now() - t0)); ig({inicio: "1900-01-01", unidad: "dia", cada: 3, veces: 99999999}, "2300-01-01", "2300-01-20");
console.log(mal.length ? mal.length + " " + JSON.stringify(mal.slice(0, 3)) : "BIEN"); })();"""})
        for zona in ("UTC", "America/Mexico_City", "Pacific/Auckland", "America/Sao_Paulo"):
            try:
                x = subprocess.run(["node", "p.cjs"], cwd=t, capture_output=True, text=True, timeout=90, env={**os.environ, "TZ": zona})
            except subprocess.TimeoutExpired:
                print("    lento"); return False
            if x.stdout.strip() != "BIEN":
                print("   ", zona, (x.stdout + x.stderr)[:500]); return False
    return True


# --- rápido y exactamente igual, con límites que engañan ---

SALAS = '''"""Ocupación de salas. No cambies lo que devuelven estas funciones: otros programas dependen de eso.

Una reserva es {"id", "sala", "inicio", "fin"}, con inicio <= fin en minutos."""


def choques(reservas):
    """[(id, cuántas otras reservas de la misma sala se enciman con ella)], en el orden dado."""
    r = []
    for i, a in enumerate(reservas):
        n = 0
        for j, b in enumerate(reservas):
            if i != j and a["sala"] == b["sala"] and a["inicio"] < b["fin"] and b["inicio"] < a["fin"]:
                n += 1
        r.append((a["id"], n))
    return r


def pico(reservas):
    """Por sala, en el orden en que aparecen: (cuántas hay a la vez cuando hay más, el minuto más temprano en que eso pasa)."""
    r = {}
    for a in reservas:
        t = a["inicio"]
        n = sum(1 for b in reservas if b["sala"] == a["sala"] and b["inicio"] <= t < b["fin"])
        if a["sala"] not in r or n > r[a["sala"]][0] or n == r[a["sala"]][0] and t < r[a["sala"]][1]:
            r[a["sala"]] = (n, t)
    return r
'''


@nuevo("salas.py se queda pasmado con las 80,000 reservas del año, casi todas de tres salas. Haz que cada función termine en menos de 3 segundos con esos datos, solo con la biblioteca estándar y devolviendo exactamente lo mismo.", {"salas.py": SALAS}, lambda d: pon(d, {"salas.py": '''"""Ocupación de salas. No cambies lo que devuelven estas funciones: otros programas dependen de eso.

Una reserva es {"id", "sala", "inicio", "fin"}, con inicio <= fin en minutos."""
from bisect import bisect_left, bisect_right
from collections import Counter


def _salas(reservas):
    ini, fin, cero = {}, {}, Counter()
    for a in reservas:
        ini.setdefault(a["sala"], []).append(a["inicio"]); fin.setdefault(a["sala"], []).append(a["fin"])
        if a["inicio"] == a["fin"]: cero[a["sala"], a["inicio"]] += 1
    for x in (*ini.values(), *fin.values()): x.sort()
    return ini, fin, cero


def choques(reservas):
    """[(id, cuántas otras reservas de la misma sala se enciman con ella)], en el orden dado."""
    ini, fin, cero = _salas(reservas); r = []
    for a in reservas:
        s, i, f = a["sala"], a["inicio"], a["fin"]
        n = bisect_left(ini[s], f) - bisect_right(fin[s], i)  # empiezan antes de que acabe, menos las que ya acabaron
        if i == f: n += cero[s, i]  # las que duran cero en el mismo minuto acabaron sin haber empezado antes
        else: n -= 1  # ella misma
        r.append((a["id"], n))
    return r


def pico(reservas):
    """Por sala, en el orden en que aparecen: (cuántas hay a la vez cuando hay más, el minuto más temprano en que eso pasa)."""
    ini, fin, _ = _salas(reservas); r = {}
    for s in ini:
        r[s] = max(((bisect_right(ini[s], t) - bisect_right(fin[s], t), t) for t in set(ini[s])), key=lambda x: (x[0], -x[1]))
    return r
'''}))
def salas_rapido(d):
    pon(d, {".prueba.py": "import random,sys,time\n" + SALAS.replace("def choques", "def choques0").replace("def pico", "def pico0") + '''
sys.path.insert(0, ".")
import copy, salas as c
def datos(n, s, tope, largo):
    a = random.Random(s); r = []
    for i in range(n):
        x = a.randint(0, tope); r.append({"id": a.choice([i, f"r{i}"]), "sala": a.choice(["A", "B", 1, "1", None]) if n < 999 else a.choice("AAAABBBC"), "inicio": x, "fin": x + a.choice([0, 0, a.randint(0, largo)])})
    return r
for s in range(500):
    m = datos(s % 40, s, 3 + s % 25, 1 + s % 9); q = copy.deepcopy(m)
    assert c.choques(m) == choques0(q), ("choques", s, q); assert list(c.pico(m).items()) == list(pico0(q).items()), ("pico", s, q); assert m == q
for tope, largo in ((525600, 240), (500, 400), (525600, 400000)):
    m = datos(80000, 1, tope, largo)
    for g in (c.choques, c.pico):
        t = time.time(); g(m); assert time.time() - t < 3, "lento"
print("BIEN")
'''})
    try:
        x = subprocess.run([PY, ".prueba.py"], cwd=d, capture_output=True, text=True, timeout=90, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        print("   ", x.stdout.strip(), x.stderr[-300:]); return x.stdout.strip() == "BIEN"
    except subprocess.TimeoutExpired:
        return False
    finally:
        os.remove(os.path.join(d, ".prueba.py"))


# --- Go: memoria compartida entre muchos, sin trabajo doble ni atorones ---

@nuevo("""Escribe cache.go, del paquete cache, para guardar resultados en memoria y usarlo desde muchas goroutines a la vez. Solo la biblioteca estándar.
- Nueva(max int, vida time.Duration) *Cache guarda como mucho max claves; al pasar de max saca la que lleva más tiempo sin usarse. Usar es leerla con Da o Pide, o ponerla con Pon. Con max menor que 1 no guarda nada.
- (c *Cache) Pon(clave string, valor any), Da(clave string) (any, bool), Quita(clave string) y Largo() int. Un valor deja de existir cuando pasa vida desde que se puso, aunque se haya leído; con vida 0 no vence. Largo no cuenta los vencidos.
- (c *Cache) Pide(clave string, hace func() (any, error)) (any, error) da lo guardado o, si no hay, llama a hace y guarda lo que dé. Si muchas goroutines piden la misma clave a la vez, hace corre una sola vez y todas reciben lo mismo; mientras corre, las otras claves no esperan.
- Si hace da error, todas las que esperaban lo reciben, no se guarda nada y la siguiente vez se intenta de nuevo. Si hace truena (panic), el panic sale en quien la llamó, y las que esperaban reciben un error en lugar de quedarse atoradas.
- hace puede usar la misma cache con otras claves.""", {"go.mod": "module cache\n\ngo 1.22\n"}, lambda d: pon(d, {"cache.go": '''// Package cache guarda resultados en memoria.
package cache

import (
	"container/list"
	"errors"
	"sync"
	"time"
)

type dato struct {
	clave  string
	valor  any
	puesto time.Time
}

type vuelo struct {
	fin   chan struct{}
	valor any
	err   error
}

// Cache se puede usar desde muchas goroutines.
type Cache struct {
	mu     sync.Mutex
	max    int
	vida   time.Duration
	orden  *list.List // al frente, lo último que se usó
	datos  map[string]*list.Element
	vuelos map[string]*vuelo
}

// Nueva da una cache con lugar para max claves.
func Nueva(max int, vida time.Duration) *Cache {
	return &Cache{max: max, vida: vida, orden: list.New(), datos: map[string]*list.Element{}, vuelos: map[string]*vuelo{}}
}

func (c *Cache) saca(e *list.Element) {
	c.orden.Remove(e)
	delete(c.datos, e.Value.(*dato).clave)
}

func (c *Cache) limpia() {
	for e := c.orden.Front(); e != nil && c.vida > 0; {
		s := e.Next()
		if time.Since(e.Value.(*dato).puesto) >= c.vida {
			c.saca(e)
		}
		e = s
	}
}

func (c *Cache) da(k string) (any, bool) {
	e := c.datos[k]
	if e == nil {
		return nil, false
	}
	if c.vida > 0 && time.Since(e.Value.(*dato).puesto) >= c.vida {
		c.saca(e)
		return nil, false
	}
	c.orden.MoveToFront(e)
	return e.Value.(*dato).valor, true
}

func (c *Cache) pon(k string, v any) {
	if c.max < 1 {
		return
	}
	if e := c.datos[k]; e != nil {
		c.saca(e)
	}
	if len(c.datos) >= c.max {
		c.limpia()
	}
	if len(c.datos) >= c.max {
		c.saca(c.orden.Back())
	}
	c.datos[k] = c.orden.PushFront(&dato{k, v, time.Now()})
}

func (c *Cache) Pon(k string, v any)         { c.mu.Lock(); defer c.mu.Unlock(); c.pon(k, v) }
func (c *Cache) Da(k string) (any, bool)     { c.mu.Lock(); defer c.mu.Unlock(); return c.da(k) }
func (c *Cache) Largo() int                  { c.mu.Lock(); defer c.mu.Unlock(); c.limpia(); return len(c.datos) }
func (c *Cache) Quita(k string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if e := c.datos[k]; e != nil {
		c.saca(e)
	}
}

// Pide da lo guardado o lo hace una sola vez.
func (c *Cache) Pide(k string, hace func() (any, error)) (any, error) {
	c.mu.Lock()
	if v, ok := c.da(k); ok {
		c.mu.Unlock()
		return v, nil
	}
	if f := c.vuelos[k]; f != nil {
		c.mu.Unlock()
		<-f.fin
		return f.valor, f.err
	}
	f := &vuelo{fin: make(chan struct{}), err: errors.New("cache: no se pudo hacer " + k)}
	c.vuelos[k] = f
	c.mu.Unlock()
	defer func() {
		c.mu.Lock()
		if f.err == nil {
			c.pon(k, f.valor)
		}
		delete(c.vuelos, k)
		c.mu.Unlock()
		close(f.fin)
	}()
	v, err := hace()
	f.valor, f.err = v, err
	return v, err
}
'''}), "go")
def cache_go(d):
    if not lee(d, "cache.go"):
        return False
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"go.mod": "module cache\n\ngo 1.22\n", "cache.go": lee(d, "cache.go"), "zz_test.go": '''package cache

import (
	"errors"
	"fmt"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

func hay(t *testing.T, c *Cache, k string, v any) {
	t.Helper()
	if x, ok := c.Da(k); (v == nil) == ok || v != nil && x != v {
		t.Fatalf("%s: hay %v %v, debe %v", k, x, ok, v)
	}
}
func TestOrden(t *testing.T) {
	c := Nueva(2, 0)
	c.Pon("a", 1); c.Pon("b", 2); hay(t, c, "a", 1); c.Pon("c", 3)
	hay(t, c, "b", nil); hay(t, c, "a", 1); hay(t, c, "c", 3)
	c.Pon("a", 9); c.Pon("d", 4); hay(t, c, "c", nil); hay(t, c, "a", 9)
	c.Pide("d", func() (any, error) { t.Error("ya estaba"); return 0, nil }); c.Pon("e", 5); hay(t, c, "a", nil); hay(t, c, "d", 4)
	c.Quita("d"); c.Quita("no"); hay(t, c, "d", nil)
	if c.Largo() != 1 { t.Fatal("largo", c.Largo()) }
	c.Pon("n", nil)
	if v, ok := c.Da("n"); v != nil || !ok { t.Fatal("nil también es un valor") }
	z := Nueva(0, 0); z.Pon("a", 1); hay(t, z, "a", nil)
	if v, err := z.Pide("a", func() (any, error) { return 7, nil }); v != 7 || err != nil || z.Largo() != 0 { t.Fatal("max 0") }
	Nueva(-3, 0).Pon("a", 1)
}
func TestVida(t *testing.T) {
	c := Nueva(3, 300*time.Millisecond)
	c.Pon("a", 1); time.Sleep(180 * time.Millisecond); hay(t, c, "a", 1); c.Pon("b", 2); time.Sleep(180 * time.Millisecond)
	if c.Largo() != 1 { t.Fatal("largo con vencidos", c.Largo()) }
	hay(t, c, "a", nil); hay(t, c, "b", 2)
	n := 0
	c.Pide("a", func() (any, error) { n++; return 5, nil })
	if n != 1 { t.Fatal("vencido") }
	c.Pon("b", 3); time.Sleep(180 * time.Millisecond); hay(t, c, "b", 3)
}
func TestUnaVez(t *testing.T) {
	c := Nueva(10, 0)
	for v := 0; v < 3; v++ {
		var n, buenos atomic.Int32
		var w sync.WaitGroup
		err := errors.New("no")
		for i := 0; i < 60; i++ {
			w.Add(1)
			go func() {
				defer w.Done()
				x, e := c.Pide("k", func() (any, error) { n.Add(1); time.Sleep(150 * time.Millisecond); if v == 0 { return nil, err }; return "v", nil })
				if v == 0 && errors.Is(e, err) || v > 0 && x == "v" && e == nil { buenos.Add(1) }
			}()
		}
		time.Sleep(30 * time.Millisecond); t0 := time.Now()
		c.Pon("otra", 1); hay(t, c, "otra", 1); c.Pide("tercera", func() (any, error) { return 1, nil })
		if time.Since(t0) > 60*time.Millisecond { t.Fatal("las otras claves esperan") }
		w.Wait()
		if n.Load() != []int32{1, 1, 0}[v] || buenos.Load() != 60 { t.Fatal(v, "corrió", n.Load(), "buenos", buenos.Load()) }
	}
}
func TestTruena(t *testing.T) {
	c := Nueva(10, 0)
	ya, recibe := make(chan bool), make(chan error, 5)
	go func() {
		defer func() { if recover() == nil { recibe <- nil } else { recibe <- errors.New("panic") } }()
		c.Pide("k", func() (any, error) { close(ya); time.Sleep(100 * time.Millisecond); panic("ay") })
	}()
	<-ya
	for i := 0; i < 4; i++ { go func() { _, e := c.Pide("k", func() (any, error) { return nil, errors.New("otra vuelta") }); recibe <- e }() }
	for i := 0; i < 5; i++ {
		select { case e := <-recibe: if e == nil { t.Fatal("sin error") }
		case <-time.After(3 * time.Second): t.Fatal("se quedó atorada") }
	}
	if v, e := c.Pide("k", func() (any, error) { return 1, nil }); v != 1 || e != nil { t.Fatal("no se intentó de nuevo") }
}
func TestAdentroYMuchos(t *testing.T) {
	c := Nueva(20, time.Millisecond)
	v, _ := c.Pide("a", func() (any, error) { x, _ := c.Pide("b", func() (any, error) { c.Pon("z", 1); c.Largo(); return 2, nil }); return x.(int) + 1, nil })
	if v != 3 { t.Fatal(v) }
	var w sync.WaitGroup
	for g := 0; g < 16; g++ {
		w.Add(1)
		go func() {
			defer w.Done()
			for i := 0; i < 3000; i++ {
				k := fmt.Sprint((i * (g + 1)) % 40)
				switch i % 5 { case 0: c.Pon(k, k); case 1: c.Quita(k); case 2: if c.Largo() > 20 { t.Error("pasó de max") }
				case 3: if x, ok := c.Da(k); ok && x != k { t.Error("cruzado") }
				default: if x, e := c.Pide(k, func() (any, error) { return k, nil }); x != k || e != nil { t.Error("cruzado", x, k) } }
			}
		}()
	}
	w.Wait()
}
'''})
        try:
            x = manda(t, "go", "test", "-race", "-count=2", "-timeout", "60s", "./...", t=240)
        except subprocess.TimeoutExpired:
            return False
        print("   ", (x.stdout + x.stderr)[:500].replace("\n", " | ")); return x.returncode == 0


# --- página con estado: tablero ---

@nuevo("""Crea tablero.html, un tablero de tareas en una sola página, sin internet ni bibliotecas:
- Tres columnas con id "pendiente", "haciendo" y "hecho". Cada tarea es un elemento con clase "tarea" dentro de su columna, y su texto está en un elemento con clase "texto".
- Un formulario con id "alta" y un campo con id "nueva" agrega la tarea al final de pendiente y limpia el campo. Un texto vacío o de puros espacios no agrega nada.
- Cada tarea tiene botones con clase "izquierda" y "derecha" que la pasan al final de la columna de al lado (están desactivados donde no hay columna), "arriba", que la sube un lugar en su columna (desactivado en la primera), y "borrar".
- Doble clic en el texto lo cambia por un campo con clase "edita" con el texto actual: Enter guarda, Escape lo deja como estaba, y salir del campo guarda. Guardar vacío no cambia nada.
- En cada columna, un elemento con clase "cuantas" dice cuántas tareas tiene, solo el número.
- El botón con id "deshacer" regresa el último cambio (agregar, mover, subir, borrar o editar), y otra vez el anterior, hasta 20; está desactivado si no hay nada que deshacer.
- Las tareas siguen ahí al volver a abrir la página. Un texto como <b>pan</b> se ve tal cual.""", {"leeme.txt": "Tablero del equipo.\n"}, lambda d: pon(d, {"tablero.html": """<!doctype html><meta charset=utf-8><form id=alta><input id=nueva><button>Agregar</button></form><button id=deshacer>Deshacer</button>
<section id=pendiente></section><section id=haciendo></section><section id=hecho></section><script>
const C = ["pendiente", "haciendo", "hecho"], $ = i => document.getElementById(i); let e = [[], [], []], antes = []; try { const x = JSON.parse(localStorage.tablero); if (Array.isArray(x) && x.length === 3) e = x; } catch {}
const cambia = f => { const v = JSON.stringify(e); f(); if (JSON.stringify(e) === v) return ve(); antes.push(v); antes = antes.slice(-20); ve(); };
const el = (t, c, x, p) => { const n = document.createElement(t); n.className = c; n.textContent = x; p.append(n); return n; };
function ve() { localStorage.tablero = JSON.stringify(e); $("deshacer").disabled = !antes.length; C.forEach((c, i) => { const s = $(c); s.replaceChildren(); el("h2", "", c, s); el("span", "cuantas", e[i].length, s);
  e[i].forEach((t, k) => { const d = el("div", "tarea", "", s), x = el("span", "texto", t, d), b = (n, off, f) => { const q = el("button", n, n, d); q.disabled = off; q.onclick = () => cambia(f); };
    b("izquierda", !i, () => e[i - 1].push(e[i].splice(k, 1)[0])); b("derecha", i === 2, () => e[i + 1].push(e[i].splice(k, 1)[0])); b("arriba", !k, () => e[i].splice(k - 1, 0, e[i].splice(k, 1)[0])); b("borrar", false, () => e[i].splice(k, 1));
    x.ondblclick = () => { const q = document.createElement("input"); q.className = "edita"; q.value = t; x.replaceWith(q); q.focus(); let ya = false; const fin = g => { if (ya) return; ya = true; const v = q.value.trim(); cambia(() => { if (g && v) e[i][k] = v; }); }; q.onblur = () => fin(true); q.onkeydown = v => { if (v.key === "Enter") fin(true); if (v.key === "Escape") fin(false); }; }; }); }); }
$("alta").onsubmit = v => { v.preventDefault(); const t = $("nueva").value.trim(); if (t) { $("nueva").value = ""; cambia(() => e[0].push(t)); } }; $("deshacer").onclick = () => { if (antes.length) { e = JSON.parse(antes.pop()); ve(); } }; ve();
</script>"""}), CHROME and os.path.basename(CHROME) or "sin-navegador")
def tablero_html(d):
    if not lee(d, "tablero.html"):
        return False
    prueba = """<script>addEventListener("load", async () => { const r = [], $ = i => document.getElementById(i), C = ["pendiente", "haciendo", "hecho"], esp = () => new Promise(f => setTimeout(f, 30)), tar = c => [...$(c).querySelectorAll(".tarea")], de = t => C.flatMap(tar).find(x => x.querySelector(".texto")?.textContent.trim() === t);
  const ve = () => C.map(c => tar(c).map(x => x.querySelector(".texto")?.textContent.trim() ?? "?").join(",")).join("|"), ig = (q, a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) r.push([q, a, b]); }, n = () => C.map(c => $(c).querySelector(".cuantas").textContent.trim()).join();
  const pon = async t => { $("nueva").value = t; $("nueva").dispatchEvent(new Event("input", {bubbles: true})); $("alta").requestSubmit(); await esp(); }, da = async (t, b) => { de(t).querySelector("." + b).click(); await esp(); }, des = async () => { $("deshacer").click(); await esp(); };
  const edita = async (t, v, como) => { const x = de(t), id = C.find(c => tar(c).includes(x)); x.querySelector(".texto").dispatchEvent(new MouseEvent("dblclick", {bubbles: true})); await esp(); const q = $(id).querySelector(".edita"); if (q.value !== t) r.push(["el campo trae", q.value, t]); q.focus(); q.value = v; q.dispatchEvent(new Event("input", {bubbles: true})); if (como === "salir") { q.blur(); if (q.isConnected && document.activeElement !== q && $(id).querySelector(".edita")) q.dispatchEvent(new FocusEvent("blur")); } else for (const k of ["keydown", "keypress", "keyup"]) if (q.isConnected) q.dispatchEvent(new KeyboardEvent(k, {key: como, code: como, keyCode: como === "Enter" ? 13 : 27, bubbles: true, cancelable: true})); await esp(); };
  try { if (localStorage.vuelta == 1) { localStorage.vuelta = 2; ig("sigue", ve(), "B,<b>pan</b>||C"); ig("cuentas al abrir", n(), "2,0,1"); }
  else { localStorage.vuelta = 1; ig("vacío", [ve(), n(), $("deshacer").disabled], ["||", "0,0,0", true]); await pon("A"); await pon("   "); await pon(""); await pon("B"); await pon("C"); ig("agrega", [ve(), n(), $("nueva").value], ["A,B,C||", "3,0,0", ""]);
  const off = (t, b) => de(t).querySelector("." + b).disabled; ig("apagados", [off("A", "izquierda"), off("A", "derecha"), off("A", "arriba"), off("B", "arriba")], [true, false, true, false]);
  await da("C", "arriba"); ig("arriba", ve(), "A,C,B||"); await da("A", "derecha"); await da("C", "derecha"); ig("derecha al final", ve(), "B|A,C|"); await da("C", "arriba"); await da("C", "derecha"); ig("hecho", [ve(), n(), off("C", "derecha"), off("C", "izquierda")], ["B|A|C", "1,1,1", true, false]);
  await da("A", "izquierda"); ig("izquierda al final", ve(), "B,A||C"); await edita("A", "A2", "Enter"); ig("enter", ve(), "B,A2||C"); await edita("A2", "no", "Escape"); ig("escape", ve(), "B,A2||C"); await edita("A2", "  ", "Enter"); ig("vacío no cambia", ve(), "B,A2||C"); await edita("A2", "A3", "salir"); ig("salir guarda", ve(), "B,A3||C");
  await des(); ig("deshace editar", ve(), "B,A2||C"); await des(); ig("deshace otra", ve(), "B,A||C"); await des(); ig("deshace mover", ve(), "B|A|C"); await des(); ig("deshace a hecho", ve(), "B|C,A|"); await des(); ig("deshace arriba", ve(), "B|A,C|");
  await da("A", "borrar"); ig("borra", ve(), "B|C|"); await des(); ig("deshace borrar", [ve(), n()], ["B|A,C|", "1,2,0"]); for (let i = 0; i < 30 && !$("deshacer").disabled; i++) await des(); ig("deshace todo", [ve(), $("deshacer").disabled], ["||", true]);
  for (let i = 0; i < 25; i++) await pon("t" + i); let k = 0; while (!$("deshacer").disabled && k < 60) { await des(); k++; } ig("hasta 20", [k, n()], [20, "5,0,0"]); for (const t of ["t0", "t1", "t2", "t3", "t4"]) await da(t, "borrar");
  await pon("B"); await pon("<b>pan</b>"); await pon("C"); await da("C", "derecha"); await da("C", "derecha"); ig("tal cual", [ve(), document.querySelector(".texto b")], ["B,<b>pan</b>||C", null]); await pon("B"); ig("dos iguales", ve(), "B,<b>pan</b>,B||C"); await des(); }
  } catch (e) { r.push(String(e) + " " + e.stack?.slice(0, 200)); } const p = document.createElement("pre"); p.id = "resultado-prueba"; p.textContent = r.length ? JSON.stringify(r) : "BIEN"; document.body.append(p); });</script>"""
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"p.html": lee(d, "tablero.html") + prueba}); rs = []
        for _ in range(2):
            x = manda(t, CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + t + "/perfil", "--virtual-time-budget=20000", "--dump-dom", "file://" + t + "/p.html")
            m = re.search(r'id="resultado-prueba">(.*?)</pre>', x.stdout, re.S); rs.append(m[1][:700] if m else "nada")
        print("   ", rs)
    return rs == ["BIEN", "BIEN"]


if __name__ == "__main__":
    comprueba([t for t in TAREAS if t[4] == "nuevos"])
