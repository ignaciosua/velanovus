# Experto EXTERNO busca_imagen: SigLIP 2 base (Apache-2.0, texto en muchos idiomas) en ONNX: texto e imágenes al mismo espacio de vectores.
import os, sys, threading
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Busqueda de imagenes por texto (SigLIP 2): dada una frase como 'perros en la playa' y unas fotos, las ordena de la que mas se parece a la que menos. Tambien da vectores de imagenes para agrupar fotos parecidas."
ENTRADA = {"imagenes": "imagenes adjuntas donde BUSCAR (arreglos HxWx3 RGB uint8 o rutas de archivo)", "consulta": "que buscar, en espanol u otro idioma (str)", "k": "cuantas devolver (opcional, 5)"}
SALIDA = "lista de (indice de la imagen, puntaje 0..1) de la mas a la menos parecida, hasta k"
POR_ELEMENTO = True
LADO, LARGO, ESCALA, SESGO = 224, 64, 112.669, -16.7717   # escala y sesgo aprendidos (logit_scale y logit_bias del modelo)
_m = {}; _carga = threading.Lock()
def _red():
    import modelos, redes; from tokenizers import Tokenizer
    with _carga:
        if not _m:
            t = Tokenizer.from_file(modelos.ruta("busca_imagen", "tokenizer.json")); t.enable_truncation(LARGO); t.enable_padding(length=LARGO, pad_id=0, pad_token="<pad>")
            _m.update(t=t, txt=redes.Red(modelos.ruta("busca_imagen", "text_model_fp16.onnx")), img=redes.Red(modelos.ruta("busca_imagen", "vision_model.onnx"), gpu=True))
    return _m
def _une(v): return v / np.linalg.norm(v, axis=-1, keepdims=True)
def vec_imagenes(imagenes):
    import redes; r = _red()["img"]; return _une(np.concatenate([r(pixel_values=redes.cuadro(i, LADO, LADO, (.5,) * 3, (.5,) * 3))[1] for i in redes.fotos(imagenes)]).astype(np.float32))
def vec_textos(textos):
    m = _red(); return _une(np.concatenate([m["txt"](input_ids=np.array([m["t"].encode(t.lower()).ids], np.int64))[1] for t in textos]).astype(np.float32))
def puntajes(T, I): return 1 / (1 + np.exp(-(T @ I.T * ESCALA + SESGO)))   # probabilidad de que el texto y la imagen vayan juntos
def usa(imagenes, consulta, k=5):
    P = puntajes(vec_textos([consulta]), vec_imagenes(imagenes))[0]; return [(int(i), round(float(P[i]), 4)) for i in np.argsort(-P)[:int(k)]]
if __name__ == "__main__":
    import cv2
    c, t = (np.full((224, 224, 3), 255, np.uint8) for _ in range(2)); cv2.circle(c, (112, 112), 70, (220, 20, 20), -1); cv2.fillPoly(t, [np.array([[112, 30], [30, 190], [194, 190]])], (20, 60, 220))
    assert usa([c, t], "un triángulo azul", 1)[0][0] == 1 and usa([c, t], "a red circle", 1)[0][0] == 0; print("ok busca_imagen")
