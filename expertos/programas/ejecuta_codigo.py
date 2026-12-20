import os, sys, time, shutil, subprocess, tempfile
DESCRIPCION = "Ejecutar codigo Python en una caja aislada y sin internet: calculos a medida, simulaciones, procesar datos o tablas, hacer graficas (png). Devuelve lo que imprime y los archivos que crea."
ENTRADA = {"codigo": "programa en Python, ADJUNTO o en la peticion (texto)", "archivos": "archivos ADJUNTOS que el codigo puede leer en /entrada (lista de rutas: datos, opcional)", "segundos": "tiempo maximo (por defecto 30)"}
SALIDA = "dict con salida (lo impreso), errores, codigo de salida y archivos creados (rutas)"
PERFIL = "e/s"
LOTES, REPETICIONES = (1, 10), 3
EJEMPLOS = ["ejecuta este codigo de python", "corre este script y dime que imprime", "haz una grafica de seno de x con python"]
PY, PY0 = sys.executable, "/home/linuxbrew/.linuxbrew"   # el Python de Homebrew trae su propio cargador ahí
PYRAICES = sorted({sys.prefix, os.path.dirname(os.path.dirname(os.path.realpath(PY))), os.path.realpath(sys.base_prefix), *([PY0] if os.path.isdir(PY0) and PY0 in os.path.realpath(PY) else [])})
SALIDAS = os.path.join(tempfile.gettempdir(), "velanovus-codigo")
MEM_GB, MAX_TXT, SEG_MAX = 4, 20000, float(os.environ.get("CODIGO_SEG_MAX", 30))
def _caja(trabajo, entradas):
    ro = sum((["--ro-bind", p, p] for p in ("/usr", "/etc") if os.path.exists(p)), [])
    ro += sum((["--symlink", f"usr/{d}", f"/{d}"] for d in ("bin", "lib", "lib64", "sbin") if os.path.islink(f"/{d}")), [])
    ent = sum((["--ro-bind", os.path.realpath(r), f"/entrada/{os.path.basename(r)}"] for r in entradas), [])
    return ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", *ro, "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", *sum((["--ro-bind", p, p] for p in PYRAICES), []),
            "--bind", trabajo, "/trabajo", *ent, "--chdir", "/trabajo", "--setenv", "HOME", "/trabajo", "--setenv", "MPLBACKEND", "Agg", "--setenv", "MPLCONFIGDIR", "/tmp", "--setenv", "XDG_CACHE_HOME", "/tmp"]
JAULA = True   # API: lo creado queda en <carpeta del cliente>/codigo (las entradas ya las revisa orquesta.en_jaula)
ESCRIBE = ("Escribe SOLO un programa en Python 3 que haga lo que se pide, sin explicaciones. Usa numpy y matplotlib si hace falta; guarda cada grafica con "
           "plt.savefig('grafica.png', dpi=120, bbox_inches='tight') (sin plt.show) con titulo y etiquetas en espanol, e imprime un resumen corto del resultado. "
           "Los archivos adjuntos estan en /entrada. Sin internet.")
def programa(codigo):
    try: compile(codigo, "programa.py", "exec"); return codigo
    except SyntaxError: pass
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "externos")); import llm, re
    r = llm.uno(ESCRIBE, codigo, 1024); m = re.search(r"```(?:python|py)?\s*\n(.*?)```", r, re.S)
    return m[1] if m else r
def usa(codigo, archivos=None, segundos=30, jaula=None):
    codigo = programa(codigo)
    sal = os.path.join(jaula, "codigo") if jaula else SALIDAS; segundos = min(float(segundos), SEG_MAX)
    os.makedirs(sal, exist_ok=True); trabajo = tempfile.mkdtemp(prefix=time.strftime("%Y%m%d_%H%M%S_"), dir=sal)
    archivos = [archivos] if isinstance(archivos, str) else list(archivos or [])
    open(f"{trabajo}/programa.py", "w").write(codigo)
    lim = ["prlimit", f"--as={MEM_GB << 30}", f"--cpu={int(segundos) + 1}", f"--fsize={1 << 30}", "--"]
    t = time.time()
    try: r = subprocess.run(lim + _caja(trabajo, archivos) + [os.path.realpath(PY), "-I", "-c", f"import sys, runpy; sys.path += {[x for x in sys.path if x.endswith('-packages')]!r}; runpy.run_path('programa.py', run_name='__main__')"], capture_output=True, text=True, timeout=segundos); cod, out, err = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as x: cod, out, err = -9, (x.stdout or b"").decode(errors="replace") if isinstance(x.stdout, bytes) else (x.stdout or ""), f"tiempo agotado ({segundos} s)"
    nuevos = sorted(os.path.join(r, f) for r, _, fs in os.walk(trabajo) for f in fs if f != "programa.py" and "/." not in os.path.join(r, f)[len(trabajo):])
    if not nuevos and cod == 0: shutil.rmtree(trabajo)   # nada que guardar
    return dict(salida=out[-MAX_TXT:], errores=err[-MAX_TXT:], codigo_salida=cod, archivos=nuevos, segundos=round(time.time() - t, 2))
def cpu_bwrap(codigo, archivos=None, segundos=30, jaula=None): return [usa(c, archivos, segundos, jaula) for c in ([codigo] if isinstance(codigo, str) else codigo)]
VARIANTES = {"cpu-bwrap": cpu_bwrap}
def ejemplos(n, semilla=0): return dict(codigo=[f"print(sum(range({semilla * 1000 + i})))" for i in range(n)])
def chequea(salida, codigo): return all(o["salida"].strip() == str(sum(range(int(c.split("(")[-1].rstrip(")"))))) for o, c in zip(salida, codigo))
if __name__ == "__main__":
    p = ejemplos(3, 1); assert chequea(cpu_bwrap(**p), **p)
    for mal, que in [("import urllib.request as u; u.urlopen('http://192.0.2.1', timeout=3)", "red"), (f"open({os.path.realpath(__file__)!r}).read()", "archivos de fuera"), ("while True: pass", "tiempo"), ("x = bytearray(8 << 30)", "memoria")]:
        r = usa(mal, segundos=5); assert r["codigo_salida"] != 0, (que, r)
    print("OK ejecuta_codigo")
