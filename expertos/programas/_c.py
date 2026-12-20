# Compila una variante en C de un experto programa (gcc -O3 -march=native; OpenMP opcional) y la carga con ctypes.
# El .so se guarda por hash del codigo en ~/.cache/velanovus/c: se recompila solo si cambia el codigo.
import ctypes, hashlib, os, subprocess
DIR = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "velanovus", "c")
def compila(nombre, codigo, omp=False):
    os.makedirs(DIR, exist_ok=True); so = f"{DIR}/{nombre}_{hashlib.sha1((codigo + str(omp)).encode()).hexdigest()[:10]}.so"
    if not os.path.exists(so):
        open(so[:-3] + ".c", "w").write(codigo)
        subprocess.run(["gcc", "-O3", "-march=native", "-shared", "-fPIC", *(["-fopenmp"] if omp else []), so[:-3] + ".c", "-o", so], check=True)
    return ctypes.CDLL(so)
