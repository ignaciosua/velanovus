"""velanovus agente: el agente en carpetas desde la terminal. Habla con el servidor local
igual que la página agente.html: mismos modos, mismas preguntas antes de cambiar, mismo deshacer.
Solo biblioteca estándar."""
import argparse, http.cookiejar, json, os, re, sys, urllib.error, urllib.request

ES = not os.environ.get("LANG", "").lower().startswith("en")
MODOS = ["planear", "preguntar", "editar", "auto"]


def t(es, en):
    return es if ES else en


def color(c, s):
    return f"\033[{c}m{s}\033[0m" if sys.stdout.isatty() else s


def formato(t):
    """**negritas** y `código` del modelo, con estilos de terminal (sin terminal, el texto tal cual)."""
    if not sys.stdout.isatty():
        return t
    t = re.sub(r"\*\*([^*\n]+)\*\*", lambda m: "\033[1m" + m.group(1).strip() + "\033[22m", t)
    return re.sub(r"`([^`\n]+)`", lambda m: "\033[36m" + m.group(1) + "\033[39m", t)


class Cliente:
    def __init__(self, url):
        self.url = url.rstrip("/")
        self.op = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                                              urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def pide(self, ruta, dato=None, timeout=30):
        r = urllib.request.Request(self.url + ruta, method="POST" if dato is not None else "GET",
                                   data=None if dato is None else json.dumps(dato).encode(),
                                   headers={"Content-Type": "application/json"})
        return self.op.open(r, timeout=timeout)

    def json(self, ruta, dato=None):
        try:
            with self.pide(ruta, dato) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise SystemExit(t("error: ", "error: ") + error_de(e))


def error_de(e):
    try:
        return json.load(e).get("error", str(e))
    except Exception:
        return str(e)


def eventos(resp):
    """SSE: (nombre, dato) por evento."""
    nombre, datos = "", []
    for linea in resp:
        linea = linea.decode().rstrip("\n")
        if linea.startswith("event: "):
            nombre = linea[7:]
        elif linea.startswith("data: "):
            datos.append(linea[6:])
        elif not linea and nombre:
            yield nombre, json.loads("\n".join(datos) or "null")
            nombre, datos = "", []


# --- pasos ---

ICONO = {"listar": "📂", "leer": "📄", "buscar": "🔎", "escribir": "✏️", "editar": "✏️",
         "mover": "↪️", "borrar": "🗑️", "ejecutar": "▶️"}


def resumen(p):
    a = p.get("args") or {}
    obj = a.get("ruta") or a.get("comando") or a.get("patron") or (f"{a.get('de')} → {a.get('a')}" if "de" in a else "")
    return f"{ICONO.get(p['herramienta'], '•')} {p['herramienta']} {obj}".rstrip()


def muestra_diff(d):
    for l in (d or "").splitlines():
        print(color("32", l) if l.startswith("+") else color("31", l) if l.startswith("-") else color("2", l))


def pregunta(p, leer=input):
    opciones = t("[a]plicar  [r]echazar", "[a]pply  [r]eject")
    if p["herramienta"] == "ejecutar":
        opciones += t("  [s]iempre este comando aquí", "  [s] always allow this command here")
    while True:
        r = leer(f"{opciones} › ").strip().lower()[:1]
        if r in ("a", "r") or (r == "s" and p["herramienta"] == "ejecutar"):
            return {"id": p["id"], "aprobado": r != "r", "siempre": r == "s"}


def turno(cli, carpeta, modo, mensajes, puntos, leer=input):
    """Un turno: manda la conversación, muestra pasos y responde las preguntas. Devuelve la conversación nueva."""
    try:
        resp = cli.pide("/v1/agente", {"carpeta": carpeta, "modo": modo, "mensajes": mensajes}, timeout=None)
    except urllib.error.HTTPError as e:
        print(color("31", "error: " + error_de(e)))
        return mensajes
    final = mensajes
    with resp:
        for nombre, d in eventos(resp):
            if nombre == "paso":
                est = d["estado"]
                if est == "pregunta":
                    print(color("33", "? " + resumen(d)))
                    muestra_diff(d.get("diff"))
                    cli.json("/v1/agente/responde", pregunta(d, leer))
                elif est == "hecho":
                    print(color("2", "  " + resumen(d)))
                    if d.get("punto") and d["herramienta"] not in ("listar", "leer", "buscar"):
                        puntos.append(d["punto"])
                elif est == "error":
                    print(color("31", f"  {resumen(d)}: {d.get('resultado', '')}"))
                else:
                    print(color("31", f"  {resumen(d)}: " + {"negado": t("no permitido", "not allowed"),
                                                             "rechazado": t("rechazado", "rejected")}.get(est, est)))
            elif nombre == "texto":
                print("\n" + formato(d["texto"]) + "\n")
            elif nombre == "error":
                print(color("31", "error: " + d["error"]))
            elif nombre == "fin":
                final = d.get("mensajes") or mensajes
    return final


AYUDA = t("/modo MODO  cambia el modo (planear, preguntar, editar, auto)\n/deshacer   deshace el último cambio\n"
          "/nueva      empieza otra conversación\n/salir      termina (también Ctrl+D)",
          "/modo MODE  change the mode (planear, preguntar, editar, auto)\n/deshacer   undo the last change\n"
          "/nueva      start a new conversation\n/salir      quit (also Ctrl+D)")


def main(argv=None, leer=input):
    ap = argparse.ArgumentParser(prog="velanovus agente", description=t(
        "El agente en carpetas desde la terminal.", "The folder agent from the terminal."))
    ap.add_argument("carpeta", nargs="?", default=".")
    ap.add_argument("--modo", choices=MODOS)
    ap.add_argument("--url", required=True)
    a = ap.parse_args(argv)

    if not os.path.isdir(a.carpeta):
        raise SystemExit(t(f"error: {a.carpeta} no es una carpeta", f"error: {a.carpeta} is not a folder"))
    real = os.path.realpath(a.carpeta)
    if real in ("/", os.path.realpath(os.path.expanduser("~"))):   # el servidor tampoco las acepta: todo tu disco o toda tu carpeta personal
        raise SystemExit(t(f"El agente trabaja dentro de una carpeta de proyecto, no en {real}. Entra a una: cd ~/mi-proyecto && velanovus",
                           f"The agent works inside a project folder, not in {real}. Go into one: cd ~/my-project && velanovus"))
    cli = Cliente(a.url)
    try:
        cli.json("/v1/sesion", {})
    except urllib.error.URLError:
        raise SystemExit(t("Velanovus no está corriendo: velanovus start", "Velanovus is not running: velanovus start"))
    info = cli.json("/v1/agente")
    if info.get("web"):
        raise SystemExit(t("Conectado a Velanovus Web: el agente de carpetas solo funciona en modo privado, porque tus archivos no se mandan a velanovus.com. Para volver a privado: velanovus setup",
                           "Connected to Velanovus Web: the folder agent only works in private mode, because your files are not sent to velanovus.com. To go back to private: velanovus setup"))
    k = next((c for c in info.get("carpetas") or [] if os.path.realpath(c["ruta"]) == real), None)
    if not k:
        r = leer(t(f"{real} todavía no está permitida para el agente. ¿La agrego en modo preguntar? [s/N] ",
                   f"{real} is not allowed for the agent yet. Add it in ask mode? [y/N] "))
        if r.strip().lower()[:1] not in ("s", "y"):
            return 1
        cs = cli.json("/v1/agente/carpeta", {"ruta": real})["carpetas"]
        k = next(c for c in cs if os.path.realpath(c["ruta"]) == real)
    if not info.get("git"):
        print(t("aviso: falta git, así que el agente no puede hacer cambios (sudo apt install git)",
                "warning: git is missing, so the agent cannot make changes (sudo apt install git)"))
    modo = a.modo or k.get("modo") or "preguntar"
    print(color("1", f"Velanovus · {k['ruta']} · {t('modo', 'mode')} {modo}") + color("2", "   /ayuda"))
    mensajes, puntos = [], []
    while True:
        try:
            linea = leer("› ").strip()
        except EOFError:
            print()
            return 0
        except KeyboardInterrupt:
            print()
            return 0
        if not linea:
            continue
        if linea in ("/salir", "/exit", "/quit"):
            return 0
        if linea in ("/ayuda", "/help"):
            print(AYUDA)
        elif linea == "/nueva":
            mensajes, puntos = [], []
            print(t("conversación nueva", "new conversation"))
        elif linea.startswith("/modo"):
            m = linea[5:].strip()
            if m in MODOS:
                modo = m
                print(t("modo ", "mode ") + modo)
            else:
                print(" | ".join(MODOS))
        elif linea == "/deshacer":
            if not puntos:
                print(t("no hay cambios que deshacer", "nothing to undo"))
                continue
            cli.json("/v1/agente/deshacer", {"carpeta": k["ruta"], "punto": puntos.pop()})
            print(t("deshecho", "undone"))
        elif linea.startswith("/"):
            print(AYUDA)
        else:
            try:
                mensajes = turno(cli, k["ruta"], modo, mensajes + [{"role": "user", "content": linea}], puntos, leer)
            except KeyboardInterrupt:
                print(color("2", t("\n(detenido)", "\n(stopped)")))


if __name__ == "__main__":
    sys.exit(main())
