"""The installation assistant, with a simulated computer: no network, nothing is installed."""
import io, os, sys, tempfile
from contextlib import redirect_stderr, redirect_stdout

T = tempfile.TemporaryDirectory(); os.environ.update(XDG_DATA_HOME=T.name + "/da tos", XDG_CONFIG_HOME=T.name + "/cfg", LANG="es_MX.UTF-8")
for v in ("LC_ALL", "LC_MESSAGES", "VELANOVUS_MODELS", "VELANOVUS_BIN", "VELANOVUS_CONFIG"): os.environ.pop(v, None)
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "expertos"))
import asistente as A, modelos as M

hechos, bajados, cfg, falla = [], set(), {}, set()
def baja(a):
    if a[0] == "remove": bajados.difference_update(a[1:]); hechos.append(" ".join(a)); return 0
    for n in a[1:]:
        hechos.append("get " + n)
        if n in falla: return 1
        bajados.add(n)
    return 0
def corre(*c):
    n = os.path.basename(c[0])
    if n == "models": return baja(c[1:])
    hechos.append(" ".join((n, *c[1:])))
    if n == "setup":
        for k, v in zip(c, c[1:]):
            if k in ("--model", "--mmproj", "--listen"): cfg[{"--model": "model_path"}.get(k, k[2:])] = v
        cfg.update({k: v for f, k, v in (("--no-mmproj", "mmproj", ""), ("--internet", "internet", "true"), ("--private", "web_api", "")) if f in c})
        if "--web" in c: cfg["web_api"] = "web"
    if n == "setup-3d": bajados.update(("idol", "dinov3"))
    return 0
M.main = baja; M.instalado = lambda n: n in bajados; A.corre = corre; A.config = lambda: dict(cfg); A.prepara_go = lambda: False
A.vram = lambda: 16; A.ram = lambda: 32; A.libre = lambda d: disco[0]; A.ocupado = lambda p: p in (8090, 8298); A.shutil.which = lambda p: None if p in sin else "/usr/bin/" + p
disco, sin = [500], set()
def prueba(*a, teclas=None):
    hechos.clear(); e = io.StringIO()
    class Tty(io.StringIO):
        def isatty(self): return teclas is not None
    sys.stdin = Tty("".join(x + "\n" for x in teclas or []))
    with redirect_stdout(e), redirect_stderr(e):
        try: r = A.main(list(a))
        except A.Error as x: r = 1; print(x)
    return r, e.getvalue()
def limpia(): bajados.clear(); cfg.clear(); falla.clear(); sin.clear(); disco[0] = 500

assert [A.recomienda(*x) for x in ((16, 32), (8, 16), (0, 16), (0, 4), (12, 8))] == ["27b", "9b", "4b", "2b", "9b"]
for o, x in A.OPCIONES.items(): assert all(m in M.LISTA for m in x[2]) and (x[5] is None or x[5] in A.PERMISOS), o
assert set(A.DETALLE) >= set(A.OPCIONES) and all(len(o[i]) <= 38 for o in A.OPCIONES.values() for i in (0, 1)) and all(len(t) <= 240 for d in A.DETALLE.values() for t in d)   # short names, and each one explained
# Sizes: what several options share counts once, and the marked rows add up to the total.
mb = {"imagenes", "monitos", "voz", "wikipedia_es"}; r, base, total, pico = A.cuenta("4b", mb, True)
assert abs(base + sum(r[o] for o in mb) - total) < 1e-9 and r["monitos"] < .5 and A.nota("monitos", set(), "4b", mb).startswith("0.") and 2 < r["wikipedia_es"] < 3 and pico - total == 5.9
assert abs(total - 1 - sum(A.pesa(m) for m in A.modelos_de("4b", mb)) + 1.3) < 1e-9
bajados.update(("e5", "imagen")); assert A.cuenta("4b", mb, True)[2] < total - 3.5; limpia()
assert not any(A.AVANZADO & set(v) for v in A.ATAJOS.values())
todos = {m for o in A.OPCIONES for m in A.de(o, "4b")}; assert {n for n, m in M.LISTA.items() if "tipo" not in m} <= todos, "a model is in no option"

assert prueba()[0] == 2 and not hechos                                        # no terminal and no --yes
r, t = prueba("--yes", "--preset", "recomendado"); assert r == 2 and "--accept futo" in t and not hechos
r, t = prueba("--yes", "--preset", "recomendado", "--accept", "futo", "--dry-run"); assert r == 0 and "chat_27b" in t and not hechos
disco[0] = 5; r, t = prueba("--yes"); assert r == 1 and "no alcanza el disco" in t and not hechos; limpia()
sin.update(("ffmpeg", "zypper", "pacman", "dnf")); r, t = prueba("--yes", "--with", "voz", "--accept", "futo"); assert r == 1 and "sudo apt install ffmpeg" in t and not hechos; limpia()
sin.update(("ffmpeg", "zypper", "pacman")); r, t = prueba("--yes", "--with", "voz", "--accept", "futo"); assert r == 1 and "sudo dnf install ffmpeg" in t; limpia()   # Fedora

r, t = prueba("--yes", "--preset", "recomendado", "--accept", "futo"); assert r == 0, t
s = next(h for h in hechos if h.startswith("setup ")); assert "chat_27b" in s and "--mmproj" in s and "--image-engine" in s and "--listen 127.0.0.1:8190" in s and "--reconfigure" not in s, s
assert hechos.index("get chat_27b") < hechos.index(s) < hechos.index("get ocr") and hechos[-1].startswith("smoke") and "8190" in t
r, t = prueba("--yes"); assert r == 0 and not any(h.startswith("get") for h in hechos) and any("--reconfigure" in h for h in hechos)   # again: nothing to download
r, t = prueba("--yes", "--with", "3d", "--accept", "dinov3"); assert r == 0 and "setup-3d --accept-license" in hechos and not any(h.startswith("get") for h in hechos), hechos
r, t = prueba("--yes", "--chat", "4b"); assert "get chat_4b" in hechos and "get vision_4b" in hechos                                    # each model has its own vision file
r, t = prueba("--remove", "fotos"); x = next(h for h in hechos if h.startswith("remove")); assert r == 0 and " ocr" in x and "filtro_imagen" not in x, hechos; limpia()

falla.add("ocr"); r, t = prueba("--yes", "--with", "fotos"); assert r == 1 and "ocr" in t and any(h.startswith("start") for h in hechos)   # an extra fails: the chat works anyway
falla.clear(); r, t = prueba("--yes", "--with", "fotos"); assert r == 0 and [h for h in hechos if h.startswith("get")] == ["get ocr"]; limpia()
falla.add("chat_27b"); assert prueba("--yes")[0] == 1 and not any(h.startswith("setup") for h in hechos); limpia()

n = str(list(A.OPCIONES).index("musica") + 1)
r, t = prueba(teclas=["", "", "4b", "e", n, "", "n", "s"]); assert r == 0 and "get chat_4b" in hechos and "get musica" not in hechos and any("--lang es" in h for h in hechos if h.startswith("setup ")), t       # says no to the license
limpia(); r, t = prueba(teclas=["en", "", "4b", "e", "", "s"]); assert r == 0 and any("--lang en" in h for h in hechos if h.startswith("setup ")), (t, hechos)   # chosen language is saved to local.json
limpia(); r, t = prueba(teclas=["en", "", "", "e", "", "n"]); assert r == 1 and "Nothing was changed" in t and not hechos, t
limpia(); r, t = prueba(teclas=["", ""]); assert r == 1 and not hechos, t                                                                  # input closed halfway

# A missing package: the assistant offers to run the package manager through sudo (sudo asks the password itself).
corridos = []
def instala_paquete(cmd, **k): corridos.append(cmd); sin.difference_update(cmd); return A.subprocess.CompletedProcess(cmd, 0)
antes_run = A.subprocess.run; A.subprocess.run = instala_paquete
sin.update(("ffmpeg", "zypper", "pacman", "dnf")); r, t = prueba("--with", "voz", "--accept", "futo", teclas=["", "", "", "s", "n"])
assert corridos == [["sudo", "apt", "install", "ffmpeg"]] and "no la ve ni la guarda" in t and "Nothing was changed" not in t and r == 1, (corridos, t); limpia(); corridos.clear()
sin.update(("ffmpeg", "zypper", "pacman", "dnf")); r, t = prueba("--with", "voz", "--accept", "futo", teclas=["", "", "", "n"]); assert not corridos and "sudo apt install ffmpeg" in t; limpia()
A.subprocess.run = antes_run
# PentAGI: Docker without root through setup-docker, unless the system already has one; removing it takes that Docker away.
sin.add("docker"); r, t = prueba("--yes", "--with", "pentagi", "--accept", "pentagi"); assert r == 0 and "setup-docker" in hechos and hechos.index("setup-docker") < hechos.index("setup-pentagi"), hechos; limpia()
r, t = prueba("--yes", "--with", "pentagi", "--accept", "pentagi"); assert r == 0 and "setup-docker" not in hechos and "setup-pentagi" in hechos, hechos; limpia()

# Removing the abliteration engines: what they shared goes with the last one; the models made (out) stay.
ab = f"{A.DATOS}/ablitera"
for p in ("heretic/bin/heretic", "obliteratus/bin/obliteratus", "obliteratus-src/x", "llama.cpp/x", "wheels/x", "out/m.gguf"):
    os.makedirs(os.path.dirname(f"{ab}/{p}"), exist_ok=True); open(f"{ab}/{p}", "w").close()
cfg["listen"] = "x"; r, t = prueba("--remove", "abliteracion"); assert r == 0 and sorted(os.listdir(ab)) == ["llama.cpp", "obliteratus", "obliteratus-src", "out", "wheels"], os.listdir(ab)
r, t = prueba("--remove", "obliteratus"); assert r == 0 and os.listdir(ab) == ["out"] and "ablitera/out" in t, (os.listdir(ab), t); limpia()

# Velanovus Web: never by default; only if chosen, or offered when this computer cannot run it. A fake velanovus.com gives the key.
import http.server, json, threading
class Web(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        r = {"/v1/sesion": {"cliente": "u1.f"}, "/v1/llave": {"llave": "vn-" + self.headers.get("X-Cliente", "")}}.get(self.path)
        self.send_response(200 if r else 404); self.end_headers(); self.wfile.write(json.dumps(r or {}).encode())
    def log_message(self, *a): pass
w = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web); threading.Thread(target=w.serve_forever, daemon=True).start()
A.WEB = f"http://127.0.0.1:{w.server_port}"; llave = T.name + "/cfg/velanovus/web-key"
limpia(); r, t = prueba("--yes"); assert r == 0 and not cfg.get("web_api"), t                                                          # private by default
limpia(); A.ram = lambda: 2; r, t = prueba("--yes"); assert r == 1 and "--web" in t and not hechos, t                                 # too small: says how, does nothing
r, t = prueba("--yes", "--web"); s = next(h for h in hechos if h.startswith("setup ")); assert r == 0 and f"--web {llave}" in s and "--no-experts" in s and not any(h.startswith("get") for h in hechos), (t, hechos)
assert open(llave).read() == "vn-u1.f\n" and oct(os.stat(llave).st_mode)[-3:] == "600" and "velanovus.com" in t
limpia(); r, t = prueba(teclas=["", "", "s"]); assert r == 0 and cfg.get("web_api") == "web" and "salen de esta computadora" in t, t    # small computer: web is offered first
A.ram = lambda: 32; r, t = prueba("--yes", "--private"); s = next(h for h in hechos if h.startswith("setup ")); assert r == 0 and "--private" in s and "chat_27b" in s, s   # back to private
limpia(); falla.add("chat_27b"); r, t = prueba(teclas=["", "", "", "e", "", "s", "s"]); assert r == 0 and cfg.get("web_api") == "web", t   # private fails: offers web
limpia(); falla.add("chat_27b"); r, t = prueba(teclas=["", "", "", "e", "", "s", "n"]); assert r == 1 and not cfg.get("web_api"), t       # ... and the person says no
w.shutdown(); T.cleanup(); print("ok assistant")
