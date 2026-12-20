# Experto EXTERNO mejora_imagen: quita el fondo (BiRefNet_lite, MIT, en el CPU: su decodificador no cabe en WebGPU) y escala x4 (Real-ESRGAN x4plus, BSD-3, en la GPU si la hay).
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Mejora imagenes: quita el fondo de una foto (recorta la persona u objeto principal, PNG transparente) o aumenta la resolucion de imagenes chicas o pixeladas, a Full HD, y las que ya son Full HD a 4K (super resolucion)."
ENTRADA = {"imagenes": "imagenes ADJUNTAS (arreglos HxWx3 uint8 o rutas de archivo)", "op": "'quita_fondo' o 'escala'", "guarda": "carpeta donde guardar los PNG (opcional; si no, se devuelven los arreglos)"}
SALIDA = "por imagen un arreglo RGBA (quita_fondo) o RGB mas grande: 1920 px de lado, o 3840 si ya media mas de 1440 (escala), o la ruta del PNG si se dio guarda"
POR_ELEMENTO = True
LADO, MOSAICO, MARGEN, FULL_HD, UHD = 1024, 128, 16, 1920, 3840   # mosaicos de 128: 0.5 GB de GPU (con 256, 2 GB y no es más rápido)
_m = {}
def _red(n, archivo, gpu=False):
    import modelos, redes
    if n not in _m: _m[n] = redes.Red(modelos.ruta(n, archivo), gpu=gpu)
    return _m[n]
def mascara(im):
    import redes
    p = _red("sin_fondo", "model.onnx")(input_image=redes.cuadro(im, LADO, LADO))[0][0, 0]
    return redes.estira(p if 0 <= p.min() and p.max() <= 1 else 1 / (1 + np.exp(-p)), im.shape[1], im.shape[0])
def escala(im, t=MOSAICO, m=MARGEN):   # x4 por mosaicos con margen, todos del mismo tamaño: memoria acotada para cualquier foto
    r = _red("escala", "escala.onnx", True); H, W = im.shape[:2]; y = np.empty((H * 4, W * 4, 3), np.uint8)
    x = np.pad(im, ((m, m + -H % t), (m, m + -W % t), (0, 0)), "symmetric").astype(np.float32).transpose(2, 0, 1)[None] / 255
    for i in range(0, H, t):
        for j in range(0, W, t):
            o = r(x=np.ascontiguousarray(x[:, :, i:i + t + 2 * m, j:j + t + 2 * m]))[0][0, :, m * 4:(m + min(t, H - i)) * 4, m * 4:(m + min(t, W - j)) * 4]
            y[i * 4:(i + t) * 4, j * 4:(j + t) * 4] = (np.clip(o, 0, 1) * 255).round().astype(np.uint8).transpose(1, 2, 0)
    return y
def _reduce(i, lado):
    from PIL import Image; f = lado / max(i.shape[:2])
    return i if f >= 1 else np.asarray(Image.fromarray(i).resize((round(i.shape[1] * f), round(i.shape[0] * f)), Image.LANCZOS))
def _amplia(i):   # al escalón que sigue, por el lado largo: hasta 1440 px -> Full HD; más -> 4K; la que ya es 4K se queda igual
    lado = max(i.shape[:2])
    if lado >= UHD: return i
    if lado > 1440: return _reduce(escala(i), UHD)
    o = _reduce(escala(i), FULL_HD); h, w = o.shape[:2]; c = [(n - 1080) // 2 if 1080 < n <= 1092 else 0 for n in (h, w)]   # casi 16:9 (el motor dibuja 1360x768): 1080 exactos
    return o[c[0]:c[0] + (1080 if c[0] or h == 1081 else h), c[1]:c[1] + (1080 if c[1] or w == 1081 else w)]
def usa(imagenes, op="quita_fondo", guarda=None):
    import modelos, redes
    n = {"quita_fondo": "sin_fondo", "escala": "escala"}.get(op)
    if n is None: raise ValueError(f"mejora_imagen: op debe ser 'quita_fondo' o 'escala', no {op!r}")
    if not modelos.instalado(n): raise RuntimeError(f"falta el modelo: ./scripts/models get {n}")
    ims = redes.fotos(imagenes)
    out = [np.dstack([i, (np.clip(mascara(i), 0, 1) * 255).round().astype(np.uint8)]) if op == "quita_fondo" else _amplia(i) for i in ims]
    if not guarda: return out
    from PIL import Image; import programas.archivos as A
    os.makedirs(A._escribe_ok(guarda), exist_ok=True); rutas = []
    for k, o in enumerate(out):
        b = os.path.splitext(os.path.basename(imagenes[k]))[0] if isinstance(imagenes, list) and isinstance(imagenes[k], str) else f"imagen{k}"
        r = A._libre(f"{guarda}/{b}_{op}.png"); Image.fromarray(o).save(r); rutas.append(r)
    return rutas
if __name__ == "__main__":
    import cv2, modelos
    im = np.full((300, 400, 3), 235, np.uint8); cv2.circle(im, (200, 150), 80, (180, 40, 30), -1)
    if modelos.instalado("sin_fondo"): a = usa([im])[0]; assert a.shape == (300, 400, 4) and a[150, 200, 3] > 200 and a[10, 10, 3] < 50, (a[150, 200], a[10, 10])
    if modelos.instalado("escala"):
        e = usa([im], "escala")[0]; r = cv2.resize(im, None, fx=4, fy=4, interpolation=cv2.INTER_CUBIC); assert e.shape == (1200, 1600, 3) and np.corrcoef(e.ravel(), r.ravel())[0, 1] > .97, np.corrcoef(e.ravel(), r.ravel())
        g = usa([np.full((540, 960, 3), 90, np.uint8), np.full((768, 1360, 3), 90, np.uint8), np.zeros((1080, 1920, 3), np.uint8), np.zeros((2160, 3840, 3), np.uint8)], "escala"); assert [x.shape[:2] for x in g] == [(1080, 1920), (1080, 1920), (2160, 3840), (2160, 3840)], [x.shape for x in g]
    print("ok mejora_imagen")
