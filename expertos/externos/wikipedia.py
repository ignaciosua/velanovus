# Wikipedia sin internet: la introducción de cada artículo, en una base con índice de texto (scripts/models get wikipedia_es). No es un experto del plan: el chat la consulta.
import html, os, re, sqlite3, sys, unicodedata
LARGO = 1200
VACIAS = set("""el la los las un una unos unas de del al a en y o u que quien quienes cual cuales cuando cuanto cuantos cuanta cuantas como donde
por para con sin sobre es son fue fueron era ser esta estan estuvo hay me te se le lo mi tu su sus mas muy ya dime dame explicame sabes puedes
the a an of in on and or is are was were who what which when where how many much did does do tell me about please año ano""".split())

def _plano(t):
    return unicodedata.normalize("NFKD", t.lower()).encode("ascii", "ignore").decode()

def _limpio(h):
    t = html.unescape(re.sub(r"(?s)<[^>]+>", " ", h))
    t = re.sub(r"\[\s*(\d+|nota \d+)\s*\]", "", t)
    return re.sub(r" ([,.;:)])", r"\1", re.sub(r"\s+", " ", t.replace("\ufeff", ""))).strip()

def texto_html(h, largo=LARGO):
    h = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", h)
    ps = [x for x in (_limpio(p) for p in re.findall(r"(?is)<p\b[^>]*>(.*?)</p>", h)) if x]
    ficha = []
    for fila in re.findall(r"(?is)<tr\b[^>]*>(.*?)</tr>", h):
        th, td = re.search(r"(?is)<th\b[^>]*>(.*?)</th>", fila), re.search(r"(?is)<td\b[^>]*>(.*?)</td>", fila)
        if th and td and len(v := _limpio(td[1])) < 120 and (k := _limpio(th[1]).lstrip("• ")): ficha.append(f"{k}: {v}")
    t = "\n".join(ps)[:largo]
    return (t + ("\nFicha: " + "; ".join(ficha))[:largo // 2] if ficha else t).strip()

def consulta(msg):
    ps = [p for p in re.findall(r"\w+", _plano(msg)) if len(p) > 1 and p not in VACIAS and (not p.isdigit() or len(p) == 4)]
    return " OR ".join(f'"{p}"' for p in dict.fromkeys(ps))[:500]

_db = {}
def _ruta(idioma): import modelos; return modelos.ruta(f"wikipedia_{idioma}", "wiki.db")
def _con(idioma):
    if idioma not in _db and os.path.exists(_ruta(idioma)): _db[idioma] = sqlite3.connect(f"file:{_ruta(idioma)}?mode=ro", uri=True, check_same_thread=False)
    return _db.get(idioma)
def por_titulo(nombres, idioma="es"):   # artículos que se llaman justo así, con o sin «(aclaración)»
    if not (con := _con(idioma)): return []
    k = lambda t: " ".join(re.findall(r"\w+", _plano(re.sub(r"\s*\(.*\)$", "", t)))); ks = {k(n) for n in nombres} - {""}
    return [r for n in ks for r in con.execute("SELECT titulo, texto FROM w WHERE w MATCH ? ORDER BY length(titulo) LIMIT 40", (f'titulo : "{n}"',)) if k(r[0]) == n]
def busca(msg, idioma="es", k=3):
    q = consulta(msg)
    if not q: return []
    if not (con := _con(idioma)): return []
    rs = con.execute("SELECT titulo, texto FROM w WHERE w MATCH ? ORDER BY bm25(w, 10.0, 6.0, 1.0) LIMIT ?", (q, k + 10)).fetchall()
    return [r for r in rs if not PORTAL.match(r[0])][:k]
PORTAL = re.compile(r"(Portal|Anexo|Wikipedia|Wikiproyecto|WikiProject|Category|Categoría|Template|Plantilla|Help|Ayuda|Draft|File|Archivo):")

CANDIDATOS = 50
def reordena(msg, rs, vec, k):   # hibrida: los candidatos por palabras se reordenan por significado (e5: consulta contra titulo + inicio del texto)
    if not rs: return rs
    import numpy as np
    q = np.asarray(vec([msg], "consulta"), np.float32)[0]
    V = np.asarray(vec([f"{t}. {x[:500]}" for t, x in rs], "pasaje"), np.float32)
    s = V @ q; orden = {i: p for p, i in enumerate(np.argsort(-s))}; return [rs[i] for i in sorted(range(len(rs)), key=lambda i: -(1 / (60 + i) + 1 / (60 + orden[i])))[:k]]   # fusión por lugares (RRF)

def referencia(msg, idioma="es", k=3, largo=700, vec=None):
    n = CANDIDATOS if vec else k
    rs = busca(msg, idioma, n) or (busca(msg, "en", n) if idioma != "en" else [])
    if vec:
        try: rs = reordena(msg, rs, vec, k)
        except Exception: rs = rs[:k]   # sin vectores a tiempo (GPU ocupada): el orden por palabras
    return "\n\n".join(f"### {t}\n{x[:largo]}" for t, x in rs)

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    h = "<head><title>x</title></head><p>El <b>ajolote</b> es un anfibio<sup>[1]</sup> de México .</p><table><tr><th>Reino</th><td>Animalia</td></tr></table>"; assert texto_html(h) == "El ajolote es un anfibio de México.\nFicha: Reino: Animalia", texto_html(h)
    assert consulta("¿Quién fue Benito Juárez?") == '"benito" OR "juarez"'
    if _con("es"): r = busca("¿quién fue Benito Juárez?"); assert "Benito Juárez" in r[0][0] and por_titulo(["Puebla de Zaragoza", "Oaxaca de Juárez"]), r[0]
    print("ok wikipedia")
