# Experto PROGRAMA, perfil DIVERGENTE: pasos de Collatz hasta llegar a 1 para cada numero. Cada elemento es una cadena secuencial
# de largo distinto (ramas irregulares): el caso que Bend deja en la CPU. Sirve para medir multinucleo (OpenMP) contra GPU con divergencia.
import ctypes, numpy as np
from programas._c import compila
DESCRIPCION = "Pasos de Collatz de cada entero hasta llegar a 1 (prueba de un trabajo divergente: cada elemento tarda distinto)."
ENTRADA = {"x": "enteros >= 1"}
SALIDA = "pasos de cada entero"
PERFIL = "divergente"
C = r"""#include <stdint.h>
void collatz(const int64_t*x, int64_t*y, long n){
  #pragma omp parallel for schedule(dynamic, 256)
  for(long i=0;i<n;i++){int64_t v=x[i], c=0; while(v>1){v=(v&1)?3*v+1:v>>1; c++;} y[i]=c;}}"""
_c1, _cn = compila("collatz", C), compila("collatz", C, omp=True)
P_ = ctypes.POINTER(ctypes.c_int64)

def cpu_python(x):
    r = []
    for v in x:
        v, c = int(v), 0
        while v > 1: v, c = (3 * v + 1 if v & 1 else v >> 1), c + 1
        r.append(c)
    return r
def cpu_numpy(x):   # vectorizado con mascara: hace tantas vueltas como el elemento mas largo
    v = np.array(x, np.int64); c = np.zeros_like(v)
    while (a := v > 1).any(): v = np.where(a, np.where(v & 1, 3 * v + 1, v >> 1), v); c += a
    return c
def _cc(lib, x):
    x = np.ascontiguousarray(x, np.int64); y = np.empty_like(x); lib.collatz(x.ctypes.data_as(P_), y.ctypes.data_as(P_), ctypes.c_long(len(x))); return y
def cpu_c(x): return _cc(_c1, x)
def cpu_c_omp(x): return _cc(_cn, x)

VARIANTES = {"cpu-python": cpu_python, "cpu-numpy": cpu_numpy, "cpu-c": cpu_c, "cpu-c-omp": cpu_c_omp}

def ejemplos(n, semilla=0): return dict(x=np.random.default_rng(semilla).integers(1, 10**6, n))
def _ref(v):
    c = 0
    while v > 1: v, c = (3 * v + 1 if v & 1 else v >> 1), c + 1
    return c
def chequea(salida, x):   # referencia independiente: escalar en Python sobre una muestra, y casos conocidos
    s = np.asarray(salida, np.int64); i = np.linspace(0, len(x) - 1, min(len(x), 200)).astype(int)
    return all(s[j] == _ref(int(x[j])) for j in i)

if __name__ == "__main__":
    assert _ref(27) == 111 and _ref(1) == 0 and _ref(6) == 8
    p = ejemplos(1000); assert all(chequea(f(**p), **p) for k, f in VARIANTES.items() if k != "gpu-residente")
    print("OK collatz")
