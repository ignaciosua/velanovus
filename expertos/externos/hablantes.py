# Experto EXTERNO hablantes: huella de voz ECAPA (SpeechBrain, Apache-2.0) por ventanas de 1.5 s y agrupamiento: quién habla y cuándo.
import os, sys, threading, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Separacion de hablantes (diarizacion, ECAPA): en una grabacion con varias personas dice quien habla y cuando (Hablante 1, Hablante 2...), por ejemplo en entrevistas, reuniones o llamadas."
ENTRADA = {"audios": "audios adjuntos a ANALIZAR (ondas 16 kHz o rutas de archivo)", "hablantes": "cuantas personas hablan, si se sabe (opcional; si no, se estima)"}
SALIDA = "por audio una lista de turnos (inicio_s, fin_s, hablante) con hablante = 1, 2, ..."
POR_ELEMENTO = True
VEN, PASO, LOTE, UMBRAL = 1.5, 0.75, 16, 0.8
_m = {}; _carga = threading.Lock()
def huellas(V):
    import ecapa, modelos
    with _carga:
        if not _m: _m["r"] = ecapa.Red(modelos.ruta("hablantes", "embedding_model.ckpt"))
    E = np.concatenate([_m["r"](np.stack(V[j:j + LOTE])) for j in range(0, len(V), LOTE)]); return E / np.linalg.norm(E, axis=1, keepdims=True)
def agrupa(E, n=None, umbral=UMBRAL):   # aglomerativo, enlace promedio, distancia coseno (cadena de vecinos: O(n²)); corta en n grupos o en el umbral
    N = len(E); D = 1 - E @ E.T; np.fill_diagonal(D, np.inf); tam, vivo, cad, M = np.ones(N), np.ones(N, bool), [], []
    while len(M) < N - 1:
        if not cad: cad = [int(vivo.argmax())]
        a = cad[-1]; b = int(D[a].argmin())
        if len(cad) > 1 and D[a, cad[-2]] <= D[a, b]: b = cad[-2]
        if len(cad) < 2 or b != cad[-2]: cad.append(b); continue
        cad = cad[:-2]; M.append((float(D[a, b]), a, b)); f = (tam[a] * D[a] + tam[b] * D[b]) / (tam[a] + tam[b]); tam[a] += tam[b]; vivo[b] = False
        f[~vivo] = np.inf; f[a] = np.inf; D[a] = D[:, a] = f; D[b] = D[:, b] = np.inf
    g = list(range(N))
    def jefe(i):
        while g[i] != i: g[i] = g[g[i]]; i = g[i]
        return i
    M.sort(key=lambda x: x[0])
    for k, (d, a, b) in enumerate(M):
        if (k < N - int(n)) if n else d < umbral: g[jefe(a)] = jefe(b)
    return [jefe(i) for i in range(N)]
def usa(audios, hablantes=None):
    import audio, vad
    ws = audio.ondas(audios); S = vad.usa(ws); V, D, n16 = [], [], int(VEN * 16000)
    for i, (w, seg) in enumerate(zip(ws, S)):
        for a, b in seg:
            t = a
            while True:
                c = min(t, max(a, b - VEN)); x = w[int(c * 16000):int(c * 16000) + n16]; V.append(np.pad(x, (0, n16 - len(x)))); D.append((i, c, min(c + VEN, b)))
                if t + VEN >= b: break
                t += PASO
    if not V: return [[] for _ in ws]
    H = huellas(V); out = []
    for i in range(len(ws)):
        k = [j for j, d in enumerate(D) if d[0] == i]
        if len(k) < 2: out.append([(D[j][1], D[j][2], 1) for j in k]); continue
        lab = agrupa(H[k], hablantes[i] if isinstance(hablantes, (list, tuple)) else hablantes); orden = {l: r + 1 for r, l in enumerate(dict.fromkeys(lab))}; T = []   # hablante 1 = el primero que habla
        for j, l in zip(k, lab):   # cada ventana manda en su tramo central; se juntan las seguidas del mismo hablante
            _, a, b = D[j]; h = orden[l]
            if T and T[-1][2] == h and a - T[-1][1] < 0.8: T[-1] = (T[-1][0], max(T[-1][1], b), h)
            elif T and a < T[-1][1]: m = (a + T[-1][1]) / 2; T[-1] = (T[-1][0], m, T[-1][2]); T.append((m, b, h))
            else: T.append((a, b, h))
        out.append([(round(a, 2), round(b, 2), h) for a, b, h in T])
    return out
if __name__ == "__main__":
    r = np.random.default_rng(0); C = np.eye(3, 64)[[0, 1, 0, 2, 1, 0, 2, 2] * 20] + .05 * r.standard_normal((160, 64)); C /= np.linalg.norm(C, axis=1, keepdims=True)
    for n in (None, 3): g = agrupa(C, n); assert len(set(g)) == 3 and all((g[i] == g[j]) == ((i, j) in ((0, 2), (0, 5), (1, 4), (3, 6))) for i, j in ((0, 2), (0, 5), (1, 4), (3, 6), (0, 1), (1, 3)))
    assert len(set(agrupa(C, 1))) == 1; import habla
    if habla.disponible():
        a, b = habla.usa(["Good morning, today we will review the progress of the project and the delivery dates."], "mujer")[0], habla.usa(["That sounds good to me, I have the list of open tasks and the comments from the team."], "hombre")[0]; habla.apaga()
        T = usa([np.concatenate([a, b, a])])[0]; assert [h for k, (_, _, h) in enumerate(T) if k == 0 or T[k - 1][2] != h] == [1, 2, 1], T
    print("ok hablantes")
