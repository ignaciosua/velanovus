# Experto EXTERNO ocr: PP-OCRv6 small (Apache-2.0) en ONNX: una red encuentra los renglones y otra los lee. Preparación y cajas como en RapidOCR.
import os, sys, threading
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Lectura de texto en imagenes (OCR, PP-OCRv6): lee lo que esta escrito en una foto, captura de pantalla, documento escaneado, letrero o ticket y devuelve el texto."
ENTRADA = {"imagenes": "imagenes adjuntas a LEER (arreglos HxWx3 o HxW uint8, o rutas de archivo)", "cajas": "True: ademas la caja y la confianza de cada renglon (opcional)",
           "fracciones": "True: las fracciones apiladas (2 sobre 3) salen como (2)/(3) (problemas de matematicas en una foto; opcional)"}
SALIDA = "por imagen el texto leido (str); con cajas=True, por imagen una lista de (texto, caja 4x2, confianza)"
POR_ELEMENTO = True
_m = {}; _carga = threading.Lock()
def _redes():
    import modelos, redes
    with _carga:
        if not _m:
            _m["det"] = redes.Red(modelos.ruta("ocr", "det.onnx")); r = _m["rec"] = redes.Red(modelos.ruta("ocr", "rec.onnx"))   # en el CPU: 0.17 s por página
            _m["abc"] = ["", *r.s.get_modelmeta().custom_metadata_map["character"].split("\n"), " "]   # 0: el blanco de CTC
    return _m["det"], _m["rec"], _m["abc"]
def _orden(p):   # 4 esquinas -> arriba izq., arriba der., abajo der., abajo izq.
    p = p[np.argsort(p[:, 0], kind="stable")]; i, d = p[:2][np.argsort(p[:2, 1])], p[2:][np.argsort(p[2:, 1])]; return np.array([i[0], d[0], d[1], i[1]], np.float32)
def cajas_de(P, ancho, alto, umbral=.3, minimo=.5, crece=1.6):   # mapa de probabilidad -> cajas en pixeles de la foto, en orden de lectura
    import cv2
    h, w = P.shape; C, _ = cv2.findContours(cv2.dilate((P > umbral).astype(np.uint8), np.ones((2, 2), np.uint8)) * 255, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE); out = []
    for c in C[:1000]:
        (cx, cy), (a, b), g = cv2.minAreaRect(c)
        if min(a, b) < 3: continue
        p = cv2.boxPoints(((cx, cy), (a, b), g)); x0, y0 = np.maximum(np.floor(p.min(0)).astype(int), 0); x1, y1 = np.minimum(np.ceil(p.max(0)).astype(int), (w - 1, h - 1)); m = np.zeros((y1 - y0 + 1, x1 - x0 + 1), np.uint8)
        cv2.fillPoly(m, [(p - (x0, y0)).astype(np.int32)], 1)
        if not m.any() or P[y0:y1 + 1, x0:x1 + 1][m > 0].mean() < minimo: continue
        e = 2 * a * b * crece / (2 * (a + b))   # la caja crece lo mismo por cada lado (área * 1.6 / perímetro)
        q = np.clip(np.round(_orden(cv2.boxPoints(((cx, cy), (a + e, b + e), g))) / (w, h) * (ancho, alto)), 0, (ancho, alto)).astype(np.float32)
        if np.linalg.norm(q[0] - q[1]) > 3 and np.linalg.norm(q[0] - q[3]) > 3: out.append(q)
    out.sort(key=lambda q: q[0, 1]); ren, y = 0, None; K = []
    for q in out: ren += y is not None and q[0, 1] - y >= 10; y = q[0, 1]; K.append((ren, q[0, 0]))
    return [out[i] for i in sorted(range(len(out)), key=lambda i: K[i])]
def _recorte(im, q):
    import cv2
    w, h = (max(1, int(max(np.linalg.norm(a), np.linalg.norm(b)))) for a, b in ((q[0] - q[1], q[2] - q[3]), (q[0] - q[3], q[1] - q[2])))
    c = cv2.warpPerspective(im, cv2.getPerspectiveTransform(q, np.array([[0, 0], [w, 0], [w, h], [0, h]], np.float32)), (w, h), borderMode=cv2.BORDER_REPLICATE, flags=cv2.INTER_CUBIC)
    return c
def lee(im):   # foto RGB -> [(texto, caja 4x2, confianza)]
    import cv2
    det, rec, abc = _redes(); H, W = im.shape[:2]; f = min(1, 2000 / max(H, W)); f = f * max(1, 736 / max(1, min(H, W) * f)) if min(H, W) * f < 736 else f
    f = min(f, 4000 / max(H, W)); h, w = (max(32, round(v * f / 32) * 32) for v in (H, W)); n = lambda x: (x.astype(np.float32) / 127.5 - 1).transpose(2, 0, 1); bgr = np.ascontiguousarray(im[..., ::-1])
    B = cajas_de(det(x=n(cv2.resize(bgr, (w, h)))[None])[0][0, 0], W, H); R = [_recorte(bgr, q) for q in B]
    for i in [i for i, c in enumerate(R) if c.shape[0] >= 1.5 * c.shape[1]]: B.append(B[i]); R.append(np.rot90(R[i], -1)); R[i] = np.rot90(R[i])   # texto de lado: en los dos sentidos
    out = [None] * len(R)
    for idx in (lambda o: [o[i:i + 6] for i in range(0, len(o), 6)])(sorted(range(len(R)), key=lambda i: R[i].shape[1] / R[i].shape[0])):
        an = max(320, *(int(np.ceil(48 * R[i].shape[1] / R[i].shape[0])) for i in idx)); X = np.zeros((len(idx), 3, 48, an), np.float32)
        for k, i in enumerate(idx): a = min(an, int(np.ceil(48 * R[i].shape[1] / R[i].shape[0]))); X[k, :, :, :a] = n(cv2.resize(R[i], (a, 48)))
        P = rec(x=X)[0]
        for k, i in enumerate(idx):
            t = P[k].argmax(1); ok = (t != 0) & np.r_[True, t[1:] != t[:-1]]; out[i] = ("".join(abc[c] for c in t[ok]), B[i], float(P[k].max(1)[ok].mean()) if ok.any() else 0.)
    mejor = {}
    for x in out: k = x[1].tobytes(); mejor[k] = max(mejor.get(k, x), x, key=lambda y: y[2])
    return [x for x in mejor.values() if x[2] >= .5 and x[0].strip()]
def fraccion(im, b, alto):   # caja mucho mas alta que un renglon con poco texto: fraccion apilada; se lee la mitad de arriba y la de abajo
    xs, ys = [p[0] for p in b], [p[1] for p in b]; x0, x1, y0, y1 = int(min(xs)), int(max(xs)) + 1, int(min(ys)), int(max(ys)) + 1
    if float(np.linalg.norm(np.asarray(b[3]) - np.asarray(b[0]))) < 1.6 * alto or x1 - x0 > 3 * (y1 - y0): return None
    m = (y0 + y1) // 2; partes = []
    for a, z in ((y0, m - 2), (m + 2, y1)):   # sin la raya de en medio
        c = np.full((z - a + 40, x1 - x0 + 40, 3), 255, np.uint8); c[20:-20, 20:-20] = im[a:z, x0:x1, :3]
        c = np.repeat(np.repeat(c, 2, 0), 2, 1); t = " ".join(x for x, _, _ in lee(c)).strip(" |-_—")   # al doble: un solo caracter no se detecta chico
        if not t: return None
        partes.append(t if len(t) == 1 or t.isdigit() else f"({t})")
    return "/".join(p.lower() if len(p) == 1 else p for p in partes)

def con_fracciones(im, R):   # el texto de la pagina con cada fraccion apilada como a/b
    T, B = [t for t, _, _ in R], [np.asarray(b) for _, b, _ in R]
    if not T: return ""
    alto = float(np.linalg.norm(B[max(range(len(T)), key=lambda k: len(T[k]))][3] - B[max(range(len(T)), key=lambda k: len(T[k]))][0]))   # el renglon con mas texto (girado tambien: lado de la caja, no su alto en y)
    return " ".join((len(t) <= 8 and fraccion(im, b, alto)) or t for t, b in zip(T, B))


def usa(imagenes, cajas=False, fracciones=False):
    import redes; out = []
    for im in redes.fotos(imagenes):
        R = lee(im); out.append([(t, b.tolist(), s) for t, b, s in R] if cajas else con_fracciones(im, R) if fracciones else " ".join(t for t, _, _ in R))
    return out
if __name__ == "__main__":
    from PIL import Image, ImageDraw, ImageFont
    L = ["El niño comió piñones en la montaña.", "¿Cuántos años tenía la señora García?", "Total: $1,234.50 el 19/12/2026"]
    try: f = ImageFont.truetype("DejaVuSans.ttf", 32)
    except OSError: f = ImageFont.load_default(34); L[:2] = ["The quick brown fox jumps over", "a lazy dog in the yard"]   # la de Pillow no tiene acentos
    im = Image.new("RGB", (900, 260), "white"); d = ImageDraw.Draw(im)
    for k, l in enumerate(L): d.text((30, 30 + 70 * k), l, fill="black", font=f)
    a = np.asarray(im); C = usa([a], cajas=True)[0]; assert len(C) == 3, C
    import difflib; s = difflib.SequenceMatcher(None, usa([a])[0], " ".join(L)).ratio(); assert s > .95, usa([a]); assert usa([np.full((90, 90, 3), 255, np.uint8)]) == [""]; print("ok ocr")
