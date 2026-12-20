# Experto EXTERNO resume: resume textos de cualquier largo con el generalista local (externos/llm.py). Lo que no cabe en el contexto
# (~6000 tokens por pedazo) se resume por partes y luego se resumen los resumenes.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import llm
DESCRIPCION = "Resume textos, documentos, articulos, transcripciones o conversaciones largas: dice las ideas principales en pocas frases o en puntos."
ENTRADA = {"textos": "texto o documento a resumir, ADJUNTO o en la peticion (str, lista de str o rutas de archivo pdf/docx/txt: texto o datos)", "largo": "'corto' (1-2 frases), 'medio' (un parrafo) o 'puntos' (lista de ideas)"}
SALIDA = "un resumen por texto"
POR_ELEMENTO = True
PEDAZO = 18000   # caracteres (~6000 tokens) por llamada
FORMA = {"corto": "en una o dos frases", "medio": "en un parrafo", "puntos": "en una lista corta de puntos con las ideas principales"}
def _sis(largo): return f"Resume el texto del usuario {FORMA.get(largo, FORMA['corto'])}, en el idioma del texto. Solo el resumen, sin introducciones."
MAX_CHARS = 300_000
def valida(t, o):
    return (len(o) < len(t) or len(t) < 400) and llm.mismo_idioma(t, o)
def usa(textos, largo="corto"):
    t = llm.textos(textos); sis = _sis(largo)
    if any(len(x) > MAX_CHARS for x in t): raise ValueError(f"resume: maximo {MAX_CHARS // 1000}k caracteres por texto (~{MAX_CHARS // 4000}k tokens)")
    while any(len(x) > PEDAZO for x in t):
        partes = [[x[i:i + PEDAZO] for i in range(0, len(x), PEDAZO)] if len(x) > PEDAZO else [x] for x in t]
        largas = [p for ps in partes if len(ps) > 1 for p in ps]; r = iter(llm.pide(_sis("medio"), largas, 400, aux=True, valida=valida))
        t = ["\n".join(next(r) for _ in ps) if len(ps) > 1 else ps[0] for ps in partes]
    return llm.pide(sis, t, 400, aux=True, valida=valida)
