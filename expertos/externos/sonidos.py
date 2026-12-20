# Experto EXTERNO sonidos: AST AudioSet (BSD-3-Clause, 87M) en ONNX, en el CPU: 527 clases de sonidos.
import json, os, sys, threading, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DESCRIPCION = "Reconocimiento de sonidos (AST AudioSet, 527 clases): escucha un audio y dice que sonidos hay (voz, musica, perro ladrando, sirena, aplausos, lluvia, trafico, motor...)."
ENTRADA = {"audios": "audios adjuntos a ESCUCHAR (ondas 16 kHz o rutas de archivo)", "n": "cuantas etiquetas devolver por audio (opcional, 5)"}
SALIDA = "por audio una lista de (sonido, probabilidad) de mayor a menor"
POR_ELEMENTO = True
VEN, LOTE = 163840, 4   # 10.24 s
_m = {}; _carga = threading.Lock()
def _red():
    import modelos, redes
    with _carga:
        if not _m:
            _m["nom"] = json.load(open(modelos.ruta("sonidos_ast", "config.json"), encoding="utf-8"))["id2label"]; _m["s"] = redes.sesion(modelos.ruta("sonidos_ast", "model_fp16.onnx"))
    return _m["s"], _m["nom"]
def _mel():   # 128 filtros triangulares en la escala mel de Kaldi, 20-8000 Hz
    mel = lambda f: 1127 * np.log(1 + f / 700); p = np.linspace(mel(20), mel(8000), 130); x = mel(np.arange(256) * 16000 / 512)[None]
    i, c, d = p[:-2, None], p[1:-1, None], p[2:, None]; return np.maximum(0, np.minimum((x - i) / (c - i), (d - x) / (d - c))).astype(np.float32)
def rasgos(w):   # fbank de Kaldi (ventana de 25 ms cada 10 ms) como ASTFeatureExtractor -> [1024, 128]
    n = 1 + max(0, len(w) - 400) // 160; x = np.lib.stride_tricks.sliding_window_view(np.pad(w, (0, max(0, 400 - len(w)))), 400)[::160][:n].astype(np.float64)
    x = x - x.mean(1, keepdims=True); x = np.concatenate([x[:, :1] * .03, x[:, 1:] - .97 * x[:, :-1]], 1) * np.hanning(400)
    e = np.abs(np.fft.rfft(x, 512)[:, :256]) ** 2 @ _MEL.T; f = np.log(np.maximum(e, 1.1920929e-07))[:1024]
    return ((np.pad(f, ((0, 1024 - len(f)), (0, 0))) + 4.2677393) / (4.5689974 * 2)).astype(np.float32)
_MEL = _mel()
def usa(audios, n=5):
    import audio
    s, nom = _red(); ws = audio.ondas(audios); n = max(1, min(527, int(n)))
    V = [(i, np.pad(w[a:a + VEN], (0, max(0, 16000 - len(w[a:a + VEN]))))) for i, w in enumerate(ws) for a in range(0, max(len(w), 1), VEN) if a == 0 or len(w) - a >= 16000]   # ventanas de todos los audios (cola >= 1 s)
    P = np.concatenate([s.run(None, {s.get_inputs()[0].name: np.stack([rasgos(v) for _, v in V[j:j + LOTE]])})[0] for j in range(0, len(V), LOTE)]); P = 1 / (1 + np.exp(-P)); out = []
    for i in range(len(ws)):
        p = P[[k for k, (j, _) in enumerate(V) if j == i]].max(0); out.append([(nom[str(c)], round(float(p[c]), 3)) for c in np.argsort(-p)[:n]])
    return out
if __name__ == "__main__":
    t = np.arange(5 * 16000) / 16000; r = np.random.default_rng(0)
    tono = .3 * np.sin(2 * np.pi * 1000 * t).astype(np.float32); ruido = .2 * r.standard_normal(len(t)).astype(np.float32)
    A, B = usa([tono, ruido], 8); assert {"Sine wave", "Beep, bleep"} & {x for x, _ in A} and "White noise" in {x for x, _ in B}, (A, B); print("ok sonidos")
