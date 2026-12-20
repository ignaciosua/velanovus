# Video musical de una canción hecha aquí: imágenes del motor de imágenes que cortan al ritmo, con la letra en karaoke.
# La letra se alinea con lo que se oye cantar (separa_musica + futo); banda_monitos usa las mismas piezas.
import difflib, json, os, re, subprocess, sys, tempfile, threading
_E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [p for p in (_E, f"{_E}/externos", f"{_E}/monitos") if p not in sys.path]
LLAMA = None   # la pone cancion
FPS, ANCHO, ALTO, FUNDIDO = 30, 1280, 720, 0.4
TAM = {"horizontal": (1280, 720), "vertical": (720, 1280)}
FUERTE, LEJOS, HUECO = 0.6, 4.0, 8.0   # HUECO: silencio de voz que separa secciones; parecido para anclar una palabra; segundos que una linea puede abarcar desde su centro
SECCION = re.compile(r"^\s*\[([^\]]*)\]\s*$")
def _norma(w): return re.sub(r"[^a-z0-9áéíóúüñ']", "", w.lower())
def secciones(letra):
    out = []
    for r in (letra or "").splitlines():
        m = SECCION.match(r)
        if m: out.append((m.group(1).strip() or "Verse", []))
        elif r.strip():
            if not out: out.append(("Verse", []))
            out[-1][1].append(r.strip())
    return [s for s in out if s[1]]

def alinea(lineas, palabras, grupo=None):
    L = [(i, w) for i, l in enumerate(lineas) for w in l.split()]; R = palabras; n, m = len(L), len(R)
    sim = lambda a, b: difflib.SequenceMatcher(None, _norma(a), _norma(b)).ratio()
    S = [[0.0] * (m + 1) for _ in range(n + 1)]; B = [[0] * (m + 1) for _ in range(n + 1)]   # B: 0 empata, 1 salta letra (no cantada), 2 salta oida (grito, relleno)
    for i in range(1, n + 1): S[i][0], B[i][0] = S[i - 1][0] - 0.3, 1
    for j in range(1, m + 1): S[0][j], B[0][j] = S[0][j - 1] - 0.1, 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            s = sim(L[i - 1][1], R[j - 1][0])
            S[i][j], B[i][j] = max((S[i - 1][j - 1] + (2 * s if s >= FUERTE else -0.35), 0), (S[i - 1][j] - 0.3, 1), (S[i][j - 1] - 0.25, 2))
    t, debil = [None] * n, [None] * n; i, j = n, m   # debil: cantada pero mal oida (sustitucion); solo cuenta si la linea no tiene ninguna fuerte
    while i and j:
        if B[i][j] == 0:
            (t if sim(L[i - 1][1], R[j - 1][0]) >= FUERTE and len(_norma(L[i - 1][1])) >= 4 else debil)[i - 1] = (R[j - 1][1], R[j - 1][2])   # 'the', 'and', 'a' empatan en cualquier lado: no anclan
            i, j = i - 1, j - 1
        elif B[i][j] == 1: i -= 1
        else: j -= 1
    P = 0.35   # s por palabra no oida (ponytail: tempo fijo; del bpm de ACE si hiciera falta)
    grupo = grupo or [0] * len(lineas)
    lin = []
    for k, l in enumerate(lineas):   # por linea: ancla en lo oido; una linea se canta seguida: fuera las anclas a mas de LEJOS s de la mediana
        idx = [q for q, (li, _) in enumerate(L) if li == k]; tt = [t[q] for q in idx]
        if any(tt): med = sorted(x[0] for x in tt if x)[sum(1 for x in tt if x) // 2]; tt = [x if x and abs(x[0] - med) <= LEJOS else None for x in tt]
        lin.append([[L[q][1] for q in idx], tt, [debil[q] for q in idx]])
    fuertes = [any(x[1]) for x in lin]
    for k, (ws, tt, dd) in enumerate(lin):   # sin ninguna fuerte: entre la linea anterior y la siguiente con tiempo
        if fuertes[k]: continue
        kp = next((q for q in range(k - 1, -1, -1) if fuertes[q]), None); ks = next((q for q in range(k + 1, len(lin)) if fuertes[q]), None)
        prev = lin[kp][1][max(q for q, v in enumerate(lin[kp][1]) if v)][1] if kp is not None else 0.0
        sig = lin[ks][1][min(q for q, v in enumerate(lin[ks][1]) if v)][0] if ks is not None else None
        hay = [x for x in dd if x and x[0] >= prev and (sig is None or x[1] <= sig)]
        if hay and (sig is None or sig - prev <= HUECO): tt[dd.index(hay[0])] = hay[0]; fuertes[k] = True; continue   # la mal oida sirve si no hay un hueco instrumental en medio
        if sig is not None and (ks is not None and grupo[ks] == grupo[k] or kp is None or sig - prev <= HUECO):   # de la seccion que sigue: pegada antes de ella
            antes = sum(len(lin[q][0]) for q in range(k, ks)); a = max(prev, sig - P * antes - 0.2)
        else: a = prev + 0.2 + P * sum(len(lin[q][0]) for q in range(0 if kp is None else kp + 1, k))   # cierra la seccion anterior: tras ella
        tt[0] = (a, a + P); fuertes[k] = True
    out = []
    for ws, tt, _ in lin:
        q0 = next(q for q, v in enumerate(tt) if v)
        for q in range(q0 - 1, -1, -1): tt[q] = (tt[q + 1][0] - P, tt[q + 1][0])
        for q in range(len(tt)):
            if tt[q]: continue
            nxt = next((r for r in range(q + 1, len(tt)) if tt[r]), None)
            if nxt is None: tt[q] = (tt[q - 1][1], tt[q - 1][1] + P)
            else: a, b = tt[q - 1][1], tt[nxt][0]; d = max(0.05, (b - a) / (nxt - q + 1)); tt[q] = (a, a + d)
        out.append((tt[0][0], tt[-1][1], list(zip(ws, [x[0] for x in tt], [x[1] for x in tt]))))
    for k in range(1, len(out)):   # sin solaparse ni ir hacia atras
        if out[k][0] < out[k - 1][1]: out[k - 1] = (out[k - 1][0], max(out[k - 1][0] + 0.3, out[k][0]), out[k - 1][2])
    return out

def _t(s): s = max(0, s); return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"
def ass(lineas, credito, dur, W=1280, H=720):   # karaoke: la linea aparece 0.4 s antes; cada palabra se llena (\kf) mientras dura; credito los ultimos 6 s
    v = H > W   # vertical: letra mas grande y arriba de los botones y el texto de la red (tercio de abajo)
    cab = (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {W}\nPlayResY: {H}\nWrapStyle: 0\n\n[V4+ Styles]\n"
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
           f"Style: K,DejaVu Sans,{52 if v else 46},&H0000D7FF,&H00FFFFFF,&H00000000,&H96000000,1,0,0,0,100,100,0,0,1,{4 if v else 3},2,2,{50 if v else 60},{50 if v else 60},{330 if v else 50},1\n"
           f"Style: C,DejaVu Sans,22,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,0,0,1,2,0,{8 if v else 9},30,30,{round(H * .15) if v else 24},1\n\n"   # vertical: arriba al centro, bajo la marca de agua
           "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n")
    ev = []
    ini_ = [max(0, a - 0.4, lineas[q - 1][1] if q else 0) for q, (a, _, _) in enumerate(lineas)]   # una sola linea a la vez: la siguiente asoma al acabar esta
    for q0, (a, b, ws) in enumerate(lineas):
        ini = ini_[q0]; fin = min(b + 0.5, ini_[q0 + 1]) if q0 + 1 < len(lineas) else b + 0.5
        k = [f"{{\\k{round((ws[0][1] - ini) * 100)}}}"]
        for q, (w, x, y) in enumerate(ws):
            hasta = ws[q + 1][1] if q + 1 < len(ws) else y
            k.append(f"{{\\kf{max(1, round((hasta - x) * 100))}}}{w.replace('{', '(').replace('}', ')')} ")
        ev.append(f"Dialogue: 0,{_t(ini)},{_t(fin)},K,,0,0,0,,{''.join(k).rstrip()}")
    if credito: ev.append(f"Dialogue: 0,{_t(max(0, dur - 6))},{_t(dur)},C,,0,0,0,,{credito}")
    return cab + "\n".join(ev) + "\n"

VISUAL = ("Eres director de videos musicales. Para cada seccion de la letra escribe UNA descripcion visual en ingles (una escena concreta: lugar, objetos, luz, "
          "encuadre) que vaya con el genero y con lo que dice esa parte. Sin citar la letra, sin letreros ni texto en la imagen, sin personas reales. "
          "Responde solo con renglones numerados con el numero de la seccion ('1: descripcion', '2: descripcion', ...), exactamente uno por seccion, en orden.")
VACIO = (" Describe SOLO el lugar, VACIO: sin personas, sin animales, sin manos ni caras, sin instrumentos musicales (la banda se dibuja encima); "
         "lo que dice la letra se cuenta con objetos, luz y decorado del lugar.")
def visuales(secs, estilo, vacio=False):
    try:
        import llm
        r = llm.uno(VISUAL + (VACIO if vacio else "") + f" Son {len(secs)} secciones: {len(secs)} renglones.", f"Genero: {estilo}\n\n" + "\n\n".join(f"{k + 1} ({n}):\n" + "\n".join(ls) for k, (n, ls) in enumerate(secs)), max_tokens=120 * len(secs) + 100, temp=0.5)
    except Exception: return None
    return lee_visuales(r, len(secs))
def lee_visuales(r, n):
    d = dict((int(m.group(1)), m.group(2).strip()) for m in re.finditer(r"^\s*(\d+)\s*[:.)-]\s*(.+)$", r or "", re.M))
    if all(k + 1 in d for k in range(n)): return [d[k + 1] for k in range(n)]
    ls = [m.group(1).strip() for m in re.finditer(r"^\s*(?:N\s*[:.)-]|[-*•])\s*(.+)$", r or "", re.M)]
    return ls if len(ls) == n else None
SIN = "Cinematic music video still, no text, no letters, no captions, no watermark."
TOMA = ("Wide establishing shot.", "Dramatic close-up detail shot, shallow depth of field.", "Low angle shot with strong backlight.")
def partes(secs, alineadas, dur, estilo, vis=None):
    out, k, sec = [dict(a=0.0, tipo="intro", seccion=None)], 0, []
    for q, (nombre, ls) in enumerate(secs):
        if k >= len(alineadas): break
        sec.append((q, nombre, alineadas[k][0], alineadas[min(k + len(ls), len(alineadas)) - 1][1])); k += len(ls)
    for j, (q, nombre, a, b) in enumerate(sec):
        out.append(dict(a=max(0.0, a - 0.5), tipo="coro" if re.search(r"chorus|coro|estribillo|hook", nombre, re.I) else "seccion", seccion=q))
        sig = sec[j + 1][2] if j + 1 < len(sec) else dur
        if sig - b > HUECO: out.append(dict(a=b + 1.0, tipo="instrumental" if j + 1 < len(sec) else "final", seccion=q))
    out.sort(key=lambda x: x["a"])
    out = [x for x in out if x["a"] <= dur - 2]   # una cancion de 30 s con mas letra: la ultima parte empezaba despues del final
    out = [x for q, x in enumerate(out) if q + 1 == len(out) or out[q + 1]["a"] - x["a"] >= 2]   # sin partes de menos de 2 s (intro vacia)
    out[0]["a"] = 0.0
    for q, x in enumerate(out):
        x["b"] = out[q + 1]["a"] if q + 1 < len(out) else dur
        base = (vis[x["seccion"]] if vis and x["seccion"] is not None else f"Imagery inspired by: {'; '.join(secs[x['seccion']][1][:4]).lower()}." if x["seccion"] is not None else "")
        if x["tipo"] == "intro": x["prompts"] = [f"{SIN} Empty atmospheric establishing shot (a place, no people, no band, no logo) that sets the mood of this music: {estilo}"]
        elif x["tipo"] in ("instrumental", "final"): x["prompts"] = [f"{SIN} {base} {TOMA[2]} Mood: {estilo}"]
        else: x["prompts"] = [f"{SIN} {base} {TOMA[i]} Mood: {estilo}" for i in range(2 if x["b"] - x["a"] >= 12 else 1)]
    return out

def _onda(audio, sr=22050):
    import numpy as np
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", audio, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)
def golpes_de(y, sr=22050, hop=512):
    import numpy as np   # ponytail: sin librosa (numba no carga con NumPy 2.5); tempo fijo en toda la cancion (ACE no cambia de tempo)
    n = 2048; fr = np.lib.stride_tricks.sliding_window_view(np.pad(y, (n // 2, n // 2)), n)[::hop] * np.hanning(n)
    S = np.log1p(np.abs(np.fft.rfft(fr, axis=1)) * 10); o = np.maximum(0, np.diff(S, axis=0)).sum(1); o = np.r_[0, o]
    o = (o - np.convolve(o, np.ones(16) / 16, "same")).clip(0); fps = sr / hop; dur = len(y) / sr
    if o.max() <= 0: return 120.0, np.arange(0, dur, 0.5)
    ac = np.correlate(o, o, "full")[len(o) - 1:]; lags = np.arange(len(ac)) / fps
    ok = (lags >= 60 / 200) & (lags <= 60 / 55); bpms = 60 / lags[ok]
    pesa = ac[ok] * np.exp(-0.5 * (np.log2(bpms / 120) / 0.9) ** 2)   # preferencia suave por ~120 bpm (evita la mitad o el doble)
    per = lags[ok][np.argmax(pesa)] * fps; bpm = 60 * fps / per
    fases = np.arange(0, per, 0.5); suma = [o[np.round(np.arange(f, len(o), per)).astype(int).clip(0, len(o) - 1)].sum() for f in fases]
    t = np.arange(fases[int(np.argmax(suma))], len(o), per); w = max(1, int(0.07 * fps)); out = []
    for x in t:   # cada golpe se corre al pico de inicio mas cercano (+-70 ms)
        i = int(round(x)); a, b = max(0, i - w), min(len(o), i + w + 1); out.append((a + int(np.argmax(o[a:b]))) / fps if b > a else x / fps)
    return float(bpm), np.asarray(out)
def ritmo(audio):
    import numpy as np
    sr = 22050; y = _onda(audio, sr); bpm, t = golpes_de(y, sr)
    c = np.r_[0, np.cumsum(y.astype(np.float64) ** 2)]; i = (t * sr).astype(int); a, b = (i - sr // 4).clip(0, len(y)), (i + sr // 4).clip(0, len(y))
    e = np.sqrt((c[b] - c[a]) / np.maximum(1, b - a))   # energia de medio segundo alrededor de cada golpe
    lo, hi = np.percentile(e, 10), np.percentile(e, 95)
    return bpm, t, np.clip((e - lo) / max(1e-6, hi - lo), 0, 1)

MOVS = ("acerca", "aleja", "izquierda", "derecha", "sube", "baja", "diagonal", "quieta")
def acentos(pts, golpes, energia):
    import numpy as np   # entrada al coro o al solo, salto de energia, y cada 4 compases dentro del coro; nunca dos a menos de 2.5 s
    g, e, out = np.asarray(golpes, float), np.asarray(energia, float), []
    for x in pts:
        for n, i in enumerate(np.nonzero((g >= x["a"]) & (g < x["b"]))[0]):
            if (n == 0 and x["tipo"] in ("coro", "instrumental") or i >= 4 and e[i] - e[i - 4] > .2 or x["tipo"] == "coro" and n % 16 == 0 and e[i] > .55) \
                    and (not out or g[i] - out[-1] >= 2.5): out.append(float(g[i]))
    return out
def tomas(pts, golpes, energia, semilla=0):
    import numpy as np
    rng = np.random.default_rng(semilla); out = []; ult = None
    for q, x in enumerate(pts):
        g = [t for t in golpes if x["a"] <= t < x["b"]]; idx = [i for i, t in enumerate(golpes) if x["a"] <= t < x["b"]]
        e = float(np.mean(energia[idx])) if idx else 0.3
        largos = (2, 4, 4, 6, 8) if x["tipo"] == "coro" or e > 0.66 else (6, 8, 8, 12) if e > 0.33 and x["tipo"] != "intro" else (8, 12, 16)
        cortes, k, ul = [x["a"]], 0, None
        while True:
            n = int(rng.choice([l for l in largos if l != ul] or largos)); ul = n; k += n
            if k >= len(g) or x["b"] - g[k] <= 0.8: break
            cortes.append(g[k])
        cortes.append(x["b"])
        for j in range(len(cortes) - 1):
            mov = rng.choice([m for m in MOVS if m != ult]); ult = mov
            out.append(dict(a=float(cortes[j]), b=float(cortes[j + 1]), img=(q, j % len(x["prompts"])), mov=str(mov), e=e,
                            entra=("destello" if x["tipo"] == "coro" and e > 0.5 else "fundido") if j == 0 and q else "fundido" if e < 0.4 and rng.random() < .5 else "corte"))
    return out

def _matriz(mov, u, z0, pulso, w, h, W, H):
    import numpy as np
    s = max(W / w, H / h) * (z0 + pulso); z = {"acerca": 0.14 * u, "aleja": 0.14 * (1 - u), "quieta": 0.03 * u}.get(mov, 0.08); s *= 1 + z
    lx, ly = max(0.0, (w * s - W) / 2), max(0.0, (h * s - H) / 2)   # holgura para panear sin salirse
    dx = {"izquierda": 1 - 2 * u, "derecha": 2 * u - 1, "diagonal": 2 * u - 1}.get(mov, 0.0) * lx
    dy = {"sube": 1 - 2 * u, "baja": 2 * u - 1, "diagonal": 1 - 2 * u}.get(mov, 0.0) * ly
    return np.float32([[s, 0, W / 2 - s * w / 2 + dx], [0, s, H / 2 - s * h / 2 + dy]])

def escribe(cuadros, audio, ass_txt, sal, W, H, dur):   # cuadros(): un generador de cuadros RGB; NVENC y, si no hay GPU para video, x264
    for cv in (["h264_nvenc", "-preset", "p4", "-cq", "23"], ["libx264", "-preset", "veryfast", "-crf", "22"]):
        with tempfile.TemporaryDirectory(prefix="velanovus-video-") as d:
            with open(f"{d}/k.ass", "w", encoding="utf-8") as f: f.write(ass_txt)
            pr = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-i", os.path.abspath(audio), "-vf", "ass=k.ass", "-map", "0:v", "-map", "1:a",
                                   "-c:v", *cv, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.3f}", "-movflags", "+faststart", os.path.abspath(sal)], cwd=d, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL if "nvenc" in cv[0] else None)
            try:
                for c in cuadros(): pr.stdin.write(c)
                pr.stdin.close()
            except BrokenPipeError: pass
            except BaseException: pr.kill(); pr.wait(); os.path.exists(sal) and os.remove(sal); raise
            if pr.wait() == 0: return sal
    raise RuntimeError("ffmpeg no pudo escribir el video")
def render(audio, imagenes, shots, golpes, ass_txt, sal, W=ANCHO, H=ALTO):
    import cv2, numpy as np
    src = {k: cv2.cvtColor(cv2.imread(v), cv2.COLOR_BGR2RGB) for k, v in imagenes.items()}; dur = shots[-1]["b"]; g = np.asarray(golpes, float)
    def cuadro(sh, t):
        im = src[tuple(sh["img"])]; u = (t - sh["a"]) / max(0.1, sh["b"] - sh["a"]); prev = g[g <= t + 1e-3]
        p = 0.05 * (0.4 + sh["e"]) * np.exp(-(t - prev[-1]) / 0.15) if len(prev) else 0.0   # golpe de zoom en el acento
        return cv2.warpAffine(im, _matriz(sh["mov"], u, 1.02, p, im.shape[1], im.shape[0], W, H), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    def cuadros():
        for k in range(int(dur * FPS)):
            t = k / FPS; i = next((q for q, x in enumerate(shots) if x["a"] <= t < x["b"]), len(shots) - 1); sh = shots[i]; f = cuadro(sh, t).astype(np.float32); dt = t - sh["a"]
            if sh["entra"] == "fundido" and dt < FUNDIDO and i: f = f * (dt / FUNDIDO) + cuadro(shots[i - 1], t) * (1 - dt / FUNDIDO)   # se cruza con la toma anterior
            elif sh["entra"] == "destello" and dt < 0.25: f = f + (255 - f) * (1 - dt / 0.25) * 0.8   # destello blanco al entrar al coro
            f *= min(1, t / 0.5) * max(0.0, min(1, dur - t))   # entra de negro y sale a negro
            yield np.clip(f, 0, 255).astype(np.uint8).tobytes()
    return escribe(cuadros, audio, ass_txt, sal, W, H, dur)

def _llama(nombre, **k):   # en el trabajador, por la cola de la GPU; en su hilo o fuera de él, directo
    import orquesta
    return (LLAMA if LLAMA and getattr(orquesta, "HILO_GPU", None) != threading.get_ident() else orquesta.llama)(nombre, **k)
def oye(voz, letra):   # palabras cantadas con sus tiempos
    import futo, llm
    i = "en" if llm.idioma_texto(letra) == "en" else "es"; hay = futo.instalados()
    return _llama("futo", audios=[voz], tiempos=True, idioma=i if i in hay else hay[0])[0]
def usa(audio, letra, estilo, sal, credito=None, imagenes=None, palabras=None, jaula=None, semilla=None, formato="horizontal"):
    import audio as au
    dur = len(au.lee(audio, 8000)) / 8000; secs = secciones(letra); lineas = [l for _, ls in secs for l in ls]
    if palabras is None and lineas: palabras = oye(_llama("separa_musica", audios=[audio], fuente="vocals")[0], letra)
    al = [x for x in (alinea(lineas, palabras, [g for g, (_, ls) in enumerate(secs) for _ in ls]) if lineas else []) if x[0] < dur - 0.5]   # lo que no alcanzó a cantarse no sale
    pts = partes(secs, al, dur, estilo[:300], visuales(secs, estilo[:300]) if imagenes is None and secs else None); W, H = TAM.get(formato, TAM["horizontal"]); bpm, golpes, energia = ritmo(audio)
    with tempfile.TemporaryDirectory(prefix="velanovus-escenas-") as d:
        if imagenes is None:
            imagenes = {}
            for n, k in enumerate((q, j) for q, x in enumerate(pts) for j in range(len(x["prompts"]))):
                imagenes[k] = _llama("genera_imagen", descripciones=[pts[k[0]]["prompts"][k[1]]], formato="9:16" if formato == "vertical" else "16:9", idioma="en", jaula=jaula, guarda=d, semilla=int(semilla or 0) + n)[0]
        render(audio, imagenes, tomas(pts, golpes, energia, int(semilla or 0)), acentos(pts, golpes, energia), ass(al, credito, dur, W, H), sal, W, H)
    with open(sal[:-4] + ".json", "w", encoding="utf-8") as f: json.dump({"lineas": al, "partes": pts, "bpm": bpm, **({"_credito": credito} if credito else {})}, f, ensure_ascii=False, indent=1)
    return sal

if __name__ == "__main__":   # con una canción de mentira (bombo a 120 golpes por minuto) e imágenes lisas
    import numpy as np, soundfile as sf
    from PIL import Image
    letra = "[Verse 1]\nmi perro corre feliz\nbajo la luna redonda\n[Chorus]\ncorre perro valiente"; oidas = [("mi", 2.0, 2.2), ("pero", 2.2, 2.6), ("corre", 2.6, 3.0), ("feliz", 3.0, 3.5), ("bajo", 4.0, 4.3), ("luna", 4.6, 5.0), ("redonda", 5.0, 5.6), ("corre", 8.0, 8.4), ("perro", 8.4, 8.8), ("valiente", 8.8, 9.5)]
    secs = secciones(letra); assert [n for n, _ in secs] == ["Verse 1", "Chorus"]
    al = alinea([l for _, ls in secs for l in ls], oidas, [0, 0, 1]); assert all(abs(x[0] - y) < .2 for x, y in zip(al, (2, 4, 8))) and all(a[1] <= b[0] for a, b in zip(al, al[1:])), al
    assert lee_visuales("1: a park\n2: the moon", 2) == ["a park", "the moon"] and lee_visuales("nada", 2) is None
    sr = 22050; t = np.arange(sr * 12) / sr; y = np.sin(2 * np.pi * 60 * t) * np.exp(-18 * (t % .5)); bpm, g = golpes_de(y.astype(np.float32)); assert 115 < bpm < 125, bpm
    with tempfile.TemporaryDirectory() as d:
        sf.write(f"{d}/a.wav", y * .5, sr)
        def falso(n, **k): r = f"{k['guarda']}/{len(os.listdir(k['guarda']))}.png"; Image.new("RGB", (320, 180), (90, 60 + 20 * (int(k["semilla"]) % 5), 160)).save(r); return [r]
        _llama = falso; visuales = lambda s, e, vacio=False: ["a park"] * len(s)
        for fmt, tam in (("horizontal", "1280,720"), ("vertical", "720,1280")):
            usa(f"{d}/a.wav", letra, "happy cumbia", f"{d}/v.mp4", "Música: ACE Music (acemusic.ai)", palabras=oidas, jaula=d, semilla=3, formato=fmt)
            v = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height:format=duration", "-of", "csv=p=0", f"{d}/v.mp4"], capture_output=True, text=True).stdout; assert tam in v and "aac" in v and 11.5 < float(v.split()[-1]) < 12.5, v
    print("ok video_musical")
