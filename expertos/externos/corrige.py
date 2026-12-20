# Experto EXTERNO corrige: ortografia, acentos, gramatica y puntuacion de textos (generalista local, externos/llm.py). No cambia el sentido ni el estilo.
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import llm
DESCRIPCION = "Corrector de ortografia y gramatica: corrige faltas, acentos, puntuacion y mayusculas de un texto sin cambiar lo que dice. Revisa la redaccion."
ENTRADA = {"textos": "texto o documento a corregir, en la peticion o ADJUNTO (str, lista de str o rutas: texto o datos)"}
SALIDA = "el texto corregido, uno por texto"
POR_ELEMENTO = True
SISTEMA = "Corrige la ortografia, los acentos, la gramatica, las mayusculas y la puntuacion del texto del usuario. No cambies el sentido, el estilo ni agregues nada. Devuelve solo el texto corregido."
def valida(t, o):
    import difflib; return 0.6 <= len(o) / max(1, len(t)) <= 1.5 and difflib.SequenceMatcher(None, t.lower(), o.lower()).ratio() >= 0.6
def usa(textos):
    t = llm.textos(textos)
    return llm.pide(SISTEMA, t, max_tokens=max(64, max(len(x) for x in t) // 2), aux=True, valida=valida)
