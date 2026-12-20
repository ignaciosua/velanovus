# Experto EXTERNO extrae: GLiNER-X small (Apache-2.0) en ONNX: saca entidades de un texto con etiquetas LIBRES en cualquier idioma (persona, lugar, producto, teléfono...).
import os, re, sys, threading, numpy as np
DESCRIPCION = "Extraccion de datos de un texto (GLiNER): saca nombres de personas, lugares, organizaciones, fechas, cantidades de dinero u otras etiquetas que se pidan, de textos o transcripciones en espanol u otros idiomas."
ENTRADA = {"textos": "textos de donde EXTRAER (lista de str)", "etiquetas": "que buscar (opcional; por defecto persona, lugar, organizacion, fecha, cantidad de dinero)"}
SALIDA = "por texto una lista de (fragmento, etiqueta, confianza)"
POR_ELEMENTO = True
ETIQ = ["persona", "lugar", "organización", "fecha", "cantidad de dinero"]
ANCHO, TROZO = 12, 200   # palabras por entidad como mucho (así se entrenó) y palabras por trozo de texto
_m = {}; _carga = threading.Lock()
def _modelo():
    with _carga:
        if not _m:
            import modelos, redes; from tokenizers import Tokenizer
            _m["t"] = Tokenizer.from_file(modelos.ruta("extrae", "tokenizer.json")); _m["r"] = redes.Red(modelos.ruta("extrae", "model.onnx"), gpu=True)
    return _m["t"], _m["r"]
def _trozos(t):   # [(palabra, inicio, fin)...]: cortes en fin de frase si se puede
    W = [(m[0], m.start(), m.end()) for m in re.finditer(r"\w+(?:[-_]\w+)*|\S", t)]
    while W:
        n = len(W) if len(W) <= TROZO else next((k + 1 for k in range(TROZO - 1, TROZO // 2, -1) if W[k][0] in ".!?;"), TROZO)
        yield W[:n]; W = W[n:]
def _lote(W, et):
    tok, r = _modelo(); pre = [x for e in et for x in ("<<ENT>>", e)] + ["<<SEP>>"]; b = [tok.encode(pre + [w[0] for w in x], is_pretokenized=True) for x in W]
    n, L = max(len(x.ids) for x in b), max(map(len, W)); ids, msk, pal = np.zeros((3, len(W), n), np.int64)
    for i, x in enumerate(b):
        ids[i, :len(x.ids)] = x.ids; msk[i, :len(x.ids)] = 1; ant = None
        for k, w in enumerate(x.word_ids):   # solo el primer trozo de cada palabra del texto, numeradas desde 1
            if w is not None and w != ant and w >= len(pre): pal[i, k] = w - len(pre) + 1
            ant = w
    sp = np.array([(i, i + k) for i in range(L) for k in range(ANCHO)], np.int64); largo = np.array([[len(x)] for x in W], np.int64); ok = sp[None, :, 1] < largo
    y = r(input_ids=ids, attention_mask=msk, words_mask=pal, text_lengths=largo, span_idx=np.where(ok[..., None], sp[None], 0), span_mask=ok)[0]
    return np.where(ok.reshape(len(W), L, ANCHO, 1), 1 / (1 + np.exp(-np.clip(y, -50, 50))), 0)
def usa(textos, etiquetas=None, umbral=0.4, spans=False):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import llm; textos = llm.textos(textos)
    et = ([x.strip() for x in etiquetas.split(",")] if isinstance(etiquetas, str) else list(etiquetas or [])) or ETIQ
    T = sorted(((i, W) for i, t in enumerate(textos) for W in _trozos(t)), key=lambda x: len(x[1])); R = [[] for _ in textos]
    for j in range(0, len(T), 8):
        g = T[j:j + 8]
        for (i, W), y in zip(g, _lote([w for _, w in g], et)):
            libre = np.ones(len(W), bool)
            for a, k, c in sorted(np.argwhere(y > umbral).tolist(), key=lambda q: -y[tuple(q)]):   # la de más confianza gana: sin encimarse
                if libre[a:a + k + 1].all(): libre[a:a + k + 1] = False; ini, fin = W[a][1], W[a + k][2]; R[i].append((ini, fin, et[c], round(float(y[a, k, c]), 3)))
    return [[(t[a:b], e, p) + ((a, b) if spans else ()) for a, b, e, p in sorted(r)] for t, r in zip(textos, R)]
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import time
    t = "Ana García viajó de Monterrey a Madrid el 3 de marzo con Telefónica y pagó 450 euros."; r = usa([t], spans=True)[0]; d = {x[0]: x[1] for x in r}
    assert d.get("Ana García") == "persona" and d.get("Monterrey") == d.get("Madrid") == "lugar" and "marzo" in " ".join(k for k, v in d.items() if v == "fecha") and all(t[x[3]:x[4]] == x[0] for x in r), r
    assert [x[0] for x in usa(["The phone costs 300 dollars; call Peter Smith in Boston."], "person, city")[0]] == ["Peter Smith", "Boston"]
    L = [t] * 64; usa(L); s = time.time(); usa(L); print(f"ok extrae ({64 / (time.time() - s):.0f} textos/s, {'GPU' if _m['r'].en_gpu() else 'CPU'}) | {r}")
