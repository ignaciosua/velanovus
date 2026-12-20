# Experto EXTERNO objetos: D-FINE-S (10M, Apache-2.0) en ONNX: 80 clases comunes, en el CPU (~90 ms por foto; su decodificador no corre en WebGPU).
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Deteccion de objetos en imagenes (D-FINE, 80 clases: personas, autos, perros, sillas, celulares...): encuentra que objetos hay en una foto y donde estan (cajas)."
ENTRADA = {"imagenes": "imagenes adjuntas a ANALIZAR (arreglos HxWx3 RGB uint8 o rutas de archivo)", "confianza": "confianza minima (opcional, 0.5)"}
SALIDA = "por imagen una lista de (clase, confianza, caja [x1, y1, x2, y2] en pixeles)"
POR_ELEMENTO = True
LADO = 640
NOMBRES = ["person", "bicycle", "car", "motorcycle", "airplane", "bus", "train", "truck", "boat", "traffic light", "fire hydrant", "stop sign",
           "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella",
           "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard", "sports ball", "kite", "baseball bat", "baseball glove", "skateboard",
           "surfboard", "tennis racket", "bottle", "wine glass", "cup", "fork", "knife", "spoon", "bowl", "banana", "apple", "sandwich", "orange",
           "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair", "couch", "potted plant", "bed", "dining table", "toilet", "tv", "laptop",
           "mouse", "remote", "keyboard", "cell phone", "microwave", "oven", "toaster", "sink", "refrigerator", "book", "clock", "vase", "scissors",
           "teddy bear", "hair drier", "toothbrush"]
_m = {}
def _red():
    import modelos, redes
    if not _m: _m["r"] = redes.Red(modelos.ruta("objetos", "model.onnx"))
    return _m["r"]
def usa(imagenes, confianza=0.5):
    import redes; out = []
    for im in redes.fotos(imagenes):
        h, w = im.shape[:2]; l, b = _red()(pixel_values=redes.cuadro(im, LADO, LADO, (0, 0, 0), (1, 1, 1))); p = 1 / (1 + np.exp(-l[0])); D = []
        for q, c in np.argwhere(p >= float(confianza)):
            cx, cy, bw, bh = b[0, q]; D.append((NOMBRES[c], round(float(p[q, c]), 3), [round(float(v), 1) for v in ((cx - bw / 2) * w, (cy - bh / 2) * h, (cx + bw / 2) * w, (cy + bh / 2) * h)]))
        out.append(sorted(D, key=lambda d: -d[1]))
    return out

COLORES = [(230, 57, 70), (42, 157, 143), (244, 162, 97), (69, 123, 157), (131, 56, 236), (255, 190, 11), (58, 134, 255), (251, 86, 7)]
def dibuja(im, dets):
    from PIL import Image, ImageDraw, ImageFont
    p = Image.fromarray(np.asarray(im)[..., :3].astype(np.uint8)); g = ImageDraw.Draw(p); a = max(2, round(max(p.size) / 300))
    try: f = ImageFont.load_default(size=max(12, a * 6))
    except TypeError: f = ImageFont.load_default()
    clases = sorted({c for c, _, _ in dets})
    for c, s, (x1, y1, x2, y2) in dets:
        col = COLORES[clases.index(c) % len(COLORES)]; g.rectangle([x1, y1, x2, y2], outline=col, width=a)
        t = f"{c} {s:.0%}"; l, tp, rr, b = g.textbbox((x1, y1), t, font=f); y = y1 - (b - tp) - 2 * a if y1 - (b - tp) - 2 * a >= 0 else y1
        g.rectangle([x1, y, x1 + rr - l + 2 * a, y + b - tp + 2 * a], fill=col); g.text((x1 + a, y + a - tp + y1), t, fill=(255, 255, 255), font=f)
    return np.asarray(p)

if __name__ == "__main__":
    r = usa(np.full((300, 400, 3), 200, np.uint8)); assert r == [[]], r
    d = dibuja(np.zeros((100, 100, 3), np.uint8), [("dog", .9, [10, 30, 60, 80])]); assert d.shape == (100, 100, 3) and d.any(); print("ok objetos")
