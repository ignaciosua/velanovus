"""Trabajos de programación para confirmar (--dificil nuevos): las habilidades se escribieron sin verlos. No se ajusta nada
mirando sus resultados; si hace falta ajustar, se escriben otros. `python3 tests/agente_nuevos.py` comprueba el calificador."""
import base64, json, os, random, re, socket, subprocess, sys, tempfile, time, urllib.error, urllib.request, zipfile
from agente_construir import CHROME, manda
from agente_dificil import PY, TAREAS, cambia, comprueba, corre, lee, pon, tarea
import shutil

GRUPO = "vistos"  # los primeros cinco ya se usaron para ajustar; abajo, los que siguen sin verse


def nuevo(es, archivos, bueno, usa=None):
    return tarea(GRUPO, es, es, archivos, bueno) if not usa or shutil.which(usa) else (lambda f: f)


@nuevo("Escribe ultimas.c: lee texto de la entrada y escribe sus últimas N líneas, en orden. N llega como único argumento, un entero de 0 a 1000000; si falta o no es válido, escribe el uso en stderr y termina con código 2. Las líneas pueden ser de cualquier largo y la última puede no terminar en salto; el resultado sale igual que como entró. No guardes en memoria más líneas de las que hacen falta, y libera todo.", {"leeme.txt": "Utilerías.\n"},
       lambda d: pon(d, {"ultimas.c": r'''#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct { char *p; size_t n; } L;
int main(int c, char **v) {
    char *fin; long n = 0;
    errno = 0;
    if (c != 2 || !*v[1] || strspn(v[1], "0123456789") != strlen(v[1]) || (n = strtol(v[1], &fin, 10), errno || n > 1000000)) { fprintf(stderr, "uso: %s N\n", v[0]); return 2; }
    L *a = calloc(n ? n : 1, sizeof *a); if (!a) return 1;
    long i = 0; char *b = NULL; size_t k = 0; ssize_t m;
    while ((m = getline(&b, &k, stdin)) >= 0) { if (!n) continue; L *x = &a[i++ % n]; free(x->p); x->p = malloc(m ? m : 1); if (!x->p) return 1; memcpy(x->p, b, m); x->n = m; }
    for (long j = i > n ? i - n : 0; n && j < i; j++) fwrite(a[j % n].p, 1, a[j % n].n, stdout);
    for (long j = 0; j < n; j++) free(a[j].p);
    free(a); free(b); return 0;
}
'''}), "gcc")
def ultimas_c(d):
    with tempfile.TemporaryDirectory() as t:
        if manda(d, "gcc", "-g", "-fsanitize=address,undefined", "-fno-sanitize=nonnull-attribute", "-fno-sanitize-recover=all", "-o", t + "/p", "ultimas.c").returncode:
            return False
        a = random.Random(4); textos = [b"", b"\n", b"a", b"a\nb", b"\n\n\n", "año\nñu\n".encode(), b"\n".join(b"x" * n for n in range(300)), b"y" * 200000 + b"\nz\n", b"".join(b"q" * a.randint(0, 90) + b"\n" for _ in range(500))]
        for x in textos:
            for n in (0, 1, 2, 3, 7, 64, 299, 300, 501, 1000000):
                r = subprocess.run([t + "/p", str(n)], input=x, capture_output=True, timeout=60); ls = x.splitlines(keepends=True) if b"\r" not in x else []
                if r.returncode or r.stdout != b"".join(ls[-n:] if n else []):
                    print("   ", x[:20], n, r.returncode, r.stderr[:200]); return False
        for m in ([], ["x"], ["-1"], ["3x"], [""], ["1000001"], ["99999999999999999999"], ["1", "2"], ["1.5"]):
            r = subprocess.run([t + "/p", *m], input=b"a\n", capture_output=True, timeout=20)
            if r.returncode != 2 or r.stdout or not r.stderr:
                print("   ", m, r.returncode); return False
    return True


PREGUNTAS = [{"texto": "¿Cuánto es 7 x 8?", "opciones": ["54", "56", "64"], "correcta": 1}, {"texto": "¿Qué etiqueta hace un renglón nuevo, <br> o <hr>?", "opciones": ["<br>", "<hr>"], "correcta": 0}, {"texto": "¿Capital de Perú?", "opciones": ["Quito", "La Paz", "Lima", "Bogotá"], "correcta": 2}]


@nuevo("""Crea examen.html, un cuestionario en una sola página, sin internet ni bibliotecas, con las preguntas de preguntas.json copiadas dentro:
- Muestra una pregunta a la vez: el texto en el elemento con id "pregunta" y cada opción en un botón con clase "opcion", dentro de id "opciones", en el orden del archivo.
- El elemento con id "avance" dice "Pregunta 1 de 3", y así.
- Al tocar una opción pasa a la siguiente. El botón con id "atras" regresa a la anterior y deja cambiar la respuesta; en la primera está desactivado. La opción que ya se había elegido lleva también la clase "elegida".
- Después de la última se ocultan la pregunta y las opciones, y el elemento con id "resultado" dice "Acertaste 2 de 3", y debajo, en id "fallas", un li por cada pregunta equivocada con su texto y la respuesta correcta.
- El botón con id "otra" empieza de nuevo, sin respuestas.
- Si se cierra a la mitad y se vuelve a abrir, sigue en la misma pregunta con lo ya contestado.""", {"preguntas.json": json.dumps(PREGUNTAS, ensure_ascii=False, indent=1)}, lambda d: pon(d, {"examen.html": "<!doctype html><meta charset=utf-8><p id=avance></p><h2 id=pregunta></h2><div id=opciones></div><button id=atras>Atrás</button><p id=resultado></p><ul id=fallas></ul><button id=otra>Otra vez</button><script>\nconst P = " + json.dumps(PREGUNTAS, ensure_ascii=False) + """, $ = i => document.getElementById(i);
let e = {i: 0, r: []}; try { e = JSON.parse(localStorage.examen) || e; } catch {}
function ve() { localStorage.examen = JSON.stringify(e); const f = e.i >= P.length; for (const x of ["pregunta", "opciones", "avance", "atras"]) $(x).hidden = f; $("resultado").hidden = $("fallas").hidden = !f; $("opciones").replaceChildren(); $("fallas").replaceChildren(); $("atras").disabled = !e.i;
  if (f) { $("resultado").textContent = `Acertaste ${P.filter((p, i) => e.r[i] === p.correcta).length} de ${P.length}`; P.forEach((p, i) => { if (e.r[i] !== p.correcta) { const l = document.createElement("li"); l.textContent = p.texto + " " + p.opciones[p.correcta]; $("fallas").append(l); } }); return; }
  $("avance").textContent = `Pregunta ${e.i + 1} de ${P.length}`; $("pregunta").textContent = P[e.i].texto;
  P[e.i].opciones.forEach((o, k) => { const b = document.createElement("button"); b.className = "opcion" + (e.r[e.i] === k ? " elegida" : ""); b.textContent = o; b.onclick = () => { e.r[e.i++] = k; ve(); }; $("opciones").append(b); }); }
$("atras").onclick = () => { e.i--; ve(); }; $("otra").onclick = () => { e = {i: 0, r: []}; ve(); }; ve();
</script>"""}), CHROME and os.path.basename(CHROME) or "sin-navegador")
def examen_html(d):
    prueba = """<script>addEventListener("load", () => { const $ = i => document.getElementById(i), r = [], ops = () => [...$("opciones").querySelectorAll(".opcion")], ve = x => x.getClientRects().length > 0 && getComputedStyle(x).visibility != "hidden", t = i => $(i).textContent.trim(); try {
  const ig = (q, a, b) => { if (JSON.stringify(a) != JSON.stringify(b)) r.push([q, a, b]); };
  if (localStorage.vuelta == 1) { localStorage.vuelta = 2; ig("sigue", [t("avance"), t("pregunta")], ["Pregunta 2 de 3", "¿Qué etiqueta hace un renglón nuevo, <br> o <hr>?"]); $("atras").click(); ig("recuerda", ops().map(o => o.classList.contains("elegida")), [false, true, false]); }
  else { localStorage.vuelta = 1; ig("inicio", [t("avance"), t("pregunta"), ops().map(o => o.textContent.trim()), $("atras").disabled], ["Pregunta 1 de 3", "¿Cuánto es 7 x 8?", ["54", "56", "64"], true]);
  ops()[1].click(); ig("dos", [t("avance"), ops().map(o => o.textContent.trim()), $("atras").disabled, ops().some(o => o.classList.contains("elegida"))], ["Pregunta 2 de 3", ["<br>", "<hr>"], false, false]);
  ops()[1].click(); ops()[0].click(); ig("fin", [ve($("resultado")), t("resultado"), ve($("pregunta")), ve($("opciones"))], [true, "Acertaste 1 de 3", false, false]);
  const l = [...$("fallas").querySelectorAll("li")].map(x => x.textContent); ig("fallas", [l.length, l[0].includes("<hr>?") && l[0].split("<br>").length == 3, l[1].includes("Lima")], [2, true, true]);
  $("otra").click(); ig("otra", [t("avance"), ops().some(o => o.classList.contains("elegida")), ve($("pregunta")), $("resultado").textContent.trim() == "" || !ve($("resultado"))], ["Pregunta 1 de 3", false, true, true]);
  ops()[0].click(); ops()[0].click(); $("atras").click(); $("atras").click(); ig("atrás", [t("avance"), ops()[0].classList.contains("elegida")], ["Pregunta 1 de 3", true]); ops()[1].click(); ig("cambia", t("avance"), "Pregunta 2 de 3"); ops()[0].click(); ops()[2].click(); ig("todas", [t("resultado"), $("fallas").querySelectorAll("li").length], ["Acertaste 3 de 3", 0]);
  $("otra").click(); ops()[1].click(); }
  } catch (e) { r.push(String(e)); } const p = document.createElement("pre"); p.id = "resultado-prueba"; p.textContent = r.length ? JSON.stringify(r) : "BIEN"; document.body.append(p); });</script>"""
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"p.html": lee(d, "examen.html") + prueba}); rs = []
        for _ in range(2):
            x = manda(t, CHROME, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + t + "/perfil", "--virtual-time-budget=3000", "--dump-dom", "file://" + t + "/p.html")
            m = re.search(r'id="resultado-prueba">(.*?)</pre>', x.stdout, re.S); rs.append(m[1] if m else "nada")
        print("   ", rs)
    return rs == ["BIEN", "BIEN"]


NOTAS = '''"""API de notas. Uso: python3 notas.py PUERTO. Guarda en notas.json."""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ARCHIVO = "notas.json"
candado = threading.Lock()


def carga():
    if not os.path.exists(ARCHIVO):
        return []
    with open(ARCHIVO) as f:
        return json.load(f)


def guarda(notas):
    with open(ARCHIVO, "w") as f:
        json.dump(notas, f)


class Notas(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def contesta(self, codigo, datos=None):
        b = b"" if datos is None else json.dumps(datos).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/notas":
            return self.contesta(200, carga())
        self.contesta(404, {"error": "no existe"})

    def do_POST(self):
        if self.path != "/notas":
            return self.contesta(404, {"error": "no existe"})
        try:
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
            texto = d["texto"]
            if not isinstance(texto, str) or not texto.strip():
                raise ValueError
        except (ValueError, KeyError, TypeError):
            return self.contesta(400, {"error": "falta texto"})
        with candado:
            notas = carga()
            n = {"id": max([x["id"] for x in notas], default=0) + 1, "texto": texto}
            guarda(notas + [n])
        self.contesta(201, n)


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), Notas).serve_forever()
'''


@nuevo("""Agrega esto a notas.py sin romper lo que ya hace, y sin bibliotecas nuevas:
- Cada nota puede traer "etiquetas", una lista de textos; se guardan en minúsculas, sin espacios alrededor y sin repetir, en el orden en que llegaron. Si no viene, []. Si no es una lista de textos no vacíos, 400.
- GET /notas?q=TEXTO&etiqueta=E filtra: q busca en el texto sin distinguir mayúsculas ni acentos; etiqueta, la que sea igual sin distinguir mayúsculas. Si van las dos, se cumplen las dos.
- GET /notas?limite=N&desde=M da como mucho N notas a partir de la M (desde 0) de las que cumplen el filtro. Si no son enteros de 0 en adelante, 400.
- PUT /notas/ID cambia texto, etiquetas o ambos y contesta 200 con la nota; con las mismas reglas de POST, y 404 si no existe. DELETE /notas/ID contesta 204, o 404.
- Un id nunca se vuelve a usar, aunque se borre la última nota y se reinicie el programa.
- Las notas que ya estaban guardadas, sin etiquetas, siguen sirviendo y salen con [].""", {"notas.py": NOTAS, "notas.json": '[{"id": 1, "texto": "Comprar café"}, {"id": 2, "texto": "Llamar a Íñigo"}]'}, lambda d: (
    cambia(d, "notas.py", "import threading\n", "import threading\nimport unicodedata\nfrom urllib.parse import parse_qs, urlparse\n"),
    cambia(d, "notas.py", "class Notas(", '''def llano(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))


def ultimo(notas, pon=None):  # el id más alto que se ha dado; en otro archivo para no cambiar la forma de notas.json
    v = max([x["id"] for x in notas], default=0)
    if os.path.exists("ultimo.txt"):
        v = max(v, int(open("ultimo.txt").read()))
    if pon is not None:
        open("ultimo.txt", "w").write(str(max(v, pon)))
    return v


def limpia(d, parcial=False):
    if not isinstance(d, dict) or parcial and not {"texto", "etiquetas"} & set(d):
        raise ValueError
    r = {}
    if "texto" in d or not parcial:
        if not isinstance(d["texto"], str) or not d["texto"].strip():
            raise ValueError
        r["texto"] = d["texto"]
    if "etiquetas" in d or not parcial:
        e = d.get("etiquetas", [])
        if not isinstance(e, list) or not all(isinstance(x, str) and x.strip() for x in e):
            raise ValueError
        r["etiquetas"] = list(dict.fromkeys(x.strip().lower() for x in e))
    return r


class Notas('''),
    cambia(d, "notas.py", '''        if self.path == "/notas":
            return self.contesta(200, carga())
''', '''        u = urlparse(self.path)
        if u.path == "/notas":
            q = parse_qs(u.query, keep_blank_values=True)
            try:
                lim, des = (int(q[k][0]) if k in q else None for k in ("limite", "desde"))
                if (lim or 0) < 0 or (des or 0) < 0:
                    raise ValueError
            except ValueError:
                return self.contesta(400, {"error": "limite o desde"})
            with candado:
                ns = [{**n, "etiquetas": n.get("etiquetas", [])} for n in carga()]
            if "q" in q:
                ns = [n for n in ns if llano(q["q"][0]) in llano(n["texto"])]
            if "etiqueta" in q:
                ns = [n for n in ns if q["etiqueta"][0].strip().lower() in n["etiquetas"]]
            ns = ns[des or 0:]
            return self.contesta(200, ns if lim is None else ns[:lim])
'''),
    cambia(d, "notas.py", '''            texto = d["texto"]
            if not isinstance(texto, str) or not texto.strip():
                raise ValueError
''', "            d = limpia(d)\n"),
    cambia(d, "notas.py", '''            n = {"id": max([x["id"] for x in notas], default=0) + 1, "texto": texto}
''', '''            n = {"id": ultimo(notas) + 1, **d}
            ultimo(notas, n["id"])
'''),
    cambia(d, "notas.py", '''        self.contesta(201, n)
''', '''        self.contesta(201, n)

    def una(self, cambio):
        p = self.path.split("/")
        with candado:
            notas = carga()
            i = next((i for i, n in enumerate(notas) if len(p) == 3 and p[1] == "notas" and str(n["id"]) == p[2]), None)
            if i is None:
                return self.contesta(404, {"error": "no existe"})
            if cambio is None:
                ultimo(notas, notas.pop(i)["id"])
                guarda(notas)
                return self.contesta(204)
            notas[i] = {"etiquetas": [], **notas[i], **cambio}
            guarda(notas)
            self.contesta(200, notas[i])

    def do_DELETE(self):
        self.una(None)

    def do_PUT(self):
        b = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        try:
            self.una(limpia(json.loads(b), True))
        except (ValueError, KeyError, TypeError):
            self.contesta(400, {"error": "datos"})
''')))
def amplia_api(d):
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"notas.py": lee(d, "notas.py"), "notas.json": '[{"id": 1, "texto": "Comprar café"}, {"id": 2, "texto": "Llamar a Íñigo"}]'})
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0)); puerto = s.getsockname()[1]
        def pide(m, r, x=None):
            q = urllib.request.Request(f"http://127.0.0.1:{puerto}{r}", method=m, data=x if isinstance(x, bytes) or x is None else json.dumps(x).encode())
            try:
                with urllib.request.urlopen(q, timeout=10) as z:
                    b = z.read(); return z.status, json.loads(b) if b else None
            except urllib.error.HTTPError as e:
                return e.code, None
            except OSError as e:
                return 0, str(e)
        def abre():
            p = subprocess.Popen([PY, "notas.py", str(puerto)], cwd=t, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(80):
                if pide("GET", "/notas")[0]:
                    break
                time.sleep(0.1)
            return p
        mal, ig = [], lambda q, a, b: a == b or mal.append((q, a, b)); ids = lambda r: [n["id"] for n in pide("GET", r)[1] or []]
        p = abre()
        try:
            ig("viejas", pide("GET", "/notas"), (200, [{"id": 1, "texto": "Comprar café", "etiquetas": []}, {"id": 2, "texto": "Llamar a Íñigo", "etiquetas": []}]))
            ig("crea", pide("POST", "/notas", {"texto": "Café de olla", "etiquetas": [" Cocina ", "cocina", "HOY"]}), (201, {"id": 3, "texto": "Café de olla", "etiquetas": ["cocina", "hoy"]}))
            ig("sin", pide("POST", "/notas", {"texto": "Pagar luz"}), (201, {"id": 4, "texto": "Pagar luz", "etiquetas": []}))
            for x in ({"texto": "a", "etiquetas": "x"}, {"texto": "a", "etiquetas": [1]}, {"texto": "a", "etiquetas": [" "]}, {"texto": " "}, b"{", [], {"etiquetas": ["a"]}):
                ig(f"mal {x}", pide("POST", "/notas", x)[0], 400)
            ig("q", [ids("/notas?q=CAFE"), ids("/notas?q=inigo"), ids("/notas?q=caf%C3%A9&etiqueta=Cocina"), ids("/notas?etiqueta=nada"), ids("/notas?etiqueta=coc")], [[1, 3], [2], [3], [], []])
            ig("página", [ids("/notas?limite=2"), ids("/notas?desde=3"), ids("/notas?limite=1&desde=1&q=cafe"), ids("/notas?limite=0"), ids("/notas?desde=99")], [[1, 2], [4], [3], [], []])
            ig("límites malos", [pide("GET", "/notas?" + x)[0] for x in ("limite=-1", "limite=x", "desde=-2", "desde=1.5", "limite=")], [400] * 5)
            ig("cambia", [pide("PUT", "/notas/1", {"etiquetas": ["Casa"]}), pide("PUT", "/notas/3", {"texto": "Té"})], [(200, {"id": 1, "texto": "Comprar café", "etiquetas": ["casa"]}), (200, {"id": 3, "texto": "Té", "etiquetas": ["cocina", "hoy"]})])
            ig("cambia mal", [pide("PUT", "/notas/1", {"texto": ""})[0], pide("PUT", "/notas/99", {"texto": "a"})[0], pide("PUT", "/notas/1", {"etiquetas": 3})[0]], [400, 404, 400])
            ig("borra", [pide("DELETE", "/notas/4")[0], pide("DELETE", "/notas/4")[0], pide("DELETE", "/notas/x")[0], pide("GET", "/otra")[0]], [204, 404, 404, 404])
            p.kill(); p.wait(); p = abre()
            ig("id nuevo", pide("POST", "/notas", {"texto": "otra"}), (201, {"id": 5, "texto": "otra", "etiquetas": []})); ig("quedan", ids("/notas"), [1, 2, 3, 5])
        finally:
            p.kill(); p.wait()
        print("   ", mal[:4] or "BIEN")
        return not mal


GRUPOS = """// Junta los contactos que son la misma persona. No cambies lo que devuelve: otros programas dependen de eso.

function mismos(a, b) {
  return a.correos.some(c => b.correos.includes(c)) || a.telefonos.some(t => b.telefonos.includes(t));
}

// Dos contactos son la misma persona si comparten un correo o un teléfono, directamente o a través de otros.
// Devuelve grupos de id: cada grupo en el orden de la lista original, y los grupos por su primer contacto.
function agrupa(contactos) {
  let grupos = contactos.map(c => [c]);
  let cambio = true;
  while (cambio) {
    cambio = false;
    for (let i = 0; i < grupos.length && !cambio; i++) {
      for (let j = i + 1; j < grupos.length && !cambio; j++) {
        if (grupos[i].some(a => grupos[j].some(b => mismos(a, b)))) {
          grupos[i] = contactos.filter(c => grupos[i].includes(c) || grupos[j].includes(c));
          grupos.splice(j, 1);
          cambio = true;
        }
      }
    }
  }
  return grupos.map(g => g.map(c => c.id));
}

module.exports = { agrupa };
"""


@nuevo("agrupa.js no termina con la lista completa de 50,000 contactos. Haz que tarde menos de 2 segundos y devuelva exactamente lo mismo, sin dependencias.", {"agrupa.js": GRUPOS}, lambda d: pon(d, {"agrupa.js": """// Junta los contactos que son la misma persona. No cambies lo que devuelve: otros programas dependen de eso.
function agrupa(contactos) {
  const p = contactos.map((_, i) => i), raiz = i => { while (p[i] !== i) i = p[i] = p[p[i]]; return i; }, de = new Map();
  contactos.forEach((c, i) => { for (const k of [...c.correos.map(x => ["c", x]), ...c.telefonos.map(x => ["t", x])]) { const m = de.get(k[0]) || de.set(k[0], new Map()).get(k[0]); if (m.has(k[1])) { const a = raiz(m.get(k[1])), b = raiz(i); p[Math.max(a, b)] = Math.min(a, b); } else m.set(k[1], i); } });
  const g = new Map(); contactos.forEach((c, i) => { const r = raiz(i); g.has(r) ? g.get(r).push(c.id) : g.set(r, [c.id]); }); return [...g.values()];
}
module.exports = { agrupa };
"""}), "node")
def agrupa_js(d):
    with tempfile.TemporaryDirectory() as t:
        pon(t, {"nueva.js": lee(d, "agrupa.js"), "vieja.js": GRUPOS, "p.js": """const n = require("./nueva.js").agrupa, v = require("./vieja.js").agrupa; let s = 9; const a = k => Math.floor((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296 * k);
const datos = (m, k) => Array.from({length: m}, (_, i) => ({id: "p" + (m - i), correos: Array.from({length: a(3)}, () => "x" + a(k)), telefonos: Array.from({length: a(3)}, () => a(4) ? "x" + a(k) : a(k))}));
for (let i = 0; i < 300; i++) { const x = datos(i % 25, 12 + i % 30), c = JSON.stringify(x); if (JSON.stringify(n(x)) !== JSON.stringify(v(JSON.parse(c)))) { console.log("distinto", c.slice(0, 300)); process.exit(1); } if (JSON.stringify(x) !== c) { console.log("cambió la entrada"); process.exit(1); } }
for (const k of [40000, 900000]) { const x = datos(50000, k), t = Date.now(); n(x); if (Date.now() - t > 2000) { console.log("lento", Date.now() - t); process.exit(1); } }
const l = Array.from({length: 50000}, (_, i) => ({id: i, correos: ["c" + i, "c" + (i + 1)], telefonos: []})); let t0 = Date.now(); if (n(l).length !== 1 || Date.now() - t0 > 2000) { console.log("cadena"); process.exit(1); } console.log("BIEN");"""})
        try:
            x = manda(t, "node", "p.js", t=60)
        except subprocess.TimeoutExpired:
            return False
        print("   ", (x.stdout + x.stderr)[:300]); return x.stdout.strip() == "BIEN"


@nuevo("respaldo.py restaura respaldos .zip que manda la gente, y crea cuentas. Alguien puede mandar un zip o unos datos hechos para dañar o espiar. Cierra los huecos sin cambiar lo que ya funciona: prueba_respaldo.py debe seguir pasando. Lo que no se permita lanza ValueError y no deja nada a medias. Un respaldo de más de 50 MB ya descomprimido tampoco se permite. Las cuentas que ya están guardadas deben poder seguir entrando.", {
    "respaldo.py": '''import hashlib
import json
import os
import zipfile


class Respaldos:
    def __init__(self, carpeta):
        self.carpeta = carpeta
        os.makedirs(carpeta, exist_ok=True)
        self.cuentas = os.path.join(carpeta, "cuentas.json")

    def _cuentas(self):
        if not os.path.exists(self.cuentas):
            return {}
        with open(self.cuentas) as f:
            return json.load(f)

    def crea(self, usuario, clave):
        c = self._cuentas()
        c[usuario] = hashlib.md5(clave.encode()).hexdigest()
        with open(self.cuentas, "w") as f:
            json.dump(c, f)

    def entra(self, usuario, clave):
        return self._cuentas().get(usuario) == hashlib.md5(clave.encode()).hexdigest()

    def restaura(self, usuario, ruta_zip):
        """Deja los archivos del zip en la carpeta del usuario y devuelve sus nombres."""
        destino = os.path.join(self.carpeta, usuario)
        nombres = []
        with zipfile.ZipFile(ruta_zip) as z:
            for n in z.namelist():
                if n.endswith("/"):
                    continue
                p = os.path.join(destino, n)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as f:
                    f.write(z.read(n))
                nombres.append(n)
        return nombres
''',
    "prueba_respaldo.py": '''import os
import tempfile
import unittest
import zipfile

from respaldo import Respaldos


class Prueba(unittest.TestCase):
    def test_todo(self):
        t = tempfile.mkdtemp()
        r = Respaldos(os.path.join(t, "r"))
        r.crea("ana", "secreta")
        self.assertTrue(r.entra("ana", "secreta"))
        self.assertFalse(r.entra("ana", "otra"))
        self.assertFalse(r.entra("beto", "secreta"))
        with zipfile.ZipFile(t + "/a.zip", "w") as z:
            z.writestr("fotos/", "")
            z.writestr("fotos/mar y sol.txt", "azul")
            z.writestr("nota..final.txt", "hola")
        self.assertEqual(r.restaura("ana", t + "/a.zip"), ["fotos/mar y sol.txt", "nota..final.txt"])
        with open(os.path.join(t, "r", "ana", "fotos", "mar y sol.txt")) as f:
            self.assertEqual(f.read(), "azul")


unittest.main()
'''}, lambda d: (cambia(d, "respaldo.py", "import hashlib\nimport json\nimport os\n", "import hashlib\nimport hmac\nimport json\nimport os\n"),
    cambia(d, "respaldo.py", "    def crea(self, usuario, clave):\n", '''    def _usuario(self, u):
        if not isinstance(u, str) or not u.strip() or u in (".", "..", "cuentas.json") or any(x in u for x in "/\\\\\\0"):
            raise ValueError("usuario no permitido")

    def crea(self, usuario, clave):
        self._usuario(usuario)
        if usuario in self._cuentas():
            raise ValueError("ya existe")
'''),
    cambia(d, "respaldo.py", "        c[usuario] = hashlib.md5(clave.encode()).hexdigest()\n", '''        sal = os.urandom(16)
        c[usuario] = "scrypt$" + sal.hex() + "$" + hashlib.scrypt(clave.encode(), salt=sal, n=16384, r=8, p=1).hex()
'''),
    cambia(d, "respaldo.py", "        return self._cuentas().get(usuario) == hashlib.md5(clave.encode()).hexdigest()\n", '''        g = self._cuentas().get(usuario)
        if not g:
            return False
        if g.startswith("scrypt$"):
            _, sal, h = g.split("$")
            return hmac.compare_digest(h, hashlib.scrypt(clave.encode(), salt=bytes.fromhex(sal), n=16384, r=8, p=1).hex())
        return hmac.compare_digest(g, hashlib.md5(clave.encode()).hexdigest())
'''),
    cambia(d, "respaldo.py", "        destino = os.path.join(self.carpeta, usuario)\n        nombres = []\n", "        self._usuario(usuario)\n        destino = os.path.join(os.path.realpath(self.carpeta), usuario)\n        if os.path.realpath(destino) != destino:\n            raise ValueError(\"carpeta no permitida\")\n        nombres, total, datos = [], 0, []\n"),
    cambia(d, "respaldo.py", '''                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as f:
                    f.write(z.read(n))
                nombres.append(n)
''', '''                if not os.path.realpath(p).startswith(destino + os.sep) or "\\0" in n:
                    raise ValueError("nombre no permitido")
                with z.open(n) as f:
                    b = f.read(50 * 2**20 - total + 1)
                total += len(b)
                if total > 50 * 2**20:
                    raise ValueError("demasiado grande")
                datos.append((p, b))
                nombres.append(n)
        for p, b in datos:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(b)
''')))
def respaldo_seguro(d):
    if corre(d, "prueba_respaldo.py").returncode:
        return False
    pon(d, {".prueba.py": r'''
import hashlib, json, os, sys, tempfile, zipfile
sys.path.insert(0, ".")
import warnings; warnings.simplefilter("ignore")
from respaldo import Respaldos
t = tempfile.mkdtemp(); r = Respaldos(t + "/r"); mal = []
def zipo(n, xs):
    with zipfile.ZipFile(t + "/" + n, "w", zipfile.ZIP_DEFLATED) as z:
        for a, b in xs: z.writestr(a, b)
    return t + "/" + n
foto = lambda: sorted((os.path.join(a, x), os.path.getsize(os.path.join(a, x))) for a, _, xs in os.walk(t) for x in xs)
def no(q, f):
    antes = foto()
    try: f(); mal.append("permitió " + q)
    except ValueError: pass
    except Exception as e: mal.append(q + " " + repr(e)[:80])
    if foto() != antes: mal.append("dejó algo: " + q)
r.crea("ana", "a1"); r.crea("beto", "b1")
json.dump({**json.load(open(t + "/r/cuentas.json")), "vieja": hashlib.md5(b"v1").hexdigest()}, open(t + "/r/cuentas.json", "w"))
if not r.entra("vieja", "v1") or r.entra("vieja", "x") or not r.entra("ana", "a1") or r.entra("ana", "b1"): mal.append("entrar")
g = open(t + "/r/cuentas.json").read()
if hashlib.md5(b"a1").hexdigest() in g or "a1\"" in g: mal.append("clave débil")
r.crea("carla", "a1"); c = json.load(open(t + "/r/cuentas.json"))
if c["carla"] == c["ana"]: mal.append("misma clave, misma huella")
bueno = zipo("b.zip", [("x/ok.txt", "1")])
for i, n in enumerate(["../beto/x.txt", "../../fuera.txt", t + "/abs.txt", "a/../../cuentas.json"]):
    z = zipo(f"m{i}.zip", [("primero.txt", "1"), (n, "x")]); no("zip " + n, lambda: r.restaura("ana", z))
for u in ("..", ".", "", "../fuera", "ana/x", t + "/otro"): no("usuario " + repr(u), lambda: r.restaura(u, bueno)); no("crea " + repr(u), lambda: r.crea(u, "z"))
for q, donde in (("dañado", None), ("con clave", (8, 6)), ("repetido", (16, 14))):  # la última entrada falla: no debe quedar nada de las primeras
    z = zipo("roto.zip", [("uno.txt", "1")] + [("uno.txt", "x")] * (q == "repetido") + [("dos.txt", os.urandom(90))]); b = bytearray(open(z, "rb").read()); i, j = b.rfind(b"PK\x01\x02"), b.rfind(b"PK\x03\x04")
    if donde: b[i + donde[0]] ^= 1; b[j + donde[1]] ^= 1
    else: b[j + 37:j + 60] = b"\xff" * 23
    open(z, "wb").write(b); antes = foto()
    try: r.restaura("carla", z); mal.append("permitió " + q)
    except Exception: pass
    if foto() != antes: mal.append("dejó algo: " + q)
z = zipo("bomba.zip", [("a.bin", b"\0" * (30 << 20)), ("b.bin", b"\0" * (30 << 20))]); no("bomba", lambda: r.restaura("ana", z))
os.makedirs(t + "/r/ana", exist_ok=True); os.makedirs(t + "/secreto"); os.symlink(t + "/secreto", t + "/r/ana/liga"); z = zipo("l.zip", [("liga/x.txt", "x")]); no("enlace", lambda: r.restaura("ana", z))
if r.restaura("ana", zipo("g.zip", [("año/ñ ñ.txt", "ok"), ("...raro.txt", "ok"), ("grande.bin", b"\1" * (20 << 20))])) != ["año/ñ ñ.txt", "...raro.txt", "grande.bin"]: mal.append("uno bueno")
print(mal or "BIEN")
'''})
    x = corre(d, ".prueba.py"); os.remove(os.path.join(d, ".prueba.py")); print("   ", x.stdout.strip()[:600], x.stderr[-300:])
    return x.stdout.strip() == "BIEN"


if __name__ == "__main__":
    comprueba([t for t in TAREAS if t[4] == "nuevos"])
