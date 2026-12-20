# Experto EXTERNO futo: Asr4All de FUTO (español e inglés) en su versión ONNX oficial, en el CPU.
# Dos pasadas: la red acústica avanza por ventanas (un cuadro = 40 ms) y PCEC pone puntuación y mayúsculas sobre los trozos reconocidos.
# Solo se leen los pesos y metadata.json del modelo: no se ejecuta código descargado.
import json, os, sys, threading, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DESCRIPCION = "Transcripcion de voz en espanol o ingles (FUTO, el mejor medido): escucha audios de cualquier largo (voz hablada, notas de voz, videos, llamadas) y escribe el texto que se dijo, opcionalmente con el inicio y fin de cada palabra (subtitulos)."
ENTRADA = {"audios": "audios adjuntos a TRANSCRIBIR (ondas 16 kHz o rutas de archivo wav/mp3/mp4)", "tiempos": "True: ademas el inicio y fin de cada palabra en segundos (opcional)",
           "idioma": "'es', 'en' o 'auto' (por defecto: lo detecta el experto idioma) (opcional)",
           "puntua": "False: texto sin puntuacion ni mayusculas (opcional)"}
SALIDA = "textos (lista de str), uno por audio; con tiempos=True, por audio una lista de (palabra, inicio_s, fin_s) (palabras sin puntuar)"
POR_ELEMENTO = True
IDIOMAS = ("es", "en"); CUADRO = 640   # muestras por cuadro
CORTA, LARGA = "stream_c64r16", "stream_c256r32"   # frases cortas (ventana de 5.9 s) y el resto (16.8 s: la más precisa)
TIPO = {"tensor(int64)": np.int64, "tensor(float)": np.float32, "tensor(float16)": np.float16}
_s, _meta, _carga = {}, {}, threading.Lock()

def instalados():
    import modelos; return [i for i in IDIOMAS if modelos.instalado("futo_" + i)]
def _sesion(ii, nombre):
    import modelos, redes
    with _carga:
        if ii not in _meta: _meta[ii] = json.load(open(modelos.ruta("futo_" + ii, "metadata.json"), encoding="utf-8"))
        if (ii, nombre) not in _s: _s[ii, nombre] = redes.sesion(modelos.ruta("futo_" + ii, nombre + ".onnx"))
        return _s[ii, nombre]
def _ceros(s, nombre): x = next(x for x in s.get_inputs() if x.name == nombre); return np.zeros([int(d) for d in x.shape], TIPO[x.type])

def _acustica(w, ii):   # -> un id por cuadro, vector de cada cuadro, confianza media
    n = CORTA if len(w) <= 5.5 * 16000 else LARGA; s = _sesion(ii, n); forma = {x.name: x.shape for x in [*s.get_inputs(), *s.get_outputs()]}
    ven, paso = int(forma[n + "_pcm"][-1]), int(forma[n + "_log_probs"][1]); fc, ac = _ceros(s, "filter_cache"), _ceros(s, "attn_cache")
    total = -(-len(w) // CUADRO); ids, H, conf = [], [], []
    for t in range(0, total, paso):   # la ventana mira hacia adelante; el pasado va en las memorias
        x = w[t * CUADRO: t * CUADRO + ven]; x = np.pad(x, (0, ven - len(x)))[None].astype(np.float32); k = min(paso, total - t)
        lp, fc, ac, h = s.run([n + "_log_probs", n + "_filter_cache_out", n + "_attn_cache_out", n + "_hidden"], {n + "_pcm": x, "filter_cache": fc, "attn_cache": ac})
        ids += lp[0, :k].argmax(-1).tolist(); H.append(h[0, :k]); conf.append(lp[0, :k].max(-1))
    return ids, np.concatenate(H) if H else np.zeros((0, 1), np.float32), float(np.concatenate(conf).mean()) if conf else -99.0

def _trozos(ids, vacio):   # CTC: repeticiones y vacíos fuera -> (id, primer cuadro, último cuadro con sonido, fin con su cola de vacíos, vacíos previos)
    out, prev, vacios = [], -1, 0
    for t, i in enumerate(ids):
        if i == vacio:
            vacios += 1
        elif i != prev: out.append([i, t, t, 0, vacios]); vacios = 0
        else: out[-1][2] = t
        prev = i
    for a, b in zip(out, out[1:] + [[0, len(ids)]]): a[3] = b[1]
    return out

def _palabras(T, vocab):
    P = []
    for i, a, b, _, _ in T:
        if i >= len(vocab): continue
        if vocab[i].startswith(" ") or not P: P.append(["", a, b])
        if vocab[i].strip() and not P[-1][0]: P[-1][1] = a   # el espacio suelto no cuenta para el inicio
        P[-1][0] += vocab[i].strip(); P[-1][2] = b
    return [(p, round(a * CUADRO / 16000, 2), round((b + 1) * CUADRO / 16000, 2)) for p, a, b in P if p]

def _puntua(T, H, ii):   # PCEC: bloques de k trozos con memoria; la salida va `atras` trozos detrás de la entrada
    m = _meta[ii]["pcec"]; p = m["rungs"]["64"]["name"]; s, f = _sesion(ii, p), _sesion(ii, p + "_flush"); ent = {x.name for x in s.get_inputs()}
    k = int(next(x for x in s.get_inputs() if x.name == p + "_hyp_ids").shape[1]); atras = (int(f.get_outputs()[0].shape[1]) - 1) // 2 - k
    est, vis, ranuras, hechos = _ceros(s, p + "_state"), _ceros(s, p + "_seen"), [], 0
    pausa = lambda v: sum(v >= u for u in (1, 2, 4, 8, 16, 32, 64, 128))
    def entra(B):
        ids = np.full((1, k), m["pad_in"], np.int64); pa = np.full((1, k), m["pause_blackout"], np.int64); ac = np.zeros((1, k, H.shape[1]), np.float32)
        for j, (i, a, _, b, v) in enumerate(B):
            ids[0, j] = i; ac[0, j] = H[a:b].astype(np.float64).mean(0)
            if m.get("real_pause"): pa[0, j] = pausa(v)
        e = {p + "_hyp_ids": ids, p + "_pause": pa, p + "_state": est, p + "_seen": vis, p + "_acoustic": ac, p + "_keep": np.zeros((1, k), np.float32)}
        return {n: v for n, v in e.items() if n in ent}
    while len(T) - hechos >= k:
        r, est, vis = s.run([p + "_slots", p + "_state_out", p + "_seen_out"], entra(T[hechos:hechos + k]))
        ranuras += r[0].tolist()[min(2 * k, max(0, 2 * (atras - hechos))): 2 * k]; hechos += k
    r, = f.run([p + "_tail_slots"], {**entra(T[hechos:]), p + "_n_real": np.array(len(T) - hechos, np.int64)})
    ranuras += r[0].tolist()[max(0, 2 * (atras - hechos)): 2 * (atras + len(T) - hechos) + 1]
    return _texto(ranuras, m)
def _texto(ranuras, m):
    c, vocab = m["ctrl"], m["vocab"]; signo = {c["period"]: ".", c["comma"]: ",", c["question"]: "?"}; P, caja, prev = [], "", -1
    for i in ranuras:
        if i == prev or i == m["blank_id"]: prev = i; continue
        prev = i
        if i in (c["cap"], c["allcaps"]): caja = "A" if i == c["cap"] else "AA"
        elif i in signo:
            if P: P[-1][2] = signo[i]
        elif i < len(vocab) and vocab[i]:
            if vocab[i].startswith(" ") or not P: P.append([vocab[i], caja, ""]); caja = ""
            else: P[-1][0] += vocab[i]
    out, inicio = [], True
    for p, caja, sg in P:
        if not (p := p.strip()): continue
        out.append((p.upper() if caja == "AA" else p[:1].upper() + p[1:] if caja or inicio else p) + sg); inicio = sg in (".", "?")
    return " ".join(out)

def detecta(W):
    hay = instalados()
    if len(hay) < 2: return [(hay or ["es"])[0]] * len(W)
    import orquesta
    if "idioma" in orquesta.registro() and not orquesta.faltan("idioma"):
        import idioma; return [c if c in IDIOMAS else "es" for c, _ in idioma.usa([w[:30 * 16000] for w in W])]
    return [max(IDIOMAS, key=lambda i: _acustica(w[:10 * 16000], i)[2]) for w in W]   # sin el detector: el idioma cuya red está más segura de lo que oye
def usa(audios, tiempos=False, puntua=True, idioma="auto"):
    import audio
    audios = [audios] if isinstance(audios, str) or (isinstance(audios, np.ndarray) and audios.ndim == 1) else list(audios)
    ya = {k for k, a in enumerate(audios) if isinstance(a, str) and not os.path.isfile(a)}   # ya es texto (una transcripción guardada): pasa tal cual
    W = [None if k in ya else audio.ondas([a])[0] for k, a in enumerate(audios)]; out = []
    for k, w in enumerate(W):
        if k in ya: out.append([] if tiempos else audios[k]); continue
        ii = detecta([w])[0] if str(idioma).lower() in ("auto", "none", "") else "en" if str(idioma).lower()[:2] in ("en", "in") else "es"
        if ii not in (hay := instalados()): raise ValueError(f"falta el modelo de voz en {'inglés' if ii == 'en' else 'español'}: ./scripts/models get futo_{ii}" if hay else "falta el modelo de voz: ./scripts/models get futo_es")
        ids, H, _ = _acustica(w, ii); T = _trozos(ids, _meta[ii]["blank_id"]); P = _palabras(T, _meta[ii]["vocab"])
        out.append(P if tiempos else "" if not P else _puntua(T, H, ii) if puntua else " ".join(p for p, _, _ in P))
    return out
if __name__ == "__main__":
    assert _palabras(_trozos([9, 0, 0, 9, 1, 2, 9, 9], 9), [" a", " ", "b"]) == [("a", .04, .12), ("b", .2, .24)]
    r = np.random.default_rng(0)
    for i in instalados(): assert len(usa([1e-4 * r.standard_normal(16000)], idioma=i)[0]) < 12   # silencio: no inventa
    print("ok futo", *instalados())
