# Experto EXTERNO genera_3d: los modelos 3D ligeros (GLB, 20 mil triángulos) que el catálogo no tiene, para escenas y juegos. Lo pide el servidor; el motor es el de modelo_3d.
import os, sys
sys.path[:0] = [p for p in (os.path.dirname(os.path.abspath(__file__)),) if p not in sys.path]
import modelo_3d as M3
def usa(descripciones, alto=1.0, guarda=None, jaula=None, semilla=0):   # -> ruta del GLB por objeto; "" el que no salió
    n = [descripciones] if isinstance(descripciones, str) else list(descripciones)
    if not M3.disponible(): raise RuntimeError(M3.NO_ESTA)
    r = M3.arma(M3.dibuja(n, jaula, semilla), alto if isinstance(alto, (list, tuple)) else [alto] * len(n), False, False, M3.carpeta(guarda, jaula), n)
    for x in r:
        if x: os.remove(x[1])   # las vistas solo hacen falta cuando la persona pidió el modelo
    return [x[0] if x else "" for x in r]
