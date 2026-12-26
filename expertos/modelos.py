#!/usr/bin/env python3
"""Download the optional models from their official sources. Velanovus never hosts them.

  modelos.py list              what exists, its license and whether it is installed
  modelos.py get NAME...       download (resumes), check SHA-256, install; "all" for every one
                               except the chat models and engines, which scripts/install chooses
  modelos.py remove NAME...    delete the files of a model
"""
import hashlib, importlib, json, os, re, shutil, subprocess, sys, time, urllib.request

LISTA = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "modelos.json"), encoding="utf-8"))
DIR = os.environ.get("VELANOVUS_MODELS") or os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "velanovus", "models")

if os.name == "nt":   # los motores tienen otro archivo oficial en Windows
    for _m in LISTA.values(): _m.update(_m.pop("windows", {}))

def ruta(nombre, archivo=""): return os.path.join(DIR, nombre, archivo)
def dentro(r, base):   # ¿r queda dentro de base (o es ella)? Con los enlaces resueltos, y sin distinguir mayúsculas donde el sistema no las distingue
    r, b = (os.path.normcase(os.path.realpath(x)) for x in (r, base)); return r == b or r.startswith(os.path.join(b, ""))
def atado(senal=9):   # para subprocess: si el trabajador muere, el motor también. En Windows de eso se encarga el job de Velanovus
    if os.name == "nt": return {"creationflags": 0x08000000}   # sin ventana
    import ctypes; c = ctypes.CDLL(None); return {"preexec_fn": lambda: c.prctl(1, senal)}
def memoria():   # GiB de RAM: (total, libre)
    if os.name == "nt":
        import ctypes; m = (ctypes.c_ulonglong * 8)(); ctypes.cast(m, ctypes.POINTER(ctypes.c_ulong))[0] = 64   # MEMORYSTATUSEX
        ctypes.windll.kernel32.GlobalMemoryStatusEx(m); return m[1] / 2**30, m[2] / 2**30
    with open("/proc/meminfo") as f: x = dict(l.split(":") for l in f)
    return tuple(int(x[k].split()[0]) / 2**20 for k in ("MemTotal", "MemAvailable"))
def con_numpy():   # los paquetes de los expertos piden un procesador con SSE4.2 (de 2009 en adelante)
    if os.name == "nt": import ctypes; return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(38))
    try:
        with open("/proc/cpuinfo") as f: return "sse4_2" in f.read()
    except OSError: return True
def instalado(nombre):   # los archivos llegan con su nombre final solo después de comprobar el SHA-256: basta el tamaño
    m = LISTA.get(nombre, {})
    if "salida" in m: return all(os.path.exists(ruta(nombre, a)) for a in m["salida"])   # catálogo: se construye aquí y se escribe completo al final
    return nombre in LISTA and all(os.path.isfile(ruta(nombre, a)) and os.path.getsize(ruta(nombre, a)) == t for a, (t, _) in LISTA[nombre]["archivos"].items())

def baja(url, destino, tam, sha):
    if os.path.isfile(destino) and os.path.getsize(destino) == tam: return
    parte = destino + ".part"; os.makedirs(os.path.dirname(destino), exist_ok=True); h = hashlib.sha256(); ya = 0
    if os.path.exists(parte):
        with open(parte, "rb") as f:
            while b := f.read(1 << 20): h.update(b); ya += len(b)
    if ya < tam:
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "velanovus", **({"Range": f"bytes={ya}-"} if ya else {})}), timeout=60)
        if ya and r.status != 206: ya, h = 0, hashlib.sha256()   # el servidor no continúa descargas: desde el principio
        t0, ya0 = time.time(), ya
        with open(parte, "ab" if ya else "wb") as f:
            while b := r.read(1 << 20):
                f.write(b); h.update(b); ya += len(b)
                if ya > tam: break
                if sys.stderr.isatty():
                    n = 24 * ya // tam; v = (ya - ya0) / max(time.time() - t0, 1e-3)
                    print(f"\r  {os.path.basename(destino)[:30]:30} [{'#' * n:.<24}] {ya / tam:4.0%}  {ya / 2**30:.2f}/{tam / 2**30:.2f} GiB  {v / 2**20:5.1f} MiB/s ", end="", file=sys.stderr)
        if sys.stderr.isatty(): print(file=sys.stderr)
    if ya < tam: raise OSError(f"{os.path.basename(destino)}: the download stopped early; run the command again to continue")
    if ya != tam or h.hexdigest() != sha:
        os.remove(parte); raise ValueError(f"{os.path.basename(destino)}: wrong SHA-256; the file was discarded")
    os.replace(parte, destino)

def baja_cambiante(url, destino, tam):   # datos públicos que su fuente renueva a diario: sin SHA-256 fijo, solo HTTPS y un tamaño parecido al conocido
    if os.path.isfile(destino) and time.time() - os.path.getmtime(destino) < 86400: return
    os.makedirs(os.path.dirname(destino), exist_ok=True); n = 0
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "velanovus"}), timeout=60) as r, open(destino + ".part", "wb") as f:
        while (b := r.read(1 << 20)) and n <= 4 * tam: f.write(b); n += len(b)
        largo = int(r.headers.get("Content-Length") or n)
    if n != largo or not tam / 4 <= n <= 4 * tam: os.remove(destino + ".part"); raise ValueError(f"{os.path.basename(destino)}: incomplete or unexpected download")
    os.replace(destino + ".part", destino)

def kiwix(prefijo):   # Kiwix solo conserva las últimas ediciones: la más nueva, con el SHA-256 que publica al lado
    base = "https://download.kiwix.org/zim/wikipedia/"; lee = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "velanovus"}), timeout=60)
    with lee(base) as r: f = max(re.findall(re.escape(prefijo) + r"_[\d-]+\.zim(?=\")", r.read().decode()))
    with lee(base + f + ".sha256") as r: sha = r.read().split()[0].decode()
    with lee(base + f) as r: return base + f, int(r.headers["Content-Length"]), sha

def guarda(f, x):   # JSON o arreglo float32, de una vez (nunca a medias)
    with open(f + ".tmp", "wb") as g: g.write(x.astype("<f4").tobytes() if hasattr(x, "astype") else json.dumps(x, ensure_ascii=False, separators=(",", ":")).encode())
    os.replace(f + ".tmp", f)

def construye(n):   # catálogos: catalogos/<nombre>.py arma los archivos finales; lo descargado ya no hace falta
    m = LISTA[n]; d = ruta(n); os.makedirs(d, exist_ok=True)
    if "git" in m:   # git comprueba el contenido contra la revisión fijada
        url, rev = m["git"]; g = lambda *a: subprocess.run(["git", "-C", f"{d}/git", *a], check=True, stdout=subprocess.DEVNULL)
        shutil.rmtree(f"{d}/git", ignore_errors=True); os.makedirs(f"{d}/git"); g("init", "-q"); g("fetch", "-q", "--depth", "1", url, rev); g("checkout", "-q", rev)
    importlib.import_module("catalogos." + m.get("catalogo", n)).construye(d)
    for a in [*m["archivos"], "git", "datos.zim"]: shutil.rmtree(ruta(n, a), ignore_errors=True) if os.path.isdir(ruta(n, a)) else os.path.exists(ruta(n, a)) and os.remove(ruta(n, a))

def _extrae_zip(archivo, destino):
    import zipfile
    os.makedirs(destino, exist_ok=True)
    with zipfile.ZipFile(archivo) as z:
        for i in z.infolist():
            if (i.external_attr >> 16) & 0o170000 == 0o120000: raise ValueError(f"zip symlink not allowed: {i.filename}")
            if i.filename.startswith(("/", "\\")) or ".." in re.split(r"[/\\]", i.filename): raise ValueError(f"unsafe zip path: {i.filename}")
            if not dentro(os.path.join(destino, i.filename), destino): raise ValueError(f"zip path outside target: {i.filename}")
        z.extractall(destino)

def extrae(n):   # motores: el archivo oficial queda en una carpeta con el nombre de su versión; las versiones anteriores se borran
    m = LISTA[n]; d = ruta(n); t = f"{d}/{m['extrae']}.new"; a = next(iter(m["archivos"])); shutil.rmtree(t, ignore_errors=True)
    if a.endswith(".zip"): _extrae_zip(ruta(n, a), t)
    else:
        import tarfile
        with tarfile.open(ruta(n, a)) as z: z.extractall(t, filter="data")
    raiz = t if len(os.listdir(t)) != 1 else os.path.join(t, os.listdir(t)[0])   # sin la carpeta única de arriba
    exe = os.path.join(raiz, m["salida"][0].split("/", 1)[1]); os.chmod(exe, 0o755)
    for x in os.listdir(d):
        if x != m['extrae'] + ".new": shutil.rmtree(ruta(n, x)) if os.path.isdir(ruta(n, x)) else os.remove(ruta(n, x))
    os.replace(raiz, ruta(n, m["extrae"])); shutil.rmtree(t, ignore_errors=True)

def main(args):
    orden, nombres = (args or ["list"])[0], args[1:]
    if orden == "list":
        for n, m in LISTA.items():
            print(f"{'installed' if instalado(n) else '-':9}  {n:14} {m.get('mib') or sum(t for t, _ in m['archivos'].values()) / 2**20:8.0f} MiB  {m['para']}\n{'':26}{m['origen']} ({m['licencia']})")
        return 0
    if orden not in ("get", "remove") or not nombres: print(__doc__); return 2
    nombres = [n for n, m in LISTA.items() if "tipo" not in m] if nombres == ["all"] else nombres
    if malos := [n for n in nombres if n not in LISTA]: print("unknown model:", *malos, file=sys.stderr); return 2
    if orden == "get": nombres = list(dict.fromkeys(x for n in nombres for x in [*(d for d in LISTA[n].get("necesita", []) if d[0] != "!"), n]))
    for n in nombres:
        if orden == "remove": shutil.rmtree(ruta(n), ignore_errors=True); print("removed", n); continue
        m = LISTA[n]; print(f"{n}: {m['origen']} ({m['licencia']})")
        if instalado(n): print("already installed"); continue
        if no := [p[1:] for p in m.get("necesita", []) if p[0] == "!" and not shutil.which(p[1:])]: print("error: install first:", *no, file=sys.stderr); return 1
        try:
            falta = sum(t for a, (t, _) in m["archivos"].items() if not os.path.isfile(ruta(n, a))); os.makedirs(DIR, exist_ok=True)
            if shutil.disk_usage(DIR).free < falta + 2**29: raise OSError(f"not enough free disk in {DIR}")
            for a, (t, sha) in m["archivos"].items(): u = (m.get("urls") or {}).get(a) or m["base"] + a; baja(u, ruta(n, a), t, sha) if sha else baja_cambiante(u, ruta(n, a), t)
            if "kiwix" in m:
                u, t, sha = kiwix(m["kiwix"])
                if shutil.disk_usage(DIR).free < 2.2 * t: raise OSError(f"not enough free disk in {DIR}: the download and the index need about {2.2 * t / 2**30:.0f} GiB")
                baja(u, ruta(n, "datos.zim"), t, sha)
            if "extrae" in m: extrae(n)
            elif "salida" in m: construye(n)
        except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e: print("error:", e, file=sys.stderr); return 1
        print("installed", n)
    if not os.environ.get("VELANOVUS_INSTALL"): print("restart Velanovus to use the changes: ./scripts/stop && ./scripts/start"); return 0

def prueba_dentro():
    import tempfile, zipfile
    with tempfile.TemporaryDirectory() as t:
        os.makedirs(f"{t}/a/b"); assert dentro(f"{t}/a/b/x", f"{t}/a") and dentro(f"{t}/a", f"{t}/a") and not dentro(f"{t}/ab", f"{t}/a") and not dentro(f"{t}/a/../z", f"{t}/a")
        if os.name == "nt": assert dentro(f"{t}\\A\\B".upper(), f"{t}/a") and not dentro("C:\\Windows", f"{t}/a")
        ok_z = f"{t}/ok.zip"
        with zipfile.ZipFile(ok_z, "w") as z: z.writestr("sub/ok.txt", "hi")
        _extrae_zip(ok_z, f"{t}/out_ok"); assert open(f"{t}/out_ok/sub/ok.txt").read() == "hi"
        for nombre, modo in (("../escape.txt", 0o100644), ("/abs.txt", 0o100644), ("link", 0o120777)):
            mal_z = f"{t}/mal.zip"
            with zipfile.ZipFile(mal_z, "w") as z:
                zi = zipfile.ZipInfo(nombre); zi.external_attr = modo << 16; z.writestr(zi, "x")
            try: _extrae_zip(mal_z, f"{t}/out_mal"); raise AssertionError(f"accepted unsafe zip: {nombre}")
            except ValueError: pass
def prueba():   # con un servidor local: descarga, continúa una parte y rechaza un archivo alterado
    import http.server, tempfile, threading
    global DIR
    dato = os.urandom(300000)
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def do_GET(self):
            r = self.headers.get("Range"); i = int(r[6:-1]) if r else 0; vistos.append(i); self.send_response(206 if r else 200); self.end_headers(); self.wfile.write(dato[i:])
    s = http.server.HTTPServer(("127.0.0.1", 0), H); threading.Thread(target=s.serve_forever, daemon=True).start(); vistos = []
    with tempfile.TemporaryDirectory() as DIR:
        m = dict(para="", origen="", licencia="", base=f"http://127.0.0.1:{s.server_port}/", archivos={"a": [len(dato), hashlib.sha256(dato).hexdigest()]}); LISTA["_p"] = m
        os.makedirs(ruta("_p")); open(ruta("_p", "a.part"), "wb").write(dato[:1000])
        assert not instalado("_p") and main(["get", "_p"]) == 0 and instalado("_p") and vistos == [1000]
        main(["remove", "_p"]); m["archivos"]["a"][1] = "0" * 64
        assert main(["get", "_p"]) == 1 and not os.listdir(ruta("_p"))
        import io, tarfile
        b = io.BytesIO()
        with tarfile.open(fileobj=b, mode="w:gz") as z: i = tarfile.TarInfo("x-1/motor"); i.size = 3; z.addfile(i, io.BytesIO(b"abc"))
        dato = b.getvalue(); LISTA["_m"] = dict(m, archivos={"a.tar.gz": [len(dato), hashlib.sha256(dato).hexdigest()]}, extrae="v2", salida=["v2/motor"]); os.makedirs(ruta("_m", "v1"))
        assert main(["get", "_m"]) == 0 and instalado("_m") and os.access(ruta("_m", "v2/motor"), os.X_OK) and os.listdir(ruta("_m")) == ["v2"]
    prueba_dentro(); s.shutdown(); print("ok modelos")
if __name__ == "__main__": sys.modules["modelos"] = sys.modules["__main__"]; sys.exit(prueba() if sys.argv[1:] == ["--prueba"] else main(sys.argv[1:]))
