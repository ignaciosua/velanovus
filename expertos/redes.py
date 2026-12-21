# Redes ONNX de los expertos: en la GPU (Vulkan, por WebGPU: NVIDIA, AMD o Intel) si la hay y la red lo pide; si no, en el CPU.
# En la GPU solo van redes fp32: en fp16 varias dan resultados malos sin avisar (el filtro de imágenes contestaba lo mismo a todo).
import glob, os, threading
import numpy as np
OCIO = 30   # segundos sin uso antes de soltar la memoria de la GPU (volver a cargar tarda menos de 1 s)
os.environ.setdefault("VK_LOADER_DRIVERS_DISABLE", "lvp*")   # llvmpipe es Vulkan por software: 6 veces más lento que usar el CPU directamente
_gpu = {"hay": os.environ.get("VELANOVUS_GPU", "1") != "0" and bool(glob.glob("/dev/dri/renderD*") or glob.glob("/dev/nvidia[0-9]*"))}; _candado = threading.RLock()   # una red a la vez en la GPU

def sesion(ruta, gpu=False, hilos=None):
    import onnxruntime as ort
    o = ort.SessionOptions(); o.log_severity_level = 3 if not gpu else 4; o.intra_op_num_threads = hilos or min(8, max(1, (os.cpu_count() or 2) // 2))
    if gpu: return ort.InferenceSession(ruta, o, providers=["WebGpuExecutionProvider", "CPUExecutionProvider"])
    return ort.InferenceSession(ruta, o, providers=["CPUExecutionProvider"], disabled_optimizers=["SimplifiedLayerNormFusion", "LayerNormFusion"])   # con ellas no abren las fp16

_vivas = []   # redes en la GPU
class Red:   # red(entrada=arreglo, ...) -> lista de salidas
    def __init__(s, ruta, gpu=False, hilos=None, salidas=None): s.ruta, s.gpu, s.hilos, s.salidas, s._s, s._t = ruta, gpu, hilos, salidas, None, None   # salidas: solo esas (las demás gastan memoria)
    @property
    def s(s):
        with _candado:
            if s._s is None:
                if s.gpu and _gpu["hay"]:
                    _suelta_otras()   # una red a la vez: la memoria es para el modelo de chat
                    try:
                        s._s = sesion(s.ruta, True, s.hilos)
                        if "WebGpuExecutionProvider" not in s._s.get_providers(): _gpu["hay"] = False
                    except Exception: s._s = None
                if s._s is None: s._s = sesion(s.ruta, False, s.hilos)
            return s._s
    def en_gpu(s): return "WebGpuExecutionProvider" in s.s.get_providers()
    def suelta(s):
        with _candado:
            s._s = None
            if s in _vivas: _vivas.remove(s)
    def __call__(s, **x):
        if not s.gpu: return s.s.run(s.salidas, x)
        with _candado:
            try: r = s.s.run(s.salidas, x)
            except Exception:
                if not s.en_gpu(): raise
                s.suelta(); _suelta_otras()   # sin memoria: con la GPU libre de las demás; si tampoco, esta vez en el CPU
                try: r = s.s.run(s.salidas, x)
                except Exception: s.suelta(); return sesion(s.ruta, False, s.hilos).run(s.salidas, x)
            if s in _vivas: _vivas.remove(s)
            _vivas.append(s)
            if s._t: s._t.cancel()
            s._t = threading.Timer(OCIO, s.suelta); s._t.daemon = True; s._t.start(); return r
def _suelta_otras():
    for r in list(_vivas): r.suelta()

MEDIA, DESV = (.485, .456, .406), (.229, .224, .225)   # ImageNet
def foto(x):   # ruta o arreglo -> HxWx3 uint8
    from PIL import Image, ImageOps
    if isinstance(x, (str, os.PathLike)): return np.asarray(ImageOps.exif_transpose(Image.open(x)).convert("RGB"))
    x = np.asarray(x); x = np.repeat(x[..., None], 3, 2) if x.ndim == 2 else x[..., :3]
    return x if x.dtype == np.uint8 else (np.clip(x, 0, 1) * 255 if x.max() <= 1 else x).astype(np.uint8)
def fotos(xs): return [foto(x) for x in ([xs] if isinstance(xs, (str, os.PathLike)) or isinstance(xs, np.ndarray) and xs.ndim in (2, 3) else xs)]
def cuadro(im, ancho, alto, media=MEDIA, desv=DESV, cubico=False):   # foto -> [1, 3, alto, ancho] float32 normalizado
    from PIL import Image
    x = np.asarray(Image.fromarray(im).resize((ancho, alto), Image.BICUBIC if cubico else Image.BILINEAR), np.float32) / 255
    return ((x - np.array(media, np.float32)) / np.array(desv, np.float32)).transpose(2, 0, 1)[None]
def estira(m, ancho, alto):   # mapa float32 HxW a otro tamaño
    import cv2; return cv2.resize(m, (ancho, alto), interpolation=cv2.INTER_LINEAR)
if __name__ == "__main__":   # con sesiones de mentira: una sola en la GPU, y GPU llena -> libera -> CPU
    class S:
        def __init__(s, ruta, gpu): s.g = gpu; s.ruta = ruta
        def get_providers(s): return ["WebGpuExecutionProvider"] if s.g else ["CPUExecutionProvider"]
        def run(s, _, x):
            if s.g and (s.ruta == "nunca" or s.ruta == "sola" and _vivas): raise RuntimeError("sin memoria")
            return ["gpu" if s.g else "cpu"]
    sesion = lambda ruta, gpu=False, hilos=None: S(ruta, gpu); _gpu["hay"] = True
    a, b, c = (Red(n, gpu=True) for n in "abc"); assert [a()[0], b()[0], c()[0]] == ["gpu"] * 3 and _vivas == [c] and a._s is None
    assert Red("sola", gpu=True)()[0] == "gpu" and len(_vivas) == 1 and Red("nunca", gpu=True)()[0] == "cpu" and Red("x")()[0] == "cpu"; print("ok redes")
