import numpy as np
DESCRIPCION = "Promedio (media aritmetica) de una lista de numeros."
ENTRADA = {"x": "lista de numeros"}
SALIDA = "el promedio (un numero)"
PERFIL = "divide-y-venceras"   # una reduccion
POR_ELEMENTO = False           # promedia toda la lista: no se juntan listas de peticiones distintas
def cpu_python(x): return sum(x) / len(x)
def cpu_numpy(x): return float(np.mean(np.asarray(x, np.float64)))
VARIANTES = {"cpu-python": cpu_python, "cpu-numpy": cpu_numpy}
def ejemplos(n, semilla=0): return dict(x=np.random.default_rng(semilla).integers(-10**6, 10**6, n))
def chequea(salida, x): return bool(np.isclose(float(np.asarray(salida)), np.asarray(x, np.float64).sum() / len(x), rtol=1e-9, atol=1e-9))
if __name__ == "__main__":
    p = ejemplos(1000); assert all(chequea(f(**p), **p) for k, f in VARIANTES.items() if k != "gpu-residente") and chequea(cpu_python([2, 4, 9]), x=[2, 4, 9]) and cpu_python([2, 4, 9]) == 5
    print("OK promedio")
