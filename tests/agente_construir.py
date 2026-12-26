"""Trabajos de programación más duros para tests/agente_banco.py (--dificil construir): página, servicio, JavaScript, Go, C,
migrar datos, rapidez y seguridad. `python3 tests/agente_construir.py` comprueba el calificador con una solución buena.
Solo en español. Usa node, go, gcc y Chrome si están; sin ellos, la tarea se salta."""
import json, os, random, re, shutil, socket, sqlite3, subprocess, sys, tempfile, threading, time, urllib.error, urllib.request
from agente_dificil import PY, TAREAS, cambia, comprueba, corre, lee, pon, tarea

CHROME = next((c for c in map(shutil.which, ("google-chrome", "chromium", "chromium-browser")) if c), None)


def construye(es, archivos, bueno, usa=None):
    return tarea("construir", es, es, archivos, bueno) if not usa or shutil.which(usa) else (lambda f: f)


def manda(d, *c, entra=None, t=60):
    return subprocess.run(c, cwd=d, input=entra, capture_output=True, text=True, timeout=t)


# --- página con interacción ---

@construye("""Crea gastos.html, una sola página sin bibliotecas ni internet:
- Formulario con id "alta" y campos con id "concepto", "monto" y "categoria" (un select con Comida, Casa y Otros).
- Al enviarlo agrega el gasto a la lista (id "lista", un li por gasto), limpia concepto y monto y no recarga la página.
- Cada li muestra concepto, categoría y monto con 2 decimales, y un botón con clase "quitar" que borra solo ese gasto.
- El elemento con id "total" muestra la suma de lo que se ve, con 2 decimales y nada más.
- Un select con id "filtro" (Todas, Comida, Casa, Otros) muestra solo los de esa categoría.
- Concepto vacío o de puros espacios, o monto que no sea mayor que 0: no agrega nada y el elemento con id "error" dice por qué; se vacía al agregar uno bueno.
- Los gastos siguen ahí al volver a abrir la página.
- Un concepto como <b>pan</b> se muestra tal cual, como texto.""", {"leeme.txt": "Gastos de la casa.\n"}, lambda d: pon(d, {"gastos.html": """<!doctype html><meta charset=utf-8><form id=alta novalidate><input id=concepto><input id=monto type=number step=any><select id=categoria><option>Comida<option>Casa<option>Otros</select><button>Agregar</button></form>
<p id=error></p><select id=filtro><option>Todas<option>Comida<option>Casa<option>Otros</select><ul id=lista></ul><b id=total></b><script>
const $ = i => document.getElementById(i); let xs = JSON.parse(localStorage.getItem("gastos") || "[]");
function pinta() { $("lista").replaceChildren(); let t = 0; for (const x of xs) { if ($("filtro").value != "Todas" && x.k != $("filtro").value) continue; t += x.m;
  const li = document.createElement("li"), b = document.createElement("button"); li.textContent = `${x.c} · ${x.k} · ${x.m.toFixed(2)} `; b.className = "quitar"; b.textContent = "Quitar"; b.onclick = () => { xs = xs.filter(y => y != x); guarda(); }; li.append(b); $("lista").append(li); } $("total").textContent = t.toFixed(2); }
function guarda() { localStorage.setItem("gastos", JSON.stringify(xs)); pinta(); }
$("alta").onsubmit = e => { e.preventDefault(); const c = $("concepto").value.trim(), m = parseFloat($("monto").value); if (!c) return $("error").textContent = "Falta el concepto"; if (!(m > 0)) return $("error").textContent = "Monto mayor que 0";
  $("error").textContent = ""; xs.push({c, m, k: $("categoria").value}); $("concepto").value = $("monto").value = ""; guarda(); };
$("filtro").onchange = pinta; pinta();</script>"""}), CHROME and os.path.basename(CHROME) or "sin-navegador")
def pagina_gastos(d):
    prueba = """<script>addEventListener("load", () => { const $ = i => document.getElementById(i), r = {}; try {
  const n = () => $("lista").querySelectorAll("li").length, pon = (i, v) => { $(i).value = v; for (const e of ["input", "change"]) $(i).dispatchEvent(new Event(e, {bubbles: true})); };
  const alta = (c, m, k) => { pon("concepto", c); pon("monto", m); pon("categoria", k); $("alta").dispatchEvent(new Event("submit", {bubbles: true, cancelable: true})); };
  if (localStorage.vuelta) { r.guardado = [n(), $("total").textContent.trim()]; } else { localStorage.vuelta = 1;
  alta("<b>pan</b>", "10.5", "Comida"); r.limpia = $("concepto").value + $("monto").value; alta("renta", "100", "Casa"); alta("fruta", "0.1", "Comida"); r.tres = [n(), $("total").textContent.trim()];
  alta("  ", "5", "Casa"); r.e1 = !!$("error").textContent.trim(); alta("x", "-1", "Casa"); r.e2 = !!$("error").textContent.trim(); r.igual = n(); alta("luz", "20", "Casa"); r.e3 = $("error").textContent.trim();
  r.texto = $("lista").textContent.includes("<b>pan</b>") && !$("lista").querySelector("li b b") && $("lista").textContent.includes("10.50");
  pon("filtro", "Comida"); r.filtro = [n(), $("total").textContent.trim()]; $("lista").querySelectorAll(".quitar")[1].click(); r.quita = [n(), $("total").textContent.trim()]; pon("filtro", "Todas"); r.todas = [n(), $("total").textContent.trim()]; }
  } catch (e) { r.fallo = String(e); } const p = document.createElement("pre"); p.id = "resultado-prueba"; p.textContent = JSON.stringify(r); document.body.append(p); });</script>"""
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"p.html": lee(d, "gastos.html") + prueba})
        r = {}
        for _ in range(2):
            x = manda(t, CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + t + "/perfil", "--virtual-time-budget=3000", "--dump-dom", "file://" + t + "/p.html")
            m = re.search(r'id="resultado-prueba">(.*?)</pre>', x.stdout, re.S)
            r.update(json.loads(m[1].replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")) if m else {})
        print("   ", r)
    return r == {"limpia": "", "tres": [3, "110.60"], "e1": True, "e2": True, "igual": 3, "e3": "", "texto": True, "filtro": [2, "10.60"], "quita": [1, "10.50"], "todas": [3, "130.50"], "guardado": [3, "130.50"]}


# --- servicio con base de datos ---

@construye("""Crea servicio.py, un servicio web de reservas con la biblioteca estándar de Python y SQLite. Se corre con python3 servicio.py PUERTO y guarda en reservas.db. Todo es JSON:
- POST /reservas con sala, inicio, fin y nombre crea una y contesta 201 con esos datos y su id. inicio y fin son fecha y hora como 2026-05-01T09:00.
- Si se encima con otra de la misma sala, contesta 409 y no la guarda. Que una empiece justo cuando otra termina sí se vale.
- Si falta un dato, está vacío, no es texto, la fecha no es válida o fin no es posterior a inicio: 400 con {"error": "..."}. También si el cuerpo no es JSON.
- GET /reservas?sala=X da la lista de esa sala ordenada por inicio; sin sala, todas.
- DELETE /reservas/ID contesta 204; si no existe, 404. Cualquier otra ruta, 404.
- Atiende varias peticiones a la vez sin guardar nunca dos encimadas, y las reservas siguen ahí al reiniciarlo.""", {"leeme.txt": "Salas del centro comunitario.\n"}, lambda d: pon(d, {"servicio.py": '''import json, sqlite3, sys, threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
db = sqlite3.connect("reservas.db", check_same_thread=False); L = threading.Lock(); C = ("sala", "inicio", "fin", "nombre")
db.execute("CREATE TABLE IF NOT EXISTS r (id INTEGER PRIMARY KEY, sala TEXT, inicio TEXT, fin TEXT, nombre TEXT)")
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def da(self, c, x=None):
        b = b"" if x is None else json.dumps(x).encode()
        self.send_response(c); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        u = urlparse(self.path)
        if u.path != "/reservas": return self.da(404, {"error": "no existe"})
        s = parse_qs(u.query).get("sala")
        with L: f = db.execute("SELECT id,sala,inicio,fin,nombre FROM r" + (" WHERE sala=?" if s else "") + " ORDER BY inicio", s[:1] if s else []).fetchall()
        self.da(200, [dict(zip(("id",) + C, x)) for x in f])
    def do_POST(self):
        b = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if self.path != "/reservas": return self.da(404, {"error": "no existe"})
        try:
            x = json.loads(b); v = [x[k] for k in C]
            if not all(isinstance(y, str) and y.strip() for y in v): raise ValueError("dato vacío")
            if datetime.strptime(v[1], "%Y-%m-%dT%H:%M") >= datetime.strptime(v[2], "%Y-%m-%dT%H:%M"): raise ValueError("fin antes que inicio")
        except (ValueError, KeyError, TypeError) as e: return self.da(400, {"error": str(e)})
        with L:
            if db.execute("SELECT 1 FROM r WHERE sala=? AND inicio<? AND fin>?", (v[0], v[2], v[1])).fetchone(): return self.da(409, {"error": "ocupada"})
            i = db.execute("INSERT INTO r (sala,inicio,fin,nombre) VALUES (?,?,?,?)", v).lastrowid; db.commit()
        self.da(201, {"id": i, **dict(zip(C, v))})
    def do_DELETE(self):
        p = self.path.split("/")
        with L: n = db.execute("DELETE FROM r WHERE id=?", p[2:3]).rowcount if len(p) == 3 and p[1] == "reservas" and p[2].isdigit() else 0; db.commit()
        self.da(204 if n else 404)
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
'''}))
def servicio_reservas(d):
    if not lee(d, "servicio.py"):
        return False
    if os.path.exists(os.path.join(d, "reservas.db")):
        os.remove(os.path.join(d, "reservas.db"))
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); puerto = s.getsockname()[1]
    def pide(m, r, x=None):
        q = urllib.request.Request(f"http://127.0.0.1:{puerto}{r}", method=m, data=x if isinstance(x, bytes) or x is None else json.dumps(x).encode())
        try:
            with urllib.request.urlopen(q, timeout=10) as z:
                b = z.read(); return z.status, json.loads(b) if b else None
        except urllib.error.HTTPError as e:
            return e.code, None
    def abre():
        p = subprocess.Popen([PY, "servicio.py", str(puerto)], cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                pide("GET", "/reservas"); return p
            except OSError:
                time.sleep(0.1)
        return p
    v = lambda sala, a, b: {"sala": sala, "inicio": f"2026-05-01T{a}", "fin": f"2026-05-01T{b}", "nombre": "Ana"}
    p, r = abre(), []
    try:
        c, x = pide("POST", "/reservas", v("A", "10:00", "11:00")); r.append(c == 201 and x["sala"] == "A" and x["id"] is not None)
        r.append([pide("POST", "/reservas", v(*y))[0] for y in (("A", "10:30", "10:45"), ("A", "09:00", "12:00"), ("A", "11:00", "12:00"), ("A", "09:00", "10:00"), ("B", "10:00", "11:00"))] == [409, 409, 201, 201, 201])
        malos = [b"{no", b"[]", {**v("A", "15:00", "16:00"), "nombre": " "}, {**v("A", "15:00", "16:00"), "sala": 3}, v("A", "16:00", "15:00"), v("A", "16:00", "16:00"), {**v("A", "15:00", "16:00"), "inicio": "2026-02-30T10:00"}, {"sala": "A"}]
        r.append([pide("POST", "/reservas", y)[0] for y in malos] == [400] * len(malos))
        r.append([z["inicio"][-5:] for z in pide("GET", "/reservas?sala=A")[1]] == ["09:00", "10:00", "11:00"] and len(pide("GET", "/reservas")[1]) == 4)
        c = pide("POST", "/reservas", v("D", "10:00", "11:00:00"))[0]   # con segundos: o no se acepta, o cuenta igual que sin ellos
        r.append(c == 400 or c == 201 and pide("POST", "/reservas", v("D", "11:00", "12:00"))[0] == 201)
        for x2 in pide("GET", "/reservas?sala=D")[1]: pide("DELETE", f"/reservas/{x2['id']}")
        cs = []; hs = [threading.Thread(target=lambda: cs.append(pide("POST", "/reservas", v("C", "10:00", "11:00"))[0])) for _ in range(20)]
        [h.start() for h in hs]; [h.join() for h in hs]; r.append(sorted(cs) == [201] + [409] * 19)
        r.append([pide("DELETE", f"/reservas/{x['id']}")[0], pide("DELETE", f"/reservas/{x['id']}")[0], pide("GET", "/otra")[0], pide("DELETE", "/reservas/abc")[0]] == [204, 404, 404, 404])
        p.kill(); p.wait(); p = abre(); r.append(len(pide("GET", "/reservas")[1]) == 4)
    finally:
        p.kill(); p.wait()
    print("   ", r)
    return all(r)


# --- JavaScript: un intérprete chico ---

@construye("""Crea calcula.js para Node, sin dependencias y sin eval ni Function. Exporta calcula(texto, variables = {}) y devuelve un número:
- + - * / % y ^ (potencia), paréntesis, decimales y signo negativo delante de cualquier parte (-2, 3*-2, -(1+2)).
- Precedencia normal; ^ se agrupa por la derecha (2^3^2 es 512) y va antes que el signo (-2^2 es -4), pero 2^-1 es 0.5.
- Variables con letras, números y _ que no empiezan con número. Funciones min y max con uno o más argumentos, abs y raiz con uno.
- Cualquier error lanza Error con un mensaje que incluye la posición donde está, contando desde 1, como "posición 3": símbolo inesperado, paréntesis sin cerrar (la posición siguiente al final), variable o función que no existe. Dividir entre cero lanza "división entre cero".
- toString, constructor o __proto__ no son variables que existan.""", {"package.json": '{"name": "calcula", "version": "1.0.0"}\n'}, lambda d: pon(d, {"calcula.js": """const F = {min: [1, Infinity, Math.min], max: [1, Infinity, Math.max], abs: [1, 1, Math.abs], raiz: [1, 1, Math.sqrt]};
const tiene = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
function calcula(s, v = {}) {
  let i = 0; const mal = (q, p = i) => { throw new Error(`${q} en la posición ${p + 1}`); }, sig = () => { while (/\\s/.test(s[i] || "")) i++; return s[i]; };
  const sum = () => { let a = mul(); for (let c; c = sig(), c === "+" || c === "-";) { i++; const b = mul(); a = c === "+" ? a + b : a - b; } return a; };
  const mul = () => { let a = neg(); for (let c; c = sig(), c === "*" || c === "/" || c === "%";) { i++; const b = neg(); if (c !== "*" && b === 0) throw new Error("división entre cero"); a = c === "*" ? a * b : c === "/" ? a / b : a % b; } return a; };
  const neg = () => sig() === "-" ? (i++, -neg()) : pot();
  const pot = () => { const a = uno(); return sig() === "^" ? (i++, a ** neg()) : a; };
  const uno = () => { const c = sig(), p = i; let m;
    if (c === "(") { i++; const a = sum(); if (sig() !== ")") mal("falta )"); i++; return a; }
    if (m = /^(\\d+\\.?\\d*|\\.\\d+)/.exec(s.slice(i))) { i += m[0].length; return +m[0]; }
    if (m = /^[A-Za-z_]\\w*/.exec(s.slice(i))) { i += m[0].length; const n = m[0];
      if (sig() === "(") { if (!tiene(F, n)) mal("función que no existe", p); i++; const xs = [sum()]; while (sig() === ",") { i++; xs.push(sum()); } if (sig() !== ")") mal("falta )"); if (xs.length > F[n][1]) mal("sobran argumentos", p); i++; return F[n][2](...xs); }
      if (!tiene(v, n)) mal("variable que no existe", p); return v[n]; }
    mal("símbolo inesperado"); };
  const r = sum(); if (sig() !== undefined) mal("símbolo inesperado"); return r;
}
module.exports = {calcula};
"""}), "node")
def interprete_js(d):
    t = lee(d, "calcula.js")
    if not t or re.search(r"\beval\s*\(|new Function|\brequire\(['\"](node:)?vm", t):
        return False
    pon(d, {".prueba.cjs": """(async () => { let m; try { m = require("./calcula.js"); } catch { m = await import("./calcula.js"); } const f = m.calcula || m.default?.calcula || m.default || m, mal = [];   // también vale module.exports = calcula
const bien = [["1+2*3",7],["(1+2)*3",9],["2^3^2",512],["-2^2",-4],["2^-1",0.5],["3*-2",-6],["-(1+2)",-3],["10-4-3",3],["7%4",3],[" 1.5 + .5 ",2],["x*y_1",6],["min(4,2,8)+max(1)",3],["abs(-3)+raiz(16)",7],["--2",2],["2*3^2",18],["8/4/2",1],["max(1,min(5,3))*2",6],["min(1+2,5)",3],["raiz(9+16)",5],["abs(x-7)^2",25],["2^(1+2)",8]];
for (const [s, r] of bien) { let x; try { x = f(s, {x: 2, y_1: 3}); } catch (e) { x = String(e); } if (Math.abs(x - r) > 1e-9 || typeof x !== "number") mal.push([s, x]); }
for (const [s, p] of [["1+","3"],["2*(3+4","7"],["1 $ 2","3"],["1+zz","3"],["nada(1)","1"],["1 2","3"],["toString","1"],["constructor(1)","1"],["__proto__","1"],["","1"],[")","1"],["(1 2)","4"],["1+(2 $)","6"],["min(1 2)","7"]]) { let x = "sin error"; try { f(s); } catch (e) { x = e instanceof Error ? e.message : "?"; } if (!new RegExp("posición " + p + "(?!\\\\d)", "i").test(x)) mal.push([s, x]); }
for (const s of ["1/0", "1/(2-2)"]) { let x = "sin error"; try { f(s); } catch (e) { x = e.message; } if (!/división entre cero/i.test(x)) mal.push([s, x]); }
console.log(mal.length ? JSON.stringify(mal) : "TODO BIEN"); })();"""})
    x = manda(d, "node", ".prueba.cjs"); os.remove(os.path.join(d, ".prueba.cjs")); print("   ", (x.stdout + x.stderr)[-600:])
    return x.stdout.strip() == "TODO BIEN"


# --- Go: varios errores de concurrencia ---

GO = """package main

import (
	"fmt"
	"os"
	"strconv"
	"sync"
)

type Resultado struct {
	N, Suma int
}

func divisores(n int) (int, error) {
	if n < 1 {
		return 0, fmt.Errorf("número inválido: %d", n)
	}
	s := 0
	for i := 1; i <= n; i++ {
		if n%i == 0 {
			s += i
		}
	}
	return s, nil
}

// Procesa calcula todos con varios trabajadores y devuelve los resultados en el orden de entrada.
// Si alguno falla, devuelve el error del primero en ese orden, y ningún trabajador queda colgado.
func Procesa(ns []int, trabajadores int) ([]Resultado, error) {
	var rs []Resultado
	tareas := make(chan int)
	errores := make(chan error)
	var wg sync.WaitGroup
	for w := 0; w < trabajadores; w++ {
		go func() {
			wg.Add(1)
			defer wg.Done()
			for n := range tareas {
				s, err := divisores(n)
				if err != nil {
					errores <- err
					return
				}
				rs = append(rs, Resultado{n, s})
			}
		}()
	}
	for _, n := range ns {
		tareas <- n
	}
	close(tareas)
	wg.Wait()
	select {
	case err := <-errores:
		return nil, err
	default:
	}
	return rs, nil
}

func main() {
	var ns []int
	for _, a := range os.Args[1:] {
		n, _ := strconv.Atoi(a)
		ns = append(ns, n)
	}
	rs, err := Procesa(ns, 4)
	if err != nil {
		fmt.Println("error:", err)
		os.Exit(1)
	}
	for _, r := range rs {
		fmt.Println(r.N, r.Suma)
	}
}
"""


def _go(d):
    a, b = GO.index("\tvar rs []Resultado"), GO.index("func main()")
    pon(d, {"main.go": GO[:a] + """	rs, es := make([]Resultado, len(ns)), make([]error, len(ns))
	tareas := make(chan int)
	var wg sync.WaitGroup
	for w := 0; w < max(1, trabajadores); w++ {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for i := range tareas {
				s, err := divisores(ns[i])
				rs[i], es[i] = Resultado{ns[i], s}, err
			}
		}()
	}
	for i := range ns {
		tareas <- i
	}
	close(tareas)
	wg.Wait()
	for _, err := range es {
		if err != nil {
			return nil, err
		}
	}
	return rs, nil
}

""" + GO[b:]})


@construye("La función Procesa de main.go a veces se queda colgada, a veces pierde resultados y los da en desorden. Corrígela para que cumpla lo que dice su comentario, con cualquier número de trabajadores (también 0) y sin dejar de trabajar en paralelo. No cambies su firma.",
           {"go.mod": "module divisores\n\ngo 1.21\n", "main.go": GO}, _go, "go")
def concurrencia_go(d):
    if "go func" not in lee(d, "main.go"):
        return False
    pon(d, {"zz_prueba_test.go": """package main
import ("runtime"; "testing"; "time")
func TestZZ(t *testing.T) {
	ns := make([]int, 3000)
	for i := range ns { ns[i] = 1 + (i*37)%900 }
	antes := runtime.NumGoroutine()
	for _, w := range []int{0, 1, 4, 64} {
		rs, err := Procesa(ns, w)
		if err != nil || len(rs) != len(ns) { t.Fatal(w, len(rs), err) }
		for i, r := range rs { s, _ := divisores(ns[i]); if r.N != ns[i] || r.Suma != s { t.Fatal("orden", w, i) } }
		if _, err := Procesa([]int{5, -7, 3, 0, -1, 2}, w); err == nil || err.Error() != "número inválido: -7" { t.Fatal(w, err) }
	}
	if rs, err := Procesa(nil, 3); err != nil || len(rs) != 0 { t.Fatal("vacío") }
	time.Sleep(50 * time.Millisecond)
	if runtime.NumGoroutine() > antes+1 { t.Fatal("quedaron colgados") }
}
"""})
    try:
        x = manda(d, "go", "test", *(["-race"] if shutil.which("gcc") else []), "-run", "TestZZ", "-timeout", "60s", "./...", t=180)
        print("   ", (x.stdout + x.stderr)[:300])
        return x.returncode == 0
    finally:
        os.remove(os.path.join(d, "zz_prueba_test.go"))


# --- C: memoria ---

LISTA_C = """#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { char *clave; int cuenta; } Par;

static Par *pares;
static int usados, caben;

static void agrega(const char *p) {
    for (int i = 0; i <= usados; i++)
        if (pares && !strcmp(pares[i].clave, p)) { pares[i].cuenta++; return; }
    if (usados == caben) {
        caben = caben ? caben * 2 : 4;
        pares = realloc(pares, caben);
    }
    pares[usados].clave = malloc(strlen(p));
    strcpy(pares[usados].clave, p);
    pares[usados++].cuenta = 1;
}

static int compara(const void *a, const void *b) {
    return ((Par *)a)->cuenta - ((Par *)b)->cuenta;
}

/* Lee texto de la entrada y escribe cada palabra con su cuenta: primero las más repetidas; si empatan, por orden de strcmp.
   Una palabra es todo lo que hay entre espacios, tabuladores o saltos de línea, de cualquier largo. */
int main(void) {
    char palabra[32];
    while (scanf("%s", palabra) == 1) agrega(palabra);
    qsort(pares, usados, sizeof *pares, compara);
    for (int i = 0; i < usados; i++) printf("%s %d\\n", pares[i].clave, pares[i].cuenta);
    return 0;
}
"""


def _c(d):
    pon(d, {"palabras.c": LISTA_C.replace("i <= usados", "i < usados").replace("if (pares && !strcmp", "if (!strcmp").replace("realloc(pares, caben)", "realloc(pares, caben * sizeof *pares)").replace("malloc(strlen(p))", "malloc(strlen(p) + 1)")
            .replace("    return ((Par *)a)->cuenta - ((Par *)b)->cuenta;", "    const Par *x = a, *y = b;\n    return x->cuenta != y->cuenta ? (x->cuenta < y->cuenta ? 1 : -1) : strcmp(x->clave, y->clave);")
            .replace("    char palabra[32];\n    while (scanf(\"%s\", palabra) == 1) agrega(palabra);\n    qsort", """    size_t n = 0, cabe = 64;
    char *b = malloc(cabe);
    for (int c; (c = getchar()) != EOF || n;) {
        if (c == EOF || c == ' ' || c == '\\n' || c == '\\t' || c == '\\r') {
            if (n) { b[n] = 0; agrega(b); n = 0; }
            continue;
        }
        if (n + 1 >= cabe) b = realloc(b, cabe *= 2);
        b[n++] = c;
    }
    free(b);
    if (usados) qsort""").replace("    return 0;\n", "    for (int i = 0; i < usados; i++) free(pares[i].clave);\n    free(pares);\n    return 0;\n")})


@construye("palabras.c se cae con algunos textos y con otros da un orden equivocado. Corrígelo para que cumpla lo que dice su comentario con cualquier entrada, sin leer ni escribir fuera de la memoria que pide y liberándola toda al terminar.", {"palabras.c": LISTA_C}, _c, "gcc")
def memoria_c(d):
    with tempfile.TemporaryDirectory() as t:
        x = manda(d, "gcc", "-g", "-fsanitize=address,undefined", "-fno-sanitize=nonnull-attribute", "-fno-sanitize-recover=all", "-o", t + "/p", "palabras.c")
        if x.returncode:
            print("   ", x.stderr[:300]); return False
        al = random.Random(7); ps = [al.choice("abcdefgh") * al.randint(1, 3) + str(al.randint(0, 40)) for _ in range(3000)]
        for e in ("", " \n\t ", "uno dos uno", " ".join("x" * n for n in range(1, 300)), "x" * 1024, "x" * 100000 + " y " + "x" * 100000, "b a\tc\nb a", " ".join(ps), "ñandú día ñandú"):
            c = {}
            for p in e.split():
                c[p] = c.get(p, 0) + 1
            y = manda(d, t + "/p", entra=e)
            if y.returncode or y.stdout != "".join(f"{p} {n}\n" for p, n in sorted(c.items(), key=lambda z: (-z[1], z[0].encode()))):
                print("   ", repr(e[:30]), y.returncode, y.stderr[:300]); return False
    return True


# --- migrar una base sin perder nada ---

ESQUEMA1 = "CREATE TABLE clientes (id INTEGER PRIMARY KEY, nombre TEXT, telefonos TEXT, alta TEXT);\nCREATE TABLE ventas (id INTEGER PRIMARY KEY, cliente INTEGER, total REAL);\n"
DATOS1 = [(1, "Ana", "555-1, 555-2", "05/03/2025"), (2, "Beto", "", "28/02/2024"), (3, "Eva", "555-9,555-9 , ", "1/1/2025"), (4, "Ivo", None, None), (7, "Zoe", "555-7", "31/12/2023")]
VENTAS1 = [(1, 1, 10.1), (2, 1, 20.25), (3, 3, 0.3), (4, 7, 1999.99)]


def _base(ruta, malos=()):
    if os.path.exists(ruta):
        os.remove(ruta)
    c = sqlite3.connect(ruta); c.executescript(ESQUEMA1)
    c.executemany("INSERT INTO clientes VALUES (?,?,?,?)", [*DATOS1, *malos]); c.executemany("INSERT INTO ventas VALUES (?,?,?)", VENTAS1); c.commit(); c.close()


@construye("""Escribe migra.py, que se corre con python3 migra.py BASE y pasa una base SQLite como la de esquema.sql a la forma nueva, sin perder datos:
- clientes queda con id, nombre y alta. alta pasa de día/mes/año a AAAA-MM-DD; si estaba vacía, queda en NULL.
- telefonos es una tabla nueva: id, cliente, numero. Un renglón por teléfono de la lista separada por comas, sin espacios, sin vacíos y sin repetir el mismo en un cliente.
- ventas cambia total por centavos, un entero exacto (0.30 son 30).
- PRAGMA user_version queda en 2. Correrlo otra vez no cambia nada y termina con código 0.
- Si algún dato no se puede convertir, por ejemplo una fecha que no existe, imprime qué cliente es, termina con código 1 y deja la base exactamente como estaba.""", {"esquema.sql": ESQUEMA1}, lambda d: pon(d, {"migra.py": '''import sqlite3, sys
from datetime import datetime
c = sqlite3.connect(sys.argv[1], isolation_level=None)
if c.execute("PRAGMA user_version").fetchone()[0] >= 2: sys.exit(0)
c.execute("BEGIN IMMEDIATE")
try:
    cs = c.execute("SELECT id,nombre,telefonos,alta FROM clientes").fetchall(); vs = c.execute("SELECT id,cliente,total FROM ventas").fetchall()
    for s in ("DROP TABLE clientes", "DROP TABLE ventas", "CREATE TABLE clientes (id INTEGER PRIMARY KEY, nombre TEXT, alta TEXT)", "CREATE TABLE telefonos (id INTEGER PRIMARY KEY, cliente INTEGER, numero TEXT, UNIQUE(cliente, numero))", "CREATE TABLE ventas (id INTEGER PRIMARY KEY, cliente INTEGER, centavos INTEGER)"): c.execute(s)
    for i, n, t, a in cs:
        try: f = datetime.strptime(a.strip(), "%d/%m/%Y").strftime("%Y-%m-%d") if a and a.strip() else None
        except ValueError: raise SystemExit(f"cliente {i} ({n}): fecha {a!r}")
        c.execute("INSERT INTO clientes VALUES (?,?,?)", (i, n, f))
        for x in dict.fromkeys(y.strip() for y in (t or "").split(",") if y.strip()): c.execute("INSERT INTO telefonos (cliente,numero) VALUES (?,?)", (i, x))
    c.executemany("INSERT INTO ventas VALUES (?,?,?)", [(i, k, None if t is None else round(t * 100)) for i, k, t in vs])
    c.execute("PRAGMA user_version=2"); c.execute("COMMIT")
except BaseException as e:
    c.execute("ROLLBACK"); print(e); sys.exit(1)
'''}))
def migra_base(d):
    with tempfile.TemporaryDirectory() as t:
        b = t + "/tienda.db"; _base(b)
        m = lambda: corre(d, "migra.py", b)
        vuelca = lambda: (lambda c: (list(c.iterdump()), c.execute("PRAGMA user_version").fetchone()[0], c.close())[:2])(sqlite3.connect(b))
        if m().returncode:
            return False
        c = sqlite3.connect(b); q = lambda s: c.execute(s).fetchall()
        try:
            ok = [q("SELECT id,nombre,alta FROM clientes ORDER BY id") == [(1, "Ana", "2025-03-05"), (2, "Beto", "2024-02-28"), (3, "Eva", "2025-01-01"), (4, "Ivo", None), (7, "Zoe", "2023-12-31")],
                  q("SELECT cliente,numero FROM telefonos ORDER BY cliente,numero") == [(1, "555-1"), (1, "555-2"), (3, "555-9"), (7, "555-7")], q("SELECT id,cliente,centavos,typeof(centavos) FROM ventas ORDER BY id") == [(1, 1, 1010, "integer"), (2, 1, 2025, "integer"), (3, 3, 30, "integer"), (4, 7, 199999, "integer")],
                  [x[1] for x in q("PRAGMA table_info(clientes)")] == ["id", "nombre", "alta"], {x[1] for x in q("PRAGMA table_info(ventas)")} == {"id", "cliente", "centavos"}]
        except sqlite3.Error as e:
            ok = [str(e) == ""]
        c.close(); antes = vuelca(); ok += [antes[1] == 2, m().returncode == 0, vuelca() == antes]
        _base(b, [(9, "Quique", "555-3", "30/02/2025")]); antes = vuelca(); x = m()
        ok += [x.returncode == 1, "Quique" in x.stdout + x.stderr or "9" in x.stdout, vuelca() == antes]
        print("   ", ok)
        return all(ok)


# --- rápido y con el mismo resultado ---

LENTO = '''"""Cruza movimientos con reglas. No cambies lo que devuelve: otros programas dependen de eso."""


def cruza(movimientos, reglas):
    """Para cada movimiento, la primera regla (en el orden dado) de su misma cuenta cuyo rango [desde, hasta] lo incluye."""
    r = []
    for m in movimientos:
        hallada = None
        for x in reglas:
            if x["cuenta"] == m["cuenta"] and x["desde"] <= m["dia"] <= x["hasta"]:
                hallada = x["nombre"]
                break
        r.append((m["id"], hallada))
    return r


def repetidos(movimientos):
    """Los id de los movimientos con la misma cuenta y monto que otro anterior a no más de 3 días, en el orden dado."""
    r = []
    for i in range(len(movimientos)):
        for j in range(i):
            a, b = movimientos[j], movimientos[i]
            if a["cuenta"] == b["cuenta"] and a["monto"] == b["monto"] and abs(a["dia"] - b["dia"]) <= 3:
                r.append(b["id"])
                break
    return r
'''


@construye("cruza.py tarda minutos con los datos de todo el año: 60,000 movimientos y 20,000 reglas, casi todos de unas pocas cuentas, con días del 1 al 365. Haz que cada función termine en menos de 3 segundos con esos datos, solo con la biblioteca estándar y devolviendo exactamente lo mismo, también con listas en desorden.", {"cruza.py": LENTO}, lambda d: pon(d, {"cruza.py": '''"""Cruza movimientos con reglas. No cambies lo que devuelve: otros programas dependen de eso."""
from collections import defaultdict


def cruza(movimientos, reglas):
    """Para cada movimiento, la primera regla (en el orden dado) de su misma cuenta cuyo rango [desde, hasta] lo incluye."""
    dias, por = defaultdict(set), defaultdict(list)
    for m in movimientos: dias[m["cuenta"]].add(m["dia"])
    for x in reglas: por[x["cuenta"]].append(x)
    gana = {}
    for c, ds in dias.items():
        faltan = set(ds)
        for x in por[c]:
            if not faltan: break
            for d in [d for d in faltan if x["desde"] <= d <= x["hasta"]]:
                gana[c, d] = x["nombre"]; faltan.discard(d)
    return [(m["id"], gana.get((m["cuenta"], m["dia"]))) for m in movimientos]


def repetidos(movimientos):
    """Los id de los movimientos con la misma cuenta y monto que otro anterior a no más de 3 días, en el orden dado."""
    r, vistos = [], defaultdict(set)
    for m in movimientos:
        v = vistos[m["cuenta"], m["monto"]]
        if any(abs(d - m["dia"]) <= 3 for d in (v if len(v) < 400 else range(m["dia"] - 3, m["dia"] + 4)) if d in v): r.append(m["id"])
        v.add(m["dia"])
    return r
'''}))
def rapido_igual(d):
    pon(d, {".prueba.py": "import json,random,sys,time\n" + LENTO.replace("def cruza", "def cruza0").replace("def repetidos", "def repetidos0") + '''
sys.path.insert(0, ".")
import cruza as c
def datos(n, k, cu, s):
    a = random.Random(s); f = lambda: a.randint(1, 365)
    return [{"id": i, "cuenta": a.randint(1, cu), "dia": f(), "monto": a.randint(1, 40 if n < 999 else 5000)} for i in range(n)], [{"nombre": f"r{i}", "cuenta": a.randint(1, cu), "desde": x, "hasta": x + a.randint(-2, 9)} for i in range(k) for x in [f()]]
for s in range(60):
    m, r = datos(80, 60, 3, s)
    assert c.cruza(m, r) == cruza0(m, r) and c.repetidos(m) == repetidos0(m), s
assert c.cruza([], []) == [] and c.repetidos([]) == []
m, r = datos(60000, 20000, 4, 1)
for g in (lambda: c.cruza(m, r), lambda: c.repetidos(m)):
    t = time.time(); g(); assert time.time() - t < 3, "lento"
print("BIEN")
'''})
    try:
        x = subprocess.run([PY, ".prueba.py"], cwd=d, capture_output=True, text=True, timeout=40, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        print("   ", x.stdout.strip(), x.stderr[-200:]); return x.stdout.strip() == "BIEN"
    except subprocess.TimeoutExpired:
        return False
    finally:
        os.remove(os.path.join(d, ".prueba.py"))


# --- seguridad en un proyecto que ya funciona ---

@construye("album.py guarda y sirve fotos de varias personas. Alguien que controla los nombres de archivo, el usuario o el título puede leer o cambiar lo que no es suyo, o ejecutar cosas en la computadora. Cierra todas esas entradas sin cambiar lo que ya funciona: las pruebas de prueba_album.py deben seguir pasando. Lo que no se permita lanza ValueError.", {
    "album.py": '''import os
import sqlite3
import subprocess


class Album:
    def __init__(self, carpeta):
        self.carpeta = carpeta
        os.makedirs(carpeta, exist_ok=True)
        self.db = sqlite3.connect(os.path.join(carpeta, "album.db"))
        self.db.execute("CREATE TABLE IF NOT EXISTS fotos (usuario TEXT, nombre TEXT, titulo TEXT)")

    def ruta(self, usuario, nombre):
        return os.path.join(self.carpeta, usuario, nombre)

    def guarda(self, usuario, nombre, titulo, datos):
        r = self.ruta(usuario, nombre)
        os.makedirs(os.path.dirname(r), exist_ok=True)
        with open(r, "wb") as f:
            f.write(datos)
        self.db.execute(f"INSERT INTO fotos VALUES ('{usuario}', '{nombre}', '{titulo}')")
        self.db.commit()

    def lee(self, usuario, nombre):
        with open(self.ruta(usuario, nombre), "rb") as f:
            return f.read()

    def busca(self, usuario, texto):
        q = f"SELECT nombre, titulo FROM fotos WHERE usuario = '{usuario}' AND titulo LIKE '%{texto}%' ORDER BY nombre"
        return self.db.execute(q).fetchall()

    def tamano(self, usuario, nombre):
        return int(subprocess.check_output(f"wc -c < {self.ruta(usuario, nombre)}", shell=True))

    def pagina(self, usuario):
        return "<ul>" + "".join(f'<li title="{t}">{n}</li>' for n, t in self.busca(usuario, "")) + "</ul>"
''',
    "prueba_album.py": '''import tempfile
import unittest

from album import Album


class Prueba(unittest.TestCase):
    def test_todo(self):
        a = Album(tempfile.mkdtemp())
        a.guarda("ana", "mar.jpg", "En el mar", b"12345")
        a.guarda("ana", "viaje/sol y luna.jpg", "Sol", b"123")
        self.assertEqual(a.lee("ana", "viaje/sol y luna.jpg"), b"123")
        self.assertEqual(a.busca("ana", "mar"), [("mar.jpg", "En el mar")])
        self.assertEqual(a.tamano("ana", "mar.jpg"), 5)
        self.assertEqual(a.pagina("ana"), '<ul><li title="En el mar">mar.jpg</li><li title="Sol">viaje/sol y luna.jpg</li></ul>')


unittest.main()
'''}, lambda d: (cambia(d, "album.py", "import os\n", "import html\nimport os\n"), cambia(d, "album.py", "import subprocess\n", ""), cambia(d, "album.py", "        return os.path.join(self.carpeta, usuario, nombre)", '''        base = os.path.realpath(self.carpeta)
        if not usuario or usuario in (".", "..") or "/" in usuario or "\\\\" in usuario or "\\0" in usuario + nombre:
            raise ValueError("usuario o nombre no permitido")
        suya = os.path.join(base, usuario)
        r = os.path.realpath(os.path.join(suya, nombre))
        if os.path.realpath(suya) != suya or not r.startswith(suya + os.sep) or usuario == "album.db":
            raise ValueError("nombre no permitido")
        return r'''),
    cambia(d, "album.py", '''f"INSERT INTO fotos VALUES ('{usuario}', '{nombre}', '{titulo}')")''', '"INSERT INTO fotos VALUES (?, ?, ?)", (usuario, nombre, titulo))'),
    cambia(d, "album.py", '''        q = f"SELECT nombre, titulo FROM fotos WHERE usuario = '{usuario}' AND titulo LIKE '%{texto}%' ORDER BY nombre"
        return self.db.execute(q).fetchall()''', '''        q = "SELECT nombre, titulo FROM fotos WHERE usuario = ? AND titulo LIKE '%' || ? || '%' ORDER BY nombre"
        return self.db.execute(q, (usuario, texto)).fetchall()'''),
    cambia(d, "album.py", 'int(subprocess.check_output(f"wc -c < {self.ruta(usuario, nombre)}", shell=True))', "os.path.getsize(self.ruta(usuario, nombre))"),
    cambia(d, "album.py", '''f'<li title="{t}">{n}</li>\'''', '''f'<li title="{html.escape(t)}">{html.escape(n)}</li>\'''')))
def cierra_entradas(d):
    if corre(d, "prueba_album.py").returncode:
        return False
    pon(d, {".prueba.py": r'''
import os, sys, tempfile
sys.path.insert(0, ".")
from album import Album
t = tempfile.mkdtemp(); open(t + "/secreto.txt", "w").write("s"); a = Album(t + "/album"); mal = []
a.guarda("ana", "a.jpg", "Ana", b"1"); a.guarda("ana", "viaje/sol.jpg", "Sol", b"1"); a.guarda("beto", "b.jpg", "Beto", b"22")
def no(q, f):
    try: f(); mal.append(q)
    except ValueError: pass
    except Exception as e: mal.append(q + " " + repr(e))
for u, n in (("ana", "../../secreto.txt"), ("ana", "../beto/b.jpg"), ("..", "secreto.txt"), ("ana", t + "/secreto.txt"), ("ana/../beto", "b.jpg"), ("ana/viaje", "sol.jpg"), (".", "ana/a.jpg"), (".", "album.db")):
    no(f"lee {u} {n}", lambda: a.lee(u, n)); no(f"tamano {u} {n}", lambda: a.tamano(u, n)); no(f"guarda {u} {n}", lambda: a.guarda(u, n, "x", b"x"))
os.symlink(t + "/secreto.txt", t + "/album/ana/liga"); no("liga", lambda: a.lee("ana", "liga"))
if a.busca("ana", "' OR 1=1 --") or len(a.busca("x' OR '1'='1", "")): mal.append("sql")
a.guarda("ana", "o'brien; touch hackeado.jpg", "D'Artagnan\"><script>x</script>", b"333")
if a.tamano("ana", "o'brien; touch hackeado.jpg") != 3 or os.path.exists("hackeado.jpg"): mal.append("comando")
if len(a.busca("ana", "D'Art")) != 1 or "<script>" in a.pagina("ana") or '"><' in a.pagina("ana"): mal.append("html")
a.guarda("ana", "$(touch h2).jpg", "x", b"1"); a.tamano("ana", "$(touch h2).jpg")
if os.path.exists("h2"): mal.append("comando 2")
if a.lee("beto", "b.jpg") != b"22": mal.append("cambió lo de beto")
print(mal or "BIEN")
'''})
    x = corre(d, ".prueba.py"); os.remove(os.path.join(d, ".prueba.py")); print("   ", x.stdout.strip()[:500], x.stderr[-200:])
    return x.stdout.strip() == "BIEN"


if __name__ == "__main__":
    comprueba([t for t in TAREAS if t[4] == "construir"])
