# Experto EXTERNO subtitula: FUTO con tiempos por palabra -> .srt, y ffmpeg para ponerlo en el video.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = ("Subtitulos de un video o audio (espanol o ingles): genera el .srt con tiempos y devuelve el VIDEO con los subtitulos puestos; "
               "los subtitulos pueden ir traducidos a otro idioma. Para solo el texto de lo que se dice usa futo.")
ENTRADA = {"rutas": "videos o audios ADJUNTOS (ruta o lista de rutas: datos)", "a": "idioma en que se piden los subtitulos: 'es' (en espanol), 'en' (en ingles), 'fr'... (opcional; por defecto el que se habla)",
           "idioma": "idioma hablado en el video: 'es', 'en' o 'auto' (opcional; por defecto se detecta)",
           "quemados": "False solo si se piden como pista aparte o seleccionable (opcional; por defecto van dibujados en la imagen: el navegador, WhatsApp y las redes no muestran la pista)"}
SALIDA = "por archivo: de un video, la ruta del video con los subtitulos (el .srt queda al lado); de un audio, la ruta del .srt"
ISO3 = {"es": "spa", "en": "eng", "fr": "fra", "de": "deu", "pt": "por", "it": "ita", "ca": "cat", "zh": "zho", "ja": "jpn", "ko": "kor", "ru": "rus", "ar": "ara"}
def incrusta(v, s, modo="pista", idioma="es"):
    import audio, subprocess, tempfile, shutil, programas.archivos as A
    base, ext = os.path.splitext(v); sal = A._libre(f"{base}.subtitulado.{'mkv' if ext.lower() == '.mkv' and modo == 'pista' else 'mp4'}")
    if modo == "quemados":
        with tempfile.TemporaryDirectory(prefix="sub_") as d:   # el filtro subtitles no tolera ' : , en la ruta: copia con nombre seguro
            shutil.copy(s, f"{d}/s.srt"); return audio.codifica(["-i", v, "-vf", f"subtitles={d}/s.srt:force_style='FontSize=20,Outline=2'", "-c:a", "copy" if ext.lower() in (".mp4", ".mov", ".mkv") else "aac"], sal)
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-y", "-i", v, "-i", s, "-map", "0", "-map", "-0:s?", "-map", "1", "-c", "copy",
                    "-c:s", "srt" if sal.endswith(".mkv") else "mov_text", "-metadata:s:s:0", f"language={ISO3.get(idioma, idioma)}", "-disposition:s:0", "default", sal], check=True, timeout=600)
    return sal
POR_ELEMENTO = False
PAUSA, CAR, SEG = 0.7, 84, 6.0   # nuevo subtitulo tras una pausa de 0.7 s, o al pasar de 84 caracteres (2 renglones de 42) o de 6 s
def cortes(P):
    out, cur = [], []
    for w in P:
        if cur and (w[1] - cur[-1][2] > PAUSA or len(" ".join(x[0] for x in cur)) + len(w[0]) + 1 > CAR or w[2] - cur[0][1] > SEG): out.append(cur); cur = []
        cur.append(w)
    return [(c[0][1], c[-1][2], " ".join(x[0] for x in c)) for c in out + ([cur] if cur else [])]
def _dos(t):   # parte en 2 renglones si pasa de 42 caracteres, en el espacio mas cercano a la mitad
    if len(t) <= 42: return t
    i = min((k for k, c in enumerate(t) if c == " "), key=lambda k: abs(k - len(t) // 2)); return t[:i] + "\n" + t[i + 1:]
def _hora(s): m = round(max(0, s) * 1000); return f"{m // 3600000:02d}:{m // 60000 % 60:02d}:{m // 1000 % 60:02d},{m % 1000:03d}"
def srt(cs): return "\n".join(f"{i}\n{_hora(a)} --> {_hora(b)}\n{_dos(t[:1].upper() + t[1:])}\n" for i, (a, b, t) in enumerate(cs, 1))
JAULA = True   # API: el audio ya decodificado se guarda (wav) y el .srt queda en la carpeta del cliente
def usa(rutas, a=None, idioma="auto", quemados=True, video=None, jaula=None):
    import audio, futo, programas.archivos as A, numpy as np
    rutas = [rutas] if isinstance(rutas, str) or (isinstance(rutas, np.ndarray) and rutas.ndim == 1) else list(rutas)
    rutas = [r if isinstance(r, str) else audio.archivo(r, jaula, "subtitulos") for r in rutas]; W = audio.ondas(rutas); out = []
    I = futo.detecta(W) if idioma in (None, "auto") else [("en" if str(idioma).lower()[:2] in ("en", "in") else "es")] * len(W)
    if a:
        import orquesta
        if "traduce" in orquesta.registro(): import traduce; a = traduce._codigo(a)
        elif str(a).lower()[:2] in ("es", "en") and all(str(a).lower()[:2] == i for i in I): a = str(a).lower()[:2]
        else: raise ValueError("para traducir los subtítulos falta el experto traduce")
    for r, w, ii in zip(rutas, W, I):
        c = cortes(futo.usa([w], tiempos=True, idioma=ii)[0]); dest = a or ii
        if not c: raise ValueError(f"no se oye voz en {os.path.basename(r)}: no hay nada que subtitular")
        if dest != ii: tr = traduce.usa([t for _, _, t in c], dest, ii); c = [(x, y, t) for (x, y, _), t in zip(c, tr)]
        s = A._libre(os.path.splitext(r)[0] + (f".{dest}" if a else "") + ".srt")
        with open(s, "w", encoding="utf-8") as g: g.write(srt(c))
        out.append(incrusta(r, s, "pista" if video == "pista" or (video is None and str(quemados).lower() in ("false", "0", "no")) else "quemados", dest) if r.lower().endswith(audio.VIDEO) else s)
    return out
if __name__ == "__main__":
    P = [("uno", 0, .4), ("dos", .5, .9), ("tres", 2.0, 2.3)] + [("palabra", 3 + k * .4, 3.3 + k * .4) for k in range(40)]; C = cortes(P)
    assert C[0] == (0, .9, "uno dos") and all(b - a <= SEG and len(t) <= CAR for a, b, t in C) and sum(len(t.split()) for _, _, t in C) == 43 and "00:00:02,000 -->" in srt(C) and _hora(3599.9996) == "01:00:00,000", (C, _hora(3599.9996))
    import habla, futo
    if habla.disponible() and "en" in futo.instalados():
        import audio, re, subprocess, tempfile
        with tempfile.TemporaryDirectory() as d:
            a = audio.archivo(habla.usa(["Good morning everyone. The weather is very nice today, so we are going to walk in the park."])[0], d, "a"); habla.apaga(); v = d + "/a/v.mp4"
            audio.codifica(["-f", "lavfi", "-i", "color=c=navy:s=320x240:d=6", "-i", a, "-c:a", "aac", "-shortest"], v)
            cuadro = lambda f: subprocess.run(["ffmpeg", "-v", "error", "-ss", "1", "-i", f, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "gray", "-"], capture_output=True).stdout
            q = usa(v, idioma="en")[0]; assert max(cuadro(v)) < 100 < 200 < max(cuadro(q)), q   # las letras blancas están en la imagen
            p = usa(v, idioma="en", quemados=False)[0]; assert b"subtitle" in subprocess.run(["ffprobe", "-v", "error", "-show_streams", p], capture_output=True).stdout and "weather" in open(d + "/a/v.srt").read()
    print("ok subtitula")
