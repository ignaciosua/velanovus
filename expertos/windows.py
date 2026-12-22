"""Velanovus on Windows. Usage: velanovus [FOLDER] | velanovus COMMAND [options]

  (nothing)  the folder agent in the current folder, like `velanovus agente`; velanovus FOLDER for another one;
             velanovus -c resumes the last conversation in this folder
  setup      choose what to install, add or remove things (the guided assistant)
  start      start Velanovus          stop     stop it
  status     is it running, and where  open     start it if needed and open its window
  agente     the folder agent in this terminal: velanovus agente [FOLDER]
  doctor     check this computer       smoke    quick test of a running install
  models     list, download or remove optional models
  update     download the newest release (checked) and keep your settings and models
  uninstall  remove the program; keeps your conversations and models
  version    which version is installed
  help       this help

Exit codes: 0 ok, 1 failure, 2 invalid usage or configuration."""
# Lo mismo que hacen scripts/* en Linux. Solo biblioteca estándar: corre con el Python propio que trae get.ps1.
import ctypes, hashlib, http.cookiejar, json, os, re, shutil, socket, subprocess, sys, time, urllib.error, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(AQUI)
def _xdg(v, d): x = os.environ.get(v, ""); return os.path.join(x if os.path.isabs(x) else os.path.join(os.path.expanduser("~"), *d.split("/")), "velanovus")
DATOS, ESTADO = _xdg("XDG_DATA_HOME", ".local/share"), _xdg("XDG_STATE_HOME", ".local/state")
CONF = os.environ.get("VELANOVUS_CONFIG") or os.path.join(_xdg("XDG_CONFIG_HOME", ".config"), "local.json")
BIN = os.environ.get("VELANOVUS_BIN") or os.path.join(DATOS, "bin", "velanovus.exe")
RUN, REG = os.path.join(ESTADO, "run.json"), os.path.join(ESTADO, "api.log")
OCULTO, GRUPO, FUERA = 0x08000000, 0x200, 0x01000000   # CREATE_NO_WINDOW, CREATE_NEW_PROCESS_GROUP, CREATE_BREAKAWAY_FROM_JOB

class Falla(Exception):
    def __init__(self, t, rc=1): super().__init__(t); self.rc = rc

def config():
    if not os.path.isfile(BIN): raise Falla("Velanovus is not installed: velanovus setup")
    r = subprocess.run([BIN, "-config", CONF, "-config-values"], capture_output=True, text=True, encoding="utf-8")
    if r.returncode: raise Falla(r.stderr.strip(), 2)
    return dict(x.split("=", 1) for x in r.stdout.splitlines() if "=" in x)
def puerto(u): return int(re.sub(r"\D", "", u.rsplit(":", 1)[1]))
def ocupado(p):
    with socket.socket() as s: s.settimeout(.5); return s.connect_ex(("127.0.0.1", p)) == 0

class Web:   # el servidor local, sin proxies y con su sesión
    def __init__(self, c): self.u = "http://" + c["listen"]; self.o = urllib.request.build_opener(urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def __call__(self, ruta, dato=None, metodo=None, plazo=10):   # -> (código, texto); 0 si no contesta
        q = urllib.request.Request(self.u + ruta, None if dato is None else json.dumps(dato).encode(), {"Content-Type": "application/json"}, method=metodo or ("GET" if dato is None else "POST"))
        try:
            with self.o.open(q, timeout=plazo) as r: return r.status, r.read().decode()
        except urllib.error.HTTPError as e: return e.code, e.read().decode(errors="replace")
        except OSError: return 0, ""

# --- la identidad del proceso: PID, hora de inicio y programa. Nunca se detiene nada por nombre ni por puerto ---
def _proceso(pid):   # -> (hora de inicio, programa) o None
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32"); k.OpenProcess.restype = w.HANDLE; h = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h: return None
    h = w.HANDLE(h)
    try:
        cod = w.DWORD(); t = [w.FILETIME() for _ in range(4)]; b = ctypes.create_unicode_buffer(32768); n = w.DWORD(len(b))
        if not k.GetExitCodeProcess(h, ctypes.byref(cod)) or cod.value != 259: return None   # ya terminó
        if not k.GetProcessTimes(h, *map(ctypes.byref, t)) or not k.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)): return None
        return str(t[0].dwHighDateTime << 32 | t[0].dwLowDateTime), b.value
    finally: k.CloseHandle(h)
def corriendo():   # el PID de run.json si de verdad sigue siendo Velanovus
    try:
        with open(RUN, encoding="utf-8") as f: r = json.load(f)
        p = _proceso(r["pid"]); return r["pid"] if p and p[0] == r["start_time"] and os.path.normcase(p[1]) == os.path.normcase(r["exe"]) else None
    except (OSError, ValueError, KeyError, TypeError): return None
def _olvida():
    if os.path.exists(RUN): os.remove(RUN)

def start(a=()):
    c = config(); w = Web(c); os.makedirs(ESTADO, exist_ok=True)
    if p := corriendo(): print(f"already running: {w.u} (pid {p})"); return 0
    _olvida()
    if ocupado(puerto(c["listen"])): raise Falla(f"port {puerto(c['listen'])} is in use by another program")
    if c["manage_model_server"] == "true" and ocupado(puerto(c["model_url"])): raise Falla(f"model port {puerto(c['model_url'])} is in use by another program")
    if os.path.exists(REG) and os.path.getsize(REG) > 5 << 20: os.replace(REG, REG + ".1")
    with open(REG, "ab") as r:
        for f in (OCULTO | GRUPO | FUERA, OCULTO | GRUPO):   # fuera del job de la terminal, si ella lo permite
            try: p = subprocess.Popen([BIN, "-config", CONF], stdin=subprocess.DEVNULL, stdout=r, stderr=r, creationflags=f); break
            except PermissionError:
                if not f & FUERA: raise
    def falla(t):
        p.kill(); _olvida(); print(f"error: {t}", file=sys.stderr)
        for f in (REG, os.path.join(ESTADO, "llama-server.log"), os.path.join(ESTADO, "worker.log")):
            if os.path.exists(f): print(f"--- last lines of {f} ---\n" + "".join(open(f, encoding="utf-8", errors="replace").readlines()[-12:]), file=sys.stderr)
        return 1
    x = _proceso(p.pid)
    if not x: return falla("velanovus exited immediately")
    with open(RUN + ".tmp", "w", encoding="utf-8") as f: json.dump({"pid": p.pid, "start_time": x[0], "exe": x[1]}, f)
    os.replace(RUN + ".tmp", RUN); fin = time.time() + int(c["startup_timeout_sec"]); print("starting", end="", flush=True)
    while w("/v1/salud", plazo=3)[0] != 200:
        if p.poll() is not None: print(); return falla("velanovus stopped during startup")
        if time.time() > fin: print(); return falla(f"not ready after {c['startup_timeout_sec']}s")
        print(".", end="", flush=True); time.sleep(1)
    print(f"\nVelanovus is running: {w.u}")
    if '"tarjeta_llena":true' in w("/v1/salud")[1]: print("The graphics card does not have enough free memory for the model: answers will be slow. Close other programs that use it and run: velanovus stop, then velanovus start.")
    return 0

def stop(a=()):
    p = corriendo()
    if not p: _olvida(); print("not running"); return 0
    # Ctrl+Break a su consola oculta: Velanovus termina lo que está haciendo y apaga el modelo. Desde otro proceso: hay que soltar la consola propia.
    subprocess.run([sys.executable, "-I", "-c", "import ctypes,sys; k=ctypes.windll.kernel32; p=int(sys.argv[1]); k.FreeConsole(); k.AttachConsole(p) and k.GenerateConsoleCtrlEvent(1, p)", str(p)], creationflags=OCULTO)
    for _ in range(200):
        if not corriendo(): break
        time.sleep(.1)
    else:
        print(f"still running after 20 s; ending pid {p}"); subprocess.run(["taskkill", "/F", "/PID", str(p)], capture_output=True); time.sleep(.5)
        if corriendo(): raise Falla(f"could not stop pid {p}")
    _olvida(); print("stopped"); return 0

def status(a=()):
    c = config(); w = Web(c); p = corriendo(); listo = lambda x: "ready" if x else "not ready"
    if not p: print(f"state:    stopped\nconfig:   {CONF}\nlogs:     {ESTADO}"); return 1
    s = w("/v1/salud"); s = json.loads(s[1]) if s[0] == 200 else {}
    bien = bool(s.get("chat")) and (not s.get("expertos") or bool(s.get("trabajador")))
    print(f"state:    {'running' if bien else 'degraded'} (pid {p})\nurl:      {w.u}\nversion:  {s.get('version', '')}")
    print("model:    " + ("Velanovus Web (velanovus.com): your messages leave this computer; to go back to private: velanovus setup" if s.get("web") else f"{listo(s.get('chat'))} (private, on this computer)"))
    print("experts:  " + (listo(s.get("trabajador")) if s.get("expertos") else "not installed") + f"\nlanguage: {c['language']}\nhistory:  {c['history']}\nconfig:   {CONF}\nlogs:     {ESTADO}")
    if sys.stdout.isatty():   # solo para una persona: un programa que lee el estado no espera a GitHub
        w("/v1/sesion", {}); u = w("/v1/actualizacion", plazo=15); u = json.loads(u[1]) if u[0] == 200 else {}
        if u.get("hay"): print(f"update:   {u['nueva']} available (velanovus update)")
    return 0 if bien else 1

def smoke(a=()):
    c = config(); w = Web(c); ids = []
    def ve(b, t, d=""):
        if not b: raise Falla(f"[fail] {t} {d}".strip())
        print(f"[ok]   {t}")
    s = w("/v1/salud"); ve(s[0] == 200 and json.loads(s[1]).get("chat"), "health", s[1][:200]); ve(w("/v1/sesion", {})[0] == 200, "session")
    def chat(idioma, m):
        r = w("/v1/chat", {"mensaje": m, "idioma": idioma, "razonar": False}, plazo=600); ev = re.findall(r"^event: (\S+)\ndata: (.*)$", r[1], re.M)
        ve(r[0] == 200 and "fin" in dict(ev) and "error" not in dict(ev), f"chat {idioma}", f"HTTP {r[0]} {r[1][-200:]}")
        ids.append(re.search(r"[0-9a-f]{16,}", dict(ev)["conversacion"])[0]); return ev
    assert_ = lambda ev, i: ve(any(k == "token" for k, _ in ev), f"answer {i}")
    assert_(chat("es", "Escribe una frase corta sobre la lluvia."), "es"); assert_(chat("en", "Write a short sentence about rain."), "en")
    if json.loads(s[1]).get("expertos") and os.environ.get("VELANOVUS_SMOKE_EXPERTS", "1") != "0":
        ve('"respuesta":[126]' in str(chat("es", "¿Cuánto es el 15% de 840?")), "experts (15% of 840 = 126)")
    ve(w(f"/v1/conversaciones/{ids[0]}", metodo="DELETE")[0] == 200 and w(f"/v1/conversaciones/{ids[0]}")[0] == 404, "delete one conversation")
    ve(w(f"/v1/conversaciones/{ids[1]}")[0] == 200 and w("/v1/mis-datos", metodo="DELETE")[0] == 200, "delete all test data"); print("smoke ok"); return 0

def doctor(a=()):
    import modelos; mal = 0
    def di(b, si, no, grave=False):
        nonlocal mal; print(f"[{'ok]  ' if b else 'fail]' if grave else 'warn]'} {si if b else no}"); mal += bool(grave and not b)
    total, libre = modelos.memoria(); di(sys.getwindowsversion().build >= 17763, "Windows 10/11", "Windows 10 (1809) or newer is needed", True)
    di(modelos.con_numpy(), "this processor can run the experts", "this processor is too old for the experts (no SSE4.2): chat and folder agent only")
    di(shutil.which("git"), "git found: the folder agent can change files and undo", "git not found: the folder agent can only read (winget install Git.Git)")
    di(shutil.which("ffmpeg"), "ffmpeg found", "ffmpeg not found: needed for audio and video (winget install Gyan.FFmpeg)")
    di(libre >= 1, f"available memory {libre:.1f} of {total:.1f} GiB", f"available memory {libre:.1f} GiB: small models only")
    d = shutil.disk_usage(os.path.splitdrive(DATOS)[0] + "\\").free / 2 ** 30; di(d >= 2, f"free disk {d:.0f} GiB", f"free disk {d:.1f} GiB (models need room)")
    if os.path.isfile(BIN) and os.path.isfile(CONF):
        c = config(); nuestro = corriendo()
        for t, u in (("web", c["listen"]), ("model", c["model_url"])): di(nuestro or c["manage_model_server"] != "true" and t == "model" or not ocupado(puerto(u)), f"{t} port {puerto(u)} free or ours", f"{t} port {puerto(u)} is in use by another program", True)
        if c["manage_model_server"] == "true":
            corre = lambda x: subprocess.run([c["llama_server"], x], capture_output=True, text=True, errors="replace", timeout=60)
            r = corre("--version"); g = re.search(r"^ +\w+\d+: .*", corre("--list-devices").stdout, re.M)
            di(not r.returncode, "llama-server runs", f"llama-server does not run (exit {r.returncode & 0xffffffff:#x}); 0xc0000135 = install https://aka.ms/vs/17/release/vc_redist.x64.exe", True)
            di(g, f"chat model runs on the GPU: {g and g[0].strip()}", "chat model runs on the CPU"); di(os.path.isfile(c["model_path"]), "model readable", f"model not readable: {c['model_path']}", True)
        if c["worker_python"]: di(subprocess.run([c["worker_python"], "-I", "-c", IMPORTA], capture_output=True).returncode == 0, "Python experts ready", "Python experts missing or incomplete: velanovus setup", True)
    elif "--configured" in a: di(False, "", "Velanovus is not installed: velanovus setup", True)
    print(f"doctor: {mal or 'no'} failure{'s' * (mal != 1)}"); return bool(mal)

IMPORTA = "import pypdfium2, docx, openpyxl, pptx, bs4, sympy, cv2, PIL, numpy, soundfile, onnxruntime, tokenizers"
def _setup(a):   # lo que hace scripts/setup, con las mismas opciones que le pasa el asistente
    nombres = {"lang": "language", "model": "model_path"}; fijas = {"internet": {"internet": "true"}, "no-internet": {"internet": "false", "search_url": "", "finnhub_key_file": ""}, "private": {"web_api": "", "web_key_file": "", "manage_model_server": "true"},
        "no-mmproj": {"mmproj": ""}, "no-music": {"music_engine": ""}, "no-images": {"image_engine": "", "image_model": "", "image_vae": "", "image_text_model": ""}, "no-execute-code": {"execute_code": "false"},
        "no-lan": {"lan_listen": ""}, "history": {"history": "true"}, "non-interactive": {}}
    o, a, py, exe, expertos, cambia = {}, list(a), sys.executable, "", True, False
    while a:
        x = a.pop(0); n = x.removeprefix("--")
        if n == "no-experts": expertos = False
        elif n == "reconfigure": cambia = True
        elif n in fijas: o.update(fijas[n])
        elif not a: raise Falla(f"unknown option or missing value: {x}", 2)
        elif n == "python": py = a.pop(0)
        elif n == "binary": exe = a.pop(0)
        elif n == "web": o.update(web_api=os.environ.get("VELANOVUS_WEB", "https://velanovus.com") + "/api/v1", web_key_file=a.pop(0), manage_model_server="false")
        else: o[nombres.get(n, n.replace("-", "_"))] = a.pop(0)   # el programa rechaza las que no conoce
    if exe:
        os.makedirs(os.path.dirname(BIN), exist_ok=True); shutil.copyfile(exe, BIN + ".new"); os.replace(BIN + ".new", BIN)
        print("installed", subprocess.run([BIN, "-version"], capture_output=True, text=True, check=True).stdout.strip(), "at", BIN)
    if not expertos: o["worker_python"] = ""
    else:
        venv, req = os.path.join(DATOS, "worker"), os.path.join(AQUI, "requirements.txt"); p = os.path.join(venv, "Scripts", "python.exe"); marca = os.path.join(venv, ".requirements.sha256")
        with open(req, "rb") as f: quiere = hashlib.sha256(f.read()).hexdigest()
        if not (os.path.isfile(p) and os.path.isfile(marca) and open(marca).read() == quiere):   # un venv de Windows no se puede mover: se hace en su lugar y la marca se pone al final
            print(f"installing the Python experts in {venv} (packages from PyPI, checked against pinned SHA-256) ...", flush=True); shutil.rmtree(venv, ignore_errors=True)
            if subprocess.run([py, "-I", "-X", "utf8", "-m", "venv", venv]).returncode or subprocess.run([p, "-I", "-X", "utf8", "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--no-input", "--require-hashes", "--only-binary", ":all:", "--no-deps", "-r", req]).returncode:
                raise Falla("could not install the experts' packages (network? see above)")
            with open(marca, "w") as f: f.write(quiere)
        if subprocess.run([p, "-I", "-X", "utf8", "-c", IMPORTA]).returncode: raise Falla(f"the experts' packages do not run: remove {venv} and run velanovus setup again")
        d = os.path.join(DATOS, "expertos"); shutil.rmtree(d, ignore_errors=True); shutil.copytree(AQUI, d, ignore=shutil.ignore_patterns("__pycache__")); o["worker_python"] = p; print("Python experts ready")
    return 2 if subprocess.run([BIN, "-config", CONF, "-write-config", *(["-reconfigure"] if cambia else []), *(f"-{k.replace('_', '-')}={v}" for k, v in ((k, os.path.normpath(v) if os.path.isabs(v) else v) for k, v in o.items()))]).returncode else 0

def _py(*a): return subprocess.run([sys.executable, "-X", "utf8", *a]).returncode
def setup(a=()): return _py(os.path.join(AQUI, "asistente.py"), *a)
def models(a=()):
    p = os.path.join(DATOS, "worker", "Scripts", "python.exe"); return subprocess.run([p if os.path.isfile(p) else sys.executable, "-X", "utf8", os.path.join(AQUI, "modelos.py"), *a]).returncode
def agente(a=()):
    c = config()
    if not corriendo() and start(): return 1
    return _py(os.path.join(AQUI, "agente_cli.py"), "--url", "http://" + c["listen"], *a)
def open_(a=()):
    if not (os.path.isfile(BIN) and os.path.isfile(CONF)):   # la instalación quedó a medias: la sigue, en su propia ventana
        if sys.stdin and sys.stdin.isatty(): return setup()
        subprocess.Popen(f'cmd /c ""{os.path.join(DATOS, "cmd", "velanovus.cmd")}" setup & pause"', creationflags=subprocess.CREATE_NEW_CONSOLE); return 0
    c = config(); u = "http://" + c["listen"]
    if not corriendo() and start(): return 1
    e = next((x for v in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData") for y in ("Microsoft\\Edge\\Application\\msedge.exe", "Google\\Chrome\\Application\\chrome.exe") if os.path.isfile(x := os.path.join(os.environ.get(v, "?"), y))), None)
    subprocess.Popen([e, f"--app={u}"], creationflags=OCULTO) if e else os.startfile(u); print(u); return 0   # su propia ventana, sin pestañas
def update(a=()): return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(RAIZ, "scripts", "get.ps1"), "-Update", *a]).returncode
def uninstall(a=()):
    c = config() if os.path.isfile(CONF) and os.path.isfile(BIN) else {}; stop()
    for x in ("bin", "worker", "expertos"): shutil.rmtree(os.path.join(DATOS, x), ignore_errors=True)
    for x in ("api.log", "llama-server.log", "worker.log"):
        for f in (os.path.join(ESTADO, x), os.path.join(ESTADO, x + ".1")): os.path.exists(f) and os.remove(f)
    print("removed the program and its logs\n\nKept (delete only if you want):")
    for t, f in (("conversations", c.get("data_dir")), ("config", CONF), ("models", os.path.join(DATOS, "models")), ("the program, its Python and command", ", ".join(os.path.join(DATOS, x) for x in ("app", "python", "cmd")))):
        if f: print(f"  {t}: {f}")
    return 0
def version(a=()): return subprocess.run([BIN, "--version"]).returncode if os.path.isfile(BIN) else (print("Velanovus is not installed: velanovus setup", file=sys.stderr), 1)[1]
def ayuda(a=()): print(__doc__); return 0

ORDENES = {"setup": setup, "_setup": _setup, "start": start, "stop": stop, "status": status, "open": open_, "app": open_, "agente": agente, "doctor": doctor, "smoke": smoke, "models": models, "update": update,
           "uninstall": uninstall, "version": version, "--version": version, "help": ayuda, "-h": ayuda, "--help": ayuda}
def main(a):
    if not os.environ.get("LANG"): os.environ["LANG"] = "es" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3ff == 0x0a else "en"
    os.environ["PYTHONUTF8"] = "1"; o = a[0] if a else "agente" if sys.stdin and sys.stdin.isatty() else "help"
    if o in ORDENES: return ORDENES[o](a[1:])
    if o in ("-c", "--continuar", "--modo") or os.path.isdir(o): return agente(a)
    print(f"unknown command: {o} (see: velanovus help)", file=sys.stderr); return 2
if __name__ == "__main__":
    if sys.stdout is None: sys.stdout = sys.stderr = open(os.devnull, "w")   # pythonw, desde el menú Inicio
    try: sys.exit(main(sys.argv[1:]))
    except Falla as e: print(f"error: {e}", file=sys.stderr); sys.exit(e.rc)
    except KeyboardInterrupt: sys.exit(130)
