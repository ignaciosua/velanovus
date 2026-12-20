# Experto EXTERNO busca_objeto: en qué momentos de un video aparece algo: ffmpeg (1 cuadro por segundo) + objetos (D-FINE) + recorta.
import os, re, sys, subprocess, unicodedata, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = ("Busca en un video en que momentos (segundos) aparece un objeto, persona o animal: 'busca en que partes del video sale el perro', "
               "'en que lugares aparece un auto en el video', 'cuando sale una persona'. Mira 1 cuadro por segundo con el detector de objetos (80 clases: "
               "personas, autos, perros, gatos, sillas, celulares...) y devuelve los tramos, un cuadro de cada tramo y un clip con esas partes.")
ENTRADA = {"rutas": "videos ADJUNTOS donde buscar (ruta o lista de rutas: datos)", "objeto": "que objeto buscar, en espanol o ingles (perro, auto, persona, celular...)",
           "confianza": "confianza minima (opcional, 0.65)"}
SALIDA = "por video: {objeto, tramos: [{inicio, fin, imagen (cuadro con la caja)}], clip (video con esos tramos)}; lista vacia si no aparece"
POR_ELEMENTO = False
MAX_MIN, JUNTA_S, MAX_TRAMOS = 60, 2, 20   # video de hasta 60 min; huecos de hasta 2 s se juntan
ES = {"person": "persona gente hombre mujer nino nina personas", "bicycle": "bicicleta bici", "car": "auto carro coche autos carros coches", "motorcycle": "moto motocicleta",
      "airplane": "avion avioneta", "bus": "autobus camion de pasajeros bus", "train": "tren", "truck": "camion camioneta trailer", "boat": "barco lancha bote",
      "traffic light": "semaforo", "fire hydrant": "hidrante", "stop sign": "senal de alto alto", "parking meter": "parquimetro", "bench": "banca banco",
      "bird": "pajaro ave pajaros aves", "cat": "gato gatos", "dog": "perro perros", "horse": "caballo", "sheep": "oveja", "cow": "vaca", "elephant": "elefante",
      "bear": "oso", "zebra": "cebra", "giraffe": "jirafa", "backpack": "mochila", "umbrella": "paraguas sombrilla", "handbag": "bolsa bolso", "tie": "corbata",
      "suitcase": "maleta", "frisbee": "frisbee disco", "skis": "esquis", "snowboard": "snowboard", "sports ball": "pelota balon", "kite": "papalote cometa",
      "baseball bat": "bate", "baseball glove": "guante de beisbol", "skateboard": "patineta", "surfboard": "tabla de surf", "tennis racket": "raqueta",
      "bottle": "botella", "wine glass": "copa", "cup": "taza vaso", "fork": "tenedor", "knife": "cuchillo", "spoon": "cuchara", "bowl": "plato hondo tazon",
      "banana": "platano banana", "apple": "manzana", "sandwich": "sandwich torta", "orange": "naranja", "broccoli": "brocoli", "carrot": "zanahoria",
      "hot dog": "hot dog", "pizza": "pizza", "donut": "dona", "cake": "pastel", "chair": "silla sillas", "couch": "sillon sofa", "potted plant": "planta maceta",
      "bed": "cama", "dining table": "mesa comedor", "toilet": "inodoro excusado", "tv": "television tele pantalla", "laptop": "laptop computadora portatil portatil",
      "mouse": "mouse raton", "remote": "control remoto", "keyboard": "teclado", "cell phone": "celular telefono movil", "microwave": "microondas", "oven": "horno",
      "toaster": "tostador", "sink": "lavabo fregadero", "refrigerator": "refrigerador nevera refri", "book": "libro libros", "clock": "reloj", "vase": "florero jarron",
      "scissors": "tijeras", "teddy bear": "oso de peluche peluche", "hair drier": "secadora de pelo", "toothbrush": "cepillo de dientes"}
def _norm(t): return " ".join(re.sub(r"[^a-z ]", " ", "".join(c for c in unicodedata.normalize("NFD", str(t).lower()) if unicodedata.category(c) != "Mn")).split())
def clase(objeto):
    o = _norm(objeto); cands = []
    for en, es in ES.items():
        for n in {en, *es.split(), *re.findall(r"\b\w+ de \w+\b", es)}:
            if re.search(rf"\b{re.escape(_norm(n))}\b", o): cands.append((len(n), en))
    if not cands: raise ValueError(f"busca_objeto: el detector no conoce '{objeto}'; conoce 80 cosas comunes: personas, vehiculos, animales domesticos, muebles, aparatos, comida...")
    return max(cands)[1]
def nombre(en): return ES[en].split()[0] if en in ES else en

def cuadros_por_segundo(ruta, lado=640):   # (cuadros [N, H, W, 3] uint8, segundos de cada cuadro)
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration", "-of", "default=nw=1", ruta], capture_output=True, text=True, timeout=30).stdout
    w, h, d = (float(re.search(rf"{k}=([\d.]+)", p)[1]) for k in ("width", "height", "duration"))
    if d > MAX_MIN * 60: raise ValueError(f"busca_objeto: video de {d / 60:.0f} min; maximo {MAX_MIN} min")
    s = lado / max(w, h); W, H = int(w * s) // 2 * 2, int(h * s) // 2 * 2
    r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", ruta, "-t", str(MAX_MIN * 60), "-vf", f"fps=1,scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True, timeout=180)
    f = np.frombuffer(r.stdout, np.uint8).reshape(-1, H, W, 3)
    return f, [float(i) for i in range(len(f))], d   # fps=1 toma el cuadro mas cercano a cada segundo exacto (0, 1, 2...)

def tramos(seg, junta=JUNTA_S):
    out = []
    for t in sorted(seg):
        if out and t - out[-1][1] <= junta: out[-1][1] = t
        else: out.append([t, t])
    return [(a, b) for a, b in out]

def usa(rutas, objeto, confianza=0.65, jaula=None):   # precision ~0.9
    import objetos, recorta, programas.archivos as A
    en = clase(objeto); rutas = [rutas] if isinstance(rutas, str) else list(rutas); out = []
    for r in rutas:
        F, T, dur = cuadros_por_segundo(r)
        dets = objetos.usa(list(F), confianza=float(confianza))
        en_s = {i: [x for x in d if x[0] == en] for i, d in enumerate(dets)}
        seg = [T[i] for i, x in en_s.items() if x]
        if not seg: out.append([]); continue
        tr = []
        for a, b in tramos(seg)[:MAX_TRAMOS]:
            i = max((i for i in en_s if a <= T[i] <= b), key=lambda i: max(c for _, c, _ in en_s[i]))   # el cuadro del tramo donde se ve mas claro
            img = objetos.dibuja(F[i], en_s[i])
            tr.append({"inicio": round(max(0, a), 1), "fin": round(min(dur, b + 1), 1), "imagen": img})   # desde el primer segundo en que se ve (con margen el clip del gato empezaba con el auto)
        base = os.path.splitext(r)[0]; partes = []
        for k, t in enumerate(tr):
            p = A._libre(f"{base}.{en.replace(' ', '_')}_{k}.mp4"); recorta.corta(r, t["inicio"], t["fin"], p); partes.append(p)
        clip = A._libre(f"{base}.{nombre(en)}.mp4")
        if len(partes) == 1: os.replace(partes[0], clip)
        else:
            lista = clip + ".txt"; open(lista, "w").write("".join(f"file '{p}'\n" for p in partes))
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", clip], check=True)
            for p in partes + [lista]: os.remove(p)
        out.append({"objeto": f"{nombre(en)} ({en})", "tramos": tr, "clip": clip})
    return out

if __name__ == "__main__":
    import tempfile; import objetos
    assert clase("busca el perro") == "dog" and clase("los autos") == "car" and clase("un oso de peluche") == "teddy bear" and clase("cell phone") == "cell phone"
    try: clase("una piramide"); raise AssertionError
    except ValueError: pass
    assert tramos([0, 1, 2, 7, 8]) == [(0, 2), (7, 8)]
    with tempfile.TemporaryDirectory() as d:   # video de colores y un detector de mentira: los tramos, los cortes y el clip
        v = f"{d}/v.mp4"; subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "lavfi", "-i", "color=red:s=320x240:d=4", "-f", "lavfi", "-i", "color=blue:s=320x240:d=4", "-f", "lavfi", "-i", "color=red:s=320x240:d=4",
                                          "-filter_complex", "[0][1][2]concat=n=3:v=1:a=0,format=yuv420p", "-r", "25", v], check=True)
        real, objetos.usa = objetos.usa, lambda F, confianza: [[("person", .9, [10, 10, 50, 50])] if f[..., 0].mean() > 150 else [] for f in F]
        R = usa(v, "personas")[0]; assert [(x["inicio"], x["fin"]) for x in R["tramos"]] == [(0, 4), (8, 12)] and os.path.getsize(R["clip"]) > 1000, R["tramos"]; assert usa(v, "gato") == [[]]; objetos.usa = real
    print("ok busca_objeto")
