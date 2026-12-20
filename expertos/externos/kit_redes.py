"""Kit para redes de cualquier video: miniatura 1280x720, portada 720x1280, textos listos para copiar, subtítulos .srt si el
video trae diálogos, corte vertical opcional y un .zip con todo. Solo CPU. Lo usa el servidor (POST /v1/kit_redes), no el plan."""
import json, os, re, shutil, subprocess, sys, time, zipfile
import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _p in (RAIZ, f"{RAIZ}/externos", f"{RAIZ}/monitos"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

URL_RE = re.compile(r"(?i)(https?://\S+|www\.\S+|\b[a-z0-9-]+\.(com|mx|org|net|io|ai|co)(?:/\S*)?)")
EMOJIS_RE = re.compile(r"[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F\u200D]")
F_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _fuente(tam):
    from PIL import ImageFont
    if os.path.exists(F_BOLD):
        return ImageFont.truetype(F_BOLD, tam)
    for alt in ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
                "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"):
        if os.path.exists(alt):
            return ImageFont.truetype(alt, tam)
    return ImageFont.load_default()


def _sin_emojis(s):
    return EMOJIS_RE.sub("", str(s or "")).strip()


def _envuelve(draw, texto, font, max_w, max_lineas=3):
    """Divide texto en renglones que caben en max_w px (máximo max_lineas)."""
    palabras = _sin_emojis(texto).split()
    if not palabras:
        return []
    lineas = []
    for p in palabras:
        if lineas and draw.textlength(lineas[-1] + " " + p, font=font) <= max_w:
            lineas[-1] += " " + p
        else:
            lineas.append(p)
    if len(lineas) > max_lineas:
        lineas = lineas[:max_lineas]
        if not lineas[-1].endswith("…"):
            lineas[-1] = lineas[-1].rstrip(".,;: ") + "…"
    return lineas


def _ajusta_titulo(draw, texto, max_w, tam_ini, tam_min, max_lineas=2):
    """Reduce el tamaño de fuente hasta que el título quepa limpio en max_lineas."""
    tam = tam_ini
    while tam >= tam_min:
        f = _fuente(tam)
        palabras = _sin_emojis(texto).split()
        ls = []
        for p in palabras:
            if ls and draw.textlength(ls[-1] + " " + p, font=f) <= max_w:
                ls[-1] += " " + p
            else:
                ls.append(p)
        if len(ls) <= max_lineas and all(draw.textlength(l, font=f) <= max_w for l in ls):
            return f, ls
        tam -= 4
    f = _fuente(tam_min)
    return f, _envuelve(draw, texto, f, max_w, max_lineas)


def info_video(video_path):
    """(W, H, dur_s) vía ffprobe."""
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-select_streams", "v:0",
         "-show_entries", "stream=width,height:format=duration", "-of", "json", video_path],
        capture_output=True, text=True, check=True,
    )
    d = json.loads(p.stdout)
    st = (d.get("streams") or [{}])[0]
    return int(st.get("width") or 1280), int(st.get("height") or 720), float((d.get("format") or {}).get("duration") or 0.0)


def _extrae_cuadro(video_path, t_seg, W, H):
    """Extrae 1 cuadro RGB escalado/recortado limpiamente (cover) a WxH."""
    from PIL import Image
    vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H}"
    raw = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-ss", f"{max(0.0, t_seg):.2f}", "-i", video_path,
         "-frames:v", "1", "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
        capture_output=True, check=True,
    ).stdout
    return Image.frombytes("RGB", (W, H), raw)


def _mejor_instante(video_path, dur):
    """Muestrea 5 instantes y elige el cuadro más nítido y no negro (evita fundidos)."""
    muestras = [dur * f for f in (0.18, 0.32, 0.48, 0.64, 0.78)] if dur > 3.0 else [max(0.1, dur * 0.3)]
    mejor_t, mejor_score = muestras[0], -1.0
    for t in muestras:
        try:
            im = _extrae_cuadro(video_path, t, 320, 180)
            a = np.asarray(im, dtype=np.float32)
            brillo = float(a.mean())
            if brillo < 18.0:
                continue
            gx = np.abs(np.diff(a, axis=1)).mean()
            gy = np.abs(np.diff(a, axis=0)).mean()
            score = float(gx + gy) + min(brillo, 120.0) * 0.15
            if score > mejor_score:
                mejor_score, mejor_t = score, t
        except Exception:
            continue
    return mejor_t


ETIQUETAS_FMT = {
    "es": {
        "noticiero": "NOTICIERO",
        "pasos": "GUÍA PASO A PASO",
        "documental": "DOCUMENTAL",
        "mito": "MITO VS REALIDAD",
        "top": "TOP CLAVES",
        "debate": "DEBATE",
        "clase": "EXPLICADO FÁCIL",
        "historia": "HISTORIA ANIMADA",
        "banda": "CANCIÓN COMPLETA",
        "video": "VIDEO",
    },
    "en": {
        "noticiero": "NEWS BRIEF",
        "pasos": "STEP BY STEP",
        "documental": "DOCUMENTARY",
        "mito": "MYTH VS REALITY",
        "top": "TOP POINTS",
        "debate": "DEBATE",
        "clase": "EXPLAINED",
        "historia": "ANIMATED STORY",
        "banda": "FULL SONG",
        "video": "VIDEO",
    },
}


def miniatura_monitos(guion, out_png, formato="16x9", tag="", titulo="", caja="", sub="", url_visual=""):
    """Renderiza miniatura 1280x720 (16x9) o portada 720x1280 (9x16) limpia directo desde stickman_escena
    usando el fondo y personajes reales de la escena 1 del guion (CERO subtítulos ni rótulos de fondo)."""
    from PIL import Image, ImageDraw
    import stickman_escena as S, stickman_figura as F, stickman_acciones as A

    idioma = guion.get("idioma", "es")
    escs = guion.get("escenas") or [{}]
    esc0 = escs[0]
    fondo = esc0.get("fondo") or "estudio"
    if fondo not in S.SUELOS:
        fondo = "estudio"

    estilos_map = {p.get("nombre"): p.get("vestuario", "leo") for p in guion.get("personajes", []) if p.get("nombre")}
    noms = [p.get("nombre") for p in esc0.get("personajes", []) if p.get("nombre")][:2]
    if not noms:
        noms = list(estilos_map.keys())[:2] or ["Ana", "Leo"]

    fh = guion.get("formato_historia") or "historia"
    tag = (tag or ETIQUETAS_FMT.get(idioma, ETIQUETAS_FMT["es"]).get(fh, "EXPLICADO")).upper()
    titulo = (titulo or guion.get("gancho") or esc0.get("rotulo") or "Video animado").strip()
    caja = (caja or esc0.get("rotulo") or guion.get("idea") or "").strip()
    if caja.lower() == titulo.lower():
        caja = (guion.get("idea") or "").strip()
    if caja.lower() == titulo.lower():
        caja = ""

    W, H = (1280, 720) if formato == "16x9" else (720, 1280)
    if formato == "16x9":
        xs = [1320, 1540] if len(noms) >= 2 else [1430]
        actores = [
            (A.Monito(x, sentido=-1, nombre=nom, estilo=F.ESTILOS.get(estilos_map.get(nom, "leo"), F.ESTILOS["leo"])), 900., None)
            for x, nom in zip(xs, noms)
        ]
        esc = S.Escena(fondo, actores, {}, {})
        base = esc.cuadro(0.2, 1080., (0, 0, 1280, 720), (1280, 720))

        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        for x in range(800):
            gd.line([(x, 0), (x, H)], fill=(10, 16, 32, int(246 * (1.0 - (x / 800.0) ** 1.85))))
        gd.rectangle((0, H - 16, W, H), fill=(244, 189, 53, 255))
        im = Image.alpha_composite(base.convert("RGBA"), grad).convert("RGB")
        d = ImageDraw.Draw(im)

        f_tag = _fuente(30)
        tw = max(280, int(d.textlength(_sin_emojis(tag), font=f_tag)) + 56)
        d.rounded_rectangle((48, 44, min(680, 48 + tw), 100), 12, fill=(214, 34, 42))
        d.text((48 + min(632, tw) / 2, 72), _sin_emojis(tag), font=f_tag, fill="white", anchor="mm")

        f_big, ls = _ajusta_titulo(d, titulo.upper(), 710, 88, 52, max_lineas=3)
        y = 128
        for idx, l in enumerate(ls):
            col = (244, 189, 53) if idx == len(ls) - 1 and len(ls) >= 2 else (255, 255, 255)
            d.text((48, y), l, font=f_big, fill=col, stroke_width=5, stroke_fill=(0, 0, 0))
            y += int(f_big.size * 1.16)

        if caja:
            f_c, cls = _ajusta_titulo(d, caja, 640, 36, 26, max_lineas=2)
            ch = len(cls) * int(f_c.size * 1.2) + (42 if sub else 28)
            cy = min(H - 120 - ch if url_visual else H - 46 - ch, max(y + 24, 410))
            cw = max(480, int(max(d.textlength(l, font=f_c) for l in cls)) + 56)
            d.rounded_rectangle((48, cy, min(720, 48 + cw), cy + ch), 16, fill=(20, 132, 72), outline=(255, 255, 255), width=3)
            yy = cy + 14
            for l in cls:
                d.text((74, yy), l, font=f_c, fill="white")
                yy += int(f_c.size * 1.2)
            if sub:
                d.text((74, yy + 2), _sin_emojis(sub), font=_fuente(24), fill=(230, 255, 235))

        if url_visual:
            f_u = _fuente(28)
            uw = max(380, int(d.textlength(url_visual, font=f_u)) + 64)
            d.rounded_rectangle((48, H - 106, 48 + uw, H - 38), 14, fill=(14, 20, 36), outline=(244, 189, 53), width=3)
            d.text((48 + uw / 2, H - 72), url_visual, font=f_u, fill=(244, 189, 53), anchor="mm")
    else:
        # Portada vertical 9:16 (720x1280): personajes centrados abajo-medio, titular grande arriba
        xs = [560, 740] if len(noms) >= 2 else [650]
        actores = [
            (A.Monito(x, sentido=1 if i == 0 else -1, nombre=nom, estilo=F.ESTILOS.get(estilos_map.get(nom, "leo"), F.ESTILOS["leo"])), 950., None)
            for i, (x, nom) in enumerate(zip(xs, noms))
        ]
        esc = S.Escena(fondo, actores, {}, {})
        raw = esc.cuadro(0.2, None, (200, 0, 880, 720), (880, 720))
        # Escala a cobertura vertical 720x1280 enfocada en los personajes
        k = H / raw.height
        rw = round(raw.width * k)
        base = raw.resize((rw, H)).crop(((rw - W) // 2, 0, (rw - W) // 2 + W, H))

        grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        gd = ImageDraw.Draw(grad)
        for y in range(560):
            gd.line([(0, y), (W, y)], fill=(10, 16, 32, int(240 * (1.0 - (y / 560.0) ** 1.5))))
        for y in range(H - 260, H):
            gd.line([(0, y), (W, y)], fill=(10, 16, 32, int(230 * ((y - (H - 260)) / 260.0))))
        gd.rectangle((0, H - 16, W, H), fill=(244, 189, 53, 255))
        im = Image.alpha_composite(base.convert("RGBA"), grad).convert("RGB")
        d = ImageDraw.Draw(im)

        f_tag = _fuente(28)
        tw = max(260, int(d.textlength(_sin_emojis(tag), font=f_tag)) + 52)
        d.rounded_rectangle(((W - tw) // 2, 92, (W + tw) // 2, 146), 12, fill=(214, 34, 42))
        d.text((W / 2, 119), _sin_emojis(tag), font=f_tag, fill="white", anchor="mm")

        f_big, ls = _ajusta_titulo(d, titulo.upper(), W - 96, 68, 42, max_lineas=4)
        y = 186
        for idx, l in enumerate(ls):
            col = (244, 189, 53) if idx == len(ls) - 1 and len(ls) >= 2 else (255, 255, 255)
            d.text((W / 2, y), l, font=f_big, fill=col, anchor="ma", stroke_width=5, stroke_fill=(0, 0, 0))
            y += int(f_big.size * 1.18)

        if caja:
            f_c, cls = _ajusta_titulo(d, caja, W - 120, 32, 24, max_lineas=2)
            ch = len(cls) * int(f_c.size * 1.2) + 28
            cy = H - 220 if url_visual else H - 150
            d.rounded_rectangle((48, cy, W - 48, cy + ch), 16, fill=(20, 132, 72), outline=(255, 255, 255), width=3)
            yy = cy + 14
            for l in cls:
                d.text((W / 2, yy), l, font=f_c, fill="white", anchor="ma")
                yy += int(f_c.size * 1.2)

        if url_visual:
            f_u = _fuente(28)
            uw = max(360, int(d.textlength(url_visual, font=f_u)) + 64)
            d.rounded_rectangle(((W - uw) // 2, H - 108, (W + uw) // 2, H - 42), 14, fill=(14, 20, 36), outline=(244, 189, 53), width=3)
            d.text((W / 2, H - 75), url_visual, font=f_u, fill=(244, 189, 53), anchor="mm")

    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    im.save(out_png, optimize=True)
    return out_png


def miniatura_banda(video_path, meta_json, out_png, formato="16x9", titulo="", subtitulo="", etiqueta="", url_visual=""):
    """Crea miniatura 1280x720 o portada 720x1280 desde el primer coro del video musical con barra inferior oscura sólida
    (cubre por completo cualquier línea de karaoke del cuadro base)."""
    from PIL import Image, ImageDraw
    _, _, dur = info_video(video_path)
    partes = (meta_json or {}).get("partes") or []
    coros = [p for p in partes if p.get("tipo") == "coro"]
    t_frame = min(max(1.0, coros[0]["a"] + 2.5), max(0.5, dur - 2.0)) if coros else dur * 0.30

    W, H = (1280, 720) if formato == "16x9" else (720, 1280)
    base = _extrae_cuadro(video_path, t_frame, W, H)
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    idioma = (meta_json or {}).get("idioma", "es")
    etiqueta = (etiqueta or ETIQUETAS_FMT.get(idioma, ETIQUETAS_FMT["es"])["banda"]).upper()
    titulo = (titulo or "CANCIÓN ORIGINAL").strip().upper()
    subtitulo = subtitulo or ("Canción original · Banda animada" if idioma == "es" else "Original song · Animated band")

    if formato == "16x9":
        for y in range(260):
            gd.line([(0, y), (W, y)], fill=(12, 10, 22, int(230 * (1.0 - y / 260.0))))
        for y in range(548, 592):
            gd.line([(0, y), (W, y)], fill=(12, 14, 24, int(248 * ((y - 548) / 44.0))))
        gd.rectangle((0, 592, W, 706), fill=(12, 14, 24, 252))
        gd.rectangle((0, 706, W, H), fill=(255, 196, 42, 255))
        im = Image.alpha_composite(base.convert("RGBA"), grad).convert("RGB")
        d = ImageDraw.Draw(im)

        f_tag = _fuente(30)
        tw = max(300, int(d.textlength(_sin_emojis(etiqueta), font=f_tag)) + 56)
        d.rounded_rectangle((44, 28, 44 + tw, 80), 12, fill=(214, 34, 42))
        d.text((44 + tw / 2, 54), _sin_emojis(etiqueta), font=f_tag, fill="white", anchor="mm")

        f_big, ls = _ajusta_titulo(d, titulo, 1180, 92, 66, max_lineas=1)
        if len(ls) > 1 or d.textlength(ls[0], font=f_big) > 1180:
            f_big, ls = _ajusta_titulo(d, titulo, 1180, 84, 52, max_lineas=2)
        y = 104
        for l in ls:
            d.text((W / 2, y), l, font=f_big, fill=(255, 212, 54), anchor="ma", stroke_width=6, stroke_fill=(0, 0, 0))
            y += int(f_big.size * 1.12)

        d.text((48, 648), _sin_emojis(subtitulo), font=_fuente(40), fill="white", anchor="lm")
        if url_visual:
            f_u = _fuente(28)
            uw = max(280, int(d.textlength(url_visual, font=f_u)) + 56)
            d.rounded_rectangle((W - 44 - uw, 614, W - 44, 680), 12, fill=(20, 26, 42), outline=(255, 212, 54), width=3)
            d.text((W - 44 - uw / 2, 647), url_visual, font=f_u, fill=(255, 212, 54), anchor="mm")
    else:
        for y in range(440):
            gd.line([(0, y), (W, y)], fill=(12, 10, 22, int(235 * (1.0 - y / 440.0))))
        for y in range(H - 310, H - 250):
            gd.line([(0, y), (W, y)], fill=(12, 14, 24, int(250 * ((y - (H - 310)) / 60.0))))
        gd.rectangle((0, H - 250, W, H - 16), fill=(12, 14, 24, 252))
        gd.rectangle((0, H - 16, W, H), fill=(255, 196, 42, 255))
        im = Image.alpha_composite(base.convert("RGBA"), grad).convert("RGB")
        d = ImageDraw.Draw(im)

        f_tag = _fuente(28)
        tw = max(280, int(d.textlength(_sin_emojis(etiqueta), font=f_tag)) + 52)
        d.rounded_rectangle(((W - tw) // 2, 90, (W + tw) // 2, 142), 12, fill=(214, 34, 42))
        d.text((W / 2, 116), _sin_emojis(etiqueta), font=f_tag, fill="white", anchor="mm")

        f_big, ls = _ajusta_titulo(d, titulo, W - 80, 72, 44, max_lineas=3)
        y = 180
        for l in ls:
            d.text((W / 2, y), l, font=f_big, fill=(255, 212, 54), anchor="ma", stroke_width=6, stroke_fill=(0, 0, 0))
            y += int(f_big.size * 1.15)

        d.text((W / 2, H - 170 if url_visual else H - 130), _sin_emojis(subtitulo), font=_fuente(34), fill="white", anchor="mm")
        if url_visual:
            f_u = _fuente(28)
            uw = max(320, int(d.textlength(url_visual, font=f_u)) + 56)
            d.rounded_rectangle(((W - uw) // 2, H - 114, (W + uw) // 2, H - 48), 12, fill=(20, 26, 42), outline=(255, 212, 54), width=3)
            d.text((W / 2, H - 81), url_visual, font=f_u, fill=(255, 212, 54), anchor="mm")

    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    im.save(out_png, optimize=True)
    return out_png


def miniatura_general(video_path, out_png, formato="16x9", titulo="VIDEO", subtitulo="", etiqueta="VIDEO", url_visual=""):
    """Miniatura limpia 16:9 o portada 9:16 para cualquier video (doblaje, 3D, subtitulado o subido por el usuario)."""
    from PIL import Image, ImageDraw
    _, _, dur = info_video(video_path)
    t_best = _mejor_instante(video_path, dur)
    W, H = (1280, 720) if formato == "16x9" else (720, 1280)
    base = _extrae_cuadro(video_path, t_best, W, H)

    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    if formato == "16x9":
        for x in range(820):
            gd.line([(x, 0), (x, H)], fill=(12, 16, 28, int(235 * (1.0 - (x / 820.0) ** 1.7))))
        gd.rectangle((0, H - 16, W, H), fill=(244, 189, 53, 255))
        im = Image.alpha_composite(base.convert("RGBA"), grad).convert("RGB")
        d = ImageDraw.Draw(im)
        f_tag = _fuente(28)
        tw = max(200, int(d.textlength(_sin_emojis(etiqueta).upper(), font=f_tag)) + 48)
        d.rounded_rectangle((48, 46, 48 + tw, 98), 12, fill=(214, 34, 42))
        d.text((48 + tw / 2, 72), _sin_emojis(etiqueta).upper(), font=f_tag, fill="white", anchor="mm")
        f_big, ls = _ajusta_titulo(d, titulo.upper(), 720, 86, 48, max_lineas=3)
        y = 136
        for idx, l in enumerate(ls):
            col = (244, 189, 53) if idx == len(ls) - 1 and len(ls) >= 2 else (255, 255, 255)
            d.text((48, y), l, font=f_big, fill=col, stroke_width=5, stroke_fill=(0, 0, 0))
            y += int(f_big.size * 1.16)
        if subtitulo:
            d.text((48, min(H - 80, y + 28)), _sin_emojis(subtitulo), font=_fuente(34), fill=(230, 236, 245), stroke_width=3, stroke_fill=(0, 0, 0))
    else:
        for y in range(520):
            gd.line([(0, y), (W, y)], fill=(12, 16, 28, int(235 * (1.0 - (y / 520.0) ** 1.5))))
        gd.rectangle((0, H - 16, W, H), fill=(244, 189, 53, 255))
        im = Image.alpha_composite(base.convert("RGBA"), grad).convert("RGB")
        d = ImageDraw.Draw(im)
        f_tag = _fuente(28)
        tw = max(200, int(d.textlength(_sin_emojis(etiqueta).upper(), font=f_tag)) + 48)
        d.rounded_rectangle(((W - tw) // 2, 92, (W + tw) // 2, 144), 12, fill=(214, 34, 42))
        d.text((W / 2, 118), _sin_emojis(etiqueta).upper(), font=f_tag, fill="white", anchor="mm")
        f_big, ls = _ajusta_titulo(d, titulo.upper(), W - 96, 68, 42, max_lineas=4)
        y = 186
        for idx, l in enumerate(ls):
            col = (244, 189, 53) if idx == len(ls) - 1 and len(ls) >= 2 else (255, 255, 255)
            d.text((W / 2, y), l, font=f_big, fill=col, anchor="ma", stroke_width=5, stroke_fill=(0, 0, 0))
            y += int(f_big.size * 1.18)
    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    im.save(out_png, optimize=True)
    return out_png


def _fmt_srt_ts(seg):
    ms = max(0, int(round(float(seg) * 1000)))
    h, rem = divmod(ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def exporta_srt(meta_json, out_srt):
    """Exporta subtítulos SRT estándar desde un JSON de banda_monitos (lineas) o video_monitos (subtitulos)."""
    if not meta_json:
        return None
    bloques = []
    if meta_json.get("lineas"):
        for item in meta_json["lineas"]:
            a, b = float(item[0]), float(item[1])
            pals = item[2] if len(item) > 2 else []
            txt = " ".join(w[0] if isinstance(w, (list, tuple)) else str(w) for w in pals).strip()
            if txt and b > a:
                bloques.append((a, b, txt))
    elif meta_json.get("subtitulos"):
        for item in meta_json["subtitulos"]:
            a, b, txt = float(item["a"]), float(item["b"]), str(item.get("texto", "")).strip()
            if txt and b > a:
                bloques.append((a, b, txt))
    if not bloques:
        return None
    lineas = []
    for idx, (a, b, txt) in enumerate(bloques, 1):
        lineas.append(f"{idx}\n{_fmt_srt_ts(a)} --> {_fmt_srt_ts(b)}\n{txt}\n")
    os.makedirs(os.path.dirname(os.path.abspath(out_srt)), exist_ok=True)
    open(out_srt, "w", encoding="utf-8").write("\n".join(lineas))
    return out_srt


def extrae_capitulos(meta_json):
    """Devuelve lista [{tiempo, titulo}] desde video_monitos (capitulos) o banda_monitos (partes)."""
    if not meta_json:
        return []
    if meta_json.get("capitulos"):
        return list(meta_json["capitulos"])
    if meta_json.get("partes"):
        idioma = meta_json.get("idioma", "es")
        nombres = ({"intro": "Intro", "seccion": "Estrofa", "coro": "Coro", "solo": "Solo instrumental", "final": "Final"}
                   if idioma == "es" else {"intro": "Intro", "seccion": "Verse", "coro": "Chorus", "solo": "Instrumental solo", "final": "Outro"})
        cnt, out = {}, []
        for p in meta_json["partes"]:
            tipo = p.get("tipo", "parte")
            cnt[tipo] = cnt.get(tipo, 0) + 1
            mm, ss = divmod(int(round(float(p.get("a", 0)))), 60)
            et = nombres.get(tipo, tipo.capitalize())
            out.append({"tiempo": f"{mm}:{ss:02d}", "titulo": f"{et} {cnt[tipo]}" if tipo in ("seccion", "coro") else et})
        if out and out[0]["tiempo"] != "0:00":
            out[0]["tiempo"] = "0:00"
        return out
    return []


def _limpia_sin_urls(s):
    return re.sub(r"\s{2,}", " ", URL_RE.sub("", str(s or ""))).strip()


def _bonsai_json(prompt, max_tokens=900):
    import llm
    txt = llm.uno("Eres estratega de redes sociales. Responde SOLO con un objeto JSON válido, sin markdown ni texto fuera del JSON. Nunca incluyas URLs ni enlaces ni nombres de empresas o modelos de IA.", prompt, max_tokens, 0.4)
    m = re.search(r"\{.*\}", txt, re.S)
    return json.loads(m.group(0)) if m else None


def textos_redes(meta_json, receta_json=None, titulo_base="", idioma="es", dur_s=0.0, llama=None):
    """Genera textos listos para YouTube, TikTok, Reels/X y comentario fijado (0 URLs, sin nombres de modelos).
    Usa Bonsai con respaldo determinista si Bonsai no responde."""
    caps = extrae_capitulos(meta_json)
    es_banda = (meta_json or {}).get("modo") == "banda"
    gancho = (titulo_base or (meta_json or {}).get("gancho") or (receta_json or {}).get("pedido") or "Video nuevo").strip()
    idea = ((meta_json or {}).get("idea") or "").strip()
    historia = ((meta_json or {}).get("_info") or {}).get("historia", "")[:900]
    letra = ((receta_json or {}).get("letra") or "")[:900]

    bloque_caps = "\n".join(f"{c['tiempo']} {c['titulo']}" for c in caps) if len(caps) >= 3 else ""
    aviso_ia = ("Video y audio generados con herramientas de inteligencia artificial." if idioma == "es"
                else "Video and audio generated with artificial intelligence tools.")

    # Respaldo determinista siempre válido
    tit_limpio = _limpia_sin_urls(gancho)[:70]
    def _respaldo():
        if idioma == "en":
            titulos = [tit_limpio, f"{tit_limpio[:54]} (Explained)" if not es_banda else f"{tit_limpio[:52]} (Full Song)", f"What you need to know: {tit_limpio[:44]}"]
            desc = f"{idea or tit_limpio}\n\n" + (f"Chapters:\n{bloque_caps}\n\n" if bloque_caps else "") + aviso_ia
            return {
                "titulos": [t[:70] for t in titulos],
                "youtube_desc": desc.strip(),
                "tiktok_caption": f"{tit_limpio}\n\n{idea}\n\n#fyp #foryou #animation #ai #tips #shorts".strip(),
                "reels_x_caption": f"{tit_limpio}. {idea} {aviso_ia}"[:240].strip(),
                "comentario_fijado": "What topic should we cover in the next video? Drop your idea below!",
                "checklist": ["Enable 'Altered or synthetic content' (AI label) in YouTube/TikTok", "Upload the custom 1280x720 thumbnail", "Keep 0 URLs in descriptions and comments to protect reach"],
            }
        titulos = [tit_limpio, f"{tit_limpio[:50]} (Explicado fácil)" if not es_banda else f"{tit_limpio[:48]} (Canción completa)", f"Lo que debes saber: {tit_limpio[:46]}"]
        desc = f"{idea or tit_limpio}\n\n" + (f"Capítulos:\n{bloque_caps}\n\n" if bloque_caps else "") + aviso_ia
        return {
            "titulos": [t[:70] for t in titulos],
            "youtube_desc": desc.strip(),
            "tiktok_caption": f"{tit_limpio}\n\n{idea}\n\n#parati #fyp #animacion #ia #tips".strip(),
            "reels_x_caption": f"{tit_limpio}. {idea} {aviso_ia}"[:240].strip(),
            "comentario_fijado": "¿De qué otro tema te gustaría que hagamos el siguiente video? Déjalo en comentarios.",
            "checklist": ["Activa la etiqueta de contenido alterado/sintético (IA) en YouTube y TikTok", "Sube la miniatura 1280x720 incluida en este kit", "No pegues URLs en descripciones ni comentarios para proteger el alcance orgánico"],
        }

    base = _respaldo()
    fn = llama or _bonsai_json
    try:
        ctx = f"Tema/gancho: {gancho}\nIdea clave: {idea}\nDuración: {dur_s:.0f} s\nTipo: {'canción animada' if es_banda else 'video animado'}\nIdioma: {idioma}\n"
        if historia:
            ctx += f"Guion:\n{historia}\n"
        if letra:
            ctx += f"Letra:\n{letra}\n"
        prompt = (
            f"Genera un kit de textos en {'español de México' if idioma == 'es' else 'English'} para subir este video a redes sociales.\n"
            f"Reglas: 0 URLs/enlaces, 0 nombres de empresas o modelos de IA, hashtags SOLO en tiktok_caption (5-6 hashtags), reels_x_caption <= 230 caracteres y sin hashtags.\n"
            f"Devuelve JSON con exactamente estas claves:\n"
            f'{{"titulos": ["t1", "t2", "t3"], "youtube_intro": "2-3 frases atractivas", "tiktok_caption": "texto + #hashtags", "reels_x_caption": "texto corto sin # ni URL", "comentario_fijado": "pregunta concreta para comentarios"}}\n\n{ctx}'
        )
        r = fn(prompt)
        if isinstance(r, dict):
            ts = [_limpia_sin_urls(t)[:70] for t in (r.get("titulos") or []) if str(t).strip()][:3]
            if ts:
                base["titulos"] = ts
            intro = _limpia_sin_urls(r.get("youtube_intro") or "")
            if intro:
                base["youtube_desc"] = f"{intro}\n\n" + (f"{'Capítulos' if idioma == 'es' else 'Chapters'}:\n{bloque_caps}\n\n" if bloque_caps else "") + aviso_ia
            tt = _limpia_sin_urls(r.get("tiktok_caption") or "")
            if tt:
                base["tiktok_caption"] = tt
            rx = re.sub(r"#\w+", "", _limpia_sin_urls(r.get("reels_x_caption") or "")).strip()
            if rx:
                base["reels_x_caption"] = rx[:240]
            cf = _limpia_sin_urls(r.get("comentario_fijado") or "")
            if cf:
                base["comentario_fijado"] = cf
    except Exception:
        pass
    base["capitulos"] = caps
    return base


def saca_short_vertical(video_path, meta_json, out_mp4, gancho=""):
    """Genera un corte vertical 9:16 (720x1280, 18-25 s) desde un video horizontal 16:9, con fondo desenfocado y gancho en cuadro 0."""
    W, H, dur = info_video(video_path)
    if H >= W or dur < 16.0:
        return None
    partes = (meta_json or {}).get("partes") or []
    a, b = 0.0, min(dur, 22.0)
    if partes:
        try:
            import corto as C
            a, b = C.tramo(partes, max(15.0, dur - 1.5), entrada=2.0, minimo=16.0, maximo=25.0)
        except Exception:
            pass
    seg = max(12.0, min(25.0, b - a))
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    # 16:9 centrado sobre sí mismo ampliado y desenfocado a 720x1280 + fade out de audio limpio
    vf = (
        "[0:v]scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280,boxblur=16:2,eq=brightness=-0.12[bg];"
        "[0:v]scale=720:-2[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2[v]"
    )
    af = f"afade=t=out:st={max(0.0, seg - 0.8):.2f}:d=0.8"
    subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-y", "-ss", f"{a:.2f}", "-i", video_path, "-t", f"{seg:.2f}",
         "-filter_complex", vf, "-map", "[v]", "-map", "0:a?", "-af", af,
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
         "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out_mp4],
        check=True,
    )
    return out_mp4


def _formato_txt_kit(textos, idioma="es"):
    seps = "=" * 54
    out = [
        f"KIT PARA REDES — VELANOVUS\n{seps}\n",
        "1. IDEAS DE TÍTULO\n" + "\n".join(f"  - {t}" for t in textos.get("titulos", [])) + "\n",
        f"2. DESCRIPCIÓN YOUTUBE (0 URLs)\n{textos.get('youtube_desc', '')}\n",
        f"3. TIKTOK (con hashtags)\n{textos.get('tiktok_caption', '')}\n",
        f"4. REELS / FACEBOOK / X (0 URLs, 0 hashtags)\n{textos.get('reels_x_caption', '')}\n",
        f"5. COMENTARIO FIJADO\n{textos.get('comentario_fijado', '')}\n",
        "6. CHECKLIST ANTES DE PUBLICAR\n" + "\n".join(f"  [ ] {c}" for c in textos.get("checklist", [])) + "\n",
    ]
    return "\n".join(out)


def usa(video, titulo="", incluir_short=False, url_visual="", jaula=None, llama=None, idioma=None):
    """Genera el Kit para Redes completo para `video` dentro de `<jaula>/kits_redes/<slug>_<ts>/`."""
    if not video or not os.path.exists(video):
        raise FileNotFoundError(f"kit_redes: no existe el video {video}")
    base_no_ext = os.path.splitext(video)[0]
    meta_json = json.load(open(base_no_ext + ".json", encoding="utf-8")) if os.path.exists(base_no_ext + ".json") else {}
    receta_json = json.load(open(base_no_ext + ".receta.json", encoding="utf-8")) if os.path.exists(base_no_ext + ".receta.json") else {}
    W, H, dur = info_video(video)
    idioma = meta_json.get("idioma") or receta_json.get("idioma") or ("en" if idioma == "en" else "es")

    slug = re.sub(r"[^a-z0-9]+", "_", os.path.splitext(os.path.basename(video))[0].lower())[:36].strip("_") or "video"
    raiz_kits = os.path.join(jaula or os.path.dirname(os.path.abspath(video)), "kits_redes")
    os.makedirs(raiz_kits, exist_ok=True)
    for viejo in os.listdir(raiz_kits):
        if viejo.startswith(slug + "_"):
            shutil.rmtree(os.path.join(raiz_kits, viejo), ignore_errors=True)
    carpeta = os.path.join(raiz_kits, f"{slug}_{int(time.time())}")
    os.makedirs(carpeta, exist_ok=True)

    es_monitos = bool(meta_json.get("escenas") and meta_json.get("personajes"))
    es_banda = meta_json.get("modo") == "banda"
    tit = (titulo or meta_json.get("gancho") or (receta_json.get("pedido") if receta_json else "") or slug.replace("_", " ").capitalize()).strip()

    mini16 = os.path.join(carpeta, "miniatura_16x9.png")
    mini9 = os.path.join(carpeta, "portada_9x16.png")
    if es_monitos:
        miniatura_monitos(meta_json, mini16, "16x9", titulo=tit, url_visual=url_visual)
        miniatura_monitos(meta_json, mini9, "9x16", titulo=tit, url_visual=url_visual)
    elif es_banda:
        miniatura_banda(video, meta_json, mini16, "16x9", titulo=tit, url_visual=url_visual)
        miniatura_banda(video, meta_json, mini9, "9x16", titulo=tit, url_visual=url_visual)
    else:
        miniatura_general(video, mini16, "16x9", titulo=tit, url_visual=url_visual)
        miniatura_general(video, mini9, "9x16", titulo=tit, url_visual=url_visual)

    srt_path = exporta_srt(meta_json, os.path.join(carpeta, "subtitulos.srt"))
    textos = textos_redes(meta_json, receta_json, titulo_base=tit, idioma=idioma, dur_s=dur, llama=llama)
    txt_path = os.path.join(carpeta, "textos_redes.txt")
    open(txt_path, "w", encoding="utf-8").write(_formato_txt_kit(textos, idioma))

    short_path = None
    if incluir_short and W > H and dur >= 16.0:
        short_path = saca_short_vertical(video, meta_json, os.path.join(carpeta, "short_9x16.mp4"), gancho=tit)

    zip_path = os.path.join(carpeta, f"kit_redes_{slug}.zip")
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(video, os.path.basename(video))
        zf.write(mini16, "miniatura_16x9.png")
        zf.write(mini9, "portada_9x16.png")
        zf.write(txt_path, "textos_redes.txt")
        if srt_path and os.path.exists(srt_path):
            zf.write(srt_path, "subtitulos.srt")
        if short_path and os.path.exists(short_path):
            zf.write(short_path, "short_9x16.mp4")

    return {
        "miniatura_16x9": mini16,
        "portada_9x16": mini9,
        "subtitulos": srt_path,
        "short_9x16": short_path,
        "textos_archivo": txt_path,
        "zip": zip_path,
        "textos": textos,
        "es_horizontal": W > H,
        "duracion_s": round(dur, 1),
        "idioma": idioma,
    }


if __name__ == "__main__":
    import tempfile
    from PIL import Image
    with tempfile.TemporaryDirectory() as d:
        v = f"{d}/paseo.mp4"; subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=10:duration=17", "-pix_fmt", "yuv420p", v], check=True)   # sin sonido
        json.dump({"idioma": "es", "capitulos": [], "subtitulos": [{"a": 1.5, "b": 3, "texto": "Hola"}]}, open(f"{d}/paseo.json", "w"))
        def falso(_): return {"titulos": ["Mira https://ejemplo.com un paseo 🚲", ""], "reels_x_caption": "Corto #no", "tiktok_caption": "Va #fyp"}
        r = usa(v, "Un título larguísimo que tiene que caber en la miniatura sin salirse de los bordes", True, jaula=d, llama=falso)
        assert Image.open(r["miniatura_16x9"]).size == (1280, 720) and Image.open(r["portada_9x16"]).size == (720, 1280)
        assert r["textos"]["titulos"] == ["Mira un paseo 🚲"] and r["textos"]["reels_x_caption"] == "Corto", r["textos"]
        assert "00:00:01,500 --> 00:00:03,000\nHola" in open(r["subtitulos"], encoding="utf-8").read() and info_video(r["short_9x16"])[:2] == (720, 1280)
        assert sorted(zipfile.ZipFile(r["zip"]).namelist()) == ["miniatura_16x9.png", "paseo.mp4", "portada_9x16.png", "short_9x16.mp4", "subtitulos.srt", "textos_redes.txt"]
        os.remove(f"{d}/paseo.json"); r = usa(v, jaula=d, llama=lambda _: 1 / 0, idioma="en"); assert r["subtitulos"] is None and "artificial intelligence" in r["textos"]["youtube_desc"]   # sin modelo: textos de respaldo
        assert len(os.listdir(f"{d}/kits_redes")) == 1   # el kit anterior del mismo video se reemplaza
    print("ok kit_redes")
