# Experto EXTERNO vectores: multilingual-e5-small (117.7M de parámetros, MIT) en su versión ONNX oficial, en el CPU.
# Texto -> vector de 384 (normalizado) para buscar por significado, agrupar o comparar textos, en español, inglés y ~100 idiomas.
import hashlib, os, sys, threading, numpy as np
DESCRIPCION = "Vectores de significado de textos (embeddings multilingues e5): convierte textos en vectores para buscar por significado, encontrar parecidos, agrupar o comparar frases, en espanol, ingles y otros idiomas."
ENTRADA = {"textos": "textos a CONVERTIR (lista de str)", "tipo": "'consulta' (pregunta o busqueda) o 'pasaje' (documento) (opcional, 'pasaje')"}
SALIDA = "arreglo [n, 384] de vectores normalizados (similitud = producto punto)"
POR_ELEMENTO = True
_m = {}; _carga = threading.Lock()
def _modelo():
    with _carga:
        if not _m:
            import modelos, redes; from tokenizers import Tokenizer
            t = Tokenizer.from_file(modelos.ruta("e5", "tokenizer.json")); t.enable_truncation(512); t.enable_padding(pad_id=1, pad_token="<pad>")
            _m["s"] = redes.sesion(modelos.ruta("e5", "model.onnx"), hilos=int(os.environ.get("VECTORES_HILOS", 0))); _m["t"] = t; _m["e"] = {x.name for x in _m["s"].get_inputs()}
    return _m["t"], _m["s"], _m["e"]
def usa(textos, tipo="pasaje", lote=32, crudo=False):
    if not crudo: sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import llm; textos = llm.textos(textos)
    t, s, entradas = _modelo(); pre = "query: " if tipo == "consulta" else "passage: "
    orden = sorted(range(len(textos)), key=lambda i: len(textos[i])); out = np.zeros((len(textos), 384), np.float32)
    for j in range(0, len(textos), lote):   # lotes ordenados por largo: menos relleno
        idx = orden[j:j + lote]; b = t.encode_batch([pre + textos[i] for i in idx])
        ids, msk = np.array([x.ids for x in b], np.int64), np.array([x.attention_mask for x in b], np.int64)
        e = {"input_ids": ids, "attention_mask": msk, "token_type_ids": np.zeros_like(ids)}
        e = {k: v for k, v in e.items() if k in entradas}; h = s.run(None, e)[0]; w = msk[..., None].astype(np.float32)
        v = (h * w).sum(1) / w.sum(1); out[idx] = v / np.linalg.norm(v, axis=1, keepdims=True)   # promedio de tokens (como e5)
    return out
def fijos(textos):   # vectores de una lista que no cambia (catálogos, ejemplos): se calculan una vez y quedan en la caché del usuario
    d = os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "velanovus", "vectores")
    f = os.path.join(d, hashlib.sha256("\0".join(["e5-onnx-1", *textos]).encode()).hexdigest()[:24] + ".npy")
    try:
        v = np.load(f)
        if v.shape == (len(textos), 384): return v
    except (OSError, ValueError, EOFError): pass
    v = usa(textos, crudo=True); os.makedirs(d, exist_ok=True); tmp = f"{f}.{os.getpid()}.tmp"
    with open(tmp, "wb") as g: np.save(g, v)
    os.replace(tmp, f); return v
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import time
    q = usa(["¿dónde puedo comprar pan?"], "consulta", crudo=True); P = usa(["La panadería de la esquina abre a las siete.", "El partido de fútbol terminó empatado."], crudo=True)
    assert (q @ P.T)[0, 0] > (q @ P.T)[0, 1]
    es = ["quiero cambiar la llanta del coche", "me duele la cabeza", "el partido terminó empatado", "cómo cocino arroz"]   # entre idiomas
    en = ["How to replace a flat tire", "Remedies for a headache", "The soccer match ended in a tie", "Rice recipe, step by step"]
    q, P = usa(es, "consulta", crudo=True), usa(en, crudo=True); assert (np.argmax(q @ P.T, 1) == np.arange(4)).all(), q @ P.T
    t = time.time(); usa(es * 125, crudo=True); print(f"ok vectores ({500 / (time.time() - t):.0f} textos/s)")
