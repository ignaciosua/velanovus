# Experto EXTERNO acciones: precios de Finnhub con TU llave gratuita (ajuste finnhub_key_file). Solo sale el símbolo consultado.
import datetime as dt, json, os, re, sys, unicodedata, urllib.parse
DESCRIPCION = ("Precio de acciones de la bolsa de EE. UU. (Apple, Nvidia, Tesla, Microsoft...) y de empresas mexicanas que cotizan alla (America Movil, FEMSA, Cemex), "
               "y de los indices S&P 500, Nasdaq y Dow Jones: precio, cambio del dia, maximo y minimo, con su equivalente en pesos.")
ENTRADA = {"empresas": "empresa(s) o simbolo(s): 'Apple', 'TSLA', 'America Movil y Cemex'"}
SALIDA = "dict: acciones (simbolo, nombre, precio en USD y en pesos, cambio y % del dia, apertura, maximo, minimo, cierre anterior, hora del dato), fuente, nota y un texto corto"
POR_ELEMENTO = False
EXTRA = {   # cotizan en EE. UU. y la gente las pide; no estan en el S&P 500
    "AMX": "América Móvil", "FMX": "FEMSA", "KOF": "Coca-Cola FEMSA", "CX": "Cemex", "PAC": "Grupo Aeroportuario del Pacífico", "ASR": "Grupo Aeroportuario del Sureste",
    "OMAB": "Grupo Aeroportuario Centro Norte", "TV": "Televisa", "VIST": "Vista Energy", "SIM": "Grupo Simec",
    "TSM": "TSMC", "BABA": "Alibaba", "NU": "Nu Holdings (Nubank)", "MELI": "MercadoLibre", "SONY": "Sony", "TM": "Toyota", "SHOP": "Shopify", "SPOT": "Spotify",
    "ARM": "Arm Holdings", "ASML": "ASML", "NVO": "Novo Nordisk", "SAP": "SAP", "BIDU": "Baidu", "PDD": "PDD (Temu)", "JD": "JD.com", "PBR": "Petrobras", "VALE": "Vale",
    "ITUB": "Itaú Unibanco", "SAN": "Banco Santander", "BBVA": "BBVA", "RIO": "Rio Tinto", "BHP": "BHP", "NTDOY": "Nintendo", "RIVN": "Rivian", "LCID": "Lucid",
    "SNOW": "Snowflake", "RBLX": "Roblox", "COIN": "Coinbase", "HOOD": "Robinhood", "SPY": "S&P 500 (ETF SPY)", "QQQ": "Nasdaq 100 (ETF QQQ)", "DIA": "Dow Jones (ETF DIA)"}
ALIAS = {"google": "GOOGL", "alphabet": "GOOGL", "facebook": "META", "meta": "META", "instagram": "META", "whatsapp": "META", "coca cola": "KO", "coca-cola": "KO", "pepsi": "PEP",
         "mcdonalds": "MCD", "mc donalds": "MCD", "disney": "DIS", "walmart": "WMT", "amazon": "AMZN", "tesla": "TSLA", "microsoft": "MSFT", "netflix": "NFLX", "apple": "AAPL",
         "nvidia": "NVDA", "intel": "INTC", "amd": "AMD", "boeing": "BA", "nike": "NKE", "starbucks": "SBUX", "visa": "V", "mastercard": "MA", "berkshire": "BRK.B",
         "berkshire hathaway": "BRK.B", "jp morgan": "JPM", "jpmorgan": "JPM", "goldman sachs": "GS", "exxon": "XOM", "chevron": "CVX", "pfizer": "PFE", "uber": "UBER",
         "oracle": "ORCL", "ibm": "IBM", "paypal": "PYPL", "salesforce": "CRM", "adobe": "ADBE", "broadcom": "AVGO", "costco": "COST", "home depot": "HD", "ford": "F",
         "general motors": "GM", "gm": "GM", "airbnb": "ABNB", "palantir": "PLTR", "telmex": "AMX", "telcel": "AMX", "oxxo": "FMX", "femsa": "FMX", "nubank": "NU",
         "mercado libre": "MELI", "temu": "PDD", "petrobras": "PBR", "santander": "SAN", "s&p 500": "SPY", "s&p": "SPY", "sp500": "SPY", "nasdaq": "QQQ", "dow jones": "DIA", "dow": "DIA"}
SOLO_BMV = {"walmex", "walmart de mexico", "bimbo", "banorte", "gmexico", "grupo mexico", "cemex cpo", "elektra", "liverpool", "alsea", "peñoles", "penoles", "gruma",
            "kimberly clark de mexico", "televisa cpo", "orbia", "megacable", "volaris"}   # solo en la Bolsa Mexicana (fuera del plan gratuito)
NOTA = "Precio de la bolsa de EE. UU. en dólares, solo informativo, no es recomendación de inversión."
_m = {}

def norm(s): return re.sub(r"\s+", " ", "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")).strip(" .?¿!¡")
def limpio(d): return [w for w in re.sub(r"\b(inc|corp|corporation|co|company|ltd|plc|holdings?|group|sa|sab de cv|de cv|nv|ag|se|class [abc]|the|adr|sponsored|- ?(a|b|cl a|cl b))\b|[.,()]", " ", norm(d)).split() if re.search(r"\w", w)]   # sin guiones sueltos ("corp-class a")

def _llave():
    f = os.environ.get("VELANOVUS_FINNHUB_KEY_FILE", "")
    with open(f, encoding="utf-8") as g: return g.read().strip()
def _get(ruta):
    import internet, urllib.error
    try: return json.loads(internet.pide("https://finnhub.io/api/v1/" + ruta, 60 << 20, 30, **{"X-Finnhub-Token": _llave()})[0])   # la llave en cabecera, no en la URL
    except urllib.error.HTTPError as e: raise RuntimeError("Finnhub rechazó la llave" if e.code in (401, 403) else f"Finnhub respondió {e.code}") from None
def _catalogo():   # los ~10 mil símbolos de las bolsas principales de EE. UU. (sin OTC), una vez por semana
    import internet
    c, t = internet.guardado("finnhub_simbolos", 7 * 86400, lambda: [(x["symbol"], x["description"]) for x in _get("stock/symbol?exchange=US") if x.get("type") in TIPOS and x.get("mic") in BOLSAS])
    if _m.get("t") != t: _m.update(t=t, cat=dict(c), cat_n=[(s, limpio(d)) for s, d in c])
    return _m["cat"]
TIPOS, BOLSAS = {"Common Stock", "ADR", "ETP"}, {"XNYS", "XNAS", "ARCX", "BATS", "XASE"}
def _limpia(texto): return re.sub(r"^(la |las |el |los )?(accion(es)? (de |del )?|precio (de |del )?)?(la |las |el |los )?", "", norm(texto)).strip()
def simbolo(texto):
    cat, t = _catalogo(), _limpia(texto)
    if t in ALIAS: return ALIAS[t]
    if t.upper() in EXTRA or texto.strip().upper() in cat and texto.strip().isupper(): return t.upper() if t.upper() in EXTRA else texto.strip().upper()
    if privada(texto): return None   # "Anthropic" daba un ETF con ese nombre: es una empresa privada, se dice eso
    q = limpio(t); N = [(s, limpio(n)) for s, n in EXTRA.items()] + _m["cat_n"]
    if not q: return None
    mejor = min(((len(w) - len(q), s not in EXTRA, len(s), s) for s, w in N if w[:len(q)] == q), default=None)   # todas las palabras de la consulta, al inicio del nombre
    if mejor: return mejor[3]
    import difflib
    c = difflib.get_close_matches(" ".join(q), ALIAS, n=1, cutoff=0.8) or ([t.upper()] if t.upper() in cat else [])
    return ALIAS.get(c[0], c[0]) if c else None
def precio(s):   # con 5 minutos de copia: el plan gratuito permite 60 consultas por minuto
    import internet
    def baja():
        q = _get(f"quote?symbol={urllib.parse.quote(s)}"); return {k: q[k] for k in ("c", "d", "dp", "h", "l", "o", "pc", "t")} if q.get("t") and q.get("c") else None
    return internet.guardado(f"finnhub_{s}", 300, baja)[0]

PREFIJO = re.compile(r"(?i)^\s*¿?\s*(qu[eé]|cu[aá]l es|cu[aá]nto (vale|cuesta|est[aá]n?)|dame|dime|ver|revisa|a c[oó]mo (est[aá]n?|cotiza))?\s*(el |la |los |las )?"
                     r"(precio|cotizaci[oó]n|valor)?\s*(que tienen?|tienen?|actual(es)?)?\s*(de |del )?(las |la |los |el )?(acci[oó]n(es)?)?\s*"
                     r"(de la bolsa( de (ee\.? ?uu\.?|estados unidos))?)?\s*(de |del )?(las |la |los |el )?")
def _sin_relleno(x): return re.sub(r"(?i)\s+(hoy|ahora|actual(es)?|en la bolsa)\s*$", "", re.sub(r"[?¿!.]", "", PREFIJO.sub("", x, count=1))).strip()
def partes(e):
    if isinstance(e, (list, tuple)): return [_sin_relleno(str(x)) or str(x) for x in e if str(x).strip()]
    return [_sin_relleno(x) or x for x in re.split(r"\s*(?:,|;|\by\b|\be\b|\bvs\.?|\bcontra\b)\s*", str(e or "")) if x.strip()]

PRIVADAS = {"anthropic": "Anthropic", "openai": "OpenAI", "spacex": "SpaceX", "stripe": "Stripe", "bytedance": "ByteDance (dueña de TikTok)", "tiktok": "TikTok (de ByteDance)",
            "shein": "Shein", "databricks": "Databricks", "xai": "xAI", "chatgpt": "OpenAI (ChatGPT)", "claude": "Anthropic (Claude)", "epic games": "Epic Games", "valve": "Valve"}
def privada(e):
    import difflib
    k = re.sub(r"[^a-z0-9 ]", "", norm(e)); m = difflib.get_close_matches(k, PRIVADAS, 1, 0.75) or difflib.get_close_matches(k.replace(" ", ""), PRIVADAS, 1, 0.75)
    return PRIVADAS[m[0]] if m else None
def usa(empresas):
    pedidas = partes(empresas)
    if not pedidas: raise ValueError("falta la empresa: ¿de qué acción quieres el precio?")
    try: sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import tipo_cambio; usd = tipo_cambio.usa("USD")["tipo"]
    except Exception: usd = None
    out, faltan = [], []
    for e in pedidas[:8]:
        s = None if norm(e) in SOLO_BMV else simbolo(e); x = precio(s) if s else None
        if x is None:
            pv = privada(e); faltan.append(e + (" (solo cotiza en la Bolsa Mexicana, que no está en esta fuente)" if norm(e) in SOLO_BMV else f": {pv} es una empresa privada y no cotiza en bolsa" if pv else "")); continue
        x["nombre"] = EXTRA.get(s) or " ".join(limpio(_m["cat"].get(s, s))).title() or s
        hora = dt.datetime.fromtimestamp(x["t"], dt.timezone.utc).astimezone().strftime("%d/%m %H:%M")
        out.append(dict(simbolo=s, nombre=x["nombre"], precio=x["c"], cambio=x["d"], cambio_pct=x["dp"], apertura=x["o"], maximo=x["h"], minimo=x["l"], cierre_anterior=x["pc"],
                        hora=hora, precio_mxn=round(x["c"] * usd, 2) if usd else None))
    if not out: raise ValueError("no encontré la acción de " + ", ".join(f"«{f}»" for f in faltan) + ". Tengo las de las bolsas de EE. UU. (NYSE y Nasdaq); la Bolsa Mexicana no está en esta fuente.")
    lin = [f"{a['nombre']} ({a['simbolo']}): {a['precio']:,.2f} USD ({'+' if a['cambio'] >= 0 else ''}{a['cambio_pct']:.2f} % hoy)"
           + (f", unos {a['precio_mxn']:,.2f} pesos" if a["precio_mxn"] else "") + f"; dato de {a['hora']}." for a in out]
    if faltan: lin.append("No encontré: " + ", ".join(faltan) + ".")
    return dict(acciones=out, faltan=faltan, fuente="Finnhub (bolsa de EE. UU.)", nota=NOTA, texto=" ".join(lin) + f" Fuente: Finnhub. {NOTA}")

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import internet, tipo_cambio
    C = [("AAPL", "APPLE INC"), ("APLE", "APPLE HOSPITALITY REIT INC"), ("NVDA", "NVIDIA CORP"), ("TSLA", "TESLA INC"), ("LLY", "ELI LILLY & CO"), ("KO", "COCA-COLA CO/THE"), ("ANTW", "ANTHROPIC ETF"), ("A", "AGILENT TECHNOLOGIES INC")]
    def _get(r): return [dict(symbol=s, description=d, type="Common Stock", mic="XNAS") for s, d in C] if r.startswith("stock") else dict(c=100.0, d=1.0, dp=1.0, h=101, l=99, o=99, pc=99, t=1767400000)
    internet.guardado = lambda k, d, b: (b(), 0); tipo_cambio.usa = lambda *a: dict(tipo=20.0)
    casos = {"Apple": "AAPL", "la acción de Tesla": "TSLA", "AAPL": "AAPL", "nvidia": "NVDA", "google": "GOOGL", "América Móvil": "AMX", "FEMSA": "FMX", "coca cola": "KO", "Coca-Cola FEMSA": "KOF", "Eli Lilly": "LLY", "el S&P 500": "SPY", "tsmc": "TSM", "nvidea": "NVDA", "Anthropic": None}
    assert {k: simbolo(k) for k in casos} == casos, {k: (simbolo(k), v) for k, v in casos.items() if simbolo(k) != v}
    r = usa("¿a cómo está la acción de Apple y Bimbo?"); assert r["acciones"][0]["precio_mxn"] == 2000 and "Bolsa Mexicana" in r["texto"], r["texto"]; print("ok acciones")
