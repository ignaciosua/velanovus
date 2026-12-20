# Experto PROGRAMA, perfil DIVIDE Y VENCERAS: ordenar enteros (arbol balanceado de mezclas / radix): lo que Bend paraleliza en la GPU.
import numpy as np
DESCRIPCION = "Ordena enteros de menor a mayor."
ENTRADA = {"x": "enteros"}
SALIDA = "los mismos enteros ordenados"
PERFIL = "divide-y-venceras"
POR_ELEMENTO = False   # ordena toda la lista: el orquestador no junta listas de peticiones distintas en una llamada
def cpu_python(x): return sorted(x)
def cpu_numpy(x): return np.sort(np.asarray(x, np.int64))
VARIANTES = {"cpu-python": cpu_python, "cpu-numpy": cpu_numpy}
def ejemplos(n, semilla=0): return dict(x=np.random.default_rng(semilla).integers(-10**12, 10**12, n))
def chequea(salida, x):   # ley: es una permutacion de x (mismos valores contados) y no decrece
    s = np.asarray(salida, np.int64); return len(s) == len(x) and bool((np.diff(s) >= 0).all()) and np.array_equal(np.unique(s, return_counts=True)[1], np.unique(np.asarray(x), return_counts=True)[1])
if __name__ == "__main__":
    p = ejemplos(1000); assert all(chequea(f(**p), **p) for k, f in VARIANTES.items() if k != "gpu-residente")
    print("OK ordena")
