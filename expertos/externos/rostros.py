# Experto EXTERNO rostros: YuNet (MIT, OpenCV Zoo): detecta caras (caja y 5 puntos). Solo DETECTA, no identifica a nadie.
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Deteccion de caras (YuNet): encuentra los rostros en una foto (caja y puntos de ojos, nariz y boca) para difuminarlos, contarlos o recortarlos. No reconoce quien es."
ENTRADA = {"imagenes": "imagenes adjuntas a ANALIZAR (arreglos HxWx3 RGB uint8 o rutas de archivo)", "confianza": "puntaje minimo (opcional, 0.9)"}
SALIDA = "por imagen una lista de (confianza, caja [x1, y1, x2, y2], 5 puntos [[x, y], ...]) en pixeles"
POR_ELEMENTO = True
LADO = 640
def usa(imagenes, confianza=0.9):
    import cv2, modelos, redes; out = []
    det = cv2.FaceDetectorYN.create(modelos.ruta("rostros", "face_detection_yunet_2023mar.onnx"), "", (LADO, LADO), float(confianza), 0.3, 5000)
    for im in redes.fotos(imagenes):
        h, w = im.shape[:2]; e = LADO / max(h, w); tw, th = max(1, round(w * e)), max(1, round(h * e)); det.setInputSize((tw, th))
        _, f = det.detect(cv2.resize(np.ascontiguousarray(im[..., ::-1]), (tw, th)))
        out.append([] if f is None else [(round(float(c[14]), 3), [round(float(v) / e, 1) for v in (c[0], c[1], c[0] + c[2], c[1] + c[3])], (c[4:14].reshape(5, 2) / e).round(1).tolist()) for c in f])
    return out
if __name__ == "__main__": assert usa([np.full((200, 300, 3), 127, np.uint8)]) == [[]]; print("ok rostros")
