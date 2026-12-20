# Experto EXTERNO reordena: mMiniLMv2-L12 (cross-encoder multilingüe, Apache-2.0) en ONNX. Lee juntos la pregunta y cada texto: acierta más que comparar vectores.
import os, sys, threading, numpy as np
DESCRIPCION = "Reordenar resultados de busqueda por relevancia (cross-encoder multilingue): dada una pregunta y una lista de textos, los ordena del mas al menos relevante. Mejora la busqueda de vectores."
ENTRADA = {"consulta": "la pregunta o busqueda (str)", "textos": "textos candidatos a ORDENAR, adjuntos o en la peticion (lista de str: datos o texto)"}
SALIDA = "lista de (indice del texto, puntaje) del mas al menos relevante"
POR_ELEMENTO = False
PESO = 0.5
_m = {}; _carga = threading.Lock()
def _modelo():
    with _carga:
        if not _m:
            import modelos, redes; from tokenizers import Tokenizer
            t = Tokenizer.from_file(modelos.ruta("reordena", "tokenizer.json")); t.enable_truncation(512); t.enable_padding(pad_id=1, pad_token="<pad>")
            _m["r"] = redes.Red(modelos.ruta("reordena", "model.onnx"), gpu=True); _m["t"] = t
    return _m["t"], _m["r"]
def puntajes(pares, lote=16):
    t, r = _modelo(); orden = sorted(range(len(pares)), key=lambda i: len(pares[i][0]) + len(pares[i][1])); out = np.zeros(len(pares), np.float32)
    for j in range(0, len(pares), lote):
        idx = orden[j:j + lote]; b = t.encode_batch([tuple(pares[i]) for i in idx])
        out[idx] = r(input_ids=np.array([x.ids for x in b], np.int64), attention_mask=np.array([x.attention_mask for x in b], np.int64))[0][:, 0]
    return out
def usa(consulta, textos, lote=16):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import vectores, llm; textos = llm.textos(textos)
    p = puntajes([(consulta, x) for x in textos], lote); v = (vectores.usa([consulta], "consulta", crudo=True) @ vectores.usa(textos, crudo=True).T)[0]
    z = lambda a: (a - a.mean()) / (a.std() + 1e-6) if len(a) > 1 else a * 0; f = PESO * z(p) + (1 - PESO) * z(v)
    return sorted([(i, round(float(x), 3)) for i, x in enumerate(f)], key=lambda x: -x[1])
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import time
    T = ["La garantía cubre defectos de fábrica.", "El horario de la tienda es de 9 a 18 h.", "La garantía vence dos años después de la compra.", "Para comprar, agregue el producto al carrito."]
    r = usa("¿Cuándo termina la garantía?", T); assert r[0][0] == 2 and r[1][0] == 0, r
    P = [("¿Cuándo termina la garantía?", x * 8) for x in T] * 12; puntajes(P); t = time.time(); puntajes(P); dt = time.time() - t
    print(f"ok reordena ({len(P) / dt:.0f} pares/s, {'GPU' if _m['r'].en_gpu() else 'CPU'})")
