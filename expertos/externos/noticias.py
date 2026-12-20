# Experto EXTERNO noticias: canales RSS públicos de medios en español. Se bajan todos enteros: el tema que buscas no sale del equipo.
import datetime as dt, email.utils, html, json, os, re, sys, threading, time, unicodedata
import numpy as np
DESCRIPCION = ("Noticias recientes de medios en espanol (Mexico y el mundo): los titulares de hoy o las notas sobre un tema, con su medio, hora, "
               "un resumen corto y el enlace. Que paso hoy, ultimas noticias de economia, que se sabe del huracan.")
ENTRADA = {"consulta": "tema a buscar (opcional; vacio = lo mas reciente)", "dias": "solo de los ultimos N dias (opcional, 3 si hay tema, 1 si no)"}
SALIDA = "dict: resumen de las notas hecho por el generalista (con [n] = nota n), notas (titulo, resumen, medio, fecha, enlace) de la mas relevante a la menos, y un texto corto"
POR_ELEMENTO = False
FUENTES = [("El País", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/portada"),
           ("El País México", "https://feeds.elpais.com/mrss-s/pages/ep/site/elpais.com/section/mexico/portada"),
           ("BBC Mundo", "https://feeds.bbci.co.uk/mundo/rss.xml"), ("DW", "https://rss.dw.com/xml/rss-sp-all"), ("France 24", "https://www.france24.com/es/rss"),
           ("El Universal", "https://www.eluniversal.com.mx/arc/outboundfeeds/rss/?outputType=xml"), ("La Jornada", "https://www.jornada.com.mx/rss/edicion.xml"),
           ("Infobae", "https://www.infobae.com/arc/outboundfeeds/rss/?outputType=xml"), ("El Financiero", "https://www.elfinanciero.com.mx/arc/outboundfeeds/rss/?outputType=xml"),
           ("El Economista", "https://www.eleconomista.com.mx/rss/ultimas-noticias"), ("Europa Press", "https://www.europapress.es/rss/rss.aspx"),
           ("Noticias ONU", "https://news.un.org/feed/subscribe/es/news/all/rss.xml"), ("Xataka México", "https://www.xataka.com.mx/feedburner.xml")]
GENERICAS = r"\b(noticias?|titulares?|ultim[ao]s?|principales?|recientes?|importantes?|hoy|dia|del|de|la|las|los|el|que|paso|pasa|hay|cuales|son|dime|dame|me|lo|mas|en|el mundo|mundo|actualidad|resumen|novedades)\b"
DIAS_MAX, RESUMEN = 7, 300
DURA = 1800   # media hora entre descargas
PUBLICIDAD = re.compile(r"/escaparate/|/mundo-empresa/|patrocinad|/branded|/publirreportaje|/descubre-y-compra/|/seleccion/|cupon|/ofertas?/|/compras/", re.I)   # secciones pagadas de los medios
_m = {}

def norm(s): return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")
def limpia(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", html.unescape(s or "")))).strip()
def corta(s, n=RESUMEN): return s if len(s) <= n else s[:n].rsplit(" ", 1)[0] + "…"

_candado = threading.Lock()
def _datos():   # notas y sus vectores; solo se calculan los de las notas nuevas
    import internet
    with _candado:
        notas = internet.guardado("noticias", DURA, _baja)[0]; V = _m.setdefault("v", {}); faltan = [x for x in notas if x["enlace"] not in V]
        if faltan: V.update(zip((x["enlace"] for x in faltan), _vec([x["titulo"] + ". " + x["resumen"] for x in faltan], "pasaje")))
        for e in set(V) - {x["enlace"] for x in notas}: del V[e]
        return notas, np.array([V[x["enlace"]] for x in notas], np.float32).reshape(-1, 384)
def _baja():
    import concurrent.futures as cf, internet
    viejas = internet.guardado("noticias", float("inf"), list)[0]; limite = time.time() - DIAS_MAX * 86400; N = {x["enlace"]: x for x in viejas if x["t"] >= limite}; n = 0
    with cf.ThreadPoolExecutor(8) as ex: res = [ex.submit(_lee, m, u) for m, u in FUENTES]
    for r in res:
        try: xs = r.result()
        except PermissionError: raise
        except Exception: continue   # un medio caído no tumba a los demás
        n += 1; N |= {x["enlace"]: x for x in xs if x["t"] >= limite and x["enlace"] not in N}
    if not n: raise OSError("ningún medio respondió")
    return list(N.values())
def _lee(medio, url):
    import internet; return _canal(medio, internet.pide(url)[0])
def _canal(medio, b):
    import xml.etree.ElementTree as ET
    if b"<!ENTITY" in b[:65536]: raise ValueError("XML con entidades")   # «billion laughs»
    hijo = lambda e, *ns: next((c.text or "" for c in e if c.tag.split("}")[-1] in ns), ""); out = []
    for e in ET.fromstring(b).iter():
        if e.tag.split("}")[-1] not in ("item", "entry"): continue
        enlace = (hijo(e, "link") or next((c.get("href") for c in e if c.tag.split("}")[-1] == "link"), None) or "").strip(); f = hijo(e, "pubDate", "published", "updated", "date")
        try: t = email.utils.parsedate_to_datetime(f).timestamp() if "," in f else dt.datetime.fromisoformat(f.replace("Z", "+00:00")).timestamp()
        except Exception: t = time.time()
        titulo = limpia(hijo(e, "title"))
        if titulo and re.match(r"https?://", enlace) and not PUBLICIDAD.search(enlace): out.append(dict(titulo=titulo, resumen=corta(limpia(hijo(e, "description", "summary", "content"))), medio=medio, enlace=enlace, t=min(t, time.time())))
    return out

def _vec(textos, tipo):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import vectores
    return vectores.usa(textos, tipo=tipo, crudo=True)

RESUMIR = ("Eres un editor de noticias. Te doy notas numeradas (titular y resumen de cada medio). Escribe en español un resumen breve SOLO con lo que dicen las notas, "
           "sin inventar ni agregar datos, opiniones o contexto propio. Después de cada dato pon el número de la nota de donde sale entre corchetes, como [1] o [2][3]. "
           "Si las notas no tienen relación con lo que se pidió, dilo en una frase. No uses títulos ni saludos.")
def _resumen(consulta, tema, notas):   # el generalista resume las notas encontradas; si falla, la tarjeta queda solo con las fuentes
    if not notas: return ""
    forma = (f"Lo que se pidió: «{consulta}». Escribe un párrafo de 2 a 4 frases." if tema else
             "Son los titulares más recientes de temas distintos: escribe de 3 a 5 viñetas cortas (una por tema, empezando con «- »).")
    texto = forma + "\n\n" + "\n".join(f"[{i + 1}] {x['titulo']}. {x['resumen']} ({x['medio']}, {x['fecha']})" for i, x in enumerate(notas))
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import llm
        t = llm.uno(RESUMIR, texto, max_tokens=320)
    except Exception: return ""
    t = re.sub(r"\[([^\]\n]+)\]\([^)\s]*\)", r"\1", t); t = re.sub(r"(?i)\b(?:https?://|www\.)\S+", "", t)   # sin enlaces propios: un RSS ajeno podria colar uno en el resumen; los enlaces son solo los de las notas
    return re.sub(r"\[(\d+)\]", lambda m: m[0] if 1 <= int(m[1]) <= len(notas) else "", t).strip()   # sin citas a notas que no existen

def usa(consulta="", dias=None, n=6, resumir=True):
    if isinstance(consulta, (list, tuple)): consulta = " ".join(map(str, consulta))
    if isinstance(dias, (list, tuple)): dias = dias[0] if dias else None
    notas, V = _datos()
    if not notas: raise RuntimeError("no pude consultar los medios; intenta de nuevo en un momento")
    tema = re.sub(r"[^\w ]", " ", re.sub(GENERICAS, " ", norm(consulta or ""))).strip()
    dias = float(dias) if str(dias or "").strip() else (3 if tema else 1)
    ahora = time.time(); edad = np.array([(ahora - x["t"]) / 86400 for x in notas])
    ok = np.where(edad <= dias)[0]
    if not len(ok): ok = np.argsort(edad)[:200]   # lo más nuevo que haya
    if tema:
        s = V[ok].astype(np.float32) @ _vec([consulta], "consulta")[0] - 0.01 * edad[ok]   # parecido, con un empujon a lo reciente (un dia = 0.01)
        orden = ok[np.argsort(-s)]; orden = [i for i, v in zip(orden, np.sort(s)[::-1]) if v >= s.max() - 0.05]   # e5 junta todo en 0.80-0.90: corte relativo a la mejor
    else:   # lo mas importante del dia: las notas que cubren mas medios distintos (como una portada); empate, la mas nueva
        ok = np.array([i for i in ok if not PUBLICIDAD.search(notas[i]["enlace"])])   # las ya guardadas antes del filtro
        S = V[ok].astype(np.float32) @ V[ok].astype(np.float32).T; medio = np.array([notas[i]["medio"] for i in ok])
        cubren = [len(set(medio[S[j] >= 0.90]) - {medio[j]}) for j in range(len(ok))]   # e5 >= 0.90: el mismo hecho contado por otro medio
        orden = [ok[j] for j in sorted(range(len(ok)), key=lambda j: (-cubren[j], edad[ok[j]]))]
        vistos_v = []; o2 = []
        for i in orden:   # sin repetir el mismo hecho
            if all(float(V[i].astype(np.float32) @ V[k].astype(np.float32)) < 0.90 for k in vistos_v): o2.append(i); vistos_v.append(i)
            if len(o2) == n: break
        orden = o2
    vistos, sel = set(), []
    for i in orden:   # el mismo hecho en dos medios: se queda el primero
        k = norm(notas[i]["titulo"])[:60]
        if k not in vistos: vistos.add(k); sel.append(notas[i])
        if len(sel) == n: break
    hora = lambda t: dt.datetime.fromtimestamp(t).strftime("%d/%m %H:%M")
    out = [dict(titulo=x["titulo"], resumen=x["resumen"], medio=x["medio"], fecha=hora(x["t"]), enlace=x["enlace"]) for x in sel]
    texto = "\n".join(f"- {x['titulo']} ({x['medio']}, {x['fecha']}). {x['resumen']} {x['enlace']}" for x in out)
    res = _resumen(consulta, tema, out) if resumir else ""
    return dict(consulta=consulta, resumen=res, notas=out, texto=(res + "\n\nFuentes:\n" if res else (f"Noticias sobre «{consulta}»" if tema else "Lo más reciente") + " (fuente: RSS de cada medio):\n") + texto)

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    if "--en-vivo" in sys.argv: t = time.time(); print(usa(resumir=False)["texto"]); print(f"{time.time() - t:.1f} s"); print(usa("economía de México", resumir=False)["texto"]); sys.exit()
    f = email.utils.formatdate(time.time() - 3600); x = lambda t, d, e: f"<item><title>{t}</title><description>&lt;p&gt;{d}&lt;/p&gt;</description><link>{e}</link><pubDate>{f}</pubDate></item>"
    rss = lambda *i: ("<rss><channel>" + "".join(i) + "</channel></rss>").encode()
    A = _canal("Uno", rss(x("Sismo de 6 grados sacude la costa", "El temblor se sintió en tres ciudades.", "https://a.example/1"), x("Crema en oferta", "Compra ya", "https://a.example/escaparate/2"), x("Malo", "x", "javascript:alert(1)")))
    B = _canal("Dos", rss(x("Un sismo de 6 grados sacude la costa", "El temblor se sintió en tres ciudades.", "https://b.example/1"), x("Gana el equipo local la final de fútbol", "Tres goles en el segundo tiempo.", "https://b.example/2")))
    assert [len(A), len(B)] == [1, 2] and A[0]["resumen"] == "El temblor se sintió en tres ciudades."
    try: _canal("x", b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>'); raise SystemExit("aceptó entidades")
    except ValueError: pass
    import internet; internet.guardado = lambda k, d, b: (A + B, 0)
    r = usa(resumir=False)["notas"]; assert "sismo" in r[0]["titulo"].lower() and len(r) == 2, r   # portada: lo que cuentan más medios, sin repetir
    assert "fútbol" in usa("resultado del partido", resumir=False)["notas"][0]["titulo"]; print("ok noticias")
