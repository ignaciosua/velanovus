# Experto EXTERNO traduce: Opus-MT español <-> inglés (Marian, Apache-2.0) en ONNX, en el CPU; los demás idiomas, con el modelo de chat.
import os, re, sys, threading, numpy as np
DESCRIPCION = "Traductor entre idiomas: espanol, ingles, frances, aleman, portugues, italiano, catalan, chino, japones, coreano, ruso, arabe y muchos mas. Traduce textos de un idioma a otro."
ENTRADA = {"textos": "textos o documentos a TRADUCIR, en la peticion o ADJUNTOS (lista de str o rutas: texto o datos)", "a": "idioma destino: codigo ('en', 'es', 'fr', 'de', 'pt', 'it', 'zh', 'ja'...) o nombre",
           "de": "idioma de origen (opcional; si falta y el destino es 'en' se asume 'es' y viceversa)"}
SALIDA = "por texto su traduccion (str)"
POR_ELEMENTO = True
IDIOMAS = {"es": "espanol", "en": "ingles", "fr": "frances", "de": "aleman", "pt": "portugues", "it": "italiano", "ca": "catalan", "gl": "gallego", "eu": "euskera",
           "nl": "neerlandes", "pl": "polaco", "cs": "checo", "ru": "ruso", "uk": "ucraniano", "tr": "turco", "ar": "arabe", "he": "hebreo", "hi": "hindi",
           "zh": "chino", "ja": "japones", "ko": "coreano", "vi": "vietnamita", "th": "tailandes", "id": "indonesio", "el": "griego", "sv": "sueco", "ro": "rumano"}
FIN, RELLENO, HAZ, TOPE = 0, 65000, 4, 500
_m = {}; _carga = threading.Lock()
def _codigo(x):
    import unicodedata
    x = "".join(c for c in unicodedata.normalize("NFD", str(x).lower().strip()) if unicodedata.category(c) != "Mn")
    return x if x in IDIOMAS else next((k for k, v in IDIOMAS.items() if x.startswith(v[:5]) or x.startswith(k + "-")), x)
def usa(textos, a="en", de=None, lote=16):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import llm; textos = llm.textos(textos); a = _codigo(a)
    de = _codigo(de) if de else (llm.idioma_texto(" ".join(textos)) or {"en": "es", "es": "en"}.get(a))
    if a == de and a in ("es", "en"): a = {"en": "es", "es": "en"}[a]   # traducir al mismo idioma no tiene sentido: el plan a veces pone a="en" a un texto en inglés
    if {a, de} == {"es", "en"}: return opus(textos, a, lote)
    sis = f"Traduce el texto del usuario{' del ' + IDIOMAS.get(de, de) if de else ''} al {IDIOMAS.get(a, a)}. Devuelve solo la traduccion, sin comentarios."
    return llm.pide(sis, textos, max_tokens=max(64, max(len(t) for t in textos)))
def _modelo(par):
    with _carga:
        if par not in _m:
            import json, modelos, redes; from tokenizers import Tokenizer
            with open(modelos.ruta("traduce", f"{par}/tokenizer.json"), encoding="utf-8") as g: j = json.load(g)
            j["normalizer"] = {"type": "NFKC"}   # la conversión lo trae sin tabla y así no abre
            t = Tokenizer.from_str(json.dumps(j)); t.enable_truncation(TOPE); t.enable_padding(pad_id=RELLENO, pad_token="<pad>")
            _m[par] = (t, *(redes.sesion(modelos.ruta("traduce", f"{par}/{x}.onnx")) for x in ("encoder", "decoder")))
    return _m[par]
FRASE = re.compile(r"(?<!\b\w\.)(?<!\b\w\w\.)(?<!\b\w\w\w\.)(?<=[.!?…])(\s+)(?=[A-ZÁÉÍÓÚÑ¿¡\"«“(])")   # «Sr. López» no es fin de frase
def _piezas(t, palabras=120):   # [texto, separador, texto, ...]: el modelo traduce frases; de un párrafo entero se salta partes
    out = []
    for i, x in enumerate(re.split(r"(\s*\n\s*)", t)):
        for k, f in enumerate([x] if i % 2 else FRASE.split(x)):
            w = f.split(" ") if not (i % 2 or k % 2) else []
            if len(w) <= palabras: out.append(f); continue
            for j in range(0, len(w), palabras): out += [" ".join(w[j:j + palabras]), " "]
            out.pop()
    return out
def opus(textos, a="en", lote=16):
    P = [_piezas(t) for t in textos]; donde = [(i, j) for i, p in enumerate(P) for j, x in enumerate(p) if re.search(r"[^\W\d_]", x)]   # cifras y separadores pasan tal cual
    donde.sort(key=lambda d: len(P[d[0]][d[1]]))
    for k in range(0, len(donde), lote):
        g = donde[k:k + lote]
        for (i, j), x in zip(g, _haz([P[i][j].strip() for i, j in g], a)): P[i][j] = x
    return ["".join(p) for p in P]
def _haz(textos, a):   # búsqueda en haz de 4, como la configuración original del modelo
    t, enc, dec = _modelo({"en": "es-en", "es": "en-es"}[a]); b = t.encode_batch(textos); B = len(b)
    ids, msk = np.array([x.ids for x in b], np.int64), np.array([x.attention_mask for x in b], np.int64)
    h = enc.run(None, {"input_ids": ids, "attention_mask": msk})[0]; h, msk = np.repeat(h, HAZ, 0), np.repeat(msk, HAZ, 0)
    nombres = [x.name for x in dec.get_inputs() if x.name.startswith("past")]; sal = [x.name.replace("present", "past_key_values") for x in dec.get_outputs()][1:]
    kv = {n: np.zeros((B * HAZ, 8, 0, 64), np.float32) for n in nombres}
    S = np.full((B, HAZ), -1e9, np.float32); S[:, 0] = 0; Y = np.full((B * HAZ, 1), RELLENO, np.int64); listas = [[] for _ in b]; ya = np.zeros(B, bool)
    for paso in range(min(TOPE, 2 * ids.shape[1] + 20)):
        r = dec.run(None, {"encoder_attention_mask": msk, "encoder_hidden_states": h, "input_ids": Y[:, -1:], "use_cache_branch": np.array([paso > 0]), **kv})
        L = r[0][:, -1].astype(np.float32); L[:, RELLENO] = -1e9; m = L.max(1, keepdims=True); L -= m + np.log(np.exp(L - m).sum(1, keepdims=True))
        V = L.shape[1]; T = (S[..., None] + L.reshape(B, HAZ, V)).reshape(B, -1); C = np.argpartition(-T, 2 * HAZ, 1)[:, :2 * HAZ]; orden = np.arange(B * HAZ); nuevo = np.full(B * HAZ, FIN, np.int64)
        for i in np.flatnonzero(~ya):
            k = 0
            for c in C[i][np.argsort(-T[i, C[i]])]:
                q, v = divmod(int(c), V)
                if v == FIN: listas[i].append((T[i, c] / (paso + 1), Y[i * HAZ + q, 1:]))
                else: orden[i * HAZ + k], nuevo[i * HAZ + k], S[i, k] = i * HAZ + q, v, T[i, c]; k += 1
                if k == HAZ: break
            listas[i] = sorted(listas[i], key=lambda x: -x[0])[:HAZ]
            ya[i] = len(listas[i]) == HAZ and listas[i][-1][0] >= S[i, 0] / (paso + 1)
        Y = np.concatenate([Y[orden], nuevo[:, None]], 1)
        if ya.all(): break
        kv = {n: (x[orden] if ".decoder." in n else x if paso == 0 else kv[n]) for n, x in zip(sal, r[1:])}   # la parte del codificador solo sale en el primer paso
    return [t.decode((listas[i][0][1] if listas[i] else Y[i * HAZ, 1:]).tolist(), skip_special_tokens=True).strip() for i in range(B)]
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import time
    assert _codigo("Inglés") == "en" and _codigo("pt-BR") == "pt" and "".join(_piezas("Vi al Sr. López. Estaba bien.\n\n¿Y tú?")) == "Vi al Sr. López. Estaba bien.\n\n¿Y tú?" and len(_piezas("Vi al Sr. López. Estaba bien.")) == 3
    e = usa(["El niño comió piñones en la montaña.", "La reunión es el martes a las 10:30.\n\n- Llevar el informe.\n- Pagar 450 euros."], "en")
    assert "pine nuts" in e[0] and "Tuesday" in e[1] and "10:30" in e[1] and "450" in e[1] and e[1].count("\n") == 3, e
    v = usa(["The weather is very nice today. We are going to walk in the park with our dog."], "es")[0]; assert "parque" in v and "perro" in v, v
    largo = "El tren llegó tarde a la estación. " * 60; t = time.time(); r = usa([largo], "en")[0]; assert r.lower().count("train") == 60, r[:200]   # nada se pierde en un texto largo
    print(f"ok traduce ({60 / (time.time() - t):.0f} frases/s) | {e[0]} | {v}")
