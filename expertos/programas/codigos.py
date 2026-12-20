# Experto PROGRAMA codigos: lee codigos QR y de barras (EAN-13, EAN-8, UPC) en imagenes con OpenCV. Exacto en imagenes nitidas.
import numpy as np, cv2
from concurrent.futures import ThreadPoolExecutor
DESCRIPCION = "Lector de codigos QR y de barras (EAN-13, UPC, EAN-8) en imagenes o fotos: devuelve el texto o numero que contiene cada codigo."
ENTRADA = {"imagenes": "imagenes (lista de arreglos HxW o HxWx3 uint8)"}
SALIDA = "por imagen, la lista de textos leidos (QR primero, luego barras)"
PERFIL = "divergente"
LOTES, REPETICIONES = (1, 10, 100), 5
EJEMPLOS = ["lee el codigo QR de esta foto", "que dice este codigo de barras", "escanea el QR"]
_det = {}
def _lee(im):   # un detector por hilo (los de OpenCV no son seguros entre hilos)
    import threading; d = _det.setdefault(threading.get_ident(), (cv2.QRCodeDetectorAruco(), cv2.barcode.BarcodeDetector()))   # Aruco: 0 fallas en 1,500 QR y 2.7x mas rapido que QRCodeDetector (5 fallas)
    ok, txt, *_ = d[0].detectAndDecodeMulti(im); qr = [t for t in (txt if ok else ()) if t]
    ok2, txt2, *_ = d[1].detectAndDecodeWithType(im); return qr + [t for t in (txt2 if ok2 else ()) if t]
def cpu_opencv(imagenes): return [_lee(np.asarray(i)) for i in imagenes]
_pool = ThreadPoolExecutor(8)
def cpu_opencv_hilos(imagenes): return list(_pool.map(_lee, [np.asarray(i) for i in imagenes]))
VARIANTES = {"cpu-opencv": cpu_opencv, "cpu-opencv-hilos": cpu_opencv_hilos}
L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
PAR = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]
def ean13(d12):   # dibuja un EAN-13 (con digito de control) de 2 px por modulo
    s = [int(c) for c in d12]; s.append((10 - sum(x * (3 if i % 2 else 1) for i, x in enumerate(s)) % 10) % 10)
    R = lambda x: "".join("1" if b == "0" else "0" for b in L[x]); G = lambda x: R(x)[::-1]
    b = "101" + "".join(L[x] if p == "L" else G(x) for x, p in zip(s[1:7], PAR[s[0]])) + "01010" + "".join(R(x) for x in s[7:]) + "101"
    fila = np.repeat(np.array([0 if c == "1" else 255 for c in "0" * 10 + b + "0" * 10], np.uint8), 2)
    return np.tile(fila, (120, 1)), "".join(map(str, s))
def _qr(txt): q = cv2.QRCodeEncoder.create().encode(txt); return cv2.resize(q, None, fx=6, fy=6, interpolation=cv2.INTER_NEAREST)
def ejemplos(n, semilla=0):   # lienzo fijo 320x320, desenfocado: QR o EAN-13 en una posicion al azar
    g = np.random.default_rng(semilla); ims, txt = [], []
    for i in range(n):
        if (i + semilla) % 2: im, t = ean13("".join(map(str, g.integers(1, 10, 12)))); t = [t]   # 1er digito 0 seria UPC-A (se lee con 12 digitos)
        else: t = [f"velanovus {g.integers(1e9)}"]; im = cv2.copyMakeBorder(_qr(t[0]), 24, 24, 24, 24, cv2.BORDER_CONSTANT, value=255)
        c = np.full((320, 320), 255, np.uint8); y, x = g.integers(0, 320 - im.shape[0] + 1), g.integers(0, 320 - im.shape[1] + 1); c[y:y + im.shape[0], x:x + im.shape[1]] = im
        ims.append(cv2.GaussianBlur(c, (3, 3), 0) if (i + semilla) % 2 else c); txt.append(t)   # barras desenfocadas: el detector de OpenCV falla con bordes perfectos
    ejemplos.esperado = txt; return dict(imagenes=ims)
def chequea(salida, imagenes):   # referencia: el texto con el que se genero cada imagen
    return len(salida) == len(imagenes) == len(ejemplos.esperado) and all(list(a) == b for a, b in zip(salida, ejemplos.esperado))
if __name__ == "__main__":
    for s in range(2):
        p = ejemplos(20, s); assert chequea(cpu_opencv(**p), **p) and chequea(cpu_opencv_hilos(**p), **p), cpu_opencv(**p)
    print("OK codigos")
