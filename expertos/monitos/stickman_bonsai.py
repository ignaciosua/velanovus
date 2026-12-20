import json, re
import stickman_guion as G

EJEMPLOS = {"es": [{"idioma": "es", "personajes": [{"nombre": "Leo", "vestuario": "leo"}], "escenas": [{"fondo": "ciudad", "narracion": "Leo se toma un café.", "personajes": [{"nombre": "Leo", "donde": "izquierda"}], "objetos": [{"nombre": "mesa", "donde": "centro"}, {"nombre": "cafe", "sobre": "mesa"}, {"nombre": "silla", "donde": "mesa"}], "acciones": [{"quien": "Leo", "hace": "sienta", "a": "silla"}, {"quien": "Leo", "hace": "toma", "objeto": "cafe"}, {"quien": "Leo", "hace": "bebe"}]}]},
                   {"idioma": "es", "personajes": [{"nombre": "Ana", "vestuario": "ana"}, {"nombre": "Leo", "vestuario": "leo"}], "escenas": [{"fondo": "aeropuerto", "avion": True, "narracion": "Leo toma un avión.", "personajes": [{"nombre": "Leo", "donde": "izquierda"}, {"nombre": "Ana", "donde": "centro-izquierda"}], "acciones": [{"quien": "Leo", "hace": "aborda", "dice": "¡Adiós, Ana!"}, {"quien": "Ana", "hace": "saluda"}, {"quien": "Leo", "hace": "despega"}]}, {"fondo": "cielo", "transicion": "fundido", "narracion": "Ya va volando.", "personajes": [{"nombre": "Leo"}], "acciones": [{"quien": "Leo", "hace": "duerme"}]}]}],
            "en": [{"idioma": "en", "personajes": [{"nombre": "Leo", "vestuario": "leo"}], "escenas": [{"fondo": "ciudad", "narracion": "Leo has a coffee.", "personajes": [{"nombre": "Leo", "donde": "left"}], "objetos": [{"nombre": "table", "donde": "center"}, {"nombre": "coffee", "sobre": "table"}, {"nombre": "chair", "donde": "table"}], "acciones": [{"quien": "Leo", "hace": "sit", "a": "chair"}, {"quien": "Leo", "hace": "take", "objeto": "coffee"}, {"quien": "Leo", "hace": "drink"}]}]},
                   {"idioma": "en", "personajes": [{"nombre": "Ana", "vestuario": "ana"}, {"nombre": "Leo", "vestuario": "leo"}], "escenas": [{"fondo": "aeropuerto", "avion": True, "narracion": "Leo takes a plane.", "personajes": [{"nombre": "Leo", "donde": "left"}, {"nombre": "Ana", "donde": "center-left"}], "acciones": [{"quien": "Leo", "hace": "board", "dice": "Bye, Ana!"}, {"quien": "Ana", "hace": "wave"}, {"quien": "Leo", "hace": "takeoff"}]}, {"fondo": "cielo", "transicion": "fundido", "narracion": "Now he is flying.", "personajes": [{"nombre": "Leo"}], "acciones": [{"quien": "Leo", "hace": "sleep"}]}]}]}
CAMPOS = {   # que campos usa cada familia de verbos (lo demas es opcional: dice, emocion, a_la_vez, duracion, veces)
    "a (persona, lugar, objeto o zona)": "camina corre persigue abraza choca da_mano de_la_mano sienta acuesta sube maneja senala mira nada",
    "objeto": "toma deja guarda bebe come abre cierra mete saca carga jala empuja prende apaga usa lee foto telefono trepa barre teclea cocina toca",
    "objeto + a (persona)": "da lanza", "ropa": "viste", "en (cama, toalla, silla)": "acuesta sienta",
}


def instrucciones(idioma="es"):
    vs = ", ".join(sorted(G.VERBOS)); tipos = ", ".join(sorted(t for t in G.TIPOS if t != "escalera"))
    lug = ", ".join(k for k in G.LUGARES if ("-" in k or k in ("izquierda", "centro", "derecha", "left", "center", "right")))
    zonas = ", ".join(sorted(set(G.ZONAS.values()))); ropa = ", ".join(sorted(set(G.ROPA_ALIAS)))
    ej = "\n\n".join(json.dumps(x, ensure_ascii=False) for x in EJEMPLOS[idioma])
    campos = "\n".join(f"- {k}: {v}" for k, v in CAMPOS.items())
    return f"""Escribes guiones JSON para videos de monitos animados. Solo describes QUE pasa; el programa calcula posiciones, poses y tiempos. Nunca escribas coordenadas ni numeros de posicion.

Formato: {{"idioma": "{idioma}", "gancho": "...", "idea": "...", "personajes": [{{"nombre": "Leo", "vestuario": "leo"}}], "escenas": [{{"fondo": ..., "personajes": [{{"nombre": "Leo", "donde": "izquierda"}}], "objetos": [{{"nombre": "vaso", "donde": "centro"}}], "acciones": [{{"quien": "Leo", "hace": "<verbo>", ...}}]}}]}}
- vestuario: leo, ana, abuelo, nina, deportista (nombres libres para los personajes).
- fondos: {", ".join(sorted(G.FONDOS))}. Casa de dos pisos: "casa": true (fondo ciudad, cruce o bosque; zonas {zonas}). Alberca y playa traen su agua. Avion: "avion": true en aeropuerto (o "aterriza"), y en cielo ya van sentados. Cohete: "cohete": true en plataforma. En espacio flotan y en luna caminan a saltos (el traje espacial se pone solo).
- donde (personajes y objetos): {lug}; una zona de la casa; el nombre de otro objeto (queda junto); "avion" para empezar sentado en el avion. Objetos tambien con "sobre": "<mesa>" o "dentro": "<caja o refri>".
- tipos de objeto (se deducen del nombre: vaso, jugo, pan, pelota, libro, caja, refri, tele, lampara, escoba, guitarra, silla, sofa, mesa, cama, auto, bici, toalla, sombrilla...): {tipos}.
- verbos: {vs}. Tambien sinonimos en ingles.
{campos}
- ropa: {ropa}.
- "dice": dialogo corto (lo habla con voz); ponle "emocion" (feliz, sorpresa, enojo, triste, piensa) y, si la historia lo dice, que haga algo mientras lo dice en la MISMA accion ({{"quien": "Ana", "hace": "senala", "objeto": "caja", "dice": "...", "emocion": "sorpresa"}}). Conserva TODOS los dialogos de la historia. "a_la_vez": true = al mismo tiempo que la accion anterior. "transicion": corte, fundido o viaje (por escena).
- Narrador: copia TODAS sus frases de la historia tal cual y no inventes otras (la descripcion de la escena NO es narracion). La primera de cada escena va en "narracion" de esa escena (suena al inicio); las demas van como accion {{"quien": "narrador", "dice": "..."}} en su lugar (puente o cierre). El narrador no hace acciones.
- "gancho": la pregunta o el problema del video en maximo 8 palabras (sale en pantalla al inicio). "idea": la idea clave en maximo 12 palabras (sale en pantalla al final).
- Con "casa": true, quien esta ADENTRO va con "donde" = su zona (sala, cocina, recamara, bano), y los objetos de adentro tambien; izquierda, centro y derecha son AFUERA, en la calle.
- sala, cocina y bano NO son fondos: son zonas de la casa ("fondo": "ciudad", "casa": true). Nadar y flotar solo en alberca o playa. "despega" solo con avion o cohete en la escena.
- Objetos NUEVOS: puedes usar cualquier objeto que no este en la lista (moneda, martillo, pizarron, maceta...). Declaralo con "como": el tipo de la lista que se usa igual (pelota, caja, libro, silla, mesa...), "tamano": chico (cabe en la mano), mediano o grande, y "dibujo": descripcion corta EN INGLES para el ilustrador. Ej.: {{"nombre": "moneda", "como": "pelota", "tamano": "chico", "dibujo": "a shiny gold coin"}}. El programa lo dibuja.
- Declara cada objeto antes de usarlo y usa exactamente sus nombres. Lo obvio se completa solo (caminar antes de tomar, levantarse, salir del agua, entrar por la puerta).
- 1 a 3 escenas y 4 a 12 acciones por escena (contando los dialogos); no repitas despedidas ni frases. Responde SOLO el JSON compacto (una accion por renglon, sin sangrias), sin explicaciones.

Ejemplos:
{ej}"""


def extrae(texto):
    """el primer objeto JSON del texto (con o sin ```json); si salio cortado (se acabaron los tokens) se cierra en el ultimo objeto
    completo; sin dialogos repetidos dentro de una escena (Bonsai se cicló en «Goodbye!» hasta 6000 tokens). None si no hay"""
    m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", texto, re.S)
    s = m.group(1) if m else texto[texto.find("{"):]
    g = None
    try: g = json.loads(s[:s.rfind("}") + 1])
    except (json.JSONDecodeError, ValueError): g = repara(s)
    if isinstance(g, dict):
        vistos = set()
        for e in g.get("escenas", []) if isinstance(g.get("escenas"), list) else []:
            acc = []
            for x in e.get("acciones", []) if isinstance(e, dict) else []:
                k = (x.get("quien"), (x.get("dice") or "").strip().lower()) if isinstance(x, dict) and x.get("dice") else None
                if k and k in vistos: continue
                vistos.add(k); acc.append(x)
            dices = [i for i, x in enumerate(acc) if isinstance(x, dict) and x.get("dice") and not G.es_narrador(x.get("quien"))]   # el narrador no cuenta
            if len(dices) > MAX_DICE:
                fuera = set(dices[MAX_DICE - 1:-1]); acc = [x for i, x in enumerate(acc) if i not in fuera]
            if isinstance(e, dict) and "acciones" in e: e["acciones"] = acc
    return g if isinstance(g, dict) else None


MAX_DICE = 8   # dialogos por escena (las instrucciones piden 3 a 6)


def repara(s):
    """JSON cortado: prueba cerrar en cada «}» desde el final (hasta 400) con los corchetes que quedaron abiertos"""
    pila, cierres, en_txt, esc = [], [], False, False
    for i, c in enumerate(s):
        if en_txt:
            if esc: esc = False
            elif c == "\\": esc = True
            elif c == '"': en_txt = False
            continue
        if c == '"': en_txt = True
        elif c in "{[": pila.append(c)
        elif c in "}]":
            if pila: pila.pop()
            if c == "}": cierres.append((i, "".join("}" if x == "{" else "]" for x in reversed(pila))))
    for i, falta in reversed(cierres[-400:]):
        try: return json.loads(s[:i + 1] + falta)
        except (json.JSONDecodeError, ValueError): pass
    return None


def invariantes(ej, dt=.05):   # .1 se brincaba el pie hundido del clavado
    """fallas de los invariantes de un guion ya ejecutado (lista vacia = bien): ningun estado truena (pies y manos al alcance),
    los pies no atraviesan su piso (en el agua el piso es el fondo; no aplica a quien flota, va en nave o dentro de un auto),
    quien esta arriba sigue dentro de la casa y la escena ordena sus capas"""
    import stickman_agua as A, stickman_escena as S
    from stickman_acciones import dentro, SUELO
    out = []
    for ie, e in enumerate(ej.escenas):
        ms = e["monitos"]; T = max(m.t for m in ms) + .5; aguas = [x for x in e["estructuras"] if x["tipo"] in ("alberca", "mar")]
        casa = next((x for x in e["estructuras"] if x["tipo"] == "casa"), None)
        try:
            esc = S.Escena(e["fondo"], [(m, 1000., None) for m in ms], e["lugares"], e["zs"], estructuras=e["estructuras"])
            for k in range(int(T / dt)):
                t = k * dt; den = dentro(ms, t)
                for j, m in enumerate(ms):
                    if j in den: continue   # dentro de un auto: solo se ve por la ventana
                    s = m.estado(t); ahora = max((n for n in m.niveles if n[0] <= t), key=lambda n: n[0])[1]
                    sig = [n[1] for n in sorted(m.niveles) if t < n[0] <= t + 8]   # bajando una escalera el nivel cambia al final
                    piso = SUELO - min([ahora] + sig[:1])
                    if casa and ahora >= 300 and not casa["x0"] < s["hip"][0] < casa["x0"] + casa["ancho"]:
                        out.append(f"escena {ie + 1}: {m.nombre} arriba pero fuera de la casa en {t:.1f} s"); return out
                    if m.ingravido or any(a <= t and (b is None or t < b) for a, b, _ in m.sigue): continue
                    for f in (s["foot"], s["farfoot"]):   # 12: la interpolacion por angulos hunde el pie unos px
                        fondo = max([piso] + [A.fondo_y(a, f[0]) for a in aguas if A.fondo_y(a, f[0]) > SUELO])
                        if f[1] > fondo + 12: out.append(f"escena {ie + 1}: pie de {m.nombre} bajo el piso en {t:.1f} s"); return out
                if k % 10 == 0: esc.orden(t)
        except ValueError as ex: out.append(f"escena {ie + 1}: {ex}")
    return out


def revisa(g):
    """problemas del guion: JSON invalido, validador, o invariantes (lista vacia = listo para video)"""
    if g is None: return ["la respuesta no es un JSON valido: responde solo el objeto JSON completo"]
    try:
        ej = G.Ejecucion(g).corre()
        if ej.problemas: return ej.problemas
        return invariantes(ej)
    except Exception as ex: return [f"el guion no se pudo ejecutar ({type(ex).__name__}: {ex}); revisa el formato"]


def escribe(pedido, idioma="es", rondas=2, llama=None, prepara=None):
    """(guion, [problemas por ronda]) : pide el guion y lo corrige con los mensajes del validador. prepara(g): antes de revisar (crea los objetos nuevos)"""
    msgs = [{"role": "system", "content": instrucciones(idioma)}, {"role": "user", "content": pedido}]; hist = []; leido = None
    for r in range(rondas + 1):
        txt = llama(msgs); g = extrae(txt)
        if g is not None and prepara: prepara(g)
        p = revisa(g); hist.append(p)
        if not p: return g, hist
        if g is not None: leido = (g, p)
        msgs += [{"role": "assistant", "content": txt},
                 {"role": "user", "content": ("El validador encontro estos problemas:\n" if idioma == "es" else "The validator found these problems:\n")
                  + "\n".join(f"- {x}" for x in p[:8]) + ("\nCorrige y responde el JSON completo." if idioma == "es" else "\nFix them and answer the full JSON.")}]
    if g is None and leido: g = leido[0]; hist.append(leido[1])
    return g, hist
