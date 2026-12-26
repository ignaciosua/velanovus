#!/usr/bin/env python3
"""Guided installation of Velanovus. Run it with ./scripts/install (see its --help)."""
import argparse, glob, json, os, shlex, shutil, socket, subprocess, sys, textwrap, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__)); RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, AQUI)
import modelos

DATOS = os.path.dirname(modelos.DIR)
GIB = 2 ** 30; EXE = ".exe" if os.name == "nt" else ""
ES = [True]
def _(es, en): return es if ES[0] else en
def orden(x):   # cómo se llama cada comando: el lanzador si se instaló con get.sh, si no el script
    return f"{'velanovus' if shutil.which('velanovus') else os.path.join(DATOS, 'cmd', 'velanovus') if NT else '~/.local/bin/velanovus'} {x}" if RAIZ.startswith(os.path.join(DATOS, "app", "")) else f"./scripts/{'install' if x == 'setup' else x}"

# clave: nombre es, nombre en, modelos, extra GiB (lo que queda aparte de los modelos, lo temporal mientras se instala), programas, licencia
# Wikipedia queda más chica que su descarga (medido en español: 3.8 -> 2.5; en inglés, la misma proporción)
OPCIONES = {
    "vision": ("Ver imágenes en el chat", "See images in the chat", [], (0, 0), [], None),
    "voz": ("Voz y audio", "Voice and audio",
            ["futo_es", "futo_en", "kokoro", "vad", "sonidos_ast", "idioma", "hablantes", "limpia_voz"], (0, 0), ["ffmpeg"], "futo"),
    "fotos": ("Herramientas para fotos", "Photo tools",
              ["ocr", "describe", "objetos", "segmenta", "sin_fondo", "escala", "profundidad", "rostros", "busca_imagen"], (0, 0), [], None),
    "documentos": ("Documentos, traducción y lugares", "Documents, translation and places",
                   ["e5", "traduce", "reordena", "extrae", "lugares"], (0, 0), [], None),
    "imagenes": ("Crear y editar imágenes", "Create and edit pictures",
                 ["sdcpp", "imagen", "filtro_imagen"], (0, 0), [], None),
    "juegos": ("Material para juegos", "Game assets", ["e5", "sprites", "sonidos", "modelos3d"], (0, 0), ["git", "node", "ffmpeg"], None),
    "monitos": ("Videos de monitos", "Stick figure videos",
                ["sdcpp", "imagen", "filtro_imagen", "monitos", "kokoro", "sin_fondo"], (0, 0), ["ffmpeg"], None),
    "musica": ("Crear canciones", "Create songs", ["audiocpp", "musica", "separa_musica"], (0, 0), ["ffmpeg"], "ace"),
    "3d": ("Modelos 3D desde una foto", "3D models from a photo", ["idol", "dinov3"], (8, 4), ["nvidia-smi"], "dinov3"),
    "wikipedia_es": ("Wikipedia en español", "Wikipedia in Spanish", ["wikipedia_es"], (-1.3, 5.9), [], None),
    "wikipedia_en": ("Wikipedia en inglés", "Wikipedia in English", ["wikipedia_en"], (-4.6, 20.7), [], None),
    "internet": ("Clima, monedas y noticias", "Weather, currencies and news", ["e5", "lugares"], (0, 0), [], None),
    "habilidades": ("Skill Caster más preciso", "More precise Skill Caster", ["qwen3_emb"], (0, 0), [], None),
    "codigo": ("Ejecutar código Python", "Run Python code", [], (0, 0), ["bwrap"], None),
    "guardian": ("Modo Guardián (autoprotección)", "Guardian mode (self-protection)", [], (0, 0), [], None),
    "guardian_sistema": ("Modo Guardián (equipo + escáner)", "Guardian mode (system + scanner)", [], (0, 0), [], None),
    "abliteracion": ("Modelo sin negativas (Heretic)", "Model without refusals (Heretic)", [], (7, 12), ["curl", "nvidia-smi"], None),
    "obliteratus": ("Modelo sin negativas (OBLITERATUS)", "Model without refusals (OBLITERATUS)", [], (7, 12), ["curl", "git", "nvidia-smi"], None),
    "pentagi": ("Pruebas de seguridad (PentAGI)", "Security testing (PentAGI)", [], (7, 13), ["git"], "pentagi"),
}
DETALLE = {   # para qué sirve cada una, en una o dos frases: en el menú se ve la de la opción donde estás
    "vision": ("Adjunta una foto o una captura y pregunta sobre ella.", "Attach a photo or a screenshot and ask about it."),
    "voz": ("Dicta en lugar de escribir, transcribe grabaciones, crea subtítulos y escucha las respuestas en voz alta.", "Dictate instead of typing, transcribe recordings, make subtitles and listen to the answers."),
    "fotos": ("Lee el texto de una foto, la describe, le quita el fondo, la amplía hasta 4K y busca entre tus fotos.", "Reads the text in a photo, describes it, removes its background, enlarges it up to 4K and searches your photos."),
    "documentos": ("Pregunta por el contenido de tus archivos, traduce textos y consulta ciudades y distancias.", "Ask about the contents of your files, translate texts and look up cities and distances."),
    "imagenes": ("Crea imágenes a partir de una descripción y cambia las que ya tienes. Un filtro de contenido está siempre encendido.", "Creates pictures from a description and changes the ones you have. A content filter is always on."),
    "juegos": ("Dibujos, sonidos y modelos 3D ya hechos, para los juegos que le pidas al chat.", "Ready-made drawings, sounds and 3D models for the games you ask the chat to make."),
    "monitos": ("Convierte una historia en un video animado con figuras de palitos, voces y música.", "Turns a story into an animated video with stick figures, voices and music."),
    "musica": ("Compone canciones con letra y voz, o solo música, con ACE Music.", "Composes songs with lyrics and voice, or only music, with ACE Music."),
    "3d": ("Convierte la foto de un objeto en un modelo 3D. Necesita una tarjeta NVIDIA.", "Turns the photo of an object into a 3D model. Needs an NVIDIA card."),
    "wikipedia_es": ("Consulta datos en las introducciones de Wikipedia guardadas en tu computadora, sin internet.", "Looks up facts in the introductions of Wikipedia saved on your computer, without internet."),
    "wikipedia_en": ("Lo mismo, con los artículos en inglés: son más, y ocupa más espacio.", "The same, with the articles in English: there are more, and it takes more space."),
    "internet": ("Usa internet: para contestar, consulta los sitios que publican esos datos.", "Uses the internet: to answer, it contacts the sites that publish those data."),
    "habilidades": ("El Skill Caster, que ya viene incluido, elige qué guía usa el agente en carpetas. Esto lo mejora si tú agregas más de 30 guías; si no, no lo necesitas.",
        "Skill Caster, already included, chooses which guide the folder agent uses. This improves it if you add more than 30 guides of your own; otherwise you do not need it."),
    "codigo": ("El chat puede correr programas de Python para hacer cálculos y gráficas. Corren aislados y sin internet.", "The chat can run Python programs to calculate and draw charts. They run isolated and without internet."),
    "guardian": ("Vigila la integridad y permisos de Velanovus, bloqueos repetidos, archivos subidos y prompt injection. Sin usar GPU en reposo; nunca borra nada solo.",
                 "Watches Velanovus integrity and permissions, repeated blocks, uploaded files and prompt injection. Uses no idle GPU; never deletes anything on its own."),
    "guardian_sistema": ("Además vigila inicio automático del usuario, descargas, procesos sospechosos, puertos expuestos y habilita el modo ALL IN de caza profunda (100% solo lectura, solo en esta computadora).",
                         "Also watches user autostart, downloads, suspicious processes, exposed local ports and enables read-only ALL IN deep hunt (strictly on this computer)."),
    "abliteracion": ("Avanzado. A veces la IA contesta «no puedo ayudarte con eso». Instala un programa para crear una copia de un modelo (Qwen, no Bonsai) que casi no se niega. Puede contestar peor. Si no sabes si lo necesitas, no lo marques.",
        "Advanced. Sometimes the AI answers “I cannot help with that”. Installs a program to make a copy of a model (Qwen, not Bonsai) that rarely refuses. It may answer worse. If you are not sure you need it, leave it unchecked."),
    "obliteratus": ("Avanzado. Hace lo mismo que Heretic con otro método: una copia de un modelo que casi no se niega a contestar. Con uno de los dos basta.",
        "Advanced. Does the same as Heretic with another method: a copy of a model that rarely refuses to answer. One of the two is enough."),
    "pentagi": ("Avanzado, para profesionales de seguridad. Una IA intenta entrar a un sistema, como lo haría un atacante, para encontrar sus fallas. Úsalo solo en sistemas tuyos o con permiso.",
        "Advanced, for security professionals. An AI tries to break into a system, as an attacker would, to find its weak points. Use it only on your own systems or with permission."),
}
NT = os.name == "nt"
if NT:   # en Windows, lo que de verdad funciona; sin SSE4.2 los expertos no corren y queda el chat con el agente en carpetas
    for _o in ("codigo", "abliteracion", "obliteratus", "pentagi", "3d", *([] if modelos.con_numpy() else [o for o in OPCIONES if o != "vision"])): OPCIONES.pop(_o, None)
PAQUETES = {"ffmpeg": "Gyan.FFmpeg", "git": "Git.Git", "node": "OpenJS.NodeJS.LTS"} if NT else {"bwrap": "bubblewrap", "node": "nodejs"}
AVANZADO = {"abliteracion", "obliteratus", "pentagi"}
ATAJOS = {"esencial": [], "recomendado": [o for o in ("vision", "voz", "fotos", "documentos", "imagenes") if o in OPCIONES],
          "completo": [o for o in OPCIONES if o not in AVANZADO | {"wikipedia_en", "internet", "codigo", "guardian", "guardian_sistema"}]}
PERMISOS = {   # lo que la persona debe aceptar, con su enlace
    "futo": ("Voz: los modelos de FUTO permiten uso comercial, pero no vigilancia masiva, perfilar personas ni fines parecidos.",
             "Voice: FUTO's models allow commercial use, but not bulk surveillance, profiling people or similar uses.", "https://huggingface.co/futo-org/asr4all-m-es/blob/main/LICENSE"),
    "ace": ("Música: ACE Music es gratis hasta 500,000 USD de ingresos al año y tiene reglas de uso. No es código abierto.",
            "Music: ACE Music is free up to USD 500,000 of yearly revenue and has rules of use. It is not open source.", "https://huggingface.co/ACE-Music/ACE-Music-V1-Flash/blob/main/LICENSE"),
    "dinov3": ("3D: DINOv3, de Meta, es gratis pero no de código abierto. Prohíbe, entre otros, los usos militares.",
               "3D: DINOv3, by Meta, is free but not open source. Among other things, it forbids military uses.", "https://huggingface.co/timm/vit_huge_plus_patch16_dinov3.lvd1689m/blob/main/LICENSE.md"),
    "pentagi": ("PentAGI: solo para sistemas que tengas permiso de probar. Sus imágenes de Docker tienen el contrato de uso (EULA) de VXControl y consulta update.pentagi.com por versiones nuevas. Uno de sus contenedores controla Docker: por eso Velanovus le instala Docker sin root, solo para tu usuario (Docker y Compose oficiales, unos 250 MB), y ese contenedor queda con tus permisos, no con los de root. Si al sistema le falta algo (uidmap), lo instala con sudo, que te pide tu contraseña; Velanovus no la ve ni la guarda.",
                "PentAGI: only for systems you are authorized to test. Its Docker images come under the VXControl EULA, and it checks update.pentagi.com for new versions. One of its containers controls Docker: so Velanovus installs Docker without root, for your user only (official Docker and Compose, about 250 MB), and that container gets your rights, not root's. If the system lacks something (uidmap), it installs it with sudo, which asks for your password; Velanovus never sees or stores it.", "https://github.com/vxcontrol/pentagi/blob/bfe9bf15a5748c71d265cad6c1ef8eab293ce98b/EULA.md"),
}
CHATS = {"2b": 1.5, "4b": 3, "9b": 4.5, "27b": 10}   # memoria libre que pide cada uno, GiB
WEB = os.environ.get("VELANOVUS_WEB", "https://velanovus.com")   # Velanovus Web: solo si la persona lo elige
AVISO_WEB = ("Con Velanovus Web tus mensajes se procesan en velanovus.com: salen de esta computadora. Los archivos, el agente en carpetas, "
             "las notas y el historial se quedan aquí. Límite: 6 mensajes por minuto y 1000 al día. Para volver a privado: velanovus setup.",
             "With Velanovus Web your messages are processed on velanovus.com: they leave this computer. Files, the folder agent, "
             "notes and history stay here. Limit: 6 messages per minute and 1000 a day. To go back to private: velanovus setup.")
def privado_cabe(r): return r >= CHATS["2b"] + 1.5 and libre(DATOS) >= pesa("chat_2b") + pesa("llama") + 1   # el modelo más chico y el sistema

class Error(Exception): pass

def salida(*a): return subprocess.run(a, capture_output=True, text=True, timeout=30).stdout
def vram():   # GiB de la GPU con más memoria; 0 sin GPU o sin Vulkan
    v = [0.0]
    if shutil.which("nvidia-smi"):
        v += [float(x) / 1024 for x in salida("nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits").split() if x.replace(".", "").isdigit()]
    for f in glob.glob("/sys/class/drm/card*/device/mem_info_vram_total"):
        with open(f) as g: v.append(int(g.read()) / GIB)
    if NT:   # la memoria de cada tarjeta, en el registro de su controlador (también AMD e Intel)
        import winreg
        for k in range(16):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SYSTEM\CurrentControlSet\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{k:04}") as r: v.append(winreg.QueryValueEx(r, "HardwareInformation.qwMemorySize")[0] / GIB)
            except (OSError, TypeError): pass
        return max(v) if os.path.exists(os.path.expandvars(r"%SystemRoot%\System32\vulkan-1.dll")) else 0.0
    try: vulkan = "libvulkan.so.1" in salida(shutil.which("ldconfig") or "/sbin/ldconfig", "-p")   # /sbin puede faltar en el PATH
    except OSError: vulkan = False
    return max(v) if vulkan else 0.0
def ram(): return modelos.memoria()[0]
def recomienda(v, r): return "27b" if v >= 11.5 and r >= 12 else "9b" if v >= 3.5 and r >= 7 else "4b" if r >= 5 else "2b"
def libre(d):
    while not os.path.isdir(d): d = os.path.dirname(d)
    return shutil.disk_usage(d).free / GIB
def ocupado(p):
    with socket.socket() as s: s.settimeout(0.5); return s.connect_ex(("127.0.0.1", p)) == 0
def puertos():   # los normales o, si otro programa los usa, el primer par libre
    for k in range(0, 1000, 100):
        if not ocupado(8090 + k) and not ocupado(8098 + k): return 8090 + k, 8098 + k
    raise Error(_("no encontré puertos libres; usa scripts/setup --listen y --model-url", "no free ports found; use scripts/setup --listen and --model-url"))

def pesa(n):
    m = modelos.LISTA[n]; return (m.get("mib") or sum(t for t, _s in m["archivos"].values()) / 2 ** 20) / 1024
def de(o, chat): return ([f"vision_{chat}"] if f"vision_{chat}" in modelos.LISTA else []) if o == "vision" else OPCIONES[o][2]
def modelos_de(chat, opciones): return list(dict.fromkeys([*([f"chat_{chat}", "llama"] if chat in CHATS else []), *(m for o in opciones for m in de(o, chat))]))
def cuenta(chat, marcadas, primera):
    """GiB que ocupa cada opción (lo que comparten varias marcadas se cuenta una vez, en la primera; lo ya instalado, nunca),
    la base (chat y programa), el total cuando termine y el máximo mientras se instala (una cosa a la vez)."""
    pide = lambda ms: sum(pesa(m) for m in ms if not modelos.instalado(m)); vistos = set(modelos_de(chat, [])); r = {}
    base = pide(vistos) + (1 if primera else 0); nuevas = [o for o in OPCIONES if o in marcadas and not puesta(o, chat, {})]
    for o in [*(x for x in OPCIONES if x in marcadas), *(x for x in OPCIONES if x not in marcadas)]:
        r[o] = pide(m for m in de(o, chat) if m not in vistos) + (0 if puesta(o, chat, {}) else OPCIONES[o][3][0])
        if o in marcadas: vistos.update(de(o, chat))
    total = base + sum(r[o] for o in OPCIONES if o in marcadas)
    return r, base, total, total + max([.5, *(OPCIONES[o][3][1] for o in nuevas)])

def config():   # la configuración que ya existe, o {}
    b = os.environ.get("VELANOVUS_BIN") or os.path.join(DATOS, "bin", "velanovus" + EXE); c = ruta_config()
    if not (os.access(b, os.X_OK) and os.path.isfile(c)): return {}
    r = subprocess.run([b, "-config", c, "-config-values"], capture_output=True, text=True)
    if r.returncode: raise Error(r.stderr.strip())
    return dict(x.split("=", 1) for x in r.stdout.splitlines() if "=" in x)
def ruta_config():
    x = os.environ.get("XDG_CONFIG_HOME", "")
    return os.environ.get("VELANOVUS_CONFIG") or os.path.join(x if os.path.isabs(x) else os.path.expanduser("~/.config"), "velanovus", "local.json")
def puesta(o, chat, c):   # ¿ya está instalada?
    if o == "internet": return c.get("internet") == "true"
    if o == "codigo": return c.get("execute_code") == "true"
    if o == "guardian": return c.get("guardian") in ("velanovus", "system")
    if o == "guardian_sistema": return c.get("guardian") == "system"
    if o == "abliteracion": return os.path.exists(f"{DATOS}/ablitera/heretic/bin/heretic")
    if o == "obliteratus": return os.path.exists(f"{DATOS}/ablitera/obliteratus/bin/obliteratus")
    if o == "pentagi": return os.path.exists(f"{DATOS}/pentagi/src/docker-compose.yml")
    if o == "vision" and c.get("mmproj"): return True
    if o == "3d" and not os.path.exists(f"{DATOS}/tresd/bin/python"): return False
    ms = de(o, chat); return bool(ms) and all(modelos.instalado(m) for m in ms)

def ruta_nueva():   # lo recién instalado con winget: el PATH del registro, que esta terminal todavía no tiene
    if not NT: return
    import winreg
    for r, k in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"), (winreg.HKEY_CURRENT_USER, "Environment")):
        with winreg.OpenKey(r, k) as h: os.environ["PATH"] += os.pathsep + os.path.expandvars(winreg.QueryValueEx(h, "Path")[0])
def pregunta(t, defecto=""):
    try: return input(t).strip() or defecto
    except EOFError: raise Error(_("se cerró la entrada; no se cambió nada más", "input closed; nothing else was changed")) from None
def si(t): return pregunta(t + _(" [s/N]: ", " [y/N]: ")).lower()[:1] in ("s", "y")

def teclado():   # ¿una terminal de verdad? Sin ella (tuberías, pruebas) se pregunta por líneas
    try: return os.isatty(sys.stdin.fileno()) and (NT or os.environ.get("TERM", "dumb") != "dumb")
    except (AttributeError, OSError, ValueError): return False
def color(t, k): return f"\033[{k}m{t}\033[0m" if sys.stdout.isatty() and not os.environ.get("NO_COLOR") else t

def portada():   # el logo (expertos/banner.txt, hecho de los SVG de la interfaz); texto simple si la terminal no da
    w, h = shutil.get_terminal_size()
    try: b = open(f"{AQUI}/banner.txt", encoding="utf-8").read().rstrip("\n").split("\n")
    except OSError: b = []
    if not b or w < 76 or "utf" not in (sys.stdout.encoding or "").lower(): b = ["V E L A N O V U S"]
    elif h < 30: b = b[-3:]   # solo las letras
    try: ver = open(f"{RAIZ}/VERSION").read().strip()
    except OSError: ver = "dev"
    print("\n" + "\n".join(color(x, "1") for x in b) + "\n" + color(f"{ver} · " + _("tu chat privado, en tu computadora", "your private chat, on your own computer"), "2") + "\n")

def teclas():   # -> (lee una tecla, deja la terminal como estaba)
    if NT:
        import msvcrt; os.system("")   # enciende los colores y movimientos de la consola
        def lee():
            k = msvcrt.getwch()
            if k == "\x03": raise KeyboardInterrupt
            return {"H": "\033[A", "P": "\033[B"}.get(msvcrt.getwch(), "?") if k in "\0\xe0" else k
        return lee, lambda: None
    import termios, tty
    fd = sys.stdin.fileno(); viejo = termios.tcgetattr(fd); tty.setcbreak(fd)
    return lambda: os.read(fd, 16).decode(errors="ignore"), lambda: termios.tcsetattr(fd, termios.TCSADRAIN, viejo)

def elige(titulo, filas, i=0, marcadas=None, fijas=frozenset(), pie=None, atajos=None, detalle=None):
    """Menú con flechas. filas: [(clave, texto, nota)]; nota puede ser una función de las marcadas. Sin marcadas elige una y devuelve su clave; con marcadas, devuelve las marcadas."""
    lee, suelta = teclas(); n = 0; multi = marcadas is not None; m = set(marcadas or ())
    ayuda = _("↑↓ mover · espacio marcar · Enter seguir", "↑↓ move · space toggle · Enter continue") if multi else _("↑↓ mover · Enter elegir", "↑↓ move · Enter choose")
    try:
        sys.stdout.write("\033[?25l")
        while True:
            w, h = shutil.get_terminal_size(); w -= 1; lineas = [color(titulo[:w], "1")]
            pies = [x[:w] for x in [*(pie(m).splitlines() if pie else []), ayuda + (atajos[""] if atajos else "")]]
            det = textwrap.wrap((detalle or {}).get(filas[i][0], ""), max(20, w - 4), initial_indent="    ", subsequent_indent="    ")
            sitio = h - 2 - len(pies)   # lo que no cabe a lo alto no se puede volver a dibujar: se ve una parte de la lista alrededor de la actual
            det = det[:max(0, sitio - min(len(filas), 7))]; sitio -= len(det); ini, fin = 0, len(filas)
            if fin > sitio: sitio = max(1, sitio - 2); ini = min(max(0, i - sitio // 2), fin - sitio); fin = ini + sitio
            if ini or fin < len(filas): lineas.append(color(f"   ↑ {ini}" if ini else "", "2"))
            for k, (clave, texto, nota) in list(enumerate(filas))[ini:fin]:
                if callable(nota): nota = nota(m)
                t = f" {'›' if k == i else ' '} {('[x] ' if clave in m else '[ ] ') if multi else ''}{texto}  {nota}"[:w]
                lineas.append(color(t, "1;36") if k == i else color(t, "32") if clave in m else t)
            if ini or fin < len(filas): lineas.append(color(f"   ↓ {len(filas) - fin}" if fin < len(filas) else "", "2"))
            lineas += ([""] + det if det and len(lineas) + len(det) + len(pies) + 1 < h else det) + [color(x, "2") for x in pies]; n = min(n, h - 1)
            sys.stdout.write((f"\033[{n}F" if n else "") + "\033[J" + "\n".join(lineas) + "\n"); sys.stdout.flush(); n = len(lineas)
            k = lee()
            if not k: raise Error(_("se cerró la entrada; no se cambió nada más", "input closed; nothing else was changed"))
            if k in ("\033[A", "\033OA", "k"): i = (i - 1) % len(filas)
            elif k in ("\033[B", "\033OB", "j"): i = (i + 1) % len(filas)
            elif k == " " and multi and filas[i][0] not in fijas: m ^= {filas[i][0]}
            elif k in ("\n", "\r"): return [f[0] for f in filas if f[0] in m] if multi else filas[i][0]
            elif atajos and k.lower() in atajos: m = atajos[k.lower()]() | set(fijas)
    finally: suelta(); sys.stdout.write("\033[?25h"); sys.stdout.flush()

def nota(o, ya, chat, marcadas):
    falta = [p for p in OPCIONES[o][4] if not shutil.which(p)]; v = cuenta(chat, marcadas, False)[0][o]
    if o in ya: return _("ya instalado", "installed")
    if v < .05: t = _("sin descarga", "no download")   # no baja nada, o ya viene con lo marcado
    else: t = f"{v:.1f} GiB"   # lo que suma a lo ya marcado: lo compartido se cuenta una vez
    return t + (_("  (falta: ", "  (missing: ") + ", ".join(falta) + ")" if falta else "")
def cabe(chat, marcadas, ya):
    r, base, total, pico = cuenta(chat, marcadas, not ya); hay = libre(DATOS)
    t = _(f"Total: {total:.1f} GiB = chat y programa {base:.1f} + opciones {total - base:.1f}. Tienes {hay:.0f} libres.", f"Total: {total:.1f} GiB = chat and program {base:.1f} + options {total - base:.1f}. You have {hay:.0f} free.")
    if pico - total > 1: t += "\n" + _(f"Mientras se instala usa hasta {pico:.0f} GiB; {pico - total:.0f} son temporales y se borran solos.", f"While installing it uses up to {pico:.0f} GiB; {pico - total:.0f} are temporary and are removed.")
    if pico > hay: t += "\n" + _(f"NO CABE: quita opciones o libera {pico - hay:.0f} GiB.", f"DOES NOT FIT: uncheck options or free {pico - hay:.0f} GiB.")
    return t

def menu(marcadas, ya, chat):
    claves = list(OPCIONES); nombres = [OPCIONES[o][0 if ES[0] else 1] for o in claves]; ancho = max(map(len, nombres)); nombres = [n.ljust(ancho) for n in nombres]
    tam = lambda o, m: (lambda t: t.rjust(8) if t.endswith("GiB") else t)(nota(o, ya, chat, m))
    if teclado():
        atajos = {k: (lambda a=a: set(ATAJOS[a])) for k, a in (("e", "esencial"), ("r", "recomendado"), ("c", "completo"))}
        atajos[""] = _(" · e/r/c esencial, recomendado, completo", " · e/r/c essential, recommended, complete")
        print(); return elige(_("¿Qué quieres que pueda hacer Velanovus? (para quitar algo instalado: --remove)", "What do you want Velanovus to be able to do? (to remove something installed: --remove)"),
                              [(o, n, lambda m, o=o: tam(o, m)) for o, n in zip(claves, nombres)], marcadas=marcadas, fijas=ya, pie=lambda m: cabe(chat, m, ya), atajos=atajos, detalle={o: _(*d) for o, d in DETALLE.items()})
    while True:
        print()
        for i, o in enumerate(claves, 1): print(f" [{'x' if o in marcadas else ' '}] {i:2}  {nombres[i - 1]}  {tam(o, set(marcadas))}\n" + textwrap.fill(_(*DETALLE[o]), 90, initial_indent=" " * 10, subsequent_indent=" " * 10))
        print("\n" + cabe(chat, marcadas, ya))
        r = pregunta(_("Números para marcar o quitar; e = esencial, r = recomendado, c = completo; Enter = seguir: ", "Numbers to toggle; e = essential, r = recommended, c = complete; Enter = continue: ")).lower()
        if not r: return [o for o in claves if o in marcadas]
        for x in r.replace(",", " ").split():
            if x in "erc": marcadas = set(ATAJOS[{"e": "esencial", "r": "recomendado", "c": "completo"}[x]]) | ya
            elif x.isdigit() and 1 <= int(x) <= len(claves): marcadas = marcadas ^ {claves[int(x) - 1]} | ya   # lo instalado se quita con --remove
            else: print(_(f"No entiendo «{x}».", f"I don't understand “{x}”."))

def corre(*cmd):
    print("\n$ " + " ".join(shlex.quote(c) for c in cmd), flush=True)
    return subprocess.run(cmd).returncode
def script(n, *a):
    if NT: return corre(sys.executable, "-X", "utf8", os.path.join(AQUI, "windows.py"), "_setup" if n == "setup" else n, *a)
    return corre(f"{RAIZ}/scripts/{n}", *a)
def gestor():   # el instalador de paquetes de este sistema
    if NT: return "winget install"
    return next((c for b, c in (('zypper', 'sudo zypper install'), ('pacman', 'sudo pacman -S'), ('dnf', 'sudo dnf install')) if shutil.which(b)), 'sudo apt install')

def prepara_go():   # compilar desde el código: el Go que ya exista si alcanza; si no, el oficial, solo para esto
    with open(f"{RAIZ}/go.mod") as f: pide = next(tuple(map(int, x.split()[1].split(".")[:2])) for x in f if x.startswith("go "))
    if shutil.which("go"):
        v = salida("go", "env", "GOVERSION").strip().removeprefix("go").split(".")
        if v[0].isdigit() and (int(v[0]), int(v[1])) >= pide: return False
    if modelos.main(["get", "go"]): raise Error(_("no se pudo descargar Go", "could not download Go"))
    os.environ["PATH"] = os.path.dirname(modelos.ruta("go", modelos.LISTA["go"]["salida"][0])) + os.pathsep + os.environ["PATH"]; return True

def py_obliteratus():   # solo funciona con 3.12 o 3.13
    return sys.executable if sys.version_info[:2] < (3, 14) else shutil.which("python3.13") or shutil.which("python3.12") or sys.executable
def archivo(n, k=0): return modelos.ruta(n, (modelos.LISTA[n].get("salida") or list(modelos.LISTA[n]["archivos"]))[k])
def banderas(chat, opciones, c, args):   # las opciones de scripts/setup
    a = ["--non-interactive", "--python", sys.executable]
    a += ["--binary", f"{RAIZ}/bin/velanovus{EXE}"] if os.access(f"{RAIZ}/bin/velanovus{EXE}", os.X_OK) else ["--build"]
    if c: a += ["--reconfigure", *(["--private"] if c.get("web_api") else [])]   # de Velanovus Web a privado
    else:
        w, m = puertos(); a += ["--listen", f"127.0.0.1:{w}", "--model-url", f"http://127.0.0.1:{m}"]
        if w != 8090: print(_(f"El puerto normal está ocupado por otro programa: usaré el {w}.", f"The usual port is taken by another program: using {w}."))
    if args.lang: a += ["--lang", args.lang]
    if not modelos.con_numpy():   # procesador anterior a 2009: chat y agente en carpetas, sin expertos
        a.append("--no-experts"); print(_("Este procesador es muy antiguo para los expertos (no tiene SSE4.2): se instalan el chat y el agente en carpetas.", "This processor is too old for the experts (no SSE4.2): installing the chat and the folder agent."))
    if chat in CHATS:
        a += ["--model", archivo(f"chat_{chat}"), "--llama-server", archivo("llama")]
        if "vision" in opciones: a += ["--mmproj", archivo(f"vision_{chat}")]
        elif c.get("mmproj"): a.append("--no-mmproj")   # el de otro modelo no sirve
    elif chat not in ("", None): a += ["--model", chat, "--llama-server", args.llama_server or archivo("llama")]
    if {"imagenes", "monitos"} & set(opciones) and modelos.instalado("sdcpp") and modelos.instalado("imagen"):
        a += ["--image-engine", archivo("sdcpp"), "--image-model", archivo("imagen"), "--image-vae", archivo("imagen", 1), "--image-text-model", archivo("imagen", 2)]
    if "musica" in opciones and modelos.instalado("audiocpp"): a += ["--music-engine", archivo("audiocpp")]
    if "internet" in opciones: a.append("--internet")
    if "codigo" in opciones: a.append("--execute-code")
    if "guardian_sistema" in opciones: a.append("--guardian-system")
    elif "guardian" in opciones: a.append("--guardian")
    return a

def instala(chat, opciones, c, args):
    fallas = []; todos = modelos_de(chat, opciones); propio = chat not in CHATS
    if chat and propio and not args.llama_server: todos.insert(0, "llama")
    antes = [m for m in todos if "tipo" in modelos.LISTA[m]]; despues = [m for m in todos if "tipo" not in modelos.LISTA[m] and m not in ("idol", "dinov3")]
    for m in antes:   # con el Python del sistema: todavía no hay paquetes
        if not modelos.instalado(m) and modelos.main(["get", m]):
            if m.startswith(("chat_", "vision_")) or m == "llama": raise Error(_(f"no se pudo descargar {m}. Vuelve a correr el mismo comando: sigue donde iba.", f"could not download {m}. Run the same command again: it continues where it was."))
            fallas.append(m)
    go = not NT and not os.access(f"{RAIZ}/bin/velanovus{EXE}", os.X_OK) and prepara_go()
    if c: script("stop")
    try:
        if script("setup", *banderas(chat, opciones, c, args)): raise Error(_("falló la instalación (ver arriba)", "the installation failed (see above)"))
    finally:
        if go: shutil.rmtree(modelos.ruta("go"), ignore_errors=True)
    for m in despues:
        if not modelos.instalado(m) and script("models", "get", m): fallas.append(m)
    nuevas = [o for o in opciones if not puesta(o, chat, {})]
    if "3d" in nuevas and script("setup-3d", "--accept-license"): fallas.append("3d")
    if "abliteracion" in nuevas and script("setup-ablitera", "--engine", "heretic", "--python", sys.executable): fallas.append("abliteracion")
    if "obliteratus" in nuevas and script("setup-ablitera", "--engine", "obliteratus", "--python", py_obliteratus()): fallas.append("obliteratus")
    if "pentagi" in nuevas:   # Docker sin root, salvo que ya haya uno del sistema
        d = 0 if shutil.which("docker") and not os.path.isdir(f"{DATOS}/docker") else script("setup-docker", *(["--sudo"] if sys.stdin.isatty() else []))
        if d or script("setup-pentagi"): fallas.append("pentagi")
    if chat == "2b":   # el 2B casi nunca llama a los expertos: la prueba final no los exige
        print(_("Aviso: con el modelo 2B los expertos (cálculos exactos, documentos, fotos…) fallan a menudo. Con 5 GiB de RAM o más usa --chat 4b.",
                "Note: with the 2B model the experts (exact calculations, documents, photos…) often fail. With 5 GiB of RAM or more use --chat 4b."))
        os.environ["VELANOVUS_SMOKE_EXPERTS"] = "0"
    if not args.no_start and (script("doctor", "--configured") or script("start") or script("smoke")): raise Error(_("se instaló, pero no arrancó bien (ver arriba)", "installed, but it did not start well (see above)"))
    return fallas

def instala_web(c, args):   # Velanovus Web: una llave de la API pública de velanovus.com; nada de modelos
    def pide(ruta, h={}):
        q = urllib.request.Request(WEB + ruta, data=b"{}", headers={"Content-Type": "application/json", "User-Agent": "velanovus-setup", **h})
        with urllib.request.urlopen(q, timeout=30) as r: return json.load(r)
    try: k = pide("/v1/llave", {"X-Cliente": pide("/v1/sesion")["cliente"]})["llave"]
    except (OSError, ValueError, KeyError) as e: raise Error(_(f"no pude conectar con {WEB} ({e}). Revisa tu internet y vuelve a intentarlo.", f"could not reach {WEB} ({e}). Check your internet and try again."))
    if not k.startswith("vn-"): raise Error(_(f"{WEB} no dio una llave", f"{WEB} did not give a key"))
    llave = os.path.join(os.path.dirname(ruta_config()), "web-key"); os.makedirs(os.path.dirname(llave), exist_ok=True)
    with os.fdopen(os.open(llave, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f: f.write(k + "\n")
    a = ["--non-interactive", "--no-experts", "--web", llave, *(["--binary", f"{RAIZ}/bin/velanovus{EXE}"] if os.access(f"{RAIZ}/bin/velanovus{EXE}", os.X_OK) else ["--build"])]
    if c: a.append("--reconfigure"); script("stop")
    else: w, m = puertos(); a += ["--listen", f"127.0.0.1:{w}", "--model-url", f"http://127.0.0.1:{m}"]
    if args.lang: a += ["--lang", args.lang]
    go = "--build" in a and prepara_go()
    try:
        if script("setup", *a): raise Error(_("falló la instalación (ver arriba)", "the installation failed (see above)"))
    finally:
        if go: shutil.rmtree(modelos.ruta("go"), ignore_errors=True)
    if not args.no_start and (script("doctor", "--configured") or script("start")): raise Error(_("se instaló, pero no arrancó bien (ver arriba)", "installed, but it did not start well (see above)"))

def quita(nombres, c):
    chat = ""; quedan = [o for o in OPCIONES if o not in nombres and puesta(o, chat, c)]; usan = {m for o in quedan for m in de(o, chat)}
    b = []
    if {"imagenes", "monitos"} & set(nombres) and not {"imagenes", "monitos"} & set(quedan): b.append("--no-images")
    for o, f in (("vision", "--no-mmproj"), ("musica", "--no-music"), ("internet", "--no-internet"), ("codigo", "--no-execute-code")):
        if o in nombres: b.append(f)
    if "guardian" in nombres: b.append("--no-guardian")
    elif "guardian_sistema" in nombres: b += ["--guardian", "velanovus"] if "guardian" in quedan else ["--no-guardian"]
    script("stop")
    if b and script("setup", "--non-interactive", "--reconfigure", "--python", sys.executable, *b, *([] if c.get("worker_python") else ["--no-experts"])): raise Error(_("no se pudo cambiar la configuración", "could not change the configuration"))
    sobran = [m for o in nombres for m in de(o, chat) if m not in usan and (modelos.instalado(m) or os.path.isdir(modelos.ruta(m)))]
    if "vision" in nombres: sobran += [m for m in modelos.LISTA if m.startswith("vision_") and os.path.isdir(modelos.ruta(m))]
    if sobran: modelos.main(["remove", *dict.fromkeys(sobran)])
    for o, d in (("3d", "tresd"), ("abliteracion", "ablitera/heretic"), ("obliteratus", "ablitera/obliteratus"), ("obliteratus", "ablitera/obliteratus-src")):
        if o in nombres: shutil.rmtree(f"{DATOS}/{d}", ignore_errors=True)
    if {"abliteracion", "obliteratus"} & set(nombres) and not {"abliteracion", "obliteratus"} & set(quedan):   # lo que compartían los motores; los modelos hechos (out) se quedan
        for d in ("llama.cpp", "wheels"): shutil.rmtree(f"{DATOS}/ablitera/{d}", ignore_errors=True)
        if os.path.isdir(f"{DATOS}/ablitera/out"): print(_(f"Tus modelos abliterados siguen en {DATOS}/ablitera/out.", f"Your abliterated models are still in {DATOS}/ablitera/out."))
    if "pentagi" in nombres and os.path.isdir(f"{DATOS}/docker"):   # su Docker sin root se va con él, con imágenes y datos
        script("setup-pentagi", "--stop"); script("setup-docker", "--remove"); shutil.rmtree(f"{DATOS}/pentagi", ignore_errors=True)
    elif "pentagi" in nombres: print(_(f"PentAGI guarda datos en Docker: deténlo con ./scripts/setup-pentagi --stop y borra {DATOS}/pentagi.", f"PentAGI keeps data in Docker: stop it with ./scripts/setup-pentagi --stop and delete {DATOS}/pentagi."))
    return script("start")

def lista(v):
    x = [o.strip() for o in v.split(",") if o.strip()]
    if malas := [o for o in x if o not in OPCIONES]: raise argparse.ArgumentTypeError(f"unknown: {', '.join(malas)} (valid: {', '.join(OPCIONES)})")
    return x
def argumentos(argv):
    p = argparse.ArgumentParser(prog="scripts/install", add_help=False)
    p.add_argument("--lang", choices=("auto", "es", "en")); p.add_argument("--yes", action="store_true"); p.add_argument("--preset", choices=list(ATAJOS))
    p.add_argument("--with", dest="con", type=lista, default=[]); p.add_argument("--remove", type=lista, default=[]); p.add_argument("--accept", default="")
    p.add_argument("--chat", choices=list(CHATS)); p.add_argument("--model"); p.add_argument("--llama-server"); p.add_argument("--no-start", action="store_true"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--web", action="store_true"); p.add_argument("--private", action="store_true")
    return p.parse_args(argv)

def main(argv):
    os.environ["VELANOVUS_INSTALL"] = "1"; args = argumentos(argv); habla = args.yes is False and sys.stdin.isatty()
    ES[0] = args.lang == "es" or args.lang != "en" and (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "").startswith("es")
    if not habla and not args.yes and not args.remove: print("error: without a terminal, pass --yes and what you want (see --help)", file=sys.stderr); return 2
    if habla: portada()
    c = config()
    if args.remove:
        if not c: raise Error(_("Velanovus no está instalado", "Velanovus is not installed"))
        return quita(args.remove, c)
    if habla and not args.lang and not c and teclado():
        ES[0] = elige("Idioma / Language", [("es", "Español", ""), ("en", "English", "")], 0 if ES[0] else 1) == "es"
        args.lang = "es" if ES[0] else "en"
    elif habla and not args.lang and not c:
        ES[0] = pregunta(f"Idioma / Language (es, en) [{'es' if ES[0] else 'en'}]: ", "es" if ES[0] else "en").lower().startswith("es")
        args.lang = "es" if ES[0] else "en"

    v, r = vram(), ram(); rec = recomienda(v, r)
    print(_(f"\nEsta computadora: {r:.0f} GiB de memoria, ", f"\nThis computer: {r:.0f} GiB of memory, ") + (_(f"GPU con {v:.0f} GiB", f"GPU with {v:.0f} GiB") if v else _("sin GPU utilizable (todo irá en el procesador)", "no usable GPU (everything will run on the processor)")) + _(f", {libre(DATOS):.0f} GiB de disco libres.", f", {libre(DATOS):.0f} GiB of free disk."))
    cabe_aqui = privado_cabe(r); web = args.web or (not args.private and bool(c.get("web_api")) and not habla)
    if habla and not args.web and not args.private:   # cómo se usa: privado por defecto; Velanovus Web solo si no alcanza o si se elige
        filas = [("privado", _("Privado: todo en esta computadora, nada sale de ella", "Private: everything on this computer, nothing leaves it"),
                  _("recomendado", "recommended") if cabe_aqui else _("no alcanza aquí: pide 3 GiB de memoria y 3 GiB de disco", "does not fit here: needs 3 GiB of memory and 3 GiB of disk")),
                 ("web", _("Velanovus Web: tus mensajes se procesan en velanovus.com", "Velanovus Web: your messages are processed on velanovus.com"),
                  _("para computadoras que no alcanzan", "for computers that cannot run it") + (_(" · el que tienes", " · the one you have") if c.get("web_api") else ""))]
        i = 1 if c.get("web_api") or not cabe_aqui else 0
        if teclado(): print(); web = elige(_("¿Cómo quieres usar Velanovus?", "How do you want to use Velanovus?"), filas, i) == "web"
        else:
            print(_("\n¿Cómo quieres usar Velanovus?", "\nHow do you want to use Velanovus?"))
            for k, t_, n in filas: print(f"   {k:8} {t_}  ({n})")
            web = pregunta(_(f"¿privado o web? [{filas[i][0]}]: ", f"private or web? [{filas[i][0]}]: "), filas[i][0]).lower().startswith("w")
    elif not web and not cabe_aqui and not c:
        raise Error(_("esta computadora no alcanza para el modo privado (pide 3 GiB de memoria y 3 GiB de disco). Con --web el chat corre en velanovus.com: tus mensajes salen de esta computadora.",
                      "this computer cannot run private mode (needs 3 GiB of memory and 3 GiB of disk). With --web the chat runs on velanovus.com: your messages leave this computer."))
    if web:
        print("\n" + color(AVISO_WEB[0 if ES[0] else 1], "1;33"))
        if habla and not si(_("¿Usar Velanovus Web?", "Use Velanovus Web?")): print(_("No se cambió nada.", "Nothing was changed.")); return 1
        if args.dry_run: return 0
        instala_web(c, args)
        print(color(_(f"\nListo: conectado a Velanovus Web. Ábrelo en http://{config().get('listen', '127.0.0.1:8090')}", f"\nDone: connected to Velanovus Web. Open it at http://{config().get('listen', '127.0.0.1:8090')}"), "1;32"))
        return 0
    if c.get("web_api"): c = {**c, "model_path": ""}   # de Velanovus Web a privado: se elige modelo como la primera vez
    actual = next((k for k in CHATS if c.get("model_path") == archivo(f"chat_{k}")), None)
    chat = args.model and os.path.abspath(args.model) or args.chat or (actual or "" if c and not c.get("web_api") else rec)   # "" = el modelo propio que ya está configurado
    if args.model and not os.path.isfile(chat): print(f"error: --model: {chat} does not exist", file=sys.stderr); return 2
    if habla and not args.model and not args.chat and teclado():
        filas = [(k, f"{k:4} {pesa('chat_' + k):4.1f} GiB", (_("recomendado aquí ", "recommended here ") if k == rec else "") + (_("el que tienes", "the one you have") if k == actual else "")) for k in CHATS]
        if c and not actual: filas.insert(0, ("", *((_("el 27B que tienes", "the 27B you have"), _("elige 27b para el nuevo: escribe casi al doble", "choose 27b for the new one: writes almost twice as fast")) if c.get("model_path", "").endswith("Ternary-Bonsai-2.5-27B-Q2_0.gguf") else (_("el modelo propio que ya tienes", "your own model, already set up"), ""))))
        print(); chat = elige(_("Modelo de chat (más grande = mejor, pero pide más memoria)", "Chat model (bigger = better, but needs more memory)"), filas, [f[0] for f in filas].index(chat))
    elif habla and not args.model and not args.chat:
        print(_("\nModelo de chat:", "\nChat model:"))
        for k in CHATS: print(f"   {k:4} {pesa('chat_' + k):4.1f} GiB" + (_("   recomendado aquí", "   recommended here") if k == rec else "") + (_("   el que tienes", "   the one you have") if k == actual else ""))
        d = _("el que ya tienes", "the one you already have") if c else rec
        while (x := pregunta(_(f"¿Cuál quieres? [{d}]: ", f"Which one? [{d}]: "), chat).lower()) and x not in CHATS: print(_("Escribe 2b, 4b, 9b o 27b.", "Type 2b, 4b, 9b or 27b."))
        chat = x

    ya = {o for o in OPCIONES if puesta(o, chat, c)}
    if o_vision := chat != actual and "vision" in ya and chat in CHATS: ya.discard("vision")   # cada modelo tiene su archivo de visión
    pedidas = set(args.con) | set(ATAJOS[args.preset] if args.preset else []) | ({"vision"} if o_vision else set())
    if habla and not args.con and not args.preset: opciones = menu((ya or set(ATAJOS["recomendado"]) if not pedidas else pedidas | ya), ya, chat)
    else: opciones = [o for o in OPCIONES if o in pedidas | ya]
    if chat not in CHATS and "vision" in opciones and not c.get("mmproj"): opciones.remove("vision")   # modelo propio: su mmproj va con scripts/setup

    nuevas = [o for o in opciones if o not in ya]
    if falta := sorted({p for o in nuevas for p in OPCIONES[o][4] if not shutil.which(p)}):
        apt = [PAQUETES.get(p, p) for p in falta if p not in ("nvidia-smi", "docker")]; pm = gestor()
        if apt and habla and falta == [p for p in falta if p not in ("nvidia-smi", "docker")] and si(_(f"\nFalta: {', '.join(falta)}. ¿Lo instalo ahora con «{pm} {' '.join(apt)}»? " + ("" if NT else "sudo te pedirá tu contraseña; Velanovus no la ve ni la guarda."),
                                                                                                  f"\nMissing: {', '.join(falta)}. Install it now with “{pm} {' '.join(apt)}”? " + ("" if NT else "sudo asks for your password; Velanovus never sees or stores it."))):
            subprocess.run([*pm.split(), *apt]); ruta_nueva(); falta = [p for p in falta if not shutil.which(p)]
    if falta:
        apt = [PAQUETES.get(p, p) for p in falta if p not in ("nvidia-smi", "docker")]
        raise Error(_("primero falta: ", "install first: ") + ", ".join(falta) + (f"\n  {gestor()} {' '.join(apt)}" if apt else "") + ("\n  NVIDIA: https://ubuntu.com/server/docs/nvidia-drivers-installation" if "nvidia-smi" in falta else "") + ("\n  Docker: https://docs.docker.com/engine/install/" if "docker" in falta else ""))
    total, nec = cuenta(chat, opciones, not c)[2:]; hay = libre(DATOS)
    if nec > hay: raise Error(_(f"no alcanza el disco: hacen falta hasta {nec:.0f} GiB en {DATOS} y hay {hay:.0f}. Elige menos cosas.", f"not enough disk: up to {nec:.0f} GiB are needed in {DATOS} and there are {hay:.0f}. Choose fewer things."))
    acepta = {x.strip() for x in args.accept.split(",")}
    for p in dict.fromkeys(OPCIONES[o][5] for o in nuevas if OPCIONES[o][5]):
        if p in acepta: continue
        print("\n" + PERMISOS[p][0 if ES[0] else 1] + "\n  " + PERMISOS[p][2])
        if not habla: print(f"error: read it and pass --accept {p}", file=sys.stderr); return 2
        if not si(_("¿Lo aceptas?", "Do you accept it?")): opciones = [o for o in opciones if OPCIONES[o][5] != p or o in ya]; print(_("De acuerdo: no se instala.", "All right: it will not be installed."))

    print(_("\nSe va a instalar:", "\nThis will be installed:")); print("  -", _("Chat", "Chat"), chat or c.get("model_path", ""))
    for o in opciones: print("  -", OPCIONES[o][0 if ES[0] else 1], _("(ya está)", "(already there)") if o in ya else "")
    for m in modelos_de(chat, opciones):
        if not modelos.instalado(m): print(f"      {m}: {modelos.LISTA[m]['origen']} ({modelos.LISTA[m]['licencia']})")
    if args.dry_run: return 0
    if habla and not si(_(f"Se descargará de esas fuentes oficiales (ocupará {total:.1f} GiB). ¿Empiezo?", f"It will be downloaded from those official sources (it will take {total:.1f} GiB). Start?")): print(_("No se cambió nada.", "Nothing was changed.")); return 1
    try: fallas = instala(chat, opciones, c, args)
    except Error as e:
        if not habla: raise
        print(f"\nerror: {e}\n\n" + color(AVISO_WEB[0 if ES[0] else 1], "1;33"), file=sys.stderr)
        if not si(_("No arrancó en esta computadora. ¿Usar Velanovus Web en su lugar?", "It did not start on this computer. Use Velanovus Web instead?")): return 1
        instala_web(config(), args)
        print(color(_("\nListo: conectado a Velanovus Web.", "\nDone: connected to Velanovus Web."), "1;32")); return 0
    if fallas: print(_(f"\nFuncionó, menos esto: {', '.join(fallas)}. Vuelve a correr {orden('setup')} para reintentar.", f"\nIt works, except for: {', '.join(fallas)}. Run {orden('setup')} again to retry."), file=sys.stderr); return 1
    if args.no_start: print(color(_(f"\nListo. Arráncalo con {orden('start')}", f"\nDone. Start it with {orden('start')}"), "1;32"))
    else:
        url = f"http://{config().get('listen', '127.0.0.1:8090')}"; print(color(_(f"\nListo. Ábrelo en {url}", f"\nDone. Open it at {url}"), "1;32"))
        if NT and teclado(): script("open")
        elif teclado() and (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) and shutil.which("xdg-open"): subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(_(f"Después: {orden('status')} · {orden('stop')} · {orden('start')} · {orden('setup')} para añadir o quitar cosas", f"Later: {orden('status')} · {orden('stop')} · {orden('start')} · {orden('setup')} to add or remove things")
          + (_(f" · {orden('update')} para la versión nueva", f" · {orden('update')} for the newest version") if RAIZ.startswith(os.path.join(DATOS, "app", "")) else ""))
    return 0

if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    try: sys.exit(main(sys.argv[1:]))
    except Error as e: print(f"\nerror: {e}", file=sys.stderr); sys.exit(1)
    except KeyboardInterrupt: print(_("\nInterrumpido. Al repetir el comando sigue donde iba.", "\nInterrupted. Run the command again to continue."), file=sys.stderr); sys.exit(130)
