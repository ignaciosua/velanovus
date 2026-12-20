# Experto EXTERNO segmenta: SAM 2.1 tiny (Apache-2.0) en ONNX: máscara exacta de cada objeto. Sin cajas, primero los objetos (D-FINE) y una máscara por cada uno.
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Segmentacion de objetos (SAM 2.1): recorta con precision cada objeto de una foto (mascara pixel a pixel) para quitar el fondo, aislar una persona o medir el area de algo."
ENTRADA = {"imagenes": "imagenes adjuntas a SEGMENTAR (arreglos HxWx3 RGB uint8 o rutas de archivo)", "cajas": "por imagen las cajas [x1, y1, x2, y2] a recortar (opcional; si no, se detectan los objetos)"}
SALIDA = "por imagen una lista de (clase, mascara HxW bool)"
POR_ELEMENTO = True
LADO = 1024
_m = {}
def _redes():
    import modelos, redes
    if not _m:
        _m["dec"] = redes.Red(modelos.ruta("segmenta", "prompt_encoder_mask_decoder.onnx")); _m["enc"] = redes.Red(modelos.ruta("segmenta", "vision_encoder.onnx"), gpu=True)
    return _m["enc"], _m["dec"]
def usa(imagenes, cajas=None):
    import redes, objetos
    ims = redes.fotos(imagenes); enc, dec = _redes(); out = []
    if cajas is None: det = objetos.usa(ims, confianza=0.65); cajas = [[b for _, _, b in d] for d in det]; clases = [[c for c, _, _ in d] for d in det]
    else: cajas = [cajas] if len(cajas) == 4 and np.ndim(cajas[0]) == 0 else cajas; cajas = [cajas] if len(ims) == 1 and cajas and np.ndim(cajas[0]) == 1 else cajas; clases = [["objeto"] * len(c) for c in cajas]
    for im, cj, cl in zip(ims, cajas, clases):
        if not len(cj): out.append([]); continue
        h, w = im.shape[:2]; E = enc(pixel_values=redes.cuadro(im, LADO, LADO)); b = np.array(cj, np.float32).reshape(1, -1, 4) * np.array([LADO / w, LADO / h] * 2, np.float32)
        s, m, _ = dec(input_points=np.zeros((1, 1, 0, 2), np.float32), input_labels=np.zeros((1, 1, 0), np.int64), input_boxes=b, **{f"image_embeddings.{i}": e for i, e in enumerate(E)})
        out.append([(c, redes.estira(m[0, k, int(s[0, k].argmax())], w, h) > 0) for k, c in enumerate(cl)])
    return out
if __name__ == "__main__":
    im = np.full((300, 400, 3), 230, np.uint8); im[100:200, 150:300] = (200, 20, 20)
    c, m = usa([im], [[[140, 90, 310, 210]]])[0][0]; v = np.zeros_like(m); v[100:200, 150:300] = True
    assert m.shape == (300, 400) and (m & v).sum() / (m | v).sum() > .9; print("ok segmenta")
