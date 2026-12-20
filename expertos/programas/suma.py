# Experto PROGRAMA: suma exacta de enteros. Par convencional del experto modelo "aritmetica": si los numeros ya estan extraidos
# como parametros, el orquestador llama a este (exacto, sin modelo); si vienen en texto libre, al modelo.
# Contrato (programa.py lo exige): DESCRIPCION, ENTRADA, SALIDA, VARIANTES {nombre: funcion}, ejemplos(n), chequea(salida, **params).
import numpy as np
DESCRIPCION = "Suma exacta de pares de enteros. Usar cuando los numeros ya estan como parametros (no hace falta un modelo)."
ENTRADA = {"a": "lista o arreglo de enteros", "b": "lista o arreglo de enteros del mismo largo"}
SALIDA = "arreglo de enteros a + b"
PERFIL = "paralelo-datos"   # el mismo trabajo, independiente, por elemento (map): limitado por memoria

def cpu_python(a, b): return [x + y for x, y in zip(a, b)]
def cpu_numpy(a, b): return np.add(np.asarray(a, np.int64), np.asarray(b, np.int64))
VARIANTES = {"cpu-python": cpu_python, "cpu-numpy": cpu_numpy}

def ejemplos(n, semilla=0):
    r = np.random.default_rng(semilla); return dict(a=r.integers(0, 10**9, n), b=r.integers(0, 10**9, n))
def chequea(salida, a, b): return bool(np.array_equal(np.asarray(salida, np.int64), np.asarray(a, np.int64) + np.asarray(b, np.int64)))

if __name__ == "__main__":
    p = ejemplos(5); assert all(chequea(f(**p), **p) for k, f in VARIANTES.items() if k != "gpu-residente"); print("OK suma", p["a"][:2], "+", p["b"][:2])
