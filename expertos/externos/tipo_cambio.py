# Experto EXTERNO tipo_cambio: FIX de Banxico, Banco Central Europeo y FloatRates. Solo se bajan sus tablas del día; tu consulta no sale del equipo.
import datetime as dt, html, json, os, re, sys, unicodedata
DESCRIPCION = ("Tipo de cambio y conversion de monedas (dolar, euro, peso y ~150 mas) con los tipos oficiales del dia: el FIX de Banxico para dolar y peso, "
               "el Banco Central Europeo para las demas. Precio del dolar hoy, cuantos pesos son 100 euros, cuanto vale el yen.")
ENTRADA = {"de": "moneda de origen: codigo ISO ('USD') o nombre ('dolares', 'euros', 'yenes')",
           "a": "moneda destino (opcional, 'MXN')", "cantidad": "cuanto convertir (opcional, 1)"}
SALIDA = "dict: de, a, cantidad, resultado, tipo (1 de = tipo a), fuente, fecha del dato y un texto corto"
POR_ELEMENTO = False
NOMBRES = {
    "dolar": "USD", "dolar americano": "USD", "dolar estadounidense": "USD", "dolar de estados unidos": "USD", "verde": "USD", "euro": "EUR", "peso": "MXN", "peso mexicano": "MXN",
    "libra": "GBP", "libra esterlina": "GBP", "yen": "JPY", "yuan": "CNY", "renminbi": "CNY", "franco suizo": "CHF", "dolar canadiense": "CAD", "dolar australiano": "AUD",
    "real": "BRL", "real brasileno": "BRL", "peso argentino": "ARS", "peso colombiano": "COP", "peso chileno": "CLP", "sol": "PEN", "sol peruano": "PEN", "peso uruguayo": "UYU",
    "quetzal": "GTQ", "colon": "CRC", "colon costarricense": "CRC", "bolivar": "VES", "boliviano": "BOB", "guarani": "PYG", "peso dominicano": "DOP", "peso cubano": "CUP",
    "lempira": "HNL", "cordoba": "NIO", "balboa": "PAB", "won": "KRW", "rupia": "INR", "rupia india": "INR", "rublo": "RUB", "lira": "TRY", "lira turca": "TRY",
    "corona sueca": "SEK", "corona noruega": "NOK", "corona danesa": "DKK", "zloty": "PLN", "rand": "ZAR", "shekel": "ILS", "dolar de hong kong": "HKD",
    "dolar de singapur": "SGD", "dolar neozelandes": "NZD", "baht": "THB", "dirham": "AED", "riyal": "SAR", "bitcoin": None}
NOMBRE_ISO = {"USD": "dólar", "EUR": "euro", "MXN": "peso mexicano"}

def norm(s): return re.sub(r"\s+", " ", "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")).strip()

def iso(x):
    import itertools
    s = re.sub(r"^(el|la|los|las|un|una)\s+", "", norm(x).replace("$", "").strip(" ."))
    if s in NOMBRES: return NOMBRES[s]
    if re.fullmatch(r"[a-z]{3}", s): return s.upper()
    formas = [{w, w[:-1] if w.endswith("s") else w, w[:-2] if w.endswith("es") else w} for w in s.split()]   # cada palabra en singular o tal cual
    for c in itertools.product(*formas):
        if " ".join(c) in NOMBRES: return NOMBRES[" ".join(c)]
    raise ValueError(f"no conozco la moneda «{x}»: usa su código (USD, EUR, JPY…) o su nombre")

def _datos():   # cada fuente por su lado: si una no responde, quedan las otras (o su última copia)
    import internet; out = {}
    for k, f in (("fix", _fix), ("bce", _bce), ("float", _float)):
        try: out[k] = internet.guardado(f"cambio_{k}", 3600, f)[0]
        except PermissionError: raise
        except Exception: out[k] = None
    return out
def _fix():   # tabla: Fecha | FIX | Publicación DOF | Para pagos; el FIX del día sale a las 12:00 (antes: N/E)
    import internet
    t = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", "", internet.pide("https://www.banxico.org.mx/tipcamb/tipCamMIAction.do")[0].decode("latin-1"))))
    fix = [(f"{a}-{m}-{d}", float(v)) for d, m, a, v, _, _ in re.findall(r"(\d{2})/(\d{2})/(\d{4})\s+(N/E|\d+\.\d+)\s+(N/E|\d+\.\d+)\s+(N/E|\d+\.\d+)", t) if v != "N/E"]
    if not fix or not 5 < fix[0][1] < 100: raise ValueError("respuesta rara de Banxico")
    return dict(fecha=fix[0][0], fix=fix[0][1])
def _bce():
    import internet
    x = internet.pide("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml")[0].decode(); f = re.search(r"time=['\"]([\d-]+)", x); tasas = {a: float(b) for a, b in re.findall(r"currency=['\"](\w{3})['\"] rate=['\"]([\d.]+)", x)}
    if not f or not {"USD", "MXN"} <= set(tasas): raise ValueError("respuesta rara del BCE")
    return dict(fecha=f[1], tasas=tasas)
def _float():
    import internet
    j = json.loads(internet.pide("https://www.floatrates.com/daily/mxn.json")[0]); tasas = {v["code"]: float(v["inverseRate"]) for v in j.values()}   # pesos por 1 de cada moneda
    if len(tasas) < 100 or not 5 < tasas["USD"] < 100: raise ValueError("respuesta rara de FloatRates")
    return dict(fecha=dt.datetime.strptime(j["usd"]["date"], "%a, %d %b %Y %H:%M:%S %Z").date().isoformat(), tasas=tasas)

def _mxn(c, d):
    if c == "MXN": return 1.0, None, None
    if c == "USD" and d["fix"]: return d["fix"]["fix"], "FIX de Banxico", d["fix"]["fecha"]
    b = d["bce"]
    if b and (c == "EUR" or c in b["tasas"]) and "MXN" in b["tasas"]: return b["tasas"]["MXN"] / (1 if c == "EUR" else b["tasas"][c]), "Banco Central Europeo", b["fecha"]
    f = d["float"]
    if f and c in f["tasas"]: return f["tasas"][c], "FloatRates", f["fecha"]
    raise ValueError(f"no tengo el tipo de cambio de {c}")

def usa(de, a="MXN", cantidad=1):
    if isinstance(de, (list, tuple)): de = de[0] if de else ""
    if isinstance(a, (list, tuple)): a = a[0] if a else "MXN"
    if isinstance(cantidad, (list, tuple)): cantidad = cantidad[0] if cantidad else 1
    if not str(de or "").strip(): raise ValueError("falta la moneda: ¿de qué moneda quieres el tipo de cambio?")
    x, y = iso(de), iso(a or "MXN")
    if x is None or y is None: raise ValueError("no tengo cotizaciones de criptomonedas")
    try: q = float(str(cantidad).replace(",", "").replace("$", "")) if str(cantidad).strip() else 1.0
    except ValueError: raise ValueError(f"cantidad no válida: «{cantidad}»")
    d = _datos()
    if not any(d[k] for k in ("fix", "bce", "float")): raise RuntimeError("no pude consultar los tipos de cambio; intenta de nuevo en un momento")
    b = d["bce"]
    if {x, y} <= {"EUR"} | set(b["tasas"] if b else ()) and "MXN" not in (x, y) and b:   # dos monedas del BCE: su tipo cruzado, sin pasar por el peso
        t = (b["tasas"][y] if y != "EUR" else 1) / (b["tasas"][x] if x != "EUR" else 1); fuentes = {("Banco Central Europeo", b["fecha"])}
    else:
        (px, fx, dx), (py, fy, dy) = _mxn(x, d), _mxn(y, d); t = px / py; fuentes = {(f, dd) for f, dd in ((fx, dx), (fy, dy)) if f}
    r = q * t; fuente = "; ".join(f"{f} del {dd}" for f, dd in sorted(fuentes))
    nota = " Es el tipo interbancario: en bancos y casas de cambio la venta suele estar unos 3–5 % arriba." if "USD" in (x, y) and "MXN" in (x, y) else ""
    cifra = lambda v: f"{v:,.2f}" if abs(v) >= 1 else f"{v:.4g}"   # 4 cifras significativas bajo 1 (0.9100, 0.005565)
    return dict(de=x, a=y, cantidad=q, resultado=round(r, 6), tipo=round(t, 8), fuente=fuente, nota=nota.strip(),
                texto=f"{cifra(q)} {x} = {cifra(r)} {y}{f' (1 {x} = {cifra(t)} {y})' if q != 1 else ''}. Fuente: {fuente}.{nota}")

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    casos = {"dólares": "USD", "Dolar": "USD", "usd": "USD", "euros": "EUR", "pesos": "MXN", "pesos colombianos": "COP", "yenes": "JPY", "yen": "JPY", "sol": "PEN", "libras esterlinas": "GBP",
             "reales": "BRL", "soles": "PEN", "dólar canadiense": "CAD", "francos suizos": "CHF", "wones": "KRW", "rupias": "INR", "pesos argentinos": "ARS"}
    assert all(iso(k) == v for k, v in casos.items()), {k: iso(k) for k in casos}
    if "--en-vivo" in sys.argv: print(usa("dólares")["texto"], usa("euros", "yenes", 100)["texto"], usa("pesos colombianos", "pesos", 5000)["texto"], sep="\n")
    _datos = lambda: dict(fix=dict(fecha="2026-01-02", fix=20.0), bce=dict(fecha="2026-01-02", tasas={"USD": 1.25, "MXN": 25.0, "JPY": 150.0}), float=dict(fecha="2026-01-01", tasas={"USD": 20.1, "COP": 0.005}))
    assert usa("dólares", "pesos", "1,250")["resultado"] == 25000 and usa("euros", "dólares")["tipo"] == 1.25 and usa("euro", "yenes", 2)["resultado"] == 300 and usa("pesos colombianos", cantidad=1000)["resultado"] == 5
    print("ok tipo_cambio")
