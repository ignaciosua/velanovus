import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import llm
DESCRIPCION = "Responde preguntas generales y redacta textos (asistente de conversacion local): explica, aconseja, escribe correos, mensajes, listas, ideas o cuentos cortos; contesta preguntas sobre un documento, audio o video adjunto (que se dijo de X). Usar cuando ningun otro experto hace la tarea."
ENTRADA = {"preguntas": "la pregunta o peticion en texto (str) o varias (lista de str)", "contexto": "texto, documento, audio o video ADJUNTO opcional que la respuesta debe usar; un audio o video se transcribe (datos)"}
SALIDA = "una respuesta en texto por pregunta"
POR_ELEMENTO = True
SISTEMA = "Eres un asistente util y preciso. Responde en el idioma de la peticion, claro y sin rodeos. Si no sabes algo, dilo."
ENCABEZADO = ("El usuario te dio este archivo. Ya esta convertido a texto para ti: lo que sigue ES su contenido (lo que se ve, se oye o dice):\n{}\n\n"
              "Peticion del usuario: {}\n(Usa solo lo que dice el archivo. Si lo que pide no aparece en el, dilo claro al empezar, por ejemplo «El archivo no dice ...», "
              "y si sirve agrega lo mas cercano que si dice; no contestes otra cosa como si fuera la respuesta. "
              "Si la peticion es vaga, como 'y este?' o 'y este video', describe y resume el contenido del archivo.)")
def _ctx(c):   # varios archivos (imagen + audio...): cada uno con su nombre, para que la respuesta sepa de cual habla
    t = llm.textos(c, ver=True); fs = c if isinstance(c, list) and len(c) > 1 and all(isinstance(x, str) and os.path.isfile(x) for x in c) else None
    return "\n\n".join(f"Archivo {os.path.basename(f)}:\n{x}" for f, x in zip(fs, t)) if fs else "\n\n".join(t)
def valida(t, o):
    p = t.split("Peticion del usuario: ", 1)[1].split("\n(Usa solo", 1)[0] if "Peticion del usuario: " in t else t
    return llm.mismo_idioma(p, o)
def usa(preguntas, contexto=None, max_tokens=768):
    q = [preguntas] if isinstance(preguntas, str) else list(preguntas)
    if contexto is not None and len(contexto):
        c = contexto if isinstance(contexto, list) else [contexto]
        if len(c) == len(q): q = [ENCABEZADO.format(_ctx(x), p) for p, x in zip(q, c)]   # uno por pregunta (un elemento puede ser una lista de archivos)
        else: x = _ctx(contexto); q = [ENCABEZADO.format(x, p) for p in q]
    return llm.pide(SISTEMA, q, max_tokens, aux=True, valida=valida)
