# Experto PROGRAMA documentos: saca el texto (y las tablas como texto con tabuladores) de PDF, Word, Excel, PowerPoint, HTML y texto plano.
# PDF escaneado (pagina sin texto): la pagina se pasa a imagen y la lee el experto ocr. Todo local (pypdfium2, python-docx, openpyxl, python-pptx, bs4).
import os, tempfile, numpy as np
from concurrent.futures import ThreadPoolExecutor
DESCRIPCION = "Leer documentos: saca el texto y las tablas de archivos PDF (tambien escaneados), Word (docx), Excel (xlsx, csv), PowerPoint (pptx), HTML y txt. Primer paso para resumir, traducir o buscar en un documento."
ENTRADA = {"rutas": "documentos ADJUNTOS: una ruta (texto) o lista de rutas (datos)"}
SALIDA = "el texto de cada documento (str por archivo)"
PERFIL = "e/s"
LOTES, REPETICIONES = (1, 10, 100), 5
EJEMPLOS = ["que dice este pdf", "saca el texto de este documento de word", "lee la tabla de este excel"]
MAX_PAG_OCR = 20
MAX_PAG_PDF = 500
MAX_FILAS_XLSX = 50_000
MAX_SLIDES_PPTX = 500
MAX_CHARS_DOC = 2_000_000
MAX_RAW_BYTES = 10 * 1024 * 1024
MIN_TXT = 20
def _acota(t):
    return t[:MAX_CHARS_DOC] if len(t) > MAX_CHARS_DOC else t
def _pdf(r):
    import pypdfium2 as pdfium, pypdfium2.raw as pr; d = pdfium.PdfDocument(r); pags, ocr = [], []
    if len(d) > MAX_PAG_PDF: raise ValueError(f"documentos: el PDF tiene {len(d)} paginas; maximo {MAX_PAG_PDF}")
    total = 0
    for i in range(len(d)):
        t = d[i].get_textpage().get_text_range().replace("\r\n", "\n").strip()
        if len(t) < MIN_TXT and next(d[i].get_objects(filter=[pr.FPDF_PAGEOBJ_IMAGE]), None) is not None: ocr.append(i); pags.append(None)
        else:
            pags.append(t); total += len(t)
            if total > MAX_CHARS_DOC: break
    if len(ocr) > MAX_PAG_OCR: raise ValueError(f"documentos: maximo {MAX_PAG_OCR} paginas escaneadas por documento (cada una pasa por ocr, ~0.44 s)")
    if ocr:   # todas las paginas escaneadas en una sola llamada al ocr (lote en la GPU)
        import externos.ocr as O
        ims = [d[i].render(scale=150 / 72).to_numpy()[..., :3][..., ::-1] for i in ocr]   # BGR -> RGB
        for i, t in zip(ocr, O.usa(ims)): pags[i] = t if isinstance(t, str) else "\n".join(map(str, t))
    return _acota("\n\n".join(p for p in pags if p is not None))
def _docx(r):
    import docx; d = docx.Document(r); t, total = [], 0
    for p in d.paragraphs:
        if p.text.strip():
            t.append(p.text); total += len(p.text)
            if total > MAX_CHARS_DOC: return _acota("\n".join(t))
    for tb in d.tables:
        for f in tb.rows:
            linea = "\t".join(c.text.strip() for c in f.cells)
            t.append(linea); total += len(linea)
            if total > MAX_CHARS_DOC: return _acota("\n".join(t))
    return _acota("\n".join(t))
def _xlsx(r):
    import openpyxl; w = openpyxl.load_workbook(r, read_only=True, data_only=True); t, filas, total = [], 0, 0
    try:
        for h in w.worksheets:
            t.append(f"# {h.title}")
            for f in h.iter_rows(values_only=True):
                if any(v is not None for v in f):
                    filas += 1
                    if filas > MAX_FILAS_XLSX: return _acota("\n".join(t))
                    linea = "\t".join("" if v is None else str(v) for v in f)
                    t.append(linea); total += len(linea)
                    if total > MAX_CHARS_DOC: return _acota("\n".join(t))
    finally:
        w.close()
    return _acota("\n".join(t))
def _pptx(r):
    import pptx; t, total = [], 0
    pres = pptx.Presentation(r)
    if len(pres.slides) > MAX_SLIDES_PPTX: raise ValueError(f"documentos: la presentacion tiene {len(pres.slides)} diapositivas; maximo {MAX_SLIDES_PPTX}")
    for i, s in enumerate(pres.slides, 1):
        t.append(f"# Diapositiva {i}")
        for sh in s.shapes:
            if sh.has_text_frame and sh.text_frame.text.strip():
                txt = sh.text_frame.text; t.append(txt); total += len(txt)
                if total > MAX_CHARS_DOC: return _acota("\n".join(t))
    return _acota("\n".join(t))
def _html(r):
    from bs4 import BeautifulSoup
    with open(r, "rb") as f: raw = f.read(MAX_RAW_BYTES)
    s = BeautifulSoup(raw, "html.parser")
    for x in s(["script", "style", "noscript"]): x.decompose()
    return _acota("\n".join(l.strip() for l in s.get_text("\n").splitlines() if l.strip()))
LEE = {".pdf": _pdf, ".docx": _docx, ".xlsx": _xlsx, ".xlsm": _xlsx, ".pptx": _pptx, ".html": _html, ".htm": _html}
MEDIOS = {".mp4", ".mkv", ".mov", ".webm", ".avi", ".wav", ".mp3", ".flac", ".ogg", ".m4a", ".opus", ".aac", ".wma", ".amr", ".awb", ".3gp", ".3ga", ".caf", ".aif", ".aiff", ".weba", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".zip", ".zst", ".gz", ".tar"}
def uno(r):
    ext = os.path.splitext(r)[1].lower()
    if ext in MEDIOS: raise ValueError(f"{os.path.basename(r)} no es un documento de texto (es {ext[1:]}): para verlo u oirlo usa describe, futo o responde")   # antes leia el mp4 como texto (basura)
    if ext in LEE: return LEE[ext](r)
    with open(r, encoding="utf-8", errors="replace") as f:
        return f.read(MAX_CHARS_DOC)   # txt, md, csv, json, srt...
def cpu_secuencial(rutas): return [uno(r) for r in ([rutas] if isinstance(rutas, str) else rutas)]
_pool = ThreadPoolExecutor(8)
def cpu_hilos(rutas): return list(_pool.map(uno, [rutas] if isinstance(rutas, str) else rutas))
VARIANTES = {"cpu-secuencial": cpu_secuencial, "cpu-hilos": cpu_hilos}
def _clave(semilla, i): return f"clave{semilla}x{i}z"
def ejemplos(n, semilla=0):   # documentos generados con una palabra clave unica cada uno (un formato por documento, en rotacion)
    import docx, openpyxl, pptx; d = ejemplos.__dict__.setdefault("dir", tempfile.mkdtemp(prefix="documentos_")); rutas = []
    for i in range(n):
        k = _clave(semilla, i); f = ["docx", "xlsx", "pptx", "html", "txt"][(i + semilla) % 5]; r = f"{d}/s{semilla}_{n}_{i}.{f}"; rutas.append(r)
        if os.path.exists(r): continue
        if f == "docx": w = docx.Document(); w.add_paragraph("Titulo"); w.add_table(1, 2).rows[0].cells[1].text = k; w.save(r)
        elif f == "xlsx": w = openpyxl.Workbook(); w.active.append(["a", k, 3]); w.save(r)
        elif f == "pptx": w = pptx.Presentation(); s = w.slides.add_slide(w.slide_layouts[1]); s.shapes.title.text = k; w.save(r)
        elif f == "html": open(r, "w").write(f"<html><script>x=1</script><body><p>Hola {k}</p></body></html>")
        else: open(r, "w").write(f"texto {k}\n")
    return dict(rutas=rutas)
def chequea(salida, rutas): return len(salida) == len(rutas) and all(_clave(*map(int, os.path.basename(r)[1:].split(".")[0].split("_")[::2])) in s for s, r in zip(salida, rutas))
if __name__ == "__main__":
    for s in range(3): p = ejemplos(12, s); assert chequea(cpu_secuencial(**p), **p) and chequea(cpu_hilos(**p), **p), s
    print("OK documentos")
