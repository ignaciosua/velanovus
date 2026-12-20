# Experto EXTERNO profundidad: Depth Anything V2 Small (24.8M, Apache-2.0) en ONNX.
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Estimacion de profundidad (Depth Anything V2): a partir de una foto dice que tan cerca o lejos esta cada parte de la imagen (mapa de profundidad relativa)."
ENTRADA = {"imagenes": "imagenes adjuntas a ANALIZAR (arreglos HxWx3 RGB uint8 o rutas de archivo)"}
SALIDA = "por imagen un mapa HxW float32 en 0..1 (1 = mas cerca)"
POR_ELEMENTO = True
LADO = 518
_m = {}
def usa(imagenes):
    import modelos, redes; out = []
    if not _m: _m["r"] = redes.Red(modelos.ruta("profundidad", "model.onnx"), gpu=True)
    for im in redes.fotos(imagenes):
        d = redes.estira(_m["r"](pixel_values=redes.cuadro(im, LADO, LADO, cubico=True))[0][0], im.shape[1], im.shape[0])
        out.append(((d - d.min()) / (d.max() - d.min() + 1e-6)).astype(np.float32))
    return out
if __name__ == "__main__":
    y, x = np.mgrid[0:240, 0:320]; im = np.repeat((y[..., None] * 255 // 240).astype(np.uint8), 3, 2); im[160:200, 130:190] = (200, 30, 30)
    d = usa([im])[0]; assert d.shape == (240, 320) and d.dtype == np.float32 and d.min() == 0 and d[200:].mean() > d[:40].mean(); print("ok profundidad")   # el piso está más cerca que el horizonte
