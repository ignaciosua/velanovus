# Experto EXTERNO video_monitos: la historia y el guion los escribe el modelo de chat; las voces, Kokoro; los fondos y objetos, el motor de
# imágenes (solo la primera vez); la animación se dibuja aquí con Pillow (monitos/) y ffmpeg la junta con la música y los sonidos.
import json, os, re, sys, threading
_E = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [p for p in (_E, f"{_E}/externos", f"{_E}/monitos") if p not in sys.path]
DESCRIPCION = ("Video de monitos: crea un video MP4 animado con monitos (personajes de palitos) que actuan una historia, un cuento o la explicacion "
               "de un tema (economia, ciencia, valores, consejos, una noticia), con voz, dialogos, subtitulos, sonidos y musica, en espanol o ingles. "
               "Para 'haz un video de monitos', 'animacion con monitos que explique', 'caricatura animada', 'stick figure video'.")
ENTRADA = {"historia": "la historia o el tema del video, completo, como lo pidio el usuario (texto)", "idioma": "'es' o 'en' (opcional; por defecto el de la historia)",
           "formato": "'horizontal' (16:9) o 'vertical' (9:16, para short, reel, tiktok o celular) (opcional; si no, se deduce del pedido y es horizontal)",
           "musica": "'original' si pide una banda sonora o musica original/nueva para el video, 'sin' si la pide sin musica (opcional; por defecto musica de biblioteca)"}
SALIDA = "ruta del video MP4, una por historia"
EJEMPLOS = ["haz un video de monitos de dos amigos que van a la playa", "crea una animacion con monitos que explique por que hay que ahorrar",
            "video de monitos: Ana viaja a la Luna", "make a stick figure video about sharing toys"]
JAULA = True
POR_ELEMENTO = False
RONDAS = 2

SISTEMA = {"es": """Eres guionista de videos cortos animados de monitos (personajes de palitos). Conviertes un pedido en una historia que se pueda actuar y que no aburra.
Primero escribe una linea «Idea: ...» con la explicacion CORRECTA del tema en una o dos frases, como lo diria un buen maestro (si el pedido es una historia, la idea es su conflicto y como se resuelve).
Luego la historia, en 3 escenas, una linea por escena: «Escena 1 (lugar): ...».
- Respeta lo que pide el usuario: sus personajes, lugares y sucesos van tal cual si se pueden actuar. 1 a 4 personajes con nombre (Leo, Ana, el abuelo, una nina; los que pida el usuario), cada uno con su papel: uno no sabe y pregunta lo que preguntaria el publico; otro sabe o los dos lo descubren; con 3 o 4, uno se opone y es el climax.
- Cada escena en uno de estos lugares: {fondos}. Una casa (sala, cocina, recamara) va en ciudad con casa; di en que cuarto esta cada quien. Cambia de lugar o de cuarto entre escenas cuando la historia avanza (la calle, luego la cocina, luego el parque): tres escenas en el mismo sitio aburren. Si cambian de lugar, que la historia diga por que van ahi.
- Arco completo, aunque el pedido describa solo imagenes: escena 1 = GANCHO y PLANTEAMIENTO: un problema concreto y cotidiano que alguien quiere resolver, dicho por los personajes (la primera linea engancha: una queja, una pregunta o una sorpresa); escena 2 = DESARROLLO y CLIMAX: la explicacion o el intento con un ejemplo concreto usando un objeto que tienen en la mano, hasta el momento de mas tension (la duda mas fuerte, el intento que falla o la objecion del que no esta de acuerdo); escena 3 = DESENLACE: el problema de la escena 1 se resuelve GRACIAS a la idea, y la ultima linea es un remate que regresa a la primera.
- Dialogos: 3 a 6 por escena, de ida y vuelta, maximo 12 palabras, entre comillas, con quien habla y su emocion (sorprendido, enojado, feliz, triste, pensativo). Cada respuesta contesta EXACTAMENTE lo que se acaba de decir. Cada linea dice algo nuevo: nunca repitas una linea ni una idea, ni la misma frase en dos personajes. Nada de lemas ni de clase: gente hablando, con humor si cabe.
- 2 a 5 acciones visibles que tengan sentido en ese lugar (tomar, dar, cargar, sentarse, abrir, senalar, abrazar, celebrar...), hechas MIENTRAS hablan: quien explica senala o muestra el objeto; quien escucha asiente, niega o se sorprende. Las acciones ILUSTRAN la idea, no rellenan: trabajo y produccion = cargar o empacar cajas, barrer, teclear; pagar o ahorrar = dar una moneda o billete, guardarlo en una caja; salud = lavarse, comer, correr; compartir = dar, abrazar; un problema = triste, se sienta, piensa; la solucion = celebra. Los personajes empiezan cerca: caminar solo si la historia lo necesita.
- Narrador (obligatorio, lleva el hilo para que el publico entienda): abre la escena 1 con la pregunta o el problema que el video va a responder, en una frase que enganche; entre escenas, un puente corto (que acabamos de ver y que sigue); y al final cierra con la idea clave en una frase clara que entienda cualquiera. Maximo 20 palabras por frase y 3 a 5 frases en todo el video. Puede nombrar a los personajes para plantear («Leo cree que sin gobierno todo seria un caos»), pero nunca cuenta lo que ya se ve («Leo toma la cubeta»). Escribe sus frases como «Narrador: "..."» en su lugar de la escena.
- Elige el lugar por el tema: escuela o tarea = salon; trabajo o empresa = oficina; compras, precios o dinero = mercado; salud = consultorio; plantas, semillas, huerto o jardineria = jardin; noticias, debate o entrevista = estudio (es un set de television: solo para eso); casa, familia o comida = ciudad con casa. Playa y alberca solo si el tema es de vacaciones o agua. No repitas el mismo lugar en dos escenas seguidas (en la casa, cambia de cuarto).
- Si hay varias formas validas de hacerlo (maceta o jardin, a mano o con maquina), no descartes ninguna como mala: di cuando conviene cada una, con su ventaja y su desventaja.
- Nada que no se pueda dibujar: graficas, flechas, letreros, animales, multitudes.
- Verbos que el programa sabe actuar (referencia): {verbos}. Objetos: cualquiera que se pueda tomar, cargar o poner en el piso o en una mesa (lo que no exista se dibuja solo); ya hay: {tipos}.
- Responde solo la linea Idea y las escenas.""",
           "en": """You are a writer of short animated stick figure videos. You turn a request into a story that can be acted out and never bores.
First write one line "Idea: ..." with the CORRECT explanation of the topic in one or two sentences, as a good teacher would say it (if the request is a story, the idea is its conflict and how it is resolved).
Then the story, in 3 scenes, one line per scene: "Scene 1 (place): ...".
- Respect what the user asks: their characters, places and events stay as they are if they can be acted out. 1 to 4 named characters (Leo, Ana, grandpa, a girl; the ones the user asks for), each with a role: one doesn't know and asks what the audience would ask; another knows, or both find out; with 3 or 4, one disagrees and that is the climax.
- Each scene in one of these places: {fondos}. A house (living room, kitchen, bedroom) goes in ciudad with a house; say which room each person is in. Change place or room between scenes as the story moves on (the street, then the kitchen, then the park): three scenes in the same spot bore. If they change place, the story says why they go there.
- Full arc, even if the request only describes images: scene 1 = HOOK and SETUP: a concrete everyday problem someone wants to solve, said by the characters (the first line hooks: a complaint, a question or a surprise); scene 2 = DEVELOPMENT and CLIMAX: the explanation or the attempt with a concrete example using an object they hold, up to the moment of most tension (the strongest doubt, the attempt that fails or the objection of the one who disagrees); scene 3 = RESOLUTION: the problem from scene 1 is solved THANKS to the idea, and the last line is a punchline that calls back to the first one.
- Dialog: 3 to 6 lines per scene, back and forth, max 12 words, in quotes, with who speaks and their emotion (surprised, angry, happy, sad, thoughtful). Each answer replies EXACTLY to what was just said. Every line says something new: never repeat a line or an idea, nor the same sentence from two characters. No slogans, no lecture: people talking, with humor when it fits.
- 2 to 5 visible actions that make sense in that place (take, give, carry, sit, open, point, hug, celebrate...), done WHILE they talk: whoever explains points at or shows the object; whoever listens nods, shakes the head or is surprised. Actions ILLUSTRATE the idea, they don't fill time: work and production = carry or pack boxes, sweep, type; paying or saving = give a coin or bill, store it in a box; health = wash, eat, run; sharing = give, hug; a problem = sad, sits down, thinks; the solution = celebrate. Characters start close together: walk only if the story needs it.
- Narrator (required, it carries the thread so the audience understands): it opens scene 1 with the question or problem the video will answer, in one hooking sentence; between scenes, a short bridge (what we just saw and what comes next); and at the end it closes with the key idea in one clear sentence anyone understands. At most 20 words per sentence and 3 to 5 sentences in the whole video. It may name the characters to set things up ("Leo thinks that without a government everything would be chaos"), but it never tells what is already seen ("Leo takes the bucket"). Write its lines as 'Narrator: "..."' in their place in the scene.
- Pick the place by the topic: school or homework = salon; work or business = oficina; shopping, prices or money = mercado; health = consultorio; plants, seeds, gardening = jardin; news, debate or interview = estudio (a TV set: only for that); home, family or food = ciudad with a house. Beach and pool only if the topic is about holidays or water. Never the same place in two scenes in a row (in the house, change room).
- If there are several valid ways to do it (pot or garden, by hand or with a machine), don't dismiss any as wrong: say when each one is best, with its advantage and its drawback.
- Nothing that can't be drawn: charts, arrows, signs, animals, crowds.
- Verbs the program can act out (reference): {verbos}. Objects: anything that can be held, carried or put on the floor or a table (missing ones are drawn automatically); already available: {tipos}.
- Answer only the Idea line and the scenes."""}

DOCTOR = {"es": """Eres editor de guiones. Revisa esta historia de monitos para el pedido y reescribela corrigiendo: respuestas que no contestan lo anterior, explicaciones falsas o vagas, una opcion valida descartada como mala (si hay varias formas, di cuando conviene cada una), lineas o ideas repetidas, final que no resuelve el problema del inicio, narrador que describe lo que se ve, frases de lema o de clase, narrador que falta o que no plantea, no enlaza o no cierra con la idea clave, escena con menos de 3 dialogos, historia sin climax (la duda mas fuerte o el intento que falla antes del desenlace). Conserva el formato (linea Idea y una linea por escena con lugar, dialogos entre comillas con emocion y acciones), todas las escenas, los dialogos (puedes mejorarlos o agregar, nunca quitar), los personajes y los lugares. Si el pedido es un caso real o una noticia, no agregues hechos, fechas, lugares ni final que el pedido no trae (y quita los que ya se inventaron). Responde solo la historia corregida.

PEDIDO: {pedido}

HISTORIA:
{historia}""",
          "en": """You are a script editor. Review this stick figure story for the request and rewrite it fixing: answers that don't reply to the previous line, false or vague explanations, a valid option dismissed as wrong (if there are several ways, say when each one is best), repeated lines or ideas, an ending that doesn't solve the opening problem, a narrator that describes what is seen, slogan or lecture lines, a narrator that is missing or doesn't set up, bridge or close with the key idea. A scene with fewer than 3 dialog lines and a story without a climax (the strongest doubt or the failed attempt before the resolution) are also errors. Keep the format (Idea line and one line per scene with place, quoted dialog with emotion and actions), every scene, the dialog (improve or add lines, never remove them), the characters and the places. If the request is a real case or news, do not add facts, dates, places or an ending the request does not give (and remove any already invented). Answer only the corrected story.

REQUEST: {pedido}

STORY:
{historia}"""}


def _bonsai(mensajes, max_tokens=6000, repite=1.):
    import llm
    q = {"messages": mensajes, "temperature": 0, "max_tokens": max_tokens, "chat_template_kwargs": {"enable_thinking": False}, **({"repeat_penalty": repite} if repite != 1 else {})}
    return llm._abre("/v1/chat/completions", q, 1800)["choices"][0]["message"]["content"]


def _expertos():   # en el trabajador, por la cola de la GPU; fuera de él, directo
    import orquesta
    return orquesta.llama if LLAMA is None or getattr(orquesta, "HILO_GPU", None) == threading.get_ident() else LLAMA


def sistema(idioma):
    import stickman_guion as G
    return SISTEMA[idioma].format(fondos=", ".join(sorted(G.FONDOS)), verbos=", ".join(sorted(G.VERBOS)), tipos=", ".join(sorted(t for t in G.TIPOS if t != "escalera")))


REPITE = lambda llama: {"repite": 1.1} if llama is _bonsai else {}   # los Bonsai falsos de las pruebas no lo reciben


def concreta(historia, idioma, llama=_bonsai):
    """el pedido como historia actuable (lo abstracto se vuelve situacion cotidiana con dialogos)"""
    extra = receta(historia, idioma)
    return renglones(llama([{"role": "system", "content": sistema(idioma)}, {"role": "user", "content": PIDE[idioma].format(historia) + extra}], 1400, **REPITE(llama)))


F = lambda r: re.compile(r"\b(" + r + r")\b")
FORMATOS = {
    "documental": dict(dialogos=2, cierre="la ultima escena cierra con la consecuencia o el legado, dicho con claridad", nombra=F(r"documental\w*|documentary|biografia|biography|docuserie"), tema=F(r"como se invento|origen de|history of|historia de (la|el|los|las) (?!vez)\w+"), tono="reflexivo",
        es="FORMATO DOCUMENTAL: el Narrador lleva el hilo: 2 frases por escena (15 a 20 palabras) con datos concretos (fechas, lugares, nombres, cifras), y los personajes ilustran con pocos dialogos (2 a 3 por escena). Escena 1 = el contexto: donde y cuando; escena 2 = lo que paso o como funciona, con un objeto; escena 3 = la consecuencia o lo que cambio.",
        en="DOCUMENTARY FORMAT: the Narrator carries the thread: 2 sentences per scene (15 to 20 words) with concrete facts (dates, places, names, numbers), and the characters illustrate with few lines (2 to 3 per scene). Scene 1 = context: where and when; scene 2 = what happened or how it works, with an object; scene 3 = the consequence or what changed.",
        json='En cada escena agrega "rotulo": el lugar y la fecha o el dato clave de esa escena (maximo 6 palabras, solo hechos del pedido o de la historia).',
        juez="se siente documental: el narrador explica con datos, los personajes ilustran y cada escena tiene su lugar o dato"),
    "noticiero": dict(sencillo=True, cierre="la conductora cierra con lo que se sabe, lo que falta o que puede hacer el publico", nombra=F(r"noticias?|noticiero|informativ\w*|reportaje|reporter[oa]s?|news|newscast|reporters?"), tema=F(r"ultima hora|en vivo|que paso con|desaparec\w*|breaking"), tono="misterio",
        es="FORMATO NOTICIERO (es una noticia o un tema informativo): escena 1 en estudio: la conductora da la noticia con lo mas importante y le pregunta a un analista o le pasa al reportero; "
           "escena 2 en el lugar de los hechos (calle, mercado, oficina, salon...): el reportero con microfono entrevista a un testigo, vecino o experto; "
           "escena 3 en estudio: la conductora cierra con lo que se sabe, lo que falta saber o que puede hacer el publico. Di su papel junto al nombre (la conductora Ana, el reportero Leo).",
        en="NEWSCAST FORMAT (it is news or an informative topic): scene 1 in estudio: the anchor gives the key facts and asks an analyst or hands over to the reporter; "
           "scene 2 at the place of the events (street, market, office, classroom...): the reporter with a microphone interviews a witness, neighbor or expert; "
           "scene 3 in estudio: the anchor closes with what is known, what is still unknown or what the audience can do. Give their role next to the name (anchor Ana, reporter Leo).",
        json="", juez="se siente noticiero: estudio con conductora, reportero en el lugar de los hechos y regreso al estudio"),
    "pasos": dict(cierre="el ultimo paso muestra el resultado y cierra con la idea", nombra=F(r"paso a paso|(cada uno de )?los pasos|(\d+|tres|cinco) pasos|step by step|(each of )?the steps|(\d+|three|five) steps|tutorial"), tema=None, tono="alegre",
        es="FORMATO PASO A PASO: cada escena es UN paso, en el orden en que se hace (paso 1, 2, 3): el narrador lo anuncia («Paso uno: ...») y, si el pedido pregunta por el tiempo, dice cuanto tarda o cuanto hay que esperar; los personajes hacen el paso con el objeto de ese paso. Si un paso se puede hacer de varias formas validas (maceta o jardin), alguien pregunta por la otra y la respuesta da la ventaja y la desventaja de cada una, sin descartar ninguna. La escena 3 es el ultimo paso y muestra el resultado.",
        en="STEP BY STEP FORMAT: each scene is ONE step, in the order it is done (step 1, 2, 3): the narrator announces it (\"Step one: ...\") and, if the request asks about time, says how long it takes or how long to wait; the characters do the step with that step's object. If a step can be done in several valid ways (pot or garden), someone asks about the other one and the answer gives the advantage and the drawback of each, without dismissing any. Scene 3 is the last step and shows the result.",
        json='En cada escena agrega "rotulo": el paso de esa escena en maximo 5 palabras (con su tiempo si lo hay, por ejemplo «Riega: 7 dias»).', juez="se siente paso a paso: cada escena es un paso distinto, en orden, y se entiende que hacer"),
    "top": dict(sencillo=True, cierre="el ultimo punto es el mas fuerte y cierra con un remate", nombra=F(r"top ?\d+|top|lista de|listicle|(\d+|tres|cinco|three|five) (razones|consejos|tips|cosas|formas|maneras|pasos|errores|reasons|things|ways|steps|mistakes)"), tema=None, tono="alegre",
        es="FORMATO TOP 3: cada escena es UN punto de la lista, del menos al mas importante: el narrador lo anuncia («Numero uno: ...») y los personajes lo actuan con un ejemplo y un objeto. La escena 3 es el punto mas fuerte y cierra con el remate.",
        en="TOP 3 FORMAT: each scene is ONE point of the list, from least to most important: the narrator announces it (\"Number one: ...\") and the characters act it out with an example and an object. Scene 3 is the strongest point and ends with the punchline.",
        json='En cada escena agrega "rotulo": el punto de esa escena en maximo 5 palabras.', juez="se siente top o lista: cada escena es un punto distinto y numerado"),
    "mito": dict(nombra=F(r"mitos?|myths?|es cierto que|es verdad que|is it true|verdad o mentira|true or false"), tema=None, tono="comico",
        es="FORMATO MITO CONTRA REALIDAD: escena 1 = el MITO: alguien lo cree y lo defiende con conviccion; escena 2 = la REALIDAD: otro lo corrige con una prueba concreta usando un objeto; escena 3 = que hacer entonces, y el que creia el mito lo acepta con humor.",
        en="MYTH VS REALITY FORMAT: scene 1 = the MYTH: someone believes it and defends it with conviction; scene 2 = the REALITY: another corrects it with concrete proof using an object; scene 3 = what to do then, and the believer accepts it with humor.",
        json='En la escena 1 agrega "rotulo": el mito en maximo 6 palabras; en la escena 2, "rotulo": la realidad en maximo 6 palabras.', juez="se siente mito contra realidad: primero el mito, luego la realidad con una prueba"),
    "clase": dict(nombra=F(r"clase (de|sobre|con)|(una|la) clase(?! social)|leccion|lesson|como (una|un) clase|maestr[oa] (que )?explic\w*|profe\w* (que )?explic\w*|teacher explain\w*"), tema=None, tono="alegre",
        es="FORMATO CLASE: en salon (las 3 escenas pueden ser ahi o la ultima en otro lugar donde se aplica): escena 1 = el alumno pregunta lo que no entiende; escena 2 = la maestra explica paso a paso con un objeto y la palabra clave; escena 3 = el alumno lo aplica en un caso real y le sale bien.",
        en="CLASS FORMAT: in salon (all 3 scenes may be there, or the last in another place where it is applied): scene 1 = the student asks what they don't get; scene 2 = the teacher explains step by step with an object and the key word; scene 3 = the student applies it to a real case and gets it right.",
        json='En la escena 2 agrega "pizarron": la palabra o formula clave que escribe la maestra (maximo 3 palabras).', juez="se siente clase: el alumno pregunta, la maestra explica con la palabra clave y el alumno lo aplica"),
    "debate": dict(narrador=False, cierre="cada uno cierra y el moderador resume las dos posturas sin elegir ganador", nombra=F(r"debate|debatan|entrevista|interview|dos posturas|a favor y en contra|pros y contras|pros and cons|both sides"), tema=None, tono="reflexivo",
        es="FORMATO DEBATE: en estudio un moderador presenta el tema y dos invitados con posturas opuestas (escribe su postura junto al nombre: «Ana (a favor)», «Leo (en contra)»). Escena 1 = cada uno dice su postura; escena 2 = cada uno da su mejor argumento con un ejemplo, con EL MISMO PESO, presentados como hechos desde su perspectiva; escena 3 = cada uno cierra y el moderador resume las dos sin elegir ganador. Sin Narrador: el moderador presenta, enlaza y cierra.",
        en="DEBATE FORMAT: in estudio a moderator introduces the topic and two guests with opposite positions (write the position next to the name: \"Ana (for)\", \"Leo (against)\"). Scene 1 = each states their position; scene 2 = each gives their best argument with an example, with EQUAL WEIGHT, presented as facts from their perspective; scene 3 = each closes and the moderator sums up both without picking a winner. No Narrator: the moderator introduces, bridges and closes.",
        json='Agrega a cada invitado "postura" (a favor / en contra, o en 2 palabras) en su ficha de personaje.', juez="se siente debate: dos posturas con el mismo peso y un moderador que no elige ganador"),
    "trailer": dict(activo=False, dialogos=2, cierre="cierra con un golpe final y una frase memorable, sin moraleja de clase", nombra=F(r"trailer|trailers|tipo pelicula|estilo pelicula|como (una )?pelicula|movie trailer|like a movie|epic"), tema=None, tono="epico",
        es="FORMATO TRAILER DE PELICULA: escena 1 = el mundo normal del heroe y la amenaza; escena 2 = el conflicto crece, frases cortas y dramaticas (maximo 8 palabras); escena 3 = el golpe final y una frase memorable. El Narrador habla como voz de trailer («En un mundo donde...», «Este verano...»).",
        en="MOVIE TRAILER FORMAT: scene 1 = the hero's normal world and the threat; scene 2 = the conflict grows, short dramatic lines (max 8 words); scene 3 = the final blow and a memorable line. The Narrator speaks like a trailer voice (\"In a world where...\", \"This summer...\").",
        json='En cada escena agrega "rotulo": una frase de trailer de maximo 5 palabras (por ejemplo «Este verano»).', juez="se siente trailer de pelicula: voz de trailer, tension creciente y frases cortas"),
    "pov": dict(activo=False, dialogos=2, cierre="cierra con el giro o la leccion de la situacion", nombra=F(r"pov|un dia en la vida|a day in the life|punto de vista de"), tema=None, tono="comico",
        es="FORMATO POV: el Narrador habla en segunda persona («Eres...», «Llegas...») y el protagonista vive la situacion: escena 1 = el momento cotidiano; escena 2 = lo que se complica; escena 3 = el giro o la leccion.",
        en="POV FORMAT: the Narrator speaks in second person (\"You are...\", \"You arrive...\") and the protagonist lives the situation: scene 1 = the everyday moment; scene 2 = what gets complicated; scene 3 = the twist or the lesson.",
        json='En la escena 1 agrega "rotulo": «POV: ...» en maximo 7 palabras.', juez="se siente POV: narrado en segunda persona desde el protagonista"),
    "fabula": dict(activo=False, nombra=F(r"fabula|fable|habia una vez|once upon a time|moraleja|moral of the story|cuento con moraleja"), tema=None, tono="reflexivo",
        es="FORMATO FABULA: el Narrador cuenta como cuentacuentos y empieza con «Habia una vez...»; escena 1 = el personaje y su defecto o deseo; escena 2 = la prueba donde ese defecto le cuesta; escena 3 = aprende y el Narrador dice la moraleja.",
        en="FABLE FORMAT: the Narrator tells it like a storyteller and starts with \"Once upon a time...\"; scene 1 = the character and their flaw or wish; scene 2 = the test where that flaw costs them; scene 3 = they learn and the Narrator says the moral.",
        json="", juez="se siente fabula: cuentacuentos, la prueba y la moraleja al final"),
}
NOMBRA = ["documental", "trailer", "pov", "fabula", "debate", "mito", "pasos", "top", "clase", "noticiero"]   # el primero que se nombre (documental de una noticia = documental)


def elige_formato(texto):
    """el formato de historia del video: el que el pedido nombra; si no, el que sugiere el tema (un caso real -> noticiero); si no, historia"""
    import stickman_guion as G
    t = G.llano(texto or "")
    k = next((k for k in NOMBRA if FORMATOS[k]["nombra"].search(t)), None) or next((k for k in NOMBRA if FORMATOS[k]["tema"] and FORMATOS[k]["tema"].search(t)), None)
    return k if k and FORMATOS[k].get("activo", True) else "historia"   # apagado (no paso su validacion): sale como historia


def es_noticia(texto): return elige_formato(texto) == "noticiero"


MANDA = {"es": "EL FORMATO MANDA sobre el arco, el numero de dialogos y el papel del narrador de las reglas anteriores:", "en": "THE FORMAT OVERRIDES the arc, the number of lines and the narrator's role from the rules above:"}
def receta(pedido, idioma):
    """la receta del formato para el final del pedido (vacia en «historia»). Las reglas generales (3 a 6 dialogos, problema
    cotidiano) ganaban: el documental salia como charla con una frase de narrador (formato 0/5)"""
    f = FORMATOS.get(elige_formato(pedido)); return "" if not f else f"\n\n{f[idioma]}" if f.get("sencillo") else f"\n\n{MANDA[idioma]}\n{f[idioma]}"


TEMA = re.compile(r"\b(?:sobre|acerca de|de|explica|explicando|about|on)\s+(?!monitos\b|stick\b)((?:(?:el|la|los|las|como|un|una|the|how)\s+)*)([^\W\d][\w ]{2,40}?)(?=\s+(?:con|explicad\w*|para|en|usando|with|using|for)\b|[,.!?¿]|$)", re.I)
def tema_corto(pedido):
    """«una clase de fracciones explicada con monitos» -> «fracciones» (la palabra del pizarron); None si no se encuentra"""
    for m in TEMA.finditer(pedido or ""):
        t = m.group(2).strip()
        if t and not re.fullmatch(r"(monitos?|stick ?figures?|clase|video|lesson)", t, re.I): return " ".join(t.split()[:3])
    return None


def deduce_graficos(g, pedido):
    """lo que el formato pone en pantalla y Bonsai no escribio en el JSON (nunca escribe «pizarron»)"""
    es = g.get("escenas", [])
    if g.get("formato_historia") == "clase" and len(es) > 1 and not any(e.get("pizarron") for e in es) and (t := tema_corto(pedido)): es[1]["pizarron"] = t[:1].upper() + t[1:]


PIDE = {"es": "PEDIDO (el tema y lo que debe pasar; la duracion, el formato, los colores, el estilo y el texto en pantalla los decide el programa: ignoralos):\n{}\n\n"
              "Escribe la linea Idea y 3 escenas con las reglas: en CADA escena 3 a 6 dialogos de ida y vuelta entre comillas (gancho y planteamiento, desarrollo y climax, desenlace), "
              "frases del Narrador que abren, enlazan y cierran, y lugares de la lista, cambiando de lugar o de cuarto cuando avanza la historia. Cada linea sigue la logica de la anterior y la explicacion es correcta. Si el pedido es un caso real o una noticia (personas reales, hechos con fecha), cuenta solo los hechos que trae el pedido, sin inventar pistas, lugares, culpables ni final: si el caso sigue abierto, el desenlace dice que sigue sin resolverse y lo que se exige o se puede hacer.",
        "en": "REQUEST (the topic and what must happen; duration, format, colors, style and on-screen text are decided by the program: ignore them):\n{}\n\n"
              "Write the Idea line and 3 scenes following the rules: in EVERY scene 3 to 6 back-and-forth dialog lines in quotes (hook and setup, development and climax, resolution), "
              "Narrator lines that open, bridge and close, and places from the list, changing place or room as the story moves on. Each line follows the logic of the previous one and the explanation is correct. If the request is a real case or news (real people, dated events), tell only the facts in the request, never inventing clues, places, culprits or an ending: if the case is still open, the resolution says it is unresolved and what is being demanded or can be done."}


def transcripcion(g):
    """el guion como lo oye y ve el publico: narrador, lineas con su emocion y acciones entre corchetes"""
    out = [f"EN PANTALLA AL INICIO: {g['gancho']}"] if g.get("gancho") else []
    for k, e in enumerate(g.get("escenas", []), 1):
        out.append(f"ESCENA {k} ({e.get('fondo')})" + (f" NARRADOR: {e['narracion']}" if e.get("narracion") else ""))
        for a in e.get("acciones", []):
            q = a.get("quien", "?"); h = a.get("hace") or ""; emo = f" ({a['emocion']})" if a.get("emocion") else ""
            if h and h != "dice": out.append(f"  [{q} {h}{' ' + str(a.get('objeto') or a.get('a') or '') if (a.get('objeto') or a.get('a')) else ''}]")
            if a.get("dice"): out.append(f"  {q}{emo}: {a['dice']}")
    return "\n".join(out + ([f"EN PANTALLA AL FINAL: {g['idea']}"] if g.get("idea") else []))


CRITERIOS = ["responde", "correcto", "sin_repetir", "cierre", "narrador", "natural", "claro"]
JUEZ = """Eres editor de guiones de videos cortos animados. Califica este guion de monitos hecho para el pedido. Un punto (1) o cero (0) por criterio:
- responde: cada respuesta contesta de verdad la pregunta o frase anterior (sin saltos ni frases sueltas que no siguen la conversacion).
- correcto: lo que explica es cierto y se entiende; la idea del pedido queda clara al final; en un caso real o noticia no inventa hechos ni final que el pedido no trae; no descarta como mala una opcion que tambien es valida: si alguien propone otra forma que sirve (una maceta en vez del jardin), la respuesta dice cuando conviene cada una, no la rechaza.
- sin_repetir: ninguna linea o idea se repite casi igual, ni se contradice (el texto EN PANTALLA AL FINAL repite a proposito la ultima frase del narrador: eso no cuenta).
- cierre: la ultima escena resuelve el conflicto con un remate o moraleja que sale de la historia.
- narrador: hay narrador, plantea la pregunta o el problema, enlaza las escenas y cierra con la idea clave, sin contar lo que ya se ve.
- natural: suena a gente hablando, no a lema ni a clase.
- claro: alguien que no sabe nada del tema entiende la idea principal al terminar el video.
Responde solo JSON: {{"responde":0|1,"correcto":0|1,"sin_repetir":0|1,"cierre":0|1,"narrador":0|1,"natural":0|1,"claro":0|1,"peor":"la linea mas floja y por que (corto)"}}

PEDIDO: {pedido}

GUION:
{guion}"""


def lee_juicio(texto):
    """{criterio: 0|1, total: 0..7, peor}; lo que no venga cuenta 0"""
    m = re.search(r"\{.*\}", texto or "", re.S)
    try: j = json.loads(m.group(0)) if m else {}
    except ValueError: j = {}
    out = {c: 1 if str(j.get(c, 0)).strip() in ("1", "True", "true") else 0 for c in CRITERIOS}
    extra = {"formato": 1 if str(j.get("formato", 0)).strip() in ("1", "True", "true") else 0} if "formato" in j else {}   # aparte: no cuenta en el total de 7
    return {**out, "total": sum(out.values()), **extra, "peor": str(j.get("peor", ""))[:200]}


def juzga(pedido, g, llama=_bonsai):
    """coherencia del guion segun Bonsai (rubrica de 7 puntos): para medir, no se usa al hacer el video"""
    q = JUEZ.format(pedido=pedido, guion=transcripcion(g)); f = FORMATOS.get(g.get("formato_historia") or "")
    if f and f.get("cierre"): q = re.sub(r"- cierre: [^\n]*", lambda _: f"- cierre: {f['cierre']}.", q, count=1)
    if f: q = q.replace("- claro:", f"- formato: {f['juez']}.\n- claro:", 1).replace('"claro":0|1,', '"claro":0|1,"formato":0|1,', 1)
    j = lee_juicio(llama([{"role": "user", "content": q}], 300))
    if f: j.setdefault("formato", 0)
    else: j.pop("formato", None)
    return j


def doctor(pedido, historia, idioma, llama=_bonsai):
    """segunda pasada de editor sobre la historia (coherencia, repeticiones, final); si sale vacia o cortada se queda la original"""
    h = renglones(llama([{"role": "user", "content": DOCTOR[idioma].format(pedido=pedido, historia=historia)}], 1400, **REPITE(llama)))
    return h if len(h) > .5 * len(historia) and re.search(r"(Escena|Scene) 1", h) and conserva(historia, h) else historia


CORRIGE = {"es": "\n\nEL ERROR MAS GRAVE QUE ENCONTRO EL REVISOR (arreglalo primero, con una explicacion correcta y una transicion logica): {peor}",
           "en": "\n\nTHE WORST ERROR THE REVIEWER FOUND (fix it first, with a correct explanation and a logical transition): {peor}"}
REVISA = True
VERIFICA = True


def verifica(pedido, historia, idioma, llama=_bonsai):
    """el juez lee la historia; si la explicacion es incorrecta, no responde o no es natural, el editor la rehace con ese error senalado.
    Devuelve (historia, juicio de la original)"""
    j = lee_juicio(llama([{"role": "user", "content": JUEZ.format(pedido=pedido, guion=historia)}], 300))
    if not j or all(j.get(c, 1) for c in ("correcto", "responde", "natural")) or not j.get("peor"): return historia, j
    h = renglones(llama([{"role": "user", "content": DOCTOR[idioma].format(pedido=pedido, historia=historia) + CORRIGE[idioma].format(peor=j["peor"])}], 1400, **REPITE(llama)))
    return (h if len(h) > .5 * len(historia) and re.search(r"(Escena|Scene) 1", h) and conserva(historia, h) else historia), j


def conserva(antes, despues):
    """una reescritura no pierde escenas, dialogos ni acciones (el editor dejo 4,4,3 en 1,2,0 y el narrador borro las escenas;
    las historias se quedaron sin acciones)"""
    a, d = dialogos_por_escena(antes), dialogos_por_escena(despues)
    if len(d) < len(a) or (a and min(d or [0]) < min(min(a), 3)): return False
    return sum(acciones_por_escena(despues)) >= min(sum(acciones_por_escena(antes)), 2 * len(a))


def acciones_por_escena(historia):
    """renglones de accion por escena: lo que no es encabezado ni linea dicha («Leo (feliz) toma la moneda.»)"""
    esc = re.split(r"^\s*(?:Escena|Scene)\s*\d+[^:\n]*:?", renglones(historia), flags=re.M | re.I)[1:]
    return [sum(1 for l in e.splitlines() if l.strip() and not LINEA.match(l)) for e in esc]


PLANTEA = set("""cree creen piensa piensan quiere quieren sabe saben teme temen duda dudan imagina imaginan necesita necesitan descubre descubren
aprende aprenden no nunca todavia aun ya tiene tienen va van podria podrian sueña suena sueñan suenan espera esperan
thinks think believes believe wants want knows know fears fear doubts doubt learns learn needs need discovers discover doesn don has have will would""".split())


def describe_lo_que_se_ve(texto, nombres):
    """el narrador cuenta lo que ya se ve o se oye: un personaje (o «X y Y») seguido de cualquier verbo que no sea de planteamiento
    («Leo toma la cubeta», «Ana explica el acuerdo», «Leo y Ana estan en la cocina»). Plantear con el nombre («Leo cree que...») si vale"""
    import stickman_guion as G
    t = G.llano(texto or ""); alt = "|".join(re.escape(x) for x in nombres if x)
    if not alt: return False
    return any(m.group(6) not in PLANTEA for m in re.finditer(rf"\b({alt})(\s+(y|and)\s+({alt}))?\s+(se\s+|le\s+|lo\s+|la\s+)?(\w+)", t))


NARRA = {"es": """A esta historia de monitos le faltan frases del Narrador. Agregalas en su lugar como «Narrador: "..."»: una al inicio de la escena 1 con la pregunta o el problema que el video responde (que enganche), una al inicio de cada escena siguiente como puente (que acabamos de ver y que sigue) y una al final de la ultima escena con la idea clave, clara para cualquiera. Maximo 20 palabras cada una; nunca cuentan lo que ya se ve. No cambies nada mas. Responde solo la historia completa.

PEDIDO: {pedido}

HISTORIA:
{historia}""",
         "en": """This stick figure story is missing Narrator lines. Add them in place as 'Narrator: "..."': one at the start of scene 1 with the question or problem the video answers (hooking), one at the start of each following scene as a bridge (what we just saw and what comes next) and one at the end of the last scene with the key idea, clear to anyone. At most 20 words each; they never tell what is already seen. Change nothing else. Answer only the full story.

REQUEST: {pedido}

STORY:
{historia}"""}


DIALOGA = {"es": """A esta historia de monitos le faltan dialogos: {faltan}. Un video sin dialogos no se entiende. Reescribela con 3 a 6 dialogos de ida y vuelta en CADA escena, como «Leo (emocion): "..."» (maximo 12 palabras), donde los personajes dicen el problema (escena 1), discuten la explicacion hasta la duda mas fuerte (escena 2) y lo resuelven con la idea (escena 3). Las acciones se quedan pero van MIENTRAS hablan. Conserva la linea Idea, las frases del Narrador, los personajes y los lugares. Responde solo la historia completa.

PEDIDO: {pedido}

HISTORIA:
{historia}""",
           "en": """This stick figure story is missing dialog: {faltan}. A video without dialog can't be understood. Rewrite it with 3 to 6 back-and-forth lines in EVERY scene, as 'Leo (emotion): "..."' (max 12 words), where the characters state the problem (scene 1), argue the explanation up to the strongest doubt (scene 2) and solve it with the idea (scene 3). Keep the actions but WHILE they talk. Keep the Idea line, the Narrator lines, the characters and the places. Answer only the full story.

REQUEST: {pedido}

STORY:
{historia}"""}


def renglones(h):
    """cada linea dicha en su renglon (Bonsai a veces pone escena, narrador y dialogos en uno solo: el narrador no se contaba ni se ordenaba)"""
    h = re.sub(r"[ \t]+(?=[^\W\d_]+(?: \([^)\n]*\))?:\s*[\"“«])", "\n", (h or "").strip())
    return re.sub(r"(:\s*[\"“«][^\"”»\n]*[\"”»](?:[ \t]*\([^)\n]*\))?\.?)[ \t]+(?=\S)", "\\1\n", h)   # y lo que sigue a la cita (una accion) en otro


def dialogos_por_escena(historia):
    """lineas de personaje (no del narrador) en cada escena de la historia, aunque vengan en el mismo renglon que la escena"""
    import stickman_guion as G
    esc = re.split(r"^\s*(?:Escena|Scene)\s*\d+", historia or "", flags=re.M | re.I)[1:]
    return [sum(not G.es_narrador(q) for q in re.findall(r"([^\W\d_]+)[^:\"“«\n]{0,30}:\s*[\"“«]", e)) for e in esc]


def asegura_dialogos(pedido, historia, idioma, llama=_bonsai, minimo=3):
    """el chat reescribio el pedido como instrucciones de escena y Bonsai escribio pantomima (0-2 dialogos por escena,
    el video no se entendia). Si una escena trae menos de `minimo`, Bonsai la reescribe con dialogos; se queda la que tenga mas"""
    n = dialogos_por_escena(historia)
    if n and min(n) >= minimo: return historia
    faltan = ", ".join(f"escena {i + 1}: {k}" for i, k in enumerate(n) if k < minimo) if idioma == "es" else ", ".join(f"scene {i + 1}: {k}" for i, k in enumerate(n) if k < minimo)
    h = renglones(llama([{"role": "user", "content": DIALOGA[idioma].format(faltan=faltan or "-", pedido=pedido, historia=historia)}], 1400, **REPITE(llama)))
    m = dialogos_por_escena(h)
    return h if m and min(m) > min(n or [0]) and frases_narrador(h) >= frases_narrador(historia) else historia


def frases_narrador(historia):
    return len(re.findall(r"^\s*(Narrador|Narrator|Narradora)\s*(\([^)]*\))?\s*:", historia or "", re.M | re.I))


def asegura_narrador(pedido, historia, idioma, llama=_bonsai, minimo=3):
    """si la historia trae menos de `minimo` frases del narrador, Bonsai las agrega (apertura, puentes y cierre); si sale peor, la original"""
    if frases_narrador(historia) >= minimo: return historia
    h = renglones(llama([{"role": "user", "content": NARRA[idioma].format(pedido=pedido, historia=historia)}], 1100, **REPITE(llama)))
    return h if frases_narrador(h) > frases_narrador(historia) and len(h) > .8 * len(historia) and conserva(historia, h) else historia


LINEA = re.compile(r'^[ \t]*([^\s:(\"«]+)[^:\"«\n]*:[ \t]*["«“]?(.+?)["»”]?(?:[ \t]*\([^)\n]*\)\.?)?[ \t]*$', re.M)   # comillas opcionales (en ingles las omite)


def ordena_narrador(g, historia):
    """el narrador va donde lo puso la historia, no donde lo dejo el guion (el JSON movio la respuesta de Ana a la escena
    anterior y el puente quedo preguntando algo ya respondido; el cierre se perdia). Cada frase del narrador va justo antes de la
    siguiente linea de personaje de la historia que exista en el guion (como narracion si es la primera voz de su escena) y la
    de cierre al final. Devuelve cuantas puso; sin narrador en la historia no toca nada"""
    import difflib, stickman_guion as G
    hist = [(G.es_narrador(q), t.strip()) for q, t in LINEA.findall(historia or "")]
    if not any(n for n, _ in hist): return 0
    for e in g.get("escenas", []):
        e.pop("narracion", None); e["acciones"] = [a for a in e.get("acciones", []) if not G.es_narrador(a.get("quien"))]
    dice = [(i, j, G.llano(a.get("dice") or "")) for i, e in enumerate(g.get("escenas", [])) for j, a in enumerate(e["acciones"]) if a.get("dice")]
    def donde(k):   # la primera linea de personaje de la historia despues de k que esta en el guion
        for _, t in (x for x in hist[k + 1:] if not x[0]):
            m = max(dice, key=lambda d: difflib.SequenceMatcher(None, d[2], G.llano(t)).ratio(), default=None)
            if m and difflib.SequenceMatcher(None, m[2], G.llano(t)).ratio() > .6: return m
    pon = {}
    for k, (narr, t) in enumerate(hist):
        if narr:
            m = donde(k); last = len(g["escenas"]) - 1
            pon.setdefault((m[0], m[1]) if m else (last, None), []).append(t)
    for (i, j), ts in sorted(pon.items(), key=lambda x: (x[0][0], -1 if x[0][1] is None else -x[0][1] - 2)):   # de atras hacia adelante
        e = g["escenas"][i]; voz0 = next((jj for ii, jj, _ in dice if ii == i), None)
        if j is not None and j == voz0 and not e.get("narracion"): e["narracion"] = ts[0]; ts = ts[1:]
        k = len(e["acciones"]) if j is None else j
        e["acciones"][k:k] = [{"quien": "narrador", "dice": t} for t in ts]
    return sum(map(len, pon.values()))


PAPEL = [(r"abuel[oa]|grand(?:pa|ma|father|mother)", "abuelo"), (r"nin[oa]|niet[oa]|hij[oa]|granddaughter|grandson|girl|kid", "nina")]


def viste_por_papel(g, texto):
    """«el abuelo Tomas», «su nieta Sofi»: el vestuario (y con el, la voz) que dice el pedido, aunque Bonsai le haya puesto otro"""
    import stickman_guion as G
    t = G.llano(texto or ""); n = 0
    for p in g.get("personajes", []):
        nom = G.llano(p.get("nombre") or "")
        if not nom: continue
        for pat, vest in PAPEL:
            if re.search(rf"\b(?:{pat})\s+(?:\w+\s+)?{re.escape(nom)}\b", t) and p.get("vestuario") != vest: p["vestuario"] = vest; n += 1; break
    return n


def quita_sin_papel(g):
    """personajes que no dicen ni hacen nada en todo el video (Bonsai agrego «Abuelo» ademas del abuelo Tomas): solo estorban y se enciman"""
    import stickman_guion as G
    activos = {G.llano(a.get("quien") or "") for e in g.get("escenas", []) for a in e.get("acciones", [])} | {G.llano(a.get("a") or "") for e in g.get("escenas", []) for a in e.get("acciones", [])}
    fuera = [p["nombre"] for p in g.get("personajes", []) if p.get("nombre") and G.llano(p["nombre"]) not in activos]
    if len(fuera) == len(g.get("personajes", [])): return []
    g["personajes"] = [p for p in g.get("personajes", []) if p.get("nombre") not in fuera]
    for e in g.get("escenas", []): e["personajes"] = [p for p in e.get("personajes", []) if p.get("nombre") not in fuera]
    return fuera


def cierra_con_idea(g):
    """si lo ultimo que se oye no es el narrador, cierra diciendo la idea clave (la de la tarjeta final): el cierre quedaba al inicio
    de la ultima escena o se perdia. Devuelve si la agrego"""
    import stickman_guion as G
    voces = [a for a in (g.get("escenas") or [{}])[-1].get("acciones", []) if a.get("dice")]
    if not g.get("idea") or not g.get("escenas") or (voces and G.es_narrador(voces[-1].get("quien"))): return False
    g["escenas"][-1].setdefault("acciones", []).append({"quien": "narrador", "dice": g["idea"]}); return True


def limpia_narrador(g):
    """quita la narracion que cuenta lo que ya se ve (al inicio de escena o como accion del narrador); devuelve cuantas quito"""
    import stickman_guion as G
    nombres = [G.llano(p.get("nombre", "")) for p in g.get("personajes", []) if p.get("nombre")]; n = 0
    ult = next((a for e in reversed(g.get("escenas", [])) for a in reversed(e.get("acciones", [])) if G.es_narrador(a.get("quien"))), None)   # el cierre es la idea: se queda
    for e in g.get("escenas", []):
        if describe_lo_que_se_ve(e.get("narracion"), nombres): e.pop("narracion"); n += 1
        acc = e.get("acciones", []); quedan = [a for a in acc if a is ult or not (G.es_narrador(a.get("quien")) and describe_lo_que_se_ve(a.get("dice"), nombres))]
        n += len(acc) - len(quedan); e["acciones"] = quedan
    return n


def poda(g, problemas):
    """quita las acciones que el validador senala ('escena E, accion A: ...'); devuelve cuantas quito"""
    quita = {(int(e) - 1, int(a) - 1) for e, a in (re.match(r"escena (\d+), accion (\d+)", p).groups() for p in problemas if re.match(r"escena \d+, accion \d+", p))}
    for e, a in sorted(quita, reverse=True):
        if e < len(g.get("escenas", [])) and a < len(g["escenas"][e].get("acciones", [])): del g["escenas"][e]["acciones"][a]
    if quita: return len(quita)
    malas = sorted({int(e) - 1 for e in (re.match(r"escena (\d+):", p).group(1) for p in problemas if re.match(r"escena \d+:", p))}, reverse=True)
    malas = [e for e in malas if e < len(g.get("escenas", []))][:len(g.get("escenas", [])) - 1]   # problema de toda la escena: se quita (queda al menos una)
    for e in malas: del g["escenas"][e]
    return len(malas)


def guion(historia, idioma=None, llama=_bonsai, directo=False):
    """(guion valido, info) ; info: historia concreta, problemas por ronda y acciones podadas. directo=True salta el paso 1 (medicion)"""
    import llm, stickman_bonsai as SB
    idioma = idioma if idioma in ("es", "en") else (llm.idioma_texto(historia) or "es")
    hist, pasos = historia, {}
    if not directo:
        pf = historia + ("" if FORMATOS.get(elige_formato(historia), {}).get("sencillo") else receta(historia, idioma)); mn = FORMATOS.get(elige_formato(historia), {}).get("dialogos", 3)   # sencillo (noticiero, top): asi midieron mejor en f1; el editor y los demas pasos tambien ven el formato
        c = concreta(historia, idioma, llama); d = doctor(pf, c, idioma, llama); a = asegura_dialogos(pf, d, idioma, llama, minimo=mn)
        n = asegura_narrador(pf, a, idioma, llama) if FORMATOS.get(elige_formato(historia), {}).get("narrador", True) else a
        hist, j = verifica(pf, n, idioma, llama) if VERIFICA else (n, None)
        pasos = {"editor": d is not c, "dialogos": a is not d, "narrador": n is not a, "verifica": hist is not n, "juicio_previo": j, "acciones": acciones_por_escena(hist), "dialogos_escena": dialogos_por_escena(hist)}
    pre = "Haz un video de monitos con esta historia: " if idioma == "es" else "Make a stick figure video with this story: "
    import stickman_catalogo as CAT
    import stickman_base as E
    nuevos = []; img = E.LLAMA = _expertos()
    pista = FORMATOS.get(elige_formato(historia), {}).get("json")
    g, rondas = SB.escribe(pre + hist + (f"\n\n{pista}" if pista else ""), idioma, RONDAS, llama, prepara=lambda gg: nuevos.extend(CAT.asegura(gg, img, contexto=(historia if directo else f"Pedido: {historia}\n{hist}"))))
    p = [x for x in rondas[-1] if "encimados" not in x]; podadas = 0
    for _ in range(4):   # poda: lo que falla se quita (cada quita puede destapar el siguiente error de esa escena)
        if not p or g is None: break
        n = poda(g, p)
        if not n: break
        podadas += n; p = [x for x in SB.revisa(g) if "encimados" not in x]
    if g is None or p: raise ValueError("no pude armar el guion del video: " + "; ".join((p or ["respuesta sin JSON"])[:3]))
    g["idioma"] = idioma
    if not directo: ordena_narrador(g, hist)
    narr = limpia_narrador(g); FORMATOS.get(elige_formato(historia), {}).get("narrador", True) and cierra_con_idea(g); quita_sin_papel(g); viste_por_papel(g, historia)
    fh = elige_formato(historia)
    if fh != "historia": g["formato_historia"] = fh; g["tono"] = FORMATOS[fh]["tono"]   # graficos en el video (stickman_guion.graficos) y musica del formato
    escenas = revisa_escenas(historia, g, SB.revisa, llama, dibuja=lambda gg: nuevos.extend(CAT.asegura(gg, img, contexto=(historia if directo else f"Pedido: {historia}\n{hist}")))) if REVISA else []
    deduce_graficos(g, historia); animadas = anima(g, SB.revisa)
    return g, {"historia": hist, "pasos": pasos, "rondas": rondas, "podadas": podadas, "nuevos": nuevos, "narrador_quitado": narr, "animadas": animadas, "escenas": escenas}


REVISA_ESCENAS = """Revisas la utileria y los escenarios de un video corto de monitos antes de animarlo. Cada objeto se dibuja como dice «se ve».
Busca lo que no cuadra con el pedido o con lo que se dice: un lugar que no va con el tema (sembrar en la cocina en vez del jardin), un objeto cuyo dibujo contradice la historia (una maceta «vacia» que se ve con planta, un brote que se ve como arbol), un tamano absurdo, o algo chico en el piso que va sobre la mesa. Si cambias el lugar de una escena, las escenas de la misma actividad van al mismo lugar.
Lugares posibles: {fondos}; y casa (cocina, sala o recamara: lo de la vida diaria, comer, lavarse, dormir). Para que es cada uno: estudio = set de television, solo noticias o debate; salon = escuela; oficina = trabajo; mercado = compras; consultorio = salud o doctor; jardin = plantas y huerto; playa y alberca = vacaciones o agua; ciudad, cruce y bosque = calle, parque o naturaleza.
Cambios posibles (solo los necesarios, maximo 6):
- {{"escena": N, "fondo": "<lugar>"}} (en casa: {{"escena": N, "fondo": "casa", "cuarto": "cocina|sala|recamara"}})
- {{"objeto": "<nombre actual>", "nombre": "<nombre nuevo, especifico y corto>"}} (cambia en todas las escenas; se dibuja de nuevo segun el nombre)
- {{"escena": N, "objeto": "<nombre>", "tamano": "chico|mediano|grande"}}
- {{"escena": N, "objeto": "<nombre>", "sobre": "<mesa u otra superficie de esa escena>"}}
Si todo cuadra: {{"cambios": []}}. Responde solo JSON: {{"cambios": [...]}}

PEDIDO: {pedido}

ESCENAS:
{escenas}"""
CASA_FONDOS = {"ciudad", "cruce", "bosque"}


def resumen_escenas(g):
    """lo que ve el revisor: lugar, quien, cada objeto con donde va, su tamano y como se dibuja (el catalogo por nombre: «planta» era un arbol)"""
    import stickman_catalogo as CAT, stickman_guion as G
    reg = CAT.registro(); out = []
    for k, e in enumerate(g.get("escenas", []), 1):
        lug = e.get("fondo", "?") + (" (casa: " + ", ".join(sorted({p.get("donde", "") for p in e.get("personajes", [])})) + ")" if e.get("casa") else "")
        objs = []
        for o in e.get("objetos", []):
            n = o.get("nombre") or ""; c = reg.get(CAT.slug(n), {})
            ve = c.get("dibujo") or (f"el dibujo de un(a) {G.tipo_de(n, o.get('como'))}" if CAT.propio(n) or G.TIPOS[G.tipo_de(n, o.get("como"))].get("sprite") and not c else o.get("dibujo") or n)
            objs.append(f"  - {n}: " + ", ".join(x for x in (f"sobre {o['sobre']}" if o.get("sobre") else f"donde {o['donde']}" if o.get("donde") else "", o.get("tamano") or "", f"se ve: {ve}") if x))
        dice = [f"  {a.get('quien')}: {a['dice']}" for a in e.get("acciones", []) if a.get("dice")][:4]
        out.append(f"ESCENA {k} en {lug}" + (f"\n  NARRADOR: {e['narracion']}" if e.get("narracion") else "") + "\n" + "\n".join(objs + dice))
    return "\n".join(out)


def aplica_cambio(g, c):
    """un cambio del revisor sobre g (en su lugar) -> True si se pudo aplicar"""
    import stickman_guion as G
    esc = g.get("escenas", []); k = c.get("escena"); e = esc[int(k) - 1] if str(k).isdigit() and 0 < int(k) <= len(esc) else None
    obj = G.llano(c.get("objeto") or "")
    if c.get("fondo"):
        f = G.llano(c["fondo"])
        if f == "casa":   # adentro de la casa (fondo ciudad): la gente empieza en el cuarto que diga
            cu = G.ZONAS.get(G.llano(c.get("cuarto") or "sala"), "sala")
            if e is None or e.get("casa") or cu == "calle": return False
            e["fondo"] = "ciudad"; e["casa"] = True
            for p in e.get("personajes", []): p["donde"] = cu
            return True
        if e is None or f not in G.FONDOS or f == e.get("fondo"): return False
        e["fondo"] = f
        if e.get("casa") and f not in CASA_FONDOS:   # fuera de la casa los cuartos no existen: la gente se reparte y las cosas van al centro
            e.pop("casa"); lados = ["izquierda", "derecha", "centro-izquierda", "centro-derecha"]
            for i, p in enumerate(e.get("personajes", [])): p["donde"] = lados[i % 4]
            for o in e.get("objetos", []):
                if G.ZONAS.get(G.llano(o.get("donde") or "").replace(" ", "_")): o["donde"] = "centro"
            for a in e.get("acciones", []):
                if G.ZONAS.get(G.llano(str(a.get("a") or "")).replace(" ", "_")): a.pop("a")
        return True
    if not obj: return False
    if c.get("nombre"):   # renombrar en todo el guion (el mismo objeto en otra escena es el mismo)
        nuevo = str(c["nombre"]).strip()[:40]
        if not nuevo or G.llano(nuevo) == obj: return False
        if any(G.llano(o.get("nombre") or "") == G.llano(nuevo) for e2 in esc for o in e2.get("objetos", [])): return False   # no junta dos objetos en uno
        hubo = False
        for e2 in esc:
            for o in e2.get("objetos", []):
                if G.llano(o.get("nombre") or "") == obj: o["nombre"] = nuevo; o.pop("dibujo", None); hubo = True
                for q in ("donde", "sobre", "dentro"):
                    if G.llano(o.get(q) or "") == obj: o[q] = nuevo
            for a in e2.get("acciones", []):
                for q in ("objeto", "a"):
                    if G.llano(str(a.get(q) or "")) == obj: a[q] = nuevo
        return hubo
    o = next((o for o in (e or {}).get("objetos", []) if G.llano(o.get("nombre") or "") == obj), None)
    if o is None: return False
    if c.get("tamano") in ("chico", "mediano", "grande") and c["tamano"] != o.get("tamano"): o["tamano"] = c["tamano"]; return True
    if c.get("sobre") and G.llano(c["sobre"]) != obj and any(G.llano(x.get("nombre") or "") == G.llano(c["sobre"]) for x in e.get("objetos", [])):
        o["sobre"] = c["sobre"]; o.pop("donde", None); return True
    return False


def revisa_escenas(pedido, g, revisa, llama=_bonsai, dibuja=None):
    """Bonsai revisa lugar, objetos, tamanos y donde va cada
    cosa contra el pedido; cada cambio se queda solo si el validador sigue sin problemas. dibuja(g): crea los objetos renombrados.
    Devuelve los cambios aplicados"""
    import copy
    r = llama([{"role": "user", "content": REVISA_ESCENAS.format(fondos=", ".join(sorted(__import__("stickman_guion").FONDOS)), pedido=pedido[:1500], escenas=resumen_escenas(g))}], 600)
    m = re.search(r"\{.*\}", r or "", re.S)
    try: cambios = json.loads(m.group(0)).get("cambios", []) if m else []
    except (ValueError, AttributeError): cambios = []
    hechos = []
    for c in [c for c in cambios if isinstance(c, dict)][:6]:
        antes = copy.deepcopy(g)
        if not aplica_cambio(g, c): continue
        if c.get("nombre") and dibuja:
            try: dibuja(g)
            except Exception: pass
        if [p for p in revisa(g) if "encimados" not in p]: g.clear(); g.update(antes); continue
        hechos.append(c)
    return hechos


FIJOS = {"mesa", "sofa", "cama", "silla", "estufa", "refri", "puerta", "escalera", "escalera_mano", "banca", "auto", "tele", "estanteria", "lavamanos", "ventana", "arbol", "arbusto", "maquina", "grifo"}   # se senalan, no se cargan
GESTOS = [("rie", re.compile(r"(ja){2,}|je je|haha")), ("celebra", re.compile(r"(genial|lo logré|lo logramos|bravo|gané|ganamos|funcionó|sí se pudo|great|we did it|i did it|it worked|yes!)")),
          ("niega", re.compile(r"(no[,.!]|nunca|para nada|nope|no way)")), ("asiente", re.compile(r"(sí[,.!]|claro|exacto|es cierto|tienes razón|de acuerdo|yes[,.]|right[,.!]|exactly|of course|sure[,.!])"))]
DAR = re.compile(r"\b(toma|tomalo|tomala|ten|tenlo|aqui tienes|te doy|te lo doy|para ti|here you go|take it|take this|this is for you)\b")
def anima(g, revisa=None):
    """en las lineas que solo se dicen, quien
    menciona un objeto de la escena lo toma (la 1a vez; si no se puede cargar, lo senala) y si lo trae y dice «toma/ten/aqui tienes» se lo da
    al otro. Si el validador rechaza un cambio, esa accion vuelve a como estaba. Devuelve cuantas acciones cambio"""
    import copy, stickman_guion as G
    antes = copy.deepcopy(g); cambio = []
    for ie, e in enumerate(g.get("escenas", [])):
        objs = [o.get("nombre") for o in e.get("objetos", []) if o.get("nombre")]
        quienes = [p.get("nombre") for p in e.get("personajes", []) if p.get("nombre")]; trae = {}
        for ia, a in enumerate(e.get("acciones", [])):
            if a.get("objeto") and a.get("hace") in ("toma", "levanta", "saca", "carga"): trae[a["objeto"]] = a.get("quien")
            if not a.get("dice") or G.es_narrador(a.get("quien")) or a.get("hace") not in (None, "", "dice", "habla"): continue
            t = G.llano(a["dice"])
            o = next((o for o in objs if re.search(rf"\b{re.escape(G.llano(o).replace('_', ' '))}(e?s)?\b", t)), None)
            if not o: continue
            otro = next((q for q in quienes if q != a.get("quien")), None)
            if trae.get(o) == a.get("quien") and otro and DAR.search(t): a.update(hace="da", objeto=o, a=otro); trae[o] = otro
            elif o not in trae: a.update(hace="toma", objeto=o); trae[o] = a.get("quien")
            else: a.update(hace="senala", a=o)
            cambio.append((ie, ia))
        for ia, a in enumerate(e.get("acciones", [])):   # gesto de quien contesta segun como empieza (asiente, niega, celebra, rie)
            if not a.get("dice") or G.es_narrador(a.get("quien")) or a.get("hace") not in (None, "", "dice", "habla"): continue
            v = next((v for v, r in GESTOS if r.match(str(a["dice"]).lower().lstrip("¡¿ "))), None)
            if v: a["hace"] = v; cambio.append((ie, ia))
        if g.get("formato_historia") == "noticiero" and e.get("fondo") == "estudio" and not objs:   # la conductora con sus hojas
            e.setdefault("objetos", []).append({"nombre": "papel", "donde": "centro"}); objs = ["papel"]
        usados = {a.get("objeto") for a in e.get("acciones", [])} | {a.get("a") for a in e.get("acciones", [])}
        suelto = next((o for o in objs if o not in usados and G.llano(o) not in FIJOS), None)
        ia = next((i for i, a in enumerate(e.get("acciones", [])) if a.get("dice") and not G.es_narrador(a.get("quien")) and a.get("hace") in (None, "", "dice", "habla")), None)
        if suelto and ia is not None and not any(a.get("hace") in ("toma", "levanta", "saca", "carga", "da") for a in e.get("acciones", [])):   # nadie lo nombra: quien habla primero lo muestra
            e["acciones"][ia].update(hace="toma", objeto=suelto); cambio.append((ie, ia))
    if revisa and cambio:
        for _ in range(len(cambio)):
            malos = {(int(x) - 1, int(y) - 1) for x, y in (re.match(r"escena (\d+), accion (\d+)", p).groups() for p in revisa(g) if re.match(r"escena \d+, accion \d+", p))} & set(cambio)
            if not malos: break
            for ie, ia in malos:
                a = g["escenas"][ie]["acciones"][ia]
                if a.get("hace") != "senala": a.update(hace="senala", a=a.pop("objeto", None) or a.get("a"))
                else: g["escenas"][ie]["acciones"][ia] = antes["escenas"][ie]["acciones"][ia]; cambio.remove((ie, ia))
        if [p for p in revisa(g) if "encimados" not in p]: g.clear(); g.update(antes); return 0   # algo raro: el guion como estaba (ya era valido)
    return len(cambio)


LLAMA = None


VERTICAL = re.compile(r"\b(shorts?|reels?|tik ?toks?|vertical|portrait|9 ?[:x/] ?16|historias? de (instagram|ig)|stor(y|ies)|para (el )?(celular|movil|telefono)|for (the )?phone)\b", re.I)
HORIZONTAL = re.compile(r"\b(horizontal|landscape|apaisado|16 ?[:x/] ?9|panoramico)\b", re.I)


def formato_de(texto, formato=None):
    """'vertical' u 'horizontal': lo que se pidio; un short, reel o tiktok siempre es vertical (aunque diga YouTube); horizontal por omision"""
    import stickman_guion as G
    t = G.llano(texto or "")
    if VERTICAL.search(t): return "vertical"
    if not HORIZONTAL.search(t) and str(formato or "").lower()[:4] in ("vert", "port"): return "vertical"
    return "horizontal"


SIN = re.compile(r"(?i)sin m[uú]sica|no music|without music")
ORIGINAL = re.compile(r"(?i)m[uú]sica (original|nueva|propia)|banda sonora|original (music|soundtrack|score)|soundtrack")
def musica_de(h, musica):   # None: la biblioteca; False: sin música; una función: música original con ACE Music, si está instalado
    if SIN.search(h or "") or str(musica or "").lower() in ("sin", "no", "none", "ninguna"): return False
    if not (ORIGINAL.search(h or "") or "original" in str(musica or "").lower()): return None
    import cancion; return cancion.para_video if cancion.disponible() else None


def usa(historia, idioma=None, jaula=None, formato=None, musica=None):
    import programas.archivos as A, stickman_guion as G
    hs = [historia] if isinstance(historia, str) else list(historia)
    carpeta = os.path.join(jaula or os.getcwd(), "videos_monitos"); os.makedirs(carpeta, exist_ok=True); out = []
    for h in hs:
        g, info = guion(h, idioma)
        base = re.sub(r"[^a-z0-9]+", "_", G.llano(h)[:40]).strip("_") or "video"
        sal = A._libre(os.path.join(carpeta, f"monitos_{base}.mp4")); g["formato"] = formato_de(h, formato)
        G.video(g, sal, llama=_expertos(), formato=g["formato"], musica=musica_de(h, musica)); out.append(sal)
        meta = {**g, "_info": info, **({"_musica": G.video.musica[2]} if getattr(G.video, "musica", None) else {}), "capitulos": getattr(G.video, "capitulos", []), "subtitulos": getattr(G.video, "subtitulos", [])}
        with open(sal[:-4] + ".json", "w", encoding="utf-8") as f: json.dump(meta, f, ensure_ascii=False, indent=1)
        try:
            import kit_redes as KR
            KR.miniatura_monitos(meta, sal[:-4] + "_miniatura.png", "9x16" if g["formato"] == "vertical" else "16x9")
        except Exception as e: print(f"video_monitos: sin miniatura ({type(e).__name__}: {e})", flush=True)
    return out


if __name__ == "__main__":   # con voz y dibujos de mentira: del guion al MP4; el motor de imágenes de verdad no se usa aquí
    import subprocess, tempfile
    import numpy as np
    from PIL import Image
    import stickman_base as E, stickman_guion as G, stickman_bonsai as SB, stickman_catalogo as CAT, stickman_mezcla as MZ
    pedidos = []
    def falso(nombre, **p):
        pedidos.append(nombre)
        if nombre == "habla": return [(.3 * np.sin(np.arange(16000) * .1)).astype(np.float32) for _ in p["textos"]]
        if nombre == "genera_imagen":
            w, h = {"3:1": (1536, 512), "3:2": (768, 512)}.get(p["formato"], (512, 512)); out = []
            for k in range(p["n"]): out.append(f"{p['jaula']}/{k}.png"); Image.fromarray(np.full((h, w, 3), (90, 140, 190), np.uint8)).save(out[-1])
            return out
        if nombre == "mejora_imagen":
            out = []
            for i in p["imagenes"]: a = np.zeros((*i.shape[:2], 4), np.uint8); a[40:-40, 60:-60] = (200, 90, 30, 255); out.append(a)
            return out
        raise KeyError(nombre)
    assert elige_formato("una clase de fracciones") == "clase" and tema_corto("una clase de fracciones explicada con monitos") == "fracciones" and formato_de("un short de monitos") == "vertical" and musica_de("video sin música", None) is False and musica_de("un video de monitos", None) is None
    assert SB.extrae('x ```json\n{"a": 1}\n```') == {"a": 1} and SB.extrae('{"escenas": [{"fondo": "playa"}, {"fon') == {"escenas": [{"fondo": "playa"}]}
    t = MZ.tonos([{"nombre": "Leo"}, {"nombre": "Max"}, {"nombre": "Ana"}, {"nombre": "Abuelo", "vestuario": "abuelo"}], {"Ana": "mujer"}); assert t["Leo"] == t["Ana"] == 1 and len({t["Leo"], t["Max"], t["Abuelo"]}) == 3 and t["Abuelo"] < 1, t
    assert "Goumain" in MZ.credito_ambiente(["ciudad", "bosque"]) and not MZ.credito_ambiente(["ciudad", "playa"])
    with tempfile.TemporaryDirectory() as d:
        E.DEMO, CAT.REG, LLAMA = f"{d}/monitos", f"{d}/monitos/catalogo_nuevo.json", falso; E.LLAMA = falso
        for l in ("es", "en"):
            for g in SB.EJEMPLOS[l]: assert not SB.revisa(json.loads(json.dumps(g))), (l, SB.revisa(g))
        g0 = json.loads(json.dumps(SB.EJEMPLOS["es"][0])); g0["escenas"][0]["acciones"].append({"quien": "Leo", "dice": "¡Qué rico café!", "emocion": "feliz"}); g0["gancho"], g0["idea"] = "¿Qué hace Leo?", "Un café sabe mejor sentado."
        g, info = guion("Leo toma café", "es", llama=lambda m, n=0, **k: json.dumps(g0) if m[0]["role"] == "system" else '{"cambios": []}', directo=True)
        assert G.es_narrador(g["escenas"][-1]["acciones"][-1]["quien"]), g   # cierra el narrador con la idea
        dibujados = os.listdir(E.DEMO); assert "fondo_ciudad.png" in dibujados and "obj_mesa.png" in dibujados, dibujados
        for formato, tam in (("horizontal", "1280,720"), ("vertical", "720,1280")):
            n = len(pedidos); sal, seg, _ = G.video(json.loads(json.dumps(g)), f"{d}/{formato}.mp4", llama=falso, formato=formato)
            assert formato == "horizontal" or "genera_imagen" not in pedidos[n:]   # cada dibujo se hace una sola vez
            v = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height:format=duration", "-of", "csv=p=0", sal], capture_output=True, text=True).stdout
            assert tam in v and "aac" in v and abs(float(v.split()[-1]) - seg) < .5 and "Kevin MacLeod" in G.video.musica[2], v
            if "--guarda" in sys.argv: import shutil; shutil.copy(sal, sys.argv[-1])
        def mudo(nombre, **p):
            if nombre == "habla": raise RuntimeError("sin voz")
            if nombre == "mejora_imagen": return [np.zeros((*i.shape[:2], 4), np.uint8) for i in p["imagenes"]]
            return falso(nombre, **p)
        E.LLAMA = mudo; assert E.dibujo("obj_auto").endswith("liso_auto.png") and "obj_auto.png" not in os.listdir(E.DEMO)   # un dibujo que no sale no tira el video
        try: G.video(json.loads(json.dumps(g)), f"{d}/mal.mp4", llama=mudo); raise AssertionError("no avisó")
        except RuntimeError as e: assert "sin voz" in str(e) and not [x for x in os.listdir(d) if x.startswith("mal")]
    print("ok video_monitos")
