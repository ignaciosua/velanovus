# Experto EXTERNO clasifica_texto: pone a cada texto una de las etiquetas que se le den (sentimiento por defecto). Generalista local (externos/llm.py),
# la salida se ajusta siempre a una etiqueta valida.
import os, sys, unicodedata; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import llm
DESCRIPCION = "Clasifica textos en categorias: sentimiento (positivo, negativo, neutro) o las etiquetas que se den (tema, urgencia, tipo de mensaje, spam). Para resenas, correos, comentarios o tickets."
ENTRADA = {"textos": "textos a clasificar, en la peticion o ADJUNTOS (lista de str: texto o datos)", "etiquetas": "categorias posibles (lista de str; por defecto positivo, negativo, neutro)"}
SALIDA = "una etiqueta por texto"
POR_ELEMENTO = False
def _n(s): return unicodedata.normalize("NFKD", s.lower()).encode("ascii", "ignore").decode().strip(" .:\"'*\n")
def usa(textos, etiquetas=None):
    t = llm.textos(textos); e = list(etiquetas or ["positivo", "negativo", "neutro"])
    sis = f"Clasifica el texto del usuario en UNA de estas categorias: {', '.join(e)}. Responde solo con la categoria, sin explicar."
    out = []
    for s in llm.pide(sis, t, max_tokens=16, aux=True, valida=lambda _, o: any(_n(o).startswith(_n(x)) or _n(x) in _n(o) for x in e)):
        s = _n(s); out.append(next((x for x in e if s.startswith(_n(x))), next((x for x in e if _n(x) in s), e[-1])))
    return out
