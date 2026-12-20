# Experto EXTERNO idioma: ECAPA-TDNN VoxLingua107 (SpeechBrain, ~21M, Apache-2.0): qué idioma se habla en un audio (107 idiomas). Se usan los primeros 10 s.
import os, re, sys, threading, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DESCRIPCION = "Identificacion de idioma hablado (VoxLingua107): escucha un audio y dice en que idioma hablan (espanol, ingles, portugues, frances... 107 idiomas)."
ENTRADA = {"audios": "audios adjuntos a IDENTIFICAR (ondas 16 kHz o rutas de archivo)"}
SALIDA = "por audio (codigo de idioma ISO, p. ej. 'es', confianza 0..1)"
POR_ELEMENTO = True
MAX = 10 * 16000
_m = {}; _carga = threading.Lock()
def _red():
    import ecapa, modelos
    with _carga:
        if not _m:
            _m["nom"] = re.findall(r"^'(\w+): ", open(modelos.ruta("idioma", "label_encoder.txt"), encoding="utf-8").read(), re.M)
            _m["c"] = ecapa.pesos(modelos.ruta("idioma", "classifier.ckpt")); _m["r"] = ecapa.Red(modelos.ruta("idioma", "embedding_model.ckpt"))
    return _m
def usa(audios):
    import audio, ecapa
    m = _red(); c = m["c"]; sube = lambda x: np.where(x > 0, x, .01 * x); out = []
    for w in audio.ondas(audios):
        w = w[:MAX]; x = ecapa.norma(c, "norm", sube(m["r"](np.pad(w, (0, max(0, 8000 - len(w))))[None]).T))
        x = ecapa.norma(c, "DNN.block_0.norm", sube(c["DNN.block_0.linear.w.weight"] @ x + c["DNN.block_0.linear.w.bias"][:, None])); z = (c["out.w.weight"] @ x)[:, 0] + c["out.w.bias"]
        p = np.exp(z - z.max()); p /= p.sum(); k = int(p.argmax()); out.append((m["nom"][k], round(float(p[k]), 3)))
    return out
if __name__ == "__main__":
    assert len(_red()["nom"]) == 107 and _m["nom"][0] == "ab"; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import habla
    if habla.disponible(): R = usa(habla.usa(["Hola, ¿cómo estás? Hoy vamos a caminar por el parque y después a comer.", "Good morning, today we are going to walk in the park and then have lunch."])); habla.apaga(); assert [x for x, _ in R] == ["es", "en"], R
    print("ok idioma")
