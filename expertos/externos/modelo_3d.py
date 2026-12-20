# Experto EXTERNO modelo_3d: un objeto en 3D (GLB) desde una foto o su nombre, con Idol (https://huggingface.co/speridlabs/idol). Corre en tresd/motor.py,
# en un proceso y un entorno aparte (scripts/setup-3d), uno a la vez: al terminar no ocupa memoria. genera_3d usa lo mismo para las escenas.
import json, os, re, shutil, subprocess, sys, tempfile, threading
_E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [p for p in (_E, f"{_E}/externos") if p not in sys.path]
import modelos
DESCRIPCION = "Genera UN modelo 3D de alta calidad (GLB con textura de 4096 px) de un objeto, a partir de su nombre o de una foto"
ENTRADA = {"descripcion": "el objeto, en ingles ('red sports car')", "imagen": "foto del objeto (opcional, en vez de dibujarlo)", "alto": "alto en metros (opcional, 1.0)"}
SALIDA = "ruta del GLB y de una imagen con 4 vistas"
PLAZO = 900   # segundos por objeto
PROMPT = "{}, a single complete object, front view, centered, full object visible, plain white background, no shadow, soft even lighting, 3D game asset"
ASPECTO = ("You help an image generator draw one object for a 3D game. Given an object name, answer with ONE short English phrase (max 30 words) describing what it looks like. "
           "Start with the features that make it recognizable and different from similar things (e.g. a centaur is not just a horse: it has a human torso, arms and head where the horse neck would be), "
           "then pose, material and colors, and end with its culture or era if it has one. No intro, no quotes, do not repeat the name.")
NO_ESTA = "Los modelos 3D no están instalados: ./scripts/setup-3d (docs/models.md)"
_turno = threading.Lock()
def python(): return os.environ.get("VELANOVUS_3D_PYTHON") or os.path.join(os.path.dirname(os.path.abspath(modelos.DIR)), "tresd", "bin", "python")
def disponible(): return os.access(python(), os.X_OK) and all(map(modelos.instalado, ("idol", "dinov3")))
def _llama(nombre, **k):
    o = sys.modules.get("orquesta"); return o.llama(nombre, **k) if o else __import__(nombre).usa(**k)
def _lugar():   # los demás expertos dejan la GPU: el motor es otro proceso
    import redes
    with redes._candado: redes._suelta_otras()
def _al_morir(): import ctypes; ctypes.CDLL(None).prctl(1, 9); open("/proc/self/oom_score_adj", "w").write("1000")   # si el trabajador muere o falta RAM, cae primero el motor
def _sin_red():   # el motor no necesita red: se le quita donde el sistema lo permite
    u = shutil.which("unshare"); return [u, "-rn"] if u and subprocess.run([u, "-rn", "true"], capture_output=True).returncode == 0 else []

def arma(fotos, altos, hd, real, guarda, nombres):   # -> [(glb, vistas) o None]
    import programas.archivos as A
    from PIL import Image
    if not disponible(): raise RuntimeError(NO_ESTA)
    import modelos as M
    sale = [None] * len(fotos); mal = ""
    with _turno, tempfile.TemporaryDirectory(prefix="velanovus3d_") as d:
        for k, f in enumerate(fotos): Image.fromarray(f).save(f"{d}/foto{k}.png")
        with open(f"{d}/pedido.json", "w", encoding="utf-8") as g: json.dump(dict(hd=hd, real=real, objetos=[dict(imagen=f"{d}/foto{k}.png", alto=float(h or 1)) for k, h in enumerate(altos)]), g)
        _lugar(); e = {**os.environ, "VELANOVUS_3D_CODE": M.ruta("idol", "codigo"), "VELANOVUS_3D_IDOL": M.ruta("idol", "pesos"), "VELANOVUS_3D_VAE": M.ruta("idol", "vae"), "VELANOVUS_3D_DINO": M.ruta("dinov3"), "PYTHONDONTWRITEBYTECODE": "1"}
        for x in ("PYTHONPATH", "LLAMA_API_KEY", "VELANOVUS_CLAVE"): e.pop(x, None)
        r = subprocess.run([*_sin_red(), python(), f"{_E}/tresd/motor.py", d], env=e, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=PLAZO * len(fotos), preexec_fn=_al_morir)
        for l in r.stdout.splitlines():
            if not l.startswith("{"): continue
            x = json.loads(l); k = x["objeto"]
            if x.get("error"): mal = x["error"]; continue
            b = A._libre(os.path.join(guarda, (re.sub(r"\W+", "_", nombres[k][:40]).strip("_") or "modelo") + ".glb")); v = b[:-4] + "_vistas.png"
            shutil.move(f"{d}/{k}.glb", b); shutil.move(f"{d}/{k}.png", v); sale[k] = (b, v); print(f"modelo 3D: {l}", flush=True)
        if r.returncode: mal = (r.stderr.strip().splitlines() or [f"salida {r.returncode}"])[-1][:300]
    if mal: print(f"modelo 3D: {mal}", file=sys.stderr, flush=True)
    if not any(sale): raise RuntimeError("No pude armar el modelo 3D: " + ("no hay memoria libre en la GPU; cierra otros programas o inténtalo más tarde" if "memory" in mal else "necesita una GPU NVIDIA" if "NVIDIA" in mal else "prueba con otra foto o descripción"))
    return sale

def dibuja(nombres, jaula, semilla=0):   # una foto de frente por nombre: con el nombre solo y con su aspecto descrito por el modelo de chat; gana la que más se parece
    import genera_imagen as GI, llm, numpy as np
    from PIL import Image
    if not GI.disponible(): raise RuntimeError("Para hacer un modelo 3D desde su nombre hace falta el motor de imágenes (docs/models.md); con una foto adjunta no.")
    fotos = []
    for n in nombres:
        if not GI.pedido_ok(n) or GI.escolar(jaula) and not GI.pedido_escolar_ok(n): raise PermissionError(GI.NO_PERMITIDO)
        try: asp = " ".join(llm.uno(ASPECTO, n, max_tokens=70).split())[:300]
        except Exception as e: asp = ""; print(f"modelo 3D: sin descripción ({type(e).__name__})", file=sys.stderr, flush=True)
        with tempfile.TemporaryDirectory() as t:   # los bocetos no quedan entre los archivos de la persona
            if GI.escolar(jaula): open(f"{t}/escolar", "w").close()
            c = [np.asarray(Image.open(r).convert("RGB")) for r in _llama("genera_imagen", descripciones=[PROMPT.format(x) for x in [n] + [f"{n}: {asp}"] * bool(asp)], formato="1:1", idioma="en", semilla=semilla, jaula=t)]
        try: k = _llama("busca_imagen", imagenes=c, consulta=f"a {n}", k=1)[0][0] if len(c) > 1 else 0
        except Exception: k = len(c) - 1   # sin busca_imagen instalado: la descrita
        fotos.append(c[k])
    return fotos

def carpeta(guarda, jaula):
    import programas.archivos as A
    g = guarda or os.path.join(jaula or os.getcwd(), "modelos3d"); os.makedirs(g if jaula else A._escribe_ok(g), exist_ok=True); return g

def usa(descripcion=None, imagen=None, alto=1.0, guarda=None, jaula=None, semilla=0, respaldo=True, buscar=None):   # respaldo y buscar: los manda el servidor; aquí no hay segundo motor ni búsqueda de fotos
    import numpy as np
    from PIL import Image
    if not disponible(): raise RuntimeError(NO_ESTA)
    if isinstance(imagen, (list, tuple)): imagen = imagen[0] if imagen else None
    if imagen is None and not descripcion: raise ValueError("Dime qué objeto quieres en 3D o adjunta su foto.")
    if imagen is None: foto = dibuja([descripcion], jaula, semilla)[0]
    else:
        import genera_imagen as GI
        foto = np.asarray(Image.open(imagen).convert("RGBA")) if isinstance(imagen, str) else np.asarray(imagen)
        if modelos.instalado("filtro_imagen") and GI.explicitas([foto[..., :3]], .2 if GI.escolar(jaula) else .5)[0]: raise PermissionError(GI.NO_PERMITIDO)
    return list(arma([foto], [alto], True, imagen is not None, carpeta(guarda, jaula), [descripcion or "modelo"])[0])

if __name__ == "__main__":   # con un motor de mentira: nombres, carpeta, errores y que las claves no le lleguen
    import numpy as np
    with tempfile.TemporaryDirectory() as t:
        modelos.instalado = lambda n: n in ("idol", "dinov3"); os.makedirs(f"{t}/j")
        with open(f"{t}/py", "w") as f: f.write("""#!/bin/sh
[ -z "$VELANOVUS_CLAVE$LLAMA_API_KEY" ] || exit 9
n=$(grep -o '"imagen"' "$2/pedido.json" | wc -l); k=0
while [ $k -lt $n ]; do
  if [ -e "$2/../falla$k" ] || [ -n "$FALLA" ]; then echo "{\\"objeto\\": $k, \\"error\\": \\"not enough GPU memory\\"}"; else echo glTF >"$2/$k.glb"; echo p >"$2/$k.png"; echo "{\\"objeto\\": $k, \\"iou\\": 0.9}"; fi
  k=$((k+1)); done
""")
        os.environ.update(VELANOVUS_3D_PYTHON=f"{t}/py", VELANOVUS_CLAVE="x", LLAMA_API_KEY="y"); assert not disponible(); os.chmod(f"{t}/py", 0o700); assert disponible()
        im = np.full((64, 64, 3), 200, np.uint8); r = usa("red car", imagen=im, jaula=f"{t}/j"); assert [os.path.basename(x) for x in r] == ["red_car.glb", "red_car_vistas.png"] and all(map(os.path.isfile, r)), r
        r = usa("../../x", imagen=im, jaula=f"{t}/j"); assert os.path.dirname(r[0]) == f"{t}/j/modelos3d", r
        assert len(arma([im, im], [1, 2], False, False, f"{t}/j", ["a", "b"])) == 2
        os.environ["FALLA"] = "1"
        try: usa("red car", imagen=im, jaula=f"{t}/j"); assert False
        except RuntimeError as e: assert "memoria libre" in str(e), e
        os.environ.pop("FALLA")
        try: usa("red car", jaula=f"{t}/j"); assert False
        except RuntimeError as e: assert "motor de imágenes" in str(e), e
    print("ok modelo_3d")
