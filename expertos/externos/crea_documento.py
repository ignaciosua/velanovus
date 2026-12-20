import os, re, shutil, subprocess, sys, tempfile, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import formulas

_CHROMIUM_SEM = threading.BoundedSemaphore(2)
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Crea un documento Word, PDF, Excel o PowerPoint a partir de un texto en Markdown (titulos, viñetas, tablas)."
ENTRADA = {"contenido": "texto en Markdown", "formato": "'docx', 'pdf', 'xlsx' o 'pptx'", "titulo": "nombre del archivo (opcional)"}
SALIDA = "ruta del archivo creado"
JAULA = True
FORMATOS = {"docx", "pdf", "xlsx", "pptx"}
ALIAS = {"word": "docx", "doc": "docx", "excel": "xlsx", "xls": "xlsx", "hoja": "xlsx", "csv": "xlsx", "powerpoint": "pptx", "ppt": "pptx",
         "presentacion": "pptx", "presentación": "pptx", "diapositivas": "pptx"}
MAX = 200_000
RE_IMAGEN = re.compile(r"\[\s*(?:IMAGEN|IMAGE|ILUSTRACI[OÓ]N|FIGURA)\s*:\s*(.+?)\s*\]", re.I)   # [IMAGEN: descripcion] que escribe Bonsai
ESTILO_MONO = "ilustración en acuarela digital suave de libro de texto escolar, trazo limpio, colores naturales, fondo claro, sin texto, sin letras, sin etiquetas"   # el mismo para toda la serie
SEMILLA_MONO, MAX_IMAGENES = 7, 4
SALIDAS = os.path.join(tempfile.gettempdir(), "velanovus-documentos")

def bloques(md):
    out, tabla = [], []
    for l in md.replace("\r", "").split("\n"):
        s = l.strip()
        if s.startswith("|") and s.endswith("|") and len(s) > 1:
            if not re.fullmatch(r"\|[\s:|-]+\|", s): tabla.append(_celdas(s[1:-1]))
            continue
        if tabla: out.append(("tabla", tabla)); tabla = []
        if not s or re.fullmatch(r"[-*_]{3,}", s) or s.startswith("```"): continue
        if m := RE_IMAGEN.fullmatch(s): out.append(("img", (None, m[1].strip()))); continue   # monografia: se genera despues (ilustra)
        if m := re.match(r"(#{1,6})\s+(.*)", s): out.append(("h", (len(m[1]), m[2].strip("# ")))); continue
        if m := re.match(r"([-*+•]|\d+[.)])\s+(.*)", s): out.append(("li", (m[1][0].isdigit(), m[2]))); continue
        out.append(("p", s))
    if tabla: out.append(("tabla", tabla))
    return out

def _celdas(s):
    cs, i = [], 0
    guard = [(m.start(), m.end()) for m in formulas.RE_F.finditer(s)]
    for k, ch in enumerate(s):
        if ch == "|" and not any(a <= k < b for a, b in guard): cs.append(s[i:k].strip()); i = k + 1
    return cs + [s[i:].strip()]

def _runs(par, texto):   # **negritas**, *cursivas* y formulas (ecuacion nativa de Word) dentro de un parrafo
    for f, x, _ in formulas.partes(texto):
        if not f: _runs_md(par, x); continue
        xs = formulas.omml(x)
        if not xs: par.add_run(formulas.unicode(x)); continue
        from docx.oxml import parse_xml
        for o in xs: par._p.append(parse_xml(o))

def _runs_md(par, texto):
    for t in re.split(r"(\*\*[^*]+\*\*|\*[^*\s][^*]*\*)", texto):
        if not t: continue
        if t.startswith("**"): par.add_run(t[2:-2]).bold = True
        elif t.startswith("*") and len(t) > 2: par.add_run(t[1:-1]).italic = True
        else: par.add_run(t)

def _plano(t): t = formulas.texto(t); return re.sub(r"\*\*([^*]+)\*\*|\*([^*\s][^*]*)\*", lambda m: m[1] or m[2], t)

def _numero(v):
    s = re.sub(r"[$\s]|MXN|USD", "", v).replace(",", "")
    pct = s.endswith("%")
    try: x = float(s.rstrip("%")); return x / 100 if pct else (int(x) if x.is_integer() and "." not in s else x)
    except ValueError: return v

def docx(bs, ruta, monografia=False, en=False):
    from docx import Document
    from docx.shared import Cm, Pt
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
    d = Document(); fig = 0
    if monografia:   # portada (el titulo # y la fecha) e indice con los ## (sin numeros de pagina: LibreOffice no recalcula el campo TOC)
        tit = next((_plano(x[1]) for t, x in bs if t == "h" and x[0] == 1), "Monografía"); bs = [b for b in bs if not (b[0] == "h" and b[1][0] == 1 and _plano(b[1][1]) == tit)]
        for _ in range(6): d.add_paragraph()
        p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; r = p.add_run(tit); r.bold = True; r.font.size = Pt(30)
        p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; r = p.add_run("Monograph" if en else "Monografía"); r.font.size = Pt(16); r.italic = True
        portada = next((x[0] for t, x in bs if t == "img" and x[0]), None)
        if portada: p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.add_run().add_picture(portada, width=Cm(11)); bs = [b for b in bs if not (b[0] == "img" and b[1][0] == portada)]   # la primera imagen va en la portada
        p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.add_run(__import__("time").strftime("%d/%m/%Y")).font.size = Pt(12)
        d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        d.add_heading("Contents" if en else "Índice", 1)
        for t, x in bs:
            if t == "h" and x[0] == 2: d.add_paragraph(_plano(x[1]), style="List Number")
        d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
    for t, x in bs:
        if t == "img":
            if not x[0]: continue
            from PIL import Image as _I
            ancho, alto = _I.open(x[0]).size; w = 15.0 if x[1] != "_infografia" else 16.0
            if alto / ancho * w > 21: w = 21 * ancho / alto   # que quepa en la pagina (el cartel es alto): si no, Word lo corta
            fig += x[1] != "_infografia"; p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p.paragraph_format.keep_with_next = x[1] != "_infografia"
            p.add_run().add_picture(x[0], width=Cm(w))
            if x[1] != "_infografia": p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; r = p.add_run(f"{'Figure' if en else 'Figura'} {fig}. {x[1][:1].upper()}{x[1][1:]}"); r.italic = True; r.font.size = Pt(10)
        elif t == "h": d.add_heading(_plano(x[1]), min(x[0], 4)).paragraph_format.keep_with_next = True   # el titulo no se queda solo al final de la pagina
        elif t == "li": _runs(d.add_paragraph(style="List Number" if x[0] else "List Bullet"), x[1])
        elif t == "p" and (tex := formulas.sola(x)) and (xs := formulas.omml(tex)):   # formula en bloque: centrada, un renglon por ecuacion
            from docx.oxml import parse_xml
            for o in xs:
                p = d.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER; p._p.append(parse_xml(o.replace("<m:oMath ", f"<m:oMathPara {formulas.M_NS}><m:oMath ", 1).replace(f"<m:oMath {formulas.M_NS}", "<m:oMath", 1) + "</m:oMathPara>"))
        elif t == "p": _runs(d.add_paragraph(), x)
        else:
            n = max(len(f) for f in x); tb = d.add_table(rows=len(x), cols=n); tb.style = "Table Grid"
            largos = [max([len(_plano(f[j])) for f in x if j < len(f)] + [4]) for j in range(n)]
            anchos = [max(2.5, 16 * l / sum(largos)) for l in largos]; anchos = [16 * a / sum(anchos) for a in anchos]
            for i, f in enumerate(x):
                for j, v in enumerate(f):
                    c = tb.cell(i, j); c.width = Cm(anchos[j])
                    if formulas.partes(v)[0][0] or len(formulas.partes(v)) > 1: _runs(c.paragraphs[0], v)   # con formula: ecuacion de Word en la celda
                    else: c.text = _plano(v)
                    if i == 0 and c.paragraphs[0].runs: c.paragraphs[0].runs[0].bold = True
    d.save(ruta)

def _html_txt(t):
    out = []
    for f, x, b in formulas.partes(t):
        try: out.append(formulas.mathml(x, b) if f else _html_md(x))
        except Exception: out.append(_html_md(formulas.unicode(x)))
    return "".join(out)

def _html_md(t):
    import html as H
    t = H.escape(t)
    return re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", re.sub(r"(?<!\*)\*([^*\s][^*]*)\*(?!\*)", r"<i>\1</i>", t))

def pagina_html(bs, ruta, en=False, portada_e_indice=True):
    import base64, html as H
    def img(r):   # JPEG de 1200 px como maximo: con los PNG de FLUX la pagina pesaba 10 MB (pesada en el celular)
        import io; from PIL import Image
        i = Image.open(r).convert("RGB"); i.thumbnail((1200, 2400)); b = io.BytesIO(); i.save(b, "JPEG", quality=85)
        return "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
    tit = next((_plano(x[1]) for t, x in bs if t == "h" and x[0] == 1), "Monografía" if portada_e_indice else "Documento")
    if portada_e_indice: bs = [b for b in bs if not (b[0] == "h" and b[1][0] == 1 and _plano(b[1][1]) == tit)]
    portada = next((x[0] for t, x in bs if t == "img" and x[0] and x[1] != "_infografia"), None)
    secs = [_plano(x[1]) for t, x in bs if t == "h" and x[0] == 2]
    o = [f'<header class="portada"><h1>{H.escape(tit)}</h1><p class="sub">{"Monograph" if en else "Monografía"} · {__import__("time").strftime("%d/%m/%Y")}</p>'
         + (f'<img src="{img(portada)}" alt="">' if portada else "") + "</header>",
         f'<nav><h2>{"Contents" if en else "Índice"}</h2><ol>' + "".join(f'<li><a href="#s{i}">{H.escape(x)}</a></li>' for i, x in enumerate(secs)) + "</ol></nav>"] if portada_e_indice else []
    fig, k, lista = 0, 0, None
    for t, x in bs:
        if t != "li" and lista: o.append(f"</{lista}>"); lista = None
        if t == "img":
            if not x[0] or x[0] == portada: continue
            if x[1] == "_infografia": o.append(f'<figure class="cartel"><img src="{img(x[0])}" alt=""></figure>'); continue
            fig += 1; o.append(f'<figure><img src="{img(x[0])}" alt="{H.escape(x[1])}"><figcaption>{"Figure" if en else "Figura"} {fig}. {H.escape(x[1][:1].upper() + x[1][1:])}</figcaption></figure>')
        elif t == "h":
            n = min(x[0], 4); idx = f' id="s{k}"' if n == 2 else ""; k += n == 2
            o.append(f"<h{n}{idx}>{_html_txt(_plano(x[1]))}</h{n}>")
        elif t == "li":
            tag = "ol" if x[0] else "ul"
            if lista != tag:
                if lista: o.append(f"</{lista}>")
                o.append(f"<{tag}>"); lista = tag
            o.append(f"<li>{_html_txt(x[1])}</li>")
        elif t == "p" and formulas.sola(x): o.append(f"<p>{_html_txt(x)}</p>".replace('display="inline"', 'display="block"'))
        elif t == "p": o.append(f"<p>{_html_txt(x)}</p>")
        else: o.append("<table>" + "".join("<tr>" + "".join(f"<{'th' if i == 0 else 'td'}>{_html_txt(v)}</{'th' if i == 0 else 'td'}>" for v in f) + "</tr>" for i, f in enumerate(x)) + "</table>")
    if lista: o.append(f"</{lista}>")
    claro = "--bg:#fff;--tx:#111;--mu:#444;--pn:#f4f4f4;--th:#eee;--bd:#999;color-scheme:light"
    oscuro = "--bg:#000;--tx:#e7e9ea;--mu:#8b98a5;--pn:#16181c;--th:#16181c;--bd:#536471;color-scheme:dark"
    css = (f":root{{{claro}}}:root[data-tema=oscuro]{{{oscuro}}}@media (prefers-color-scheme:dark){{:root:not([data-tema=claro]){{{oscuro}}}}}"
           f"@media print{{:root,:root[data-tema=oscuro],:root:not([data-tema=claro]){{{claro}}}nav{{break-after:page}}}}"
           "body{font:17px/1.65 Georgia,serif;color:var(--tx);background:var(--bg);max-width:780px;margin:0 auto;padding:24px 18px}h1{font-size:2.3em;line-height:1.15;margin:.2em 0}"
           "h2{margin-top:1.8em;border-bottom:2px solid var(--tx);padding-bottom:4px}.portada{text-align:center;padding:30px 0 10px}.sub{font-style:italic;color:var(--mu)}"
           "img{max-width:100%;height:auto;border-radius:6px}figure{margin:1.4em 0;text-align:center}figcaption{font-style:italic;font-size:.9em;color:var(--mu)}"
           "nav h2{margin-top:.3em}nav{background:var(--pn);padding:12px 20px;border-radius:8px;margin:20px 0}nav a,a{color:var(--tx)}table{border-collapse:collapse;width:100%;margin:1em 0}"
           "th,td{border:1px solid var(--bd);padding:6px 8px;text-align:left}th{background:var(--th)}")
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(f'<!doctype html><html lang="{"en" if en else "es"}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
                f"<title>{H.escape(tit)}</title><style>{css}</style></head><body>" + "\n".join(o) + "</body></html>")
    return ruta

def xlsx(bs, ruta):
    from openpyxl import Workbook
    from openpyxl.styles import Font
    wb = Workbook(); wb.remove(wb.active); tablas = [x for t, x in bs if t == "tabla"]
    nombres = [x[1] for t, x in bs if t == "h"]
    if not tablas: tablas = [[[_plano(x if t != "h" and t != "li" else x[1])] for t, x in bs if t != "tabla"]]
    for k, tb in enumerate(tablas):
        ws = wb.create_sheet(re.sub(r"[\[\]:*?/\\]", "", _plano(nombres[k]) if k < len(nombres) else f"Hoja{k + 1}")[:31] or f"Hoja{k + 1}")
        for i, f in enumerate(tb):
            ws.append([_plano(v) if i == 0 else _numero(_plano(v)) for v in f])
        for c in ws[1]: c.font = Font(bold=True)
        for col in ws.columns: ws.column_dimensions[col[0].column_letter].width = min(60, max(len(str(c.value or "")) for c in col) + 2)
    wb.save(ruta)

def pptx(bs, ruta):
    from pptx import Presentation
    from pptx.util import Pt
    p = Presentation(); diap = []   # [(titulo, [lineas])]
    for t, x in bs:
        if t == "h": diap.append((_plano(x[1]), []))
        else:
            if not diap: diap.append(("", []))
            diap[-1][1].extend([_plano(x[1])] if t == "li" else [_plano(x)] if t == "p" else [" | ".join(map(_plano, f)) for f in x])
    for i, (tit, ls) in enumerate(diap):
        s = p.slides.add_slide(p.slide_layouts[0 if i == 0 and not ls else 1])
        s.shapes.title.text = tit
        if ls and len(s.placeholders) > 1:
            tf = s.placeholders[1].text_frame; tf.text = ls[0]
            for l in ls[1:12]: tf.add_paragraph().text = l
            for par in tf.paragraphs: par.font.size = Pt(18 if len(ls) > 6 else 22)
    p.save(ruta)

RE_LETRAS = re.compile(r"\b(mapa|documento|cartel|letrero|portada|bandera|escudo|placa|t[ií]tulo|texto|fecha|map|document|poster|sign|flag|title|text)\w*\b|\d{3,4}|«[^»]*»|\"[^\"]*\"", re.I)
def escena(desc, tema):
    e = " ".join(RE_LETRAS.sub(" ", desc).split()[:30]).strip(" ,.;:")
    return e if len(e.split()) >= 3 else f"escena ilustrativa de {tema}"

REF = re.compile(r"\s*\|\s*ref(?:erencia)?\s*:\s*(.+)$", re.I)
REF_TXT = "; la persona, el lugar o el objeto son los de la imagen de referencia (mismos rasgos, forma, ropa y colores), redibujados en acuarela"
def referencia_de(desc):
    m = REF.search(desc)
    if not m: return desc, None
    try:
        import referencias_img
        ims = [a for a in (referencias_img.imagen(t.strip(" .»«\"'")) for t in m[1].split(";")[:3] if t.strip()) if a is not None]
        return desc[:m.start()].strip(), ims or None
    except Exception as ex: print("crea_documento: sin referencia:", ex, file=sys.stderr, flush=True); return desc[:m.start()].strip(), None

def _palabras(t): return {w for w in re.findall(r"\w{4,}", _plano(t).lower())}
def elige_foto(escena, cands, titulo=""):
    e = _palabras(escena) - _palabras(titulo)
    fam = lambda x: bool(re.search(r"(?i)\b(padre|madre|herman[oa]|espos[oa]|hij[oa]|abuel[oa]|ni[nñ][oa]|infancia|familia|father|mother|child)\b", x))
    return max(cands, key=lambda c: (len(e & _palabras(c[1])) - (fam(c[1]) and not fam(escena)), -c[0]))[0] if cands else None

def titulo_ref(desc):
    import referencias_img
    m = REF.search(desc or "")
    return next((x.strip(" .»«\"'") for x in (m[1].split(";") if m else []) if referencias_img.imagen(x.strip(" .»«\"'")) is not None), "")

def foto_real(tema, jaula):
    try:
        import referencias_img; from PIL import Image
        for t in dict.fromkeys([tema, tema.split(":")[0].strip()]):
            a = referencias_img.imagen(t)
            if a is not None:
                d = os.path.join(jaula or tempfile.gettempdir(), "imagenes"); os.makedirs(d, exist_ok=True); r = os.path.join(d, "portada_wikipedia.jpg")
                Image.fromarray(a).save(r, quality=92); return r, t
    except Exception as ex: print("crea_documento: sin foto real:", ex, file=sys.stderr, flush=True)
    return None, None

def ilustra(bs, jaula):
    tema = next((_plano(x[1]) for t, x in bs if t == "h" and x[0] == 1), "el tema")
    secciones = [i for i, (t, x) in enumerate(bs) if t == "h" and x[0] == 2 and not re.match(r"(introducci|conclusi|referenc|bibliograf|fuentes|introduction|conclusion|references|sources)", _plano(x[1]), re.I)]
    for i in reversed(secciones):   # Bonsai pidio menos de 3: una por seccion de desarrollo sin imagen, tras su primer parrafo
        if sum(1 for t, x in bs if t == "img" and not x[0]) >= 3: break
        fin = next((j for j in range(i + 1, len(bs)) if bs[j][0] == "h"), len(bs))
        if not any(bs[j][0] == "img" for j in range(i, fin)): bs.insert(min(i + 2, fin), ("img", (None, f"escena que muestra {_plano(bs[i][1][1]).lower()} de {tema} | ref: {_plano(bs[i][1][1])}; {tema.split(':')[0]}")))
    foto, art = foto_real(tema, jaula)
    if foto:   # la portada (primera imagen) es la foto real; el credito va en Referencias
        i0 = next((i for i, (t, x) in enumerate(bs) if t == "img"), len(bs)); bs.insert(i0, ("img", (foto, f"fotografía de {art}")))
        k = next((i for i, (t, x) in enumerate(bs) if t == "h" and re.match(r"(referencias|bibliograf|fuentes|references|sources)", _plano(x[1]), re.I)), None)
        bs.insert(len(bs) if k is None else next((j for j in range(k + 1, len(bs)) if bs[j][0] == "h"), len(bs)), ("li", (False, f"Fotografía de portada: Wikimedia Commons, en Wikipedia, artículo «{art}» (licencia libre).")))
    pide = [i for i, (t, x) in enumerate(bs) if t == "img" and not x[0]][:MAX_IMAGENES - bool(foto)]
    if pide:
        import orquesta
        usadas = {(art, 0)}
        for i in pide:
            orig = bs[i][1][1]; pie, ref = referencia_de(orig); bs[i] = ("img", (None, pie)); e = escena(pie, tema)
            t = titulo_ref(orig) if ref else ""
            if t:
                import itertools, referencias_img
                k = elige_foto(pie, titulo=t, cands=[(k, p) for k, (_, p) in enumerate(itertools.islice(referencias_img.fotos(t), 12)) if (t, k) not in usadas])
                if k is not None:
                    a, pw = next(itertools.islice(referencias_img.fotos(t), k, None))
                    try:
                        r = orquesta.llama("genera_imagen", descripciones=[f"Acuarela digital: {pw}. Estilo: {ESTILO_MONO}"], imagenes=[a], sobre_foto=True, semilla=SEMILLA_MONO, jaula=jaula)
                        if r:
                            bs[i] = ("img", (r[0], f"{pw} (ilustración sobre una fotografía real)")); usadas.add((t, k))
                            bs.append(("li", (False, f"Ilustración basada en una fotografía del artículo «{t}» (Wikimedia Commons, en Wikipedia; licencia libre).")))
                            continue
                    except Exception as ex: print(f"crea_documento: sobre la foto no se pudo ({t}):", ex, file=sys.stderr, flush=True)
            kw = {"imagenes": ref, "formato": "horizontal"} if ref else {}
            for extra in ("", ", todas las personas completamente vestidas, escena apta para escuela"):
                try:
                    r = orquesta.llama("genera_imagen", descripciones=[f"Acuarela digital: {e}{extra}{REF_TXT if kw else ''}. Estilo: {ESTILO_MONO}"], semilla=SEMILLA_MONO, jaula=jaula, **kw)   # el estilo primero y la escena corta: con descripciones largas cada imagen salia de otro estilo
                    if r: bs[i] = ("img", (r[0], pie)); break
                except PermissionError as ex: print(f"crea_documento: imagen bloqueada por el filtro ({e[:60]}):", ex, file=sys.stderr, flush=True)
                except Exception as ex: print(f"crea_documento: sin imagen ({e[:60]}):", ex, file=sys.stderr, flush=True); break
    return [b for b in bs if b[0] != "img" or b[1][0]]

def _navega(fn, ancho=980):   # una página sin red ni otros archivos (navegador.py), en su hilo: la API síncrona de Playwright no corre si quien llama tiene un bucle asyncio
    def va():
        import navegador; from playwright.sync_api import sync_playwright
        if not _CHROMIUM_SEM.acquire(timeout=30): raise RuntimeError("crea_documento: ocupado generando otros diseños; intenta en unos segundos")
        try:
            with sync_playwright() as P:
                b = navegador.abre(P)
                try:
                    pg = b.new_page(viewport={"width": ancho, "height": 900}, device_scale_factor=2)
                    pg.route("**/*", lambda r: r.continue_() if r.request.url.startswith(("data:", "blob:", "about:")) else r.abort()); fn(pg)
                finally: b.close()
        finally: _CHROMIUM_SEM.release()
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(1) as x: x.submit(va).result()

IMPRIME = "<style>@media print{body{-webkit-print-color-adjust:exact;print-color-adjust:exact}}</style>"
def diseno(html, formato, destino):
    sin = re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S | re.I)   # sin cartel.js (sus comentarios traen las clases)
    esp = re.search(r'class=["\'][^"\']*\bespectacular\b', sin) is not None
    hoja = re.search(r'class=["\'][^"\']*\bhoja-trabajo\b', sin) is not None
    doc = re.sub(r"(<head[^>]*>)", lambda m: m[1] + IMPRIME, html, count=1) if re.search(r"<head[^>]*>", html) else IMPRIME + html
    def foto(pg):
        pg.set_content(doc, timeout=30000); pg.wait_for_timeout(1500)
        el = pg.locator(".espectacular" if esp else ".hoja-trabajo" if hoja else ".cartel").first
        if formato == "png": (el if el.count() else pg).screenshot(path=destino, **({} if el.count() else {"full_page": True}))
        elif hoja: pg.pdf(path=destino, format="Letter", margin={k: "14mm" for k in ("top", "bottom", "left", "right")}, print_background=True)
        else:   # una sola hoja del tamano del diseno (en carta partia el menu en 3 hojas con huecos); la impresora la ajusta al papel
            pg.add_style_tag(content="html,body{margin:0!important;padding:0!important}.espectacular{border-radius:0;max-width:none}"); pg.emulate_media(media="print")
            c = (el if el.count() else pg.locator("body")).bounding_box(); pg.add_style_tag(content=f"@page{{size:{c['width']:.0f}px {c['height'] + 2:.0f}px;margin:0}}")
            pg.pdf(path=destino, prefer_css_page_size=True, print_background=True, page_ranges="1")
    _navega(foto, 1600 if esp else 860 if hoja else 980); return destino

def pdf(bs, ruta, monografia, en):   # LibreOffice desde el Word si está; si no, el navegador imprime la página
    with tempfile.TemporaryDirectory() as tmp:
        if shutil.which("soffice"):
            w = os.path.join(tmp, f"{os.path.basename(ruta)[:-4]}.docx"); docx(bs, w, monografia, en)
            subprocess.run(["soffice", "--headless", f"-env:UserInstallation=file://{tmp}/perfil", "--convert-to", "pdf", "--outdir", os.path.dirname(ruta), w], capture_output=True, timeout=120, check=True)
            if not os.path.exists(ruta): raise RuntimeError("crea_documento: LibreOffice no genero el PDF")
            return
        html = open(pagina_html(bs, os.path.join(tmp, "d.html"), en, monografia), encoding="utf-8").read()
    import navegador
    if not navegador.ruta(): raise RuntimeError("crea_documento: para PDF instala LibreOffice, Chrome o Chromium")
    def imprime(pg): pg.set_content(html, timeout=30000); pg.pdf(path=ruta, format="Letter", margin={k: "20mm" for k in ("top", "bottom", "left", "right")}, print_background=True)
    _navega(imprime)

def nombre(titulo, md):
    t = titulo or next((x[1] for k, x in bloques(md) if k == "h"), "") or "documento"
    return re.sub(r"[^\w-]+", "_", _plano(t).strip())[:50].strip("_") or "documento"

def usa(contenido, formato="docx", titulo=None, jaula=None, monografia=False, cartel=None, diseno_html=False):
    f = ALIAS.get(str(formato).lower().strip(". "), str(formato).lower().strip(". "))
    if diseno_html:
        if f not in ("png", "pdf"): raise ValueError("crea_documento: el diseño se guarda en PNG o PDF")
        html = str(contenido or "")[:8_000_000]; d = os.path.join(jaula or SALIDAS, "documentos"); os.makedirs(d, exist_ok=True)
        t = re.search(r"<h1[^>]*>(.*?)</h1>", re.sub(r"<(script|style)\b.*?</\1>", "", html, flags=re.S | re.I), re.S); base = nombre(titulo or (re.sub(r"<[^>]+>", "", t[1]) if t else "diseno"), "")
        ruta = os.path.join(d, f"{base}.{f}"); k = 2
        while os.path.exists(ruta): ruta = os.path.join(d, f"{base}_{k}.{f}"); k += 1
        return diseno(html, f, ruta)   # titulo: el <h1> fuera de <script>/<style> (los comentarios de cartel.js traen uno)
    if f not in FORMATOS: raise ValueError(f"crea_documento: formato '{formato}' no soportado (Word, PDF, Excel o PowerPoint)")
    md = str(contenido or "")[:MAX]
    if not md.strip(): raise ValueError("crea_documento: falta el contenido")
    d = os.path.join(jaula or SALIDAS, "documentos"); os.makedirs(d, exist_ok=True)
    base = nombre(titulo, md); ruta = os.path.join(d, f"{base}.{f}"); k = 2
    while os.path.exists(ruta): ruta = os.path.join(d, f"{base}_{k}.{f}"); k += 1
    bs = bloques(formulas.une_bloques(md))
    en = len(re.findall(r"\b(the|and|of|is|are)\b", md[:3000], re.I)) > len(re.findall(r"\b(el|la|los|las|de|es|son|y)\b", md[:3000], re.I))   # monografia en ingles
    if monografia and f in ("docx", "pdf"):
        bs = ilustra(bs, jaula)
        if cartel:
            try:
                png = diseno(str(cartel)[:8_000_000], "png", ruta[:-len(f) - 1] + "_infografia.png")
                k = next((i for i, (t, x) in enumerate(bs) if t == "h" and re.match(r"(referencias|bibliograf|fuentes|references|sources)", _plano(x[1]), re.I)), len(bs))
                bs[k:k] = [("h", (2, "Infographic" if en else "Infografía")), ("img", (png, "_infografia"))]
            except Exception as e: print("crea_documento: sin infografia:", e, file=sys.stderr)
    else: bs = [b for b in bs if b[0] != "img"]
    if monografia and f in ("docx", "pdf"):
        try: pagina_html(bs, ruta[:-len(f)] + "html", en)   # al lado del PDF o Word, mismo nombre (api/documento.go:monografiaDoc lo enlaza)
        except Exception as e: print("crea_documento: sin html:", e, file=sys.stderr)
    if f == "xlsx": xlsx(bs, ruta)
    elif f == "pptx": pptx(bs, ruta)
    elif f == "docx": docx(bs, ruta, monografia, en)
    else: pdf(bs, ruta, monografia, en)
    return ruta

if __name__ == "__main__":   # autochequeo: los formatos con titulos, viñetas, fórmula y tabla se vuelven a leer con programas/documentos.py
    sys.path.insert(0, RAIZ); import programas.documentos as L, navegador
    md = "# Cotización\n\nPara **Ana**: $x^2 + \\frac{1}{2}$.\n\n## Conceptos\n- Diseño\n- Impresión\n\n| Concepto | Precio |\n|---|---|\n| Diseño | $1,250.50 |\n| Impresión | 300 |\n"
    with tempfile.TemporaryDirectory() as t:
        hay = shutil.which; modos = [("docx", hay), ("xlsx", hay), ("pptx", hay)] + [("pdf", hay)] * bool(hay("soffice")) + [("pdf", lambda n: None)] * bool(navegador.ruta())
        for f, w in modos:
            c = navegador.ruta(); navegador.ruta = lambda: c; shutil.which = w; ru = usa(md, f, jaula=t); shutil.which = hay; txt = str(L.uno(ru)); assert "Impresi" in txt and "300" in txt, (f, txt)
        ru = usa("# Los volcanes\n\n## Origen\nTexto.\n\n## Referencias\n- Una\n", "docx", jaula=t, monografia=True); assert "Índice" in str(L.uno(ru)) and os.path.exists(ru[:-4] + "html")
        if c:
            h = "<html><head><script>fetch('https://example.com')</script></head><body><h1>Menú</h1><div class='cartel' style='width:400px;height:300px;background:#eee'>Menú del día</div></body></html>"
            assert open(usa(h, "png", jaula=t, diseno_html=True), "rb").read(4) == b"\x89PNG" and "del d" in str(L.uno(usa(h, "pdf", jaula=t, diseno_html=True)))
    print("ok crea_documento", "(LibreOffice)" if hay("soffice") else "", "(browser)" if c else "")
