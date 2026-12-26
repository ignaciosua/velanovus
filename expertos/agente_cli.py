"""velanovus agente: el agente en carpetas desde la terminal. Habla con el servidor local
igual que la página agente.html: mismos modos, mismas preguntas antes de cambiar, mismo deshacer.
Solo biblioteca estándar."""
import argparse, http.client, http.cookiejar, json, os, re, sys, urllib.error, urllib.parse, urllib.request

_lang_cfg = os.environ.get("VELANOVUS_LANGUAGE", "").lower()
_lang_env = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "").lower()
ES = _lang_cfg == "es" or (_lang_cfg != "en" and _lang_env.startswith("es"))
GIT = "winget install Git.Git" if os.name == "nt" else "sudo apt install git"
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
        self.token = ""

    def entra(self):   # la misma identidad en cada uso de la terminal, para que su memoria siga (como la cookie de la página)
        f = os.path.join(os.environ.get("XDG_STATE_HOME") or os.path.expanduser("~/.local/state"), "velanovus", "agente-cliente")
        try:
            with open(f) as x:
                self.token = x.read().strip()
        except OSError:
            pass
        nuevo = self.json("/v1/sesion", {})["cliente"]
        if nuevo != self.token:
            os.makedirs(os.path.dirname(f), exist_ok=True)
            with open(os.open(f, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as x:
                x.write(nuevo)
            self.token = nuevo

    def pide(self, ruta, dato=None, timeout=30, metodo=None):
        r = urllib.request.Request(self.url + ruta, method=metodo or ("POST" if dato is not None else "GET"),
                                   data=None if dato is None else json.dumps(dato).encode(),
                                   headers={"Content-Type": "application/json", **({"X-Cliente": self.token} if self.token else {})})
        return self.op.open(r, timeout=timeout)

    def json(self, ruta, dato=None, metodo=None):
        try:
            with self.pide(ruta, dato, metodo=metodo) as r:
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

ICONO = {"listar": "📂", "leer": "📄", "buscar": "🔎", "explorar": "🔭", "escribir": "✏️", "editar": "✏️",
         "mover": "↪️", "borrar": "🗑️", "ejecutar": "▶️",
         "recordar": "🧠", "habilidad": "📘", "plan": "🗒️", "experto": "🧩", "avanza": "🗺️", "pagina": "🌐"}


def resumen(p):
    a = p.get("args") or {}
    if p["herramienta"] == "explorar":
        obj = (f"{a['ruta']}: " if a.get("ruta") else "") + (a.get("pregunta") or "")
    elif p["herramienta"] == "leer" and (a.get("desde") or a.get("hasta")):
        obj = f"{a.get('ruta', '')}:{a.get('desde') or 1}-{a.get('hasta') or ''}"
    else:
        obj = a.get("ruta") or a.get("comando") or a.get("patron") or a.get("nota") or a.get("nombre") or a.get("pedido") or (f"{a.get('de')} → {a.get('a')}" if "de" in a else "")
    return f"{ICONO.get(p['herramienta'], '•')} {p['herramienta']} {obj}".rstrip()


def muestra_diff(d):
    for l in (d or "").splitlines():
        print(color("32", l) if l.startswith("+") else color("31", l) if l.startswith("-") else color("2", l))


def pregunta(p, leer=input):
    opciones = t("[a]plicar  [r]echazar", "[a]pply  [r]eject")
    if p["herramienta"] == "ejecutar":
        opciones += t("  [s]iempre las descargas de repositorios conocidos", "  [s] always allow downloads from known package repositories") if (p.get("args") or {}).get("red") \
            else t("  [s]iempre este comando aquí", "  [s] always allow this command here")
    while True:
        r = leer(f"{opciones} › ").strip().lower()[:1]
        if r in ("a", "r") or (r == "s" and p["herramienta"] == "ejecutar"):
            return {"id": p["id"], "aprobado": r != "r", "siempre": r == "s"}


def turno(cli, carpeta, modo, mensajes, puntos, leer=input, estado=None):
    """Un turno: manda la conversación, muestra pasos y responde las preguntas. Devuelve la conversación nueva."""
    try:
        resp = cli.pide("/v1/agente", {"carpeta": carpeta, "modo": modo, "mensajes": mensajes, "sesion": (estado or {}).get("sesion", "")}, timeout=None)
    except urllib.error.HTTPError as e:
        print(color("31", "error: " + error_de(e)))
        return mensajes
    final, sesion = mensajes, resp.headers.get("X-Sesion", "")
    if estado is not None and sesion:
        estado["sesion"] = sesion
    try:
        return sigue(cli, resp, final, puntos, leer, estado)
    except (KeyboardInterrupt, EOFError):   # el trabajo vive en el servidor: hay que decirle que pare
        cli.json("/v1/agente/detener", {"sesion": sesion})
        raise


def sigue(cli, resp, final, puntos, leer, estado):
    with resp:
        for nombre, d in eventos(resp):
            if nombre == "paso":
                est = d["estado"]
                if est == "pregunta":
                    print(color("33", "? " + resumen(d)))
                    if d.get("aviso"):
                        print(color("31", "  " + d["aviso"]))
                    muestra_diff(d.get("diff"))
                    cli.json("/v1/agente/responde", pregunta(d, leer))
                elif est == "hecho":
                    print(color("2", "  " + resumen(d)))
                    if d["herramienta"] == "plan":
                        print(color("2", d.get("resultado", "")))
                    if d.get("punto") and d["herramienta"] not in ("listar", "leer", "buscar", "explorar"):
                        puntos.append(d["punto"])
                elif est == "error":
                    print(color("31", f"  {resumen(d)}: {d.get('resultado', '')}"))
                elif est == "pendiente":
                    print(color("33", f"  {resumen(d)}: " + t("te lo pregunto al final", "will ask at the end")))
                else:
                    print(color("31", f"  {resumen(d)}: " + {"negado": t("no permitido", "not allowed"),
                                                             "rechazado": t("rechazado", "rejected")}.get(est, est)))
            elif nombre == "contexto":
                print(color("2", t("📄 Uso las instrucciones de AGENTS.md de esta carpeta.", "📄 Using the instructions in this folder's AGENTS.md.")))
            elif nombre == "revision":
                if d["ok"]:
                    print(color("32", "✅ " + t("comprobado", "checked") + (f" · {d['prueba']}" if d.get("prueba") else "")))
                elif d.get("sigue"):
                    print(color("2", "🔍 " + t("Lo revisé y le falta algo; sigo: ", "I checked it and something is missing; continuing: ") + d["falta"]))
                else:
                    print(color("33", "⚠️ " + t("terminado, sin poder comprobarlo del todo", "finished, but not fully checked") + (f": {d['falta']}" if d.get("falta") else "")))
            elif nombre == "hoja":
                print("🗺️  " + t("Hoja de ruta", "Roadmap") + (color("2", " · " + t("cambió porque: ", "changed because: ") + d["cambio"]) if d.get("cambio") else ""))
                for p in d["pasos"]:
                    print(color("2" if p.get("hecho") else "0", f"  {'✓' if p.get('hecho') else '·'} {p['id']}. {p['haz']}" + (f"  📘 {p['con']}" if p.get("con") else "")))
            elif nombre == "guia":
                print(color("2", "🧭 " + t("Sigo una guía: ", "Following a guide: ") + d["nombre"]))
            elif nombre == "atoron":
                print(color("2", "🔀 " + t("Cambio de estrategia.", "Changing strategy.")))
            elif nombre == "alto":
                print(color("33", "⏸️ " + t("Me detuve antes de terminar.", "I stopped before finishing.")))
            elif nombre == "compactado":
                print(color("2", "🗜️ " + t(d["texto"], "I summarized the earlier part of this conversation so the model's memory does not fill up.")))
            elif nombre == "texto":
                print("\n" + formato(d["texto"]) + "\n")
            elif nombre == "error":
                print(color("31", "error: " + d["error"]))
            elif nombre == "fin":
                final = d.get("mensajes") or mensajes
                if estado is not None:
                    estado["sesion"], estado["punto"] = d.get("sesion", ""), d.get("punto") or estado.get("punto", "")
    return final


AYUDA = t("/modo MODO  cambia el modo (planear, preguntar, editar, auto)\n/deshacer   deshace el último cambio; /deshacer todo, lo del último pedido\n"
          "/nueva      empieza otra conversación (velanovus -c retoma la última)\n/memoria    lo que Velanovus recuerda de ti (/memoria on|off)\n/lecciones  lo que aprendió en esta carpeta (/lecciones borrar)\n/salir      termina (también Ctrl+D)",
          "/modo MODE  change the mode (planear, preguntar, editar, auto)\n/deshacer   undo the last change; /deshacer todo undoes the whole last request\n"
          "/nueva      start a new conversation (velanovus -c resumes the last one)\n/memoria    what Velanovus remembers about you (/memoria on|off)\n/lecciones  what it learned in this folder (/lecciones clear)\n/salir      quit (also Ctrl+D)")


def main(argv=None, leer=input):
    ap = argparse.ArgumentParser(prog="velanovus agente", description=t(
        "El agente en carpetas desde la terminal.", "The folder agent from the terminal."))
    ap.add_argument("carpeta", nargs="?", default=".")
    ap.add_argument("--modo", choices=MODOS)
    ap.add_argument("-c", "--continuar", action="store_true", help=t("retoma la última conversación de esta carpeta", "resume the last conversation in this folder"))
    ap.add_argument("--url", required=True)
    a = ap.parse_args(argv)

    if not os.path.isdir(a.carpeta):
        raise SystemExit(t(f"error: {a.carpeta} no es una carpeta", f"error: {a.carpeta} is not a folder"))
    real = os.path.realpath(a.carpeta)
    if real in (os.path.dirname(real), os.path.realpath(os.path.expanduser("~"))):   # el servidor tampoco las acepta: todo tu disco o toda tu carpeta personal
        raise SystemExit(t(f"El agente trabaja dentro de una carpeta de proyecto, no en {real}. Entra a una: cd ~/mi-proyecto && velanovus",
                           f"The agent works inside a project folder, not in {real}. Go into one: cd ~/my-project && velanovus"))
    cli = Cliente(a.url)
    try:
        cli.entra()
    except urllib.error.URLError:
        raise SystemExit(t("Velanovus no está corriendo: velanovus start", "Velanovus is not running: velanovus start"))
    info = cli.json("/v1/agente")
    if info.get("web"):
        raise SystemExit(t("Conectado a Velanovus Web: el agente en carpetas solo funciona en modo privado, porque tus archivos no se mandan a velanovus.com. Para volver a privado: velanovus setup",
                           "Connected to Velanovus Web: the folder agent only works in private mode, because your files are not sent to velanovus.com. To go back to private: velanovus setup"))
    k = next((c for c in info.get("carpetas") or [] if os.path.realpath(c["ruta"]) == real), None)
    if not k:
        print(t(f"{real} todavía no está permitida para el agente. ¿Cuánto decide solo aquí?\n"
                "  1  Autónomo (recomendado): trabaja hasta terminar y lo comprueba; pregunta lo que no se pueda deshacer o salga a internet\n"
                "  2  Me consulta los cambios\n  3  Solo propone",
                f"{real} is not allowed for the agent yet. How much does it decide on its own here?\n"
                "  1  Autonomous (recommended): works until done and checks; asks about what cannot be undone or goes to the internet\n"
                "  2  Asks me about changes\n  3  Only proposes"))
        r = leer(t("1, 2, 3, o Enter para salir › ", "1, 2, 3, or Enter to quit › ")).strip()
        nuevo = {"1": "auto", "2": "preguntar", "3": "planear"}.get(r)
        if not nuevo:
            return 1
        cs = cli.json("/v1/agente/carpeta", {"ruta": real, "modo": nuevo})["carpetas"]
        k = next(c for c in cs if os.path.realpath(c["ruta"]) == real)
    if not info.get("git"):
        print(t(f"aviso: falta git, así que el agente no puede hacer cambios ({GIT})",
                f"warning: git is missing, so the agent cannot make changes ({GIT})"))
    modo = a.modo or k.get("modo") or "preguntar"
    print(color("1", f"Velanovus · {k['ruta']} · {t('modo', 'mode')} {modo}") + color("2", "   /ayuda"))
    mensajes, puntos, estado = [], [], {"sesion": ""}
    if a.continuar:
        base = "/v1/agente/sesiones?carpeta=" + urllib.parse.quote(k["ruta"])
        ls = cli.json(base).get("sesiones") or []
        if not ls:
            print(t("No hay conversaciones guardadas en esta carpeta: empiezo una nueva.", "No saved conversations in this folder: starting a new one."))
        else:
            estado["sesion"], mensajes = ls[0]["id"], cli.json(base + "&id=" + ls[0]["id"]).get("mensajes") or []
            print(color("2", t("Continúo: ", "Resuming: ") + ls[0]["titulo"]))
            ultimo = next((m["content"] for m in reversed(mensajes) if m.get("role") == "assistant" and m.get("content")), "")
            if ultimo:
                print(formato(ultimo) + "\n")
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
            mensajes, puntos, estado = [], [], {"sesion": ""}
            print(t("conversación nueva", "new conversation"))
        elif linea.split()[0] == "/memoria":
            arg = linea[8:].strip()
            m = cli.json("/v1/memoria", {"activa": arg in ("on", "si", "sí")} if arg in ("on", "off", "si", "sí", "no") else None)
            print(t("memoria ", "memory ") + ("on" if m["activa"] else "off") + f" · {len(m['notas'])} " + t("notas", "notes"))
            for n in m["notas"][-10:]:
                print(color("2", "  - " + n["texto"]))
        elif linea.startswith("/modo"):
            m = linea[5:].strip()
            if m in MODOS:
                modo = m
                print(t("modo ", "mode ") + modo)
            else:
                print(" | ".join(MODOS))
        elif linea == "/lecciones" or linea.startswith("/lecciones "):
            q = "/v1/agente/lecciones?carpeta=" + urllib.parse.quote(k["ruta"])
            if linea.split()[1:] in (["borrar"], ["clear"]):
                cli.json(q, metodo="DELETE")
            for l in cli.json(q)["lecciones"]:
                print(f"- {l['cuando']}: {l['haz']}")
        elif linea in ("/deshacer todo", "/deshacer all"):
            if not estado.get("punto"):
                print(t("no hay cambios que deshacer", "nothing to undo"))
                continue
            cli.json("/v1/agente/deshacer", {"carpeta": k["ruta"], "punto": estado.pop("punto")})
            puntos.clear()
            print(t("deshecho", "undone"))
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
                mensajes = turno(cli, k["ruta"], modo, mensajes + [{"role": "user", "content": linea}], puntos, leer, estado)
            except KeyboardInterrupt:
                print(color("2", t("\n(detenido)", "\n(stopped)")))
            except EOFError:   # se acabó la entrada con una pregunta abierta: nadie la aprobó
                print(color("2", t("\n(detenido)", "\n(stopped)")))
                return 0
            except (OSError, http.client.HTTPException):
                print(color("31", t("se perdió la conexión con Velanovus; revisa «velanovus status» y continúa con «velanovus -c»",
                                    "lost the connection to Velanovus; check “velanovus status” and resume with “velanovus -c”")))
                return 1


if __name__ == "__main__":
    sys.exit(main())
