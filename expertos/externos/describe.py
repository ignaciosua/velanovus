# Experto EXTERNO describe: si el modelo de chat ve imágenes (mmproj), responde él; si no, Florence-2 base (230M, MIT) en ONNX dice en inglés qué hay en una foto; el modelo de chat lo pasa al español.
import os, sys, re, threading
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Descripcion de imagenes: dice con palabras que hay en una foto o responde una pregunta sobre lo que se ve ('un hombre de traje hablando por telefono en una oficina'), en espanol, corta o detallada. Sirve para entender una foto, generar texto alternativo o pies de foto."
ENTRADA = {"imagenes": "imagenes adjuntas a DESCRIBIR (arreglos HxWx3 RGB uint8 o rutas de archivo)", "detalle": "True para una descripcion larga (opcional, False)", "idioma": "'es' (por defecto) o 'en'", "pregunta": "lo que se quiere saber de la imagen, con las palabras del usuario (opcional)"}
SALIDA = "por imagen un texto con su descripcion"
POR_ELEMENTO = True
HAZ, PIDE = 3, {False: "What does the image describe?", True: "Describe in detail what is shown in the image."}   # lo que <CAPTION> y <DETAILED_CAPTION> significan para el modelo
_m = {}; _carga = threading.Lock()
def _redes():
    import modelos, redes; from tokenizers import Tokenizer
    with _carga:
        if not _m:
            r = lambda a, g=False: redes.Red(modelos.ruta("describe", a), gpu=g)
            _m.update(vis=r("vision_encoder.onnx", True), enc=r("encoder_model.onnx"), dec=r("decoder_model_merged.onnx"), emb=r("embed_tokens_int8.onnx"), t=Tokenizer.from_file(modelos.ruta("describe", "tokenizer.json")))
    return _m
def _prohibidas(ids):   # la palabra que repetiría un grupo de tres ya escrito
    u = tuple(ids[-2:]); return [ids[i + 2] for i in range(len(ids) - 2) if tuple(ids[i:i + 2]) == u] if len(ids) > 2 else []
def genera(E, mas, HAZ=HAZ):   # búsqueda en haz sobre la salida del codificador [1, n, 768] -> ids (inicio 2, primera 0, fin 2)
    dec, emb = _m["dec"], _m["emb"]; L = lambda b: {"encoder_hidden_states": np.repeat(E, b, 0), "encoder_attention_mask": np.ones((b, E.shape[1]), np.int64)}
    sal = [x.name for x in dec.s.get_outputs()]; nom = [n.replace("present", "past_key_values") for n in sal[1:]]
    def paso(ids, kv): o = dec(inputs_embeds=emb(input_ids=np.array(ids, np.int64))[0], use_cache_branch=np.array([kv is not None]), **L(len(ids)), **(kv or {n: np.zeros((len(ids), 12, 0, 64), np.float32) for n in nom})); return o[0][:, -1], dict(zip(nom, o[1:]))
    haces, listos, kv = [([2, 0], 0.)], [], None; p, kv = paso([[2, 0]], None); fijo = {n: v for n, v in kv.items() if ".encoder." in n}
    for _ in range(mas):
        p = p - p.max(1, keepdims=True); p = p - np.log(np.exp(p).sum(1, keepdims=True)); C = []
        for b, (ids, s) in enumerate(haces):
            p[b, _prohibidas(ids)] = -np.inf; C += [(s + float(p[b, c]), b, int(c)) for c in np.argpartition(-p[b], 2 * HAZ)[:2 * HAZ]]
        C.sort(reverse=True); sig = []
        for s, b, c in C[:2 * HAZ]:
            if c == 2: listos.append((s / len(haces[b][0]), haces[b][0]))
            elif len(sig) < HAZ: sig.append((b, (haces[b][0] + [c], s)))
        if len(listos) >= HAZ or not sig: break
        ant = [b for b, _ in sig]; haces = [h for _, h in sig]
        p, n = paso([[h[0][-1]] for h in haces], {k: np.repeat(fijo[k], len(ant), 0) if k in fijo else kv[k][ant] for k in nom}); kv = n
    return max(listos or [(s / len(i), i) for i, s in haces])[1]
def ingles(imagenes, detalle=False):
    import redes; m = _redes(); out = []
    q = m["emb"](input_ids=np.array([m["t"].encode(PIDE[bool(detalle)]).ids], np.int64))[0]
    for im in redes.fotos(imagenes):
        e = np.concatenate([m["vis"](pixel_values=redes.cuadro(im, 768, 768, cubico=True))[0], q], 1); H = m["enc"](inputs_embeds=e, attention_mask=np.ones(e.shape[:2], np.int64))[0]
        out.append(m["t"].decode(genera(H, 120 if detalle else 40), skip_special_tokens=True).strip())
    return out
def con_chat(imagenes, detalle, idioma, pregunta):
    import llm, redes
    if idioma == "en": q = "Answer in English, only with what can be seen. " + (pregunta or ("Describe in detail what this image shows." if detalle else "Say in one or two sentences what this image shows."))
    else: q = "Responde en español, solo con lo que se ve. " + (pregunta or ("Describe con detalle lo que muestra la imagen." if detalle else "Di en una o dos frases qué muestra la imagen."))
    return [llm.ve_varias([llm.imagen_url(i, 1280), {"type": "text", "text": q}], 600 if detalle or pregunta else 160) for i in redes.fotos(imagenes)]
def usa(imagenes, detalle=False, idioma="es", pregunta=""):
    if os.environ.get("VELANOVUS_VISION") == "1": return con_chat(imagenes, str(detalle).lower() == "true", idioma, str(pregunta or ""))
    t = [re.sub(r"(?i)\b(light) (house)", lambda m: m[1] + m[2].lower(), x) for x in ingles(imagenes, str(detalle).lower() == "true")]
    if idioma == "en": return t
    import llm; return llm.pide("Traduce al español la descripción de una foto, con frases naturales. Responde solo con la traducción.", t, 300)   # ponytail: con el modelo de chat; con el experto traduce cuando esté
if __name__ == "__main__":
    import cv2, llm, modelos
    visto = []; llm.ve_varias = lambda p, n: visto.append(p) or "un faro"; os.environ["VELANOVUS_VISION"] = "1"
    assert usa(np.zeros((40, 60, 3), np.uint8), pregunta="¿Qué es?") == ["un faro"] and visto[0][0]["image_url"]["url"].startswith("data:image/jpeg") and visto[0][1]["text"].endswith("¿Qué es?"); del os.environ["VELANOVUS_VISION"]
    if not modelos.instalado("describe"): print("ok describe (chat model)"); sys.exit()
    assert _prohibidas([1, 2, 3, 1, 2]) == [3] and _prohibidas([1, 2]) == []
    im = np.full((400, 400, 3), 255, np.uint8); cv2.circle(im, (200, 200), 120, (220, 20, 20), -1); t = ingles([im])[0].lower(); assert "red" in t and "circle" in t, t; print("ok describe")
