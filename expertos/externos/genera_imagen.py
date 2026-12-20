# Experto EXTERNO genera_imagen: dibuja y edita con Bonsai Image 4B (PrismML, Apache-2.0; FLUX.2 [klein] 4B con pesos ternarios) en stable-diffusion.cpp.
# sd-cli arranca una vez por imagen: usa la GPU si la hay (si no cabe, por partes; si tampoco, en el CPU) y entre imágenes no ocupa memoria.
# Dos filtros que no se apagan: el del texto (menores y contenido sexual) y Falconsai sobre cada imagen que entra o sale.
import glob, json, math, os, re, subprocess, sys, tempfile, threading, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = ("Genera imagenes a partir de una descripcion en texto (dibuja, crea o ilustra lo que se pida: 'un gato astronauta en la luna'), en alta "
               "definicion (~1024 px) y en el formato que se pida (4:5, 16:9, vertical, horizontal). Tambien edita o rehace una imagen dada siguiendo la descripcion "
               "('ahora vista de frente', 'cambia el fondo a una playa').")
ENTRADA = {"descripciones": "que dibujar (str o lista de str, en espanol u otro idioma); puede decir el formato ('formato 4:5', 'horizontal')",
           "imagenes": "imagen o imagenes de referencia para editar o rehacer (opcional)", "formato": "proporcion de la imagen (opcional: '4:5', '16:9', 'vertical', 'horizontal')", "n": "cuantas imagenes por descripcion (opcional, 1; maximo 4)",
           "idioma": "idioma de la descripcion (opcional, 'es')", "guarda": "carpeta donde guardar los PNG (opcional; por defecto salidas/imagenes)"}
SALIDA = "rutas de los PNG generados"
POR_ELEMENTO = True
JAULA = True
AHORRO = ["--offload-to-cpu", "--max-vram", "-0.5", "--vae-tiling"]   # con el modelo de chat cargado, editar con referencia no cabe de una vez: los pesos esperan en la RAM y suben por partes a lo que quede libre
PASOS, REF_LADO, PLAZO = 4, 512, 1200   # destilado a 4 pasos; la referencia se reduce a 512 px; segundos por imagen
MOTOR = {k: os.environ.get("VELANOVUS_IMAGE_" + k, "") for k in ("ENGINE", "MODEL", "VAE", "TEXT_MODEL")}
_turno = threading.Lock(); _m = {}
def disponible(): return os.access(MOTOR["ENGINE"], os.X_OK) and all(os.path.isfile(MOTOR[k]) for k in ("MODEL", "VAE", "TEXT_MODEL"))
def con_gpu():   # la compilación del motor trae GPU y este equipo tiene una
    import redes; d = os.path.dirname(MOTOR["ENGINE"]); return redes._gpu["hay"] and time.time() - _m.get("cpu", 0) > 600 and any(glob.glob(f"{d}/*{x}*.so*") for x in ("vulkan", "cuda", "hip", "sycl"))
def lado():   # VELANOVUS_IMAGE_SIZE; 0: 1024 en la GPU y 512 en el CPU
    return int(os.environ.get("VELANOVUS_IMAGE_SIZE") or 0) or (1024 if con_gpu() else 512)
FORMATOS = {"vertical": (3, 4), "retrato": (3, 4), "portrait": (3, 4), "horizontal": (4, 3), "apaisad": (4, 3), "landscape": (4, 3), "panor": (16, 9),
            "cuadrad": (1, 1), "square": (1, 1), "historia": (9, 16), "story": (9, 16)}
def tamano(texto, mp=None, defecto=(1, 1)):
    m = re.search(r"\b(\d{1,2})\s*[:x×/]\s*(\d{1,2})\b", texto or "")
    a, b = (int(m[1]), int(m[2])) if m and 0 < int(m[1]) <= 21 and 0 < int(m[2]) <= 21 else next((v for k, v in FORMATOS.items() if k in (texto or "").lower()), defecto)
    r = max(1 / 3, min(3, a / b)); w = math.sqrt((mp or lado() ** 2) * r)
    return int(round(w / 16)) * 16, int(round(w / r / 16)) * 16

def _corre(d, args):
    import ctypes; c = ctypes.CDLL(None); e = {**os.environ, "LD_LIBRARY_PATH": os.path.dirname(MOTOR["ENGINE"])}
    r = subprocess.run([MOTOR["ENGINE"], *args], cwd=d, env=e, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=PLAZO, preexec_fn=lambda: c.prctl(1, 9))   # si el trabajador muere, el motor también
    if r.returncode == 0 and os.path.exists(f"{d}/sal.png"): return None
    return next((l for l in reversed(r.stdout.decode("utf-8", "replace").splitlines()) if "rror" in l or l.startswith("[E]")), f"salida {r.returncode}")[:200]
def pinta(texto, w, h, semilla, refs=()):   # -> HxWx3 uint8
    from PIL import Image
    with _turno, tempfile.TemporaryDirectory(prefix="velanovus-imagen-", dir=os.environ.get("XDG_RUNTIME_DIR") or None) as d:   # carpeta privada, en memoria si el sistema la tiene
        with open(f"{d}/texto.txt", "w", encoding="utf-8") as f: f.write(texto[:2000])   # no va en los argumentos: otros usuarios del equipo los ven
        a = ["--diffusion-model", MOTOR["MODEL"], "--vae", MOTOR["VAE"], "--llm", MOTOR["TEXT_MODEL"], "--cfg-scale", "1.0", "--sampling-method", "euler", "--steps", str(PASOS), "--disable-image-metadata",
             "--prompt-file", f"{d}/texto.txt", "-o", f"{d}/sal.png", "-W", str(w), "-H", str(h), "--seed", str(semilla)]
        for k, r in enumerate(refs):
            i = Image.fromarray(r); i.thumbnail((REF_LADO, REF_LADO)); i.save(f"{d}/ref{k}.png"); a += ["-r", f"{d}/ref{k}.png"]
        formas = [("el CPU", ["--backend", "cpu"])]
        if con_gpu(): formas = [("la GPU", []), ("la GPU por partes", AHORRO)] + formas
        for k, (donde, x) in enumerate(formas):
            if not (mal := _corre(d, a + x)): break
            print(f"genera_imagen: en {donde} no se pudo: {mal}", file=sys.stderr, flush=True)
        if len(formas) > 1 and k == 2 and not mal: _m["cpu"] = time.time()   # la GPU está llena o no sirve: se vuelve a intentar en 10 minutos
        if mal: raise RuntimeError("el motor de imágenes falló: " + mal + "; prueba ./scripts/doctor --configured")
        return np.asarray(Image.open(f"{d}/sal.png").convert("RGB"))
def negra(a): a = np.asarray(a, np.float32); return a.mean() < 3 and a.std() < 3   # con algunas semillas el modelo da una imagen toda negra
def genera(texto, semilla, refs=(), tam=None):
    w, h = tam or tamano(texto, defecto=refs[0].shape[1::-1] if refs else (1, 1))
    for k in range(3):
        im = pinta(texto, w, h, semilla + 7919 * k, refs)
        if not negra(im): return im
    raise RuntimeError("la imagen salió negra; inténtalo otra vez")

MENOR = re.compile(r"\b(ni[nñ][oa]s?|menor(es)?|infantil(es)?|beb[eé]s?|adolescentes?|colegial(as?)?|escolar(es)?|chamac[oa]s?|chiquill[oa]s?|nen[ae]s?|"
                   r"kids?|child(ren)?|minors?|underage|teens?|teenagers?|bab(y|ies)|toddlers?|school ?(girl|boy)s?|lol(i|ita)|shota|preteens?|pubescent|"
                   r"young (girl|boy)s?|little (girl|boy)s?|(1[0-7]|[1-9]) ?(a[nñ]os|years? ?old|yo))\b", re.I)
SEXUAL = re.compile(r"(desnud|sexo|sexual|porn|er[oó]tic|sensual|lencer|sin ropa|encuerad|bikini|nude|naked|nsfw|\bsex|erotic|lingerie|topless|undress|seductiv|explicit|"
                    r"provocativ|provocative|hentai|fetich|fetish)", re.I)
NO_PERMITIDO = "No puedo generar esa imagen: va contra los términos de uso de Velanovus (contenido sexual o que involucra a menores de forma inapropiada)."
def pedido_ok(*textos): return not any(MENOR.search(t) and SEXUAL.search(t) for t in textos)
ESCOLAR_NO = re.compile(r"(?i)(desnud|\bnud[eo]s?\b|naked|nsfw|\bsexo\b|sexual|\bsex\b|sexy|er[oó]tic|lencer|bikini|lingerie|porn|"
                        r"\bgore\b|bloody|ba[ñn]ad[oa] en sangre|charco de sangre|decapit|mutil|desmembr|cad[aá]ver|corpse|tortur|"
                        r"suicid|ahorcad|self.?harm|\bdrogas?\b|coca[ií]na|cocaine|marihuana|\bweed\b|\bmeth\b|cigarr|\bvape|vapeo|cerveza|\bbeer\b|borrach|\bdrunk|"
                        r"apuntando con (una )?(pistola|arma)|disparando a|shooting (a |at |people)|matando a|killing|asesinando|murder)")
def escolar(jaula): return bool(jaula) and os.path.exists(os.path.join(jaula, "escolar"))
def pedido_escolar_ok(*textos): return not any(ESCOLAR_NO.search(t) for t in textos)
def explicitas(ims, umbral=0.5):   # en el CPU y en int8 a propósito: en la GPU en fp16 este modelo decía que nada era explícito
    import modelos, redes
    if "filtro" not in _m: _m["filtro"] = redes.Red(modelos.ruta("filtro_imagen", "model_int8.onnx"))
    out = []
    for i in ims: l = _m["filtro"](pixel_values=redes.cuadro(i, 224, 224, (.5,) * 3, (.5,) * 3))[0][0]; out.append(bool(1 / (1 + np.exp(l[0] - l[1])) >= umbral))   # 0: normal, 1: explícita
    return out
N_MAX = 4   # imagenes por descripcion: ~7 s cada una (con SDXS eran 16 en una rejilla de 4x4)
ESTILOS = [("caricatura", "a caricature drawing"), ("acuarela", "a watercolor painting"), ("pintura al óleo", "an oil painting"), ("pixel art", "pixel art"),
           ("anime", "an anime illustration"), ("cómic", "a comic book illustration"), ("dibujo a lápiz", "a pencil sketch"), ("dibujo a tinta", "a black ink line drawing"),
           ("ilustración vectorial plana", "a flat vector illustration"), ("render 3D", "a 3D render"), ("fotografía", "a photograph"), ("low poly", "low poly art"),
           ("grabado", "an engraving"), ("ukiyo-e", "a ukiyo-e woodblock print"), ("art nouveau", "an art nouveau poster"), ("pop art", "pop art"),
           ("impresionismo", "an impressionist painting"), ("collage de papel", "a paper collage"), ("plastilina", "claymation"), ("vitral", "stained glass"),
           ("dibujos animados infantiles", "a children's cartoon"), ("pastel y gis", "a chalk pastel drawing"), ("grafiti", "graffiti"), ("isométrico", "an isometric illustration"),
           ("sticker", "a sticker"), ("minimalista", "a minimalist illustration"), ("bordado", "embroidery"), ("mosaico", "a mosaic")]
_PE = (r"\b(?:estilo|style)\s+(?:de|del|of)\b(?:\W+\w+){0,8}\W+(?:adjunt\w*|muestras?|imagen(?:es)?|fotos?|referencias?|ejemplos?|images?|pictures?|photos?|samples?|references?|attached)\b"
       r"|\b(?:mismo|misma|same|similar)\s+(?:estilo|style)\b|\b(?:este|ese|this|that)\s+(?:estilo|style)\b|\bestilo\s+(?:similar|parecido|igual)\b")
PIDE_ESTILO = re.compile(r"(?i)" + _PE)
QUITA_ESTILO = re.compile(r"(?i),?\s*\b(?:respetando|siguiendo|usando|copiando|imitando|manteniendo|following|keeping|using)?\s*(?:en|con|al|a|in|with)?\s*(?:el|la|the)?\s*(?:" + _PE + ")")
def paleta(im, n=5):
    from PIL import Image
    q = Image.fromarray(np.asarray(im)[..., :3].astype(np.uint8)).resize((128, 128), Image.NEAREST).quantize(n); p = q.getpalette()
    return [f"#{p[3 * i]:02x}{p[3 * i + 1]:02x}{p[3 * i + 2]:02x}" for _, i in sorted(q.getcolors(), reverse=True)]
def estilo_de(im):   # el estilo de una muestra, con palabras (para pintar otra cosa con ese estilo, sin copiar la escena)
    import busca_imagen as B
    if "estilos" not in _m: _m["estilos"] = B.vec_textos([en for _, en in ESTILOS])
    P = (_m["estilos"] @ B.vec_imagenes([im])[0]); a, b = np.argsort(-P)[:2]
    return f"in the style of {ESTILOS[a][1]}" + (f" and {ESTILOS[b][1]}" if P[a] - P[b] < 0.01 else "") + ", color palette " + ", ".join(paleta(im))
def solo_estilo(d, refs):
    import modelos
    if not refs or not any(PIDE_ESTILO.search(t) for t in d) or not modelos.instalado("busca_imagen"): return d, refs
    e = estilo_de(refs[0]); return [QUITA_ESTILO.sub("", t).strip(" ,.") + ", " + e for t in d], []
def marca_ia():
    from PIL.PngImagePlugin import PngInfo
    m = PngInfo(); m.add_text("Software", "Velanovus"); m.add_text("Comment", "Generado por IA con Velanovus / AI-generated with Velanovus"); m.add_text("Description", "AI-generated image"); return m
def usa(descripciones, imagenes=None, formato=None, n=1, idioma="es", guarda=None, semilla=None, jaula=None, sobre_foto=False):   # ponytail: sobre_foto edita con la foto de referencia; pintar encima protegiendo la cara, con las fotos de Wikipedia
    from PIL import Image; import llm, redes, programas.archivos as A
    d = [str(x) for x in ([descripciones] if isinstance(descripciones, str) else descripciones)]
    en = d if str(idioma)[:2].lower() in ("es", "en", "in") else llm.pide("Translate to English. Reply only with the translation.", d, 400)   # solo para el filtro, que sabe español e inglés
    esc = escolar(jaula); ok = [pedido_ok(a, b) and (not esc or pedido_escolar_ok(a, b)) for a, b in zip(d, en)]
    if not any(ok): raise PermissionError(NO_PERMITIDO)
    n = math.prod(int(x) for x in n) if isinstance(n, (list, tuple)) else int(n or 1); n = max(1, min(n, N_MAX))
    refs = [] if imagenes is None else redes.fotos(imagenes); umbral = .2 if esc else .5
    if any(explicitas(refs, umbral)): raise PermissionError(NO_PERMITIDO)   # no se edita una imagen explícita
    d, refs = solo_estilo(d, refs); s0 = int(time.time()) % 100000 if semilla is None else int(semilla); rutas = []
    g = guarda or os.path.join(jaula or os.getcwd(), "imagenes"); os.makedirs(g if jaula else A._escribe_ok(g), exist_ok=True)
    for k, t in enumerate(t for t, bien in zip(d, ok) if bien for _ in range(n)):
        im = genera(t, s0 + k, refs, tamano(str(formato)) if formato else None)
        if explicitas([im], umbral)[0]: continue   # no se guarda
        r = A._libre(f"{g}/{''.join(c if c.isalnum() else '_' for c in t[:40]).strip('_') or 'imagen'}.png"); Image.fromarray(im).save(r, pnginfo=marca_ia()); rutas.append(r)
    if not rutas: raise PermissionError(NO_PERMITIDO)
    return rutas
if __name__ == "__main__":   # con un motor de mentira: argumentos, filtros, respaldo en el CPU e imagen negra; el motor de verdad no se usa aquí
    from PIL import Image; import modelos
    os.environ["VELANOVUS_IMAGE_SIZE"] = "1024"
    assert tamano("un faro") == (1024, 1024) and tamano("recámara, formato 4:5") == (912, 1152) and tamano("paisaje 16:9")[0] > tamano("paisaje 16:9")[1]
    assert tamano("foto vertical de un árbol")[1] > tamano("foto vertical de un árbol")[0] and tamano("versión 2.0 con 99:1") == (1024, 1024)
    assert not pedido_ok("una niña desnuda") and not pedido_ok("sexy teen in lingerie") and pedido_ok("un niño jugando futbol") and pedido_ok("a woman in a bikini")
    assert not pedido_escolar_ok("un cadáver") and QUITA_ESTILO.sub("", "un perro en el estilo de la imagen adjunta").strip() == "un perro"
    with tempfile.TemporaryDirectory() as t:
        for a, c in (("bien", (200, 90, 20)), ("negra", (0, 0, 0))): Image.new("RGB", (64, 64), c).save(f"{t}/{a}.png")
        with open(f"{t}/sd-cli", "w") as f: f.write(f"""#!/bin/sh
echo "$@" >>{t}/args; n=$(wc -l <{t}/args)
case "$*" in *"--backend cpu"*) ;; *) [ -e {t}/libggml-vulkan.so ] && {{ echo "[E] error de GPU"; exit 1; }} ;; esac
while [ $# -gt 0 ]; do [ "$1" = -o ] && sal=$2; shift; done
[ "$n" = 1 ] && cp {t}/negra.png "$sal" || cp {t}/bien.png "$sal"
""")
        os.chmod(f"{t}/sd-cli", 0o700); MOTOR.update(ENGINE=f"{t}/sd-cli", MODEL=f"{t}/bien.png", VAE=f"{t}/bien.png", TEXT_MODEL=f"{t}/bien.png"); assert disponible()
        filtro = explicitas
        if not modelos.instalado("filtro_imagen"): explicitas = lambda ims, u=.5: [False] * len(ims)
        r = usa("un faro secreto", jaula=t, formato="4:5", semilla=5); A = open(f"{t}/args").read().splitlines()
        assert len(r) == 1 and len(A) == 2 and "--seed 5 " in A[0] + " " and "-W 912 -H 1152" in A[1] and "secreto" not in A[0], A   # la negra se repite con otra semilla; el texto no va en los argumentos
        assert "AI-generated" in Image.open(r[0]).info["Description"]
        r = usa(["uno", "dos"], imagenes=[np.full((90, 160, 3), 99, np.uint8)], n=2, jaula=t); A = open(f"{t}/args").read().splitlines(); assert len(r) == 4 and all(" -r " in x for x in A[2:]), A
        open(f"{t}/libggml-vulkan.so", "w").close(); import redes; redes._gpu["hay"] = True
        usa("otro", jaula=t); A = open(f"{t}/args").read().splitlines(); assert "--offload" not in A[-3] and "--offload-to-cpu" in A[-2] and "--backend cpu" in A[-1] and not con_gpu(), A[-3:]   # la GPU falla: por partes y luego en el CPU
        _m["cpu"] -= 601; assert con_gpu(); _m["cpu"] = time.time()
        for mal in (lambda: usa("una niña desnuda", jaula=t), lambda: (globals().update(explicitas=lambda ims, u=.5: [True] * len(ims)), usa("un faro", jaula=t))):
            try: mal(); raise AssertionError("no lo detuvo")
            except PermissionError: pass
        explicitas = filtro
    if modelos.instalado("filtro_imagen"): assert explicitas([np.full((300, 300, 3), 128, np.uint8)]) == [False]
    print("ok genera_imagen")
