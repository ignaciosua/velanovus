# Experto PROGRAMA archivos: busca, lista, informa, renombra, copia y mueve archivos. Candados: NUNCA borra ni sobrescribe (si el destino existe
# agrega " (1)", " (2)"...), no lee carpetas de claves y solo escribe en la carpeta del usuario.
import os, re, shutil, fnmatch, subprocess, sys, tempfile, time, numpy as np
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import modelos
DESCRIPCION = "Manejo de archivos: buscar archivos por nombre, tipo o extension en una carpeta, listar una carpeta, ver tamano y fecha, renombrar, copiar o mover archivos a otra carpeta. Nunca borra."
INTERNAS = {"conversaciones", "memoria"}
ENTRADA = {"op": "'busca', 'lista', 'info', 'renombra', 'copia' o 'mueve'", "carpeta": "carpeta donde buscar o listar (str)", "patron": "nombre o comodin a buscar, p. ej. '*.pdf' o 'factura' (str)",
           "rutas": "archivos ADJUNTOS sobre los que actuar (lista de rutas: datos)", "destino": "carpeta destino (copia, mueve) o nombre nuevo (renombra; {n} = numero)"}
SALIDA = "lista de rutas (busca, lista, y las nuevas en renombra, copia, mueve) o de dicts con tamano y fecha (info)"
PERFIL = "e/s"
LOTES, REPETICIONES = (1, 10, 100), 3
EJEMPLOS = ["busca los pdf en la carpeta descargas", "mueve estas fotos a la carpeta vacaciones", "renombra estos archivos como foto_{n}.jpg"]
CASA = os.path.expanduser("~")
PRIVADO = [os.path.join(CASA, *x.split("/")) for x in ("AppData/Roaming", "AppData/LocalLow", "AppData/Local/Google", "AppData/Local/Microsoft", "AppData/Local/BraveSoftware", "NTUSER.DAT")] * (os.name == "nt") + [os.path.join(CASA, *x.split("/")) for x in (".ssh", ".gnupg", ".aws", ".kube", ".password-store", ".mozilla", ".config", ".local/share/keyrings")]   # ni leer
SOLO_LECTURA = [os.path.join(CASA, x) for x in (".cache", ".local")]
import threading; _j = threading.local(); JAULA = True   # API: cada cliente solo ve su carpeta (orquesta.resuelve pasa jaula=...)
def _casa(): return getattr(_j, "c", None) or CASA
def _abs(r):
    r = os.path.expanduser(str(r)); a = os.path.realpath(r if os.path.isabs(r) else os.path.join(_casa(), r))
    if getattr(_j, "c", None) and not modelos.dentro(a, _j.c): raise PermissionError(f"fuera de tu carpeta: {r}")
    return a
def _bajo(r, raices): r = os.path.normcase(r); return any(r.startswith(os.path.normcase(x)) for x in raices)   # prefijo: 'FIEL' tapa 'FIEL_...zip'
def _lee_ok(r):
    if _bajo(_abs(r), PRIVADO): raise PermissionError(f"carpeta o archivo privado: {r}")
    return _abs(r)
def _escribe_ok(r):
    r = _lee_ok(r)
    if _bajo(r, SOLO_LECTURA) or not (getattr(_j, "c", None) or r != CASA and modelos.dentro(r, CASA)): raise PermissionError(f"no se escribe en {r}")   # en la jaula, _abs ya garantiza que no sale
    return r
def _libre(d):
    if not os.path.exists(d): return d
    b, e = os.path.splitext(d); return next(f"{b} ({i}){e}" for i in range(1, 10**6) if not os.path.exists(f"{b} ({i}){e}"))
def _coincide(n, patron): return fnmatch.fnmatch(n.lower(), patron.lower()) if any(c in patron for c in "*?[") else patron.lower() in n.lower()
def busca_walk(carpeta, patron="*", maximo=10000):
    out = []
    for raiz, ds, fs in os.walk(_lee_ok(carpeta)):
        ds[:] = [d for d in ds if not _bajo(os.path.join(raiz, d), PRIVADO) and not d.startswith(".")]
        out += [os.path.join(raiz, f) for f in fs if _coincide(f, patron) and not os.path.islink(os.path.join(raiz, f))]   # como find -type f: sin enlaces
        if len(out) >= maximo: break
    return sorted(out)[:maximo]
def busca_find(carpeta, patron="*", maximo=10000):   # GNU find en C (sin entrar en ocultas ni privadas)
    c = _lee_ok(carpeta); pat = patron if any(x in patron for x in "*?[") else f"*{patron}*"
    poda = sum((["-path", p, "-prune", "-o"] for p in PRIVADO if p.startswith(c)), [])
    r = subprocess.run(["find", c, "-name", ".*", "-not", "-path", c, "-prune", "-o", *poda, "-type", "f", "-iname", pat, "-print"], capture_output=True, text=True)
    return sorted(r.stdout.splitlines())[:maximo]
BUSCA = busca_walk if os.name == "nt" else busca_find   # el find de Windows es otro programa
def usa(op, carpeta=None, patron="*", rutas=None, destino=None, buscador=BUSCA, jaula=None):
    _j.c = jaula
    try: return _usa(op, carpeta, patron, rutas, destino, buscador)
    finally: _j.c = None
def _usa(op, carpeta, patron, rutas, destino, buscador):
    rutas = [rutas] if isinstance(rutas, str) else list(rutas or [])
    if op == "busca": return buscador(_lee_ok(carpeta or _casa()), patron or "*")
    if op == "lista":
        c = _lee_ok(carpeta or _casa()); fs = [f for f in os.listdir(c) if not f.startswith(".") and not _bajo(os.path.join(c, f), PRIVADO)]
        if {"conversaciones", "memoria"} <= set(fs): fs = [f for f in fs if f not in INTERNAS]   # raiz de un cliente de la API: sus carpetas internas no son "sus archivos"
        return sorted(os.path.join(c, f) for f in fs)
    if op == "info": return [dict(ruta=_lee_ok(r), bytes=(s := os.stat(_lee_ok(r))).st_size, modificado=time.strftime("%Y-%m-%d %H:%M", time.localtime(s.st_mtime)),
                                  carpeta=os.path.isdir(r)) for r in rutas]
    if op in ("copia", "mueve"):
        d = _escribe_ok(destino); os.makedirs(d, exist_ok=True); out = []
        for r in rutas:
            src = _escribe_ok(r) if op == "mueve" else _lee_ok(r); dst = _libre(os.path.join(d, os.path.basename(src)))
            (shutil.move if op == "mueve" else (shutil.copytree if os.path.isdir(src) else shutil.copy2))(src, dst); out.append(dst)
        return out
    if op == "renombra":
        out = []
        for i, r in enumerate(rutas, 1):
            src = _escribe_ok(r); nuevo = str(destino).replace("{n}", str(i)) if "{n}" in str(destino) or len(rutas) == 1 else f"{os.path.splitext(str(destino))[0]}_{i}{os.path.splitext(str(destino))[1]}"
            if not os.path.splitext(nuevo)[1]: nuevo += os.path.splitext(src)[1]
            if os.path.basename(nuevo) != nuevo or os.name == "nt" and ":" in nuevo: raise ValueError("renombra solo cambia el nombre; para otra carpeta usar 'mueve'")
            dst = _libre(os.path.join(os.path.dirname(src), nuevo)); os.rename(src, dst); out.append(dst)
        return out
    raise ValueError(f"op desconocida: {op}")
def cpu_walk(op, carpeta=None, patron="*", rutas=None, destino=None, jaula=None): return usa(op, carpeta, patron, rutas, destino, busca_walk, jaula)
def cpu_find(op, carpeta=None, patron="*", rutas=None, destino=None, jaula=None): return usa(op, carpeta, patron, rutas, destino, busca_find, jaula)
VARIANTES = {"cpu-walk": cpu_walk, **({} if os.name == "nt" else {"cpu-find": cpu_find})}
def ejemplos(n, semilla=0):
    d = ejemplos.__dict__.setdefault((n, semilla), tempfile.mkdtemp(prefix="archivos_"))   # en /tmp: busca solo lee
    for i in range(n): os.makedirs(f"{d}/s{i % 7}", exist_ok=True); open(f"{d}/s{i % 7}/a{i}.{'pdf' if i % 3 == 0 else 'txt'}", "w").write("x")
    return dict(op="busca", carpeta=d, patron="*.pdf")
def chequea(salida, op, carpeta, patron="*", rutas=None, destino=None):
    return sorted(salida) == sorted(os.path.join(r, f) for r, _, fs in os.walk(carpeta) for f in fs if f.endswith(".pdf"))
if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as j, tempfile.TemporaryDirectory() as fuera:
        for n in ("a.pdf", "b.txt"): open(f"{j}/{n}", "w").write("x")
        open(f"{fuera}/z.pdf", "w").write("x"); os.symlink(f"{fuera}/z.pdf", f"{j}/enlace.pdf")
        assert [os.path.basename(x) for x in usa("busca", ".", "*.pdf", jaula=j)] == ["a.pdf"]
        c = usa("copia", rutas=[f"{j}/a.pdf"], destino="copias", jaula=j); assert os.path.isfile(c[0]) and usa("copia", rutas=[f"{j}/a.pdf"], destino="copias", jaula=j)[0].endswith("a (1).pdf")
        for mal in (lambda: usa("lista", fuera, jaula=j), lambda: usa("mueve", rutas=[f"{j}/a.pdf"], destino=fuera, jaula=j), lambda: usa("info", rutas=[f"{j}/enlace.pdf"], jaula=j),
                    lambda: usa("lista", "../", jaula=j), lambda: usa("info", rutas=[f"{CASA}/.ssh/x"])):
            try: mal()
            except PermissionError: continue
            raise AssertionError("debía negarse")
    print("OK archivos")
