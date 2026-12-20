# Experto EXTERNO vad: Silero VAD v6 (2 MB, MIT), ONNX oficial. Detecta en qué tramos de un audio hay voz.
# La red avanza de 32 en 32 ms; TODOS los audios se parten en tramos de ~8 s que corren en un solo lote, cada uno con 1 s previo de
# calentamiento que se descarta. Umbrales y limpieza: los oficiales (get_speech_timestamps_from_probs).
import os, sys, threading, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DESCRIPCION = "Deteccion de voz (VAD, Silero): en que segundos de un audio hay alguien hablando y donde hay silencio o ruido. Sirve para recortar silencios, contar cuanto se hablo o partir una grabacion."
ENTRADA = {"audios": "audios adjuntos a ANALIZAR (ondas 16 kHz o rutas de archivo)", "umbral": "probabilidad de voz minima (opcional, 0.5)"}
SALIDA = "por audio una lista de (inicio_s, fin_s) de los tramos con voz"
POR_ELEMENTO = True
VEN, TRAMO, CAL, CTX, LOTE = 512, 256, 32, 64, 64   # ventana de 32 ms; tramo de 256 ventanas (8.2 s); 32 ventanas (1 s) de calentamiento; contexto que pide la red
_m = {}; _carga = threading.Lock()
def _red():
    import modelos, redes
    with _carga:
        if not _m: _m["s"] = redes.sesion(modelos.ruta("vad", "silero_vad.onnx"), hilos=4)
    return _m["s"]
def probs(ws):
    s = _red(); n = [-(-len(w) // VEN) for w in ws]; T = [(i, j) for i, k in enumerate(n) for j in range(0, k, TRAMO)]; out = [[] for _ in ws]   # (audio, ventana inicial)
    for l in range(0, len(T), LOTE):
        B = T[l:l + LOTE]; X = np.zeros((len(B), CTX + (CAL + TRAMO) * VEN), np.float32)
        for b, (i, j) in enumerate(B):
            a = j * VEN - CAL * VEN - CTX; x = ws[i][max(0, a):(j + TRAMO) * VEN]; d = max(0, -a); X[b, d:d + len(x)] = x
        est, P = np.zeros((2, len(B), 128), np.float32), []
        for t in range(CAL + TRAMO): p, est = s.run(None, {"input": X[:, t * VEN:CTX + (t + 1) * VEN], "state": est, "sr": np.array(16000, np.int64)}); P.append(p[:, 0])
        P = np.stack(P, 1)[:, CAL:]
        for b, (i, j) in enumerate(B): out[i] += P[b, :n[i] - j].tolist()
    return out
def tramos(P, largo, umbral=0.5, voz=4000, silencio=1600, borde=480):   # como el oficial: 250 ms de voz mínima, 100 ms de silencio para cortar, 30 ms de borde
    T, ini, fin = [], None, None
    for k, p in enumerate(P):
        c = k * VEN
        if p >= umbral: fin = None; ini = c if ini is None else ini
        elif ini is not None and p < max(umbral - 0.15, 0.01):
            fin = c if fin is None else fin
            if c - fin >= silencio:
                if fin - ini > voz: T.append([ini, fin])
                ini = fin = None
    if ini is not None and largo - ini > voz: T.append([ini, largo])
    for k, t in enumerate(T):   # borde a cada lado, sin encimar dos tramos
        if k == 0: t[0] = max(0, t[0] - borde)
        hueco = T[k + 1][0] - t[1] if k + 1 < len(T) else None
        m = borde if hueco is None or hueco >= 2 * borde else hueco // 2; t[1] = min(largo, t[1] + m)
        if hueco is not None: T[k + 1][0] -= m
    return [(round(a / 16000, 1), round(b / 16000, 1)) for a, b in T]
def usa(audios, umbral=0.5):
    import audio; ws = audio.ondas(audios); return [tramos(p, len(w), float(umbral)) for p, w in zip(probs(ws), ws)]
if __name__ == "__main__":
    assert tramos([0] * 10 + [.9] * 20 + [.4] + [0] * 2 + [.9] * 10 + [0] * 10, 53 * VEN) == [(.3, 1.4)] and tramos([.9] * 3 + [0] * 9, 12 * VEN) == []
    r = np.random.default_rng(0); assert usa([0.01 * r.standard_normal(40 * 16000).astype(np.float32), np.zeros(0, np.float32)]) == [[], []]; print("ok vad")
