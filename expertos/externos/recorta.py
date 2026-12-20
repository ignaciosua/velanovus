# Experto EXTERNO recorta: busca con FUTO dónde se dice una frase (o, con el modelo local, dónde se habla de un tema) y corta el clip.
import os, sys, re, difflib, unicodedata, subprocess, numpy as np
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [RAIZ, f"{RAIZ}/externos"]
DESCRIPCION = ("Corta un clip (fragmento de video o audio) donde se dice una frase o donde se habla de un tema, en espanol o ingles: edicion de video, "
               "'recorta donde dice X', 'dame el clip de cuando hablan de Y'. Devuelve clips de video, no texto: para saber que se dijo usa responde con el video.")
ENTRADA = {"rutas": "videos o audios ADJUNTOS donde buscar (ruta o lista de rutas: datos)", "frase": "palabras exactas que se dicen y se buscan (texto; opcional si hay tema)",
           "tema": "de que se habla en la parte buscada, si se busca por tema o significado y no por palabras exactas (texto; opcional)",
           "margen": "segundos antes y despues de la frase (opcional; por defecto el fragmento es la oracion completa donde se dice)",
           "idioma": "'es', 'en' o 'auto' (opcional)"}
SALIDA = "lista de clips (rutas), uno por cada vez que se dice, en orden; error claro si no se dice"
EJEMPLOS = ["recorta el video donde dice buenas noches", "corta la parte del video en que hablan del clima", "dame el clip donde hablan del partido", "sacame un clip de cuando mencionan la boda", "dame el fragmento donde dice buenos dias", "recorta del audio cuando menciona Madrid"]
JAULA = True
UMBRAL = 0.8      # parecido minimo (difflib) entre la frase y lo transcrito
MAX_CLIPS = 10
SR = 16000

def norm(t): return " ".join(re.sub(r"[^a-z0-9ñ' ]", " ", "".join(c for c in unicodedata.normalize("NFD", t.lower().replace("ñ", "\0")) if unicodedata.category(c) != "Mn").replace("\0", "ñ")).split())

def busca(P, frase):
    f = norm(frase); n = len(f.split()); W = [norm(p) for p, _, _ in P]; C = []
    for i in range(len(P)):
        for k in {max(1, n - 1), n, n + 1}:   # el ASR a veces junta o parte palabras
            if i + k <= len(P): C.append((difflib.SequenceMatcher(None, " ".join(W[i:i + k]), f).ratio(), i, i + k))
    out = []
    for r, i, j in sorted(C, reverse=True):
        if r < UMBRAL: break
        if all(j <= a or i >= b for _, a, b in out): out.append((r, i, j))
    mejor = max(C, default=(0, 0, 0))
    return sorted((P[i][1], P[j - 1][2], round(r, 2)) for r, i, j in out), (" ".join(W[mejor[1]:mejor[2]]), P[mejor[1]][1] if P else 0)

def tramo(a, b, frases, margen):   # fragmento: la oracion (subtitulo) que contiene la frase, o la frase +- margen
    if margen is not None: return max(0, a - float(margen)), b + float(margen)
    dentro = [(x, y) for x, y, _ in frases if y > a and x < b] or [(a, b)]
    return max(0, dentro[0][0] - 0.3), dentro[-1][1] + 0.3

BLOQUE = 150
SIS_TEMA = ("Te doy las frases numeradas de la transcripcion de un video. Responde solo con los numeros de las frases (seguidas) donde se habla "
            "del tema que pide el usuario, separados por comas. Si ninguna, responde 0.")
def por_tema(frases, tema):
    import llm
    B = [range(i, min(len(frases), i + BLOQUE)) for i in range(0, len(frases), BLOQUE)]
    R = llm.pide(SIS_TEMA, ["\n".join(f"{k - b[0] + 1}. {frases[k][2]}" for k in b) + f"\n\nTema: {tema}" for b in B], max_tokens=60)
    N = sorted({b[0] + int(x) - 1 for b, r in zip(B, R) for x in re.findall(r"\d+", r) if 0 < int(x) <= len(b)})
    G = []
    for k in N:
        if G and k - G[-1][-1] <= 2: G[-1].append(k)
        else: G.append([k])
    return [(frases[g[0]][0], frases[g[-1]][1]) for g in G]

def corta(r, a, b, sal):   # corte exacto (recodifica: con -c copy el corte cae en el cuadro clave anterior)
    import audio; e = ["-ss", f"{a:.2f}", "-i", r, "-t", f"{b - a:.2f}"]
    if r.lower().endswith(audio.VIDEO): audio.codifica([*e, "-c:a", "aac"], sal)
    else: subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-y", *e, "-vn", "-c:a", "pcm_s16le", sal], check=True, timeout=600)

def usa(rutas, frase=None, tema=None, margen=None, idioma="auto", jaula=None):
    import audio, futo, subtitula, programas.archivos as A
    rutas = [rutas] if isinstance(rutas, str) or (isinstance(rutas, np.ndarray) and rutas.ndim == 1) else list(rutas)
    if not norm(str(frase or "")) and not norm(str(tema or "")): raise ValueError("recorta: falta la frase o el tema a buscar")
    out = []
    for r in rutas:
        if not isinstance(r, str): r = audio.archivo(r, jaula, "recortes")
        w = audio.lee(r); P = futo.usa([w], tiempos=True, idioma=idioma)[0]
        frases = subtitula.cortes(P); base, ext = os.path.splitext(r)
        T = busca(P, frase)[0] if frase and not tema else []
        if T: T = [tramo(a, b, frases, margen) for a, b, _ in T]
        else:   # tema, o una frase que no se dice literal: por significado
            T = [(max(0, a - (float(margen) if margen is not None else 0.3)), b + (float(margen) if margen is not None else 0.3)) for a, b in por_tema(frases, tema or frase)]
            if not T: raise ValueError(f"recorta: no se dice ni se habla de '{tema or frase}'")
        for a, b in T[:MAX_CLIPS]:
            b = min(b, len(w) / SR)
            sal = A._libre(f"{base}.recorte_{int(a // 60):02d}m{a % 60:04.1f}s{'.mp4' if r.lower().endswith(audio.VIDEO) else '.wav'}"); corta(r, a, b, sal); out.append(sal)
    return out

if __name__ == "__main__":
    assert norm("¡Buenos DÍAS, Señor!") == "buenos dias señor"
    P = [(p, k, k + .8) for k, p in enumerate("hola a todos buenos dias vamos a empezar la reunion de hoy".split())]
    assert busca(P, "¡Buenos días!")[0] == [(3, 4.8, 1.0)] and not busca(P, "presupuesto anual")[0]
    import futo, habla
    if habla.disponible() and "en" in futo.instalados():
        import audio, tempfile
        with tempfile.TemporaryDirectory() as d:
            X = habla.usa(["The first topic is the budget for next year.", "The yellow trucks arrive on Monday morning.", "Finally, we will talk about the summer holidays."]); habla.apaga()
            w = np.concatenate([np.concatenate([x, np.zeros(SR, np.float32)]) for x in X]); f = audio.archivo(w, d, "a"); C = usa(f, "yellow trucks", idioma="en"); assert len(C) == 1, C
            y = audio.lee(C[0]); oye = futo.usa([y], idioma="en")[0]; assert "yellow trucks arrive" in oye and "budget" not in oye and "holidays" not in oye, oye
    print("ok recorta")
