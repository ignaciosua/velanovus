# Experto EXTERNO lugares: GeoNames en una base local (scripts/models get lugares). Sin internet.
import math, os, re, sqlite3, sys, unicodedata
DESCRIPCION = ("Geografia y lugares, sin internet: donde queda un lugar (ciudad, pueblo, colonia, municipio, parque, montana, playa), en que estado, "
               "municipio y pais esta, su poblacion, altura sobre el nivel del mar y zona horaria; la distancia en linea recta entre dos lugares; "
               "y que poblaciones hay cerca. Muy preciso en Mexico y Estados Unidos (incluye pueblos chicos, colonias y codigos postales).")
ENTRADA = {"lugar": "el lugar como lo dijo el usuario: 'Tepoztlan', 'colonia Roma, CDMX', 'Marfa, Texas', 'CP 06700'",
           "otro": "segundo lugar para la distancia entre los dos (opcional)",
           "cerca": "True para listar las poblaciones cercanas (opcional)", "radio_km": "radio para 'cerca' en km (opcional, 30)",
           "idioma": "idioma de la respuesta (opcional, 'es')"}
SALIDA = "dict: respuesta (texto), lugar (nombre, tipo, municipio, estado, pais, lat, lon, poblacion, altitud_m, zona), distancia_km, cercanos, fuente"
POR_ELEMENTO = False
ALIAS = {"cdmx": "ciudad de mexico", "df": "ciudad de mexico", "distrito federal": "ciudad de mexico", "mexico df": "ciudad de mexico", "nyc": "nueva york",
         "edomex": "toluca", "gdl": "guadalajara", "mty": "monterrey", "la": "los angeles", "sf": "san francisco"}
ESTADOS_MX = {"ciudad de mexico": "09", "cdmx": "09", "df": "09", "distrito federal": "09", "estado de mexico": "15", "edomex": "15", "edo mex": "15",
              "mexico": "15", "nuevo leon": "19", "michoacan": "16", "veracruz": "30", "coahuila": "05", "queretaro": "22", "bcs": "03", "baja california sur": "03"}
# estados de EE. UU. en espanol (GeoNames solo los trae en ingles): "Santa Fe, Nuevo Mexico", "Raleigh, Carolina del Norte"
ESTADOS_US = {"nuevo mexico": "NM", "carolina del norte": "NC", "carolina del sur": "SC", "dakota del norte": "ND", "dakota del sur": "SD", "luisiana": "LA",
              "pensilvania": "PA", "misisipi": "MS", "misisipi": "MS", "misuri": "MO", "hawai": "HI", "nueva york": "NY", "nueva jersey": "NJ", "virginia occidental": "WV",
              "nueva hampshire": "NH", "nuevo hampshire": "NH", "oregon": "OR", "tennessee": "TN", "kansas": "KS", "arkansas": "AR", "michigan": "MI", "minesota": "MN",
              "wisconsin": "WI", "illinois": "IL", "georgia": "GA", "florida": "FL", "texas": "TX", "california": "CA", "arizona": "AZ", "nevada": "NV", "utah": "UT",
              "colorado": "CO", "washington": "WA", "alaska": "AK", "massachusetts": "MA", "maryland": "MD", "virginia": "VA", "ohio": "OH", "indiana": "IN",
              "kentucky": "KY", "alabama": "AL", "oklahoma": "OK", "iowa": "IA", "nebraska": "NE", "montana": "MT", "wyoming": "WY", "idaho": "ID", "maine": "ME",
              "vermont": "VT", "connecticut": "CT", "rhode island": "RI", "delaware": "DE"}
TIPOS = {"PPLC": ("capital del país", "national capital"), "PPLA": ("capital del estado", "state capital"), "PPLA2": ("cabecera municipal", "county seat"),
         "PPL": ("población", "town"), "PPLX": ("colonia o barrio", "neighborhood"), "COL": ("colonia", "neighborhood"), "ADM1": ("estado", "state"),
         "ADM2": ("municipio", "county or municipality"), "PRK": ("parque", "park"), "MT": ("montaña", "mountain"), "PK": ("pico", "peak"),
         "VLC": ("volcán", "volcano"), "BCH": ("playa", "beach"), "ISL": ("isla", "island"), "LK": ("lago", "lake"), "BAY": ("bahía", "bay"),
         "FLLS": ("cascada", "waterfall"), "CNYN": ("cañón", "canyon"), "ANS": ("zona arqueológica", "archaeological site"), "RUIN": ("ruinas", "ruins"),
         "AIRP": ("aeropuerto", "airport"), "MUS": ("museo", "museum"), "HSTS": ("sitio histórico", "historic site"), "MNMT": ("monumento", "monument")}
PESO = {"P": 2.0, "A": 1.5, "Z": 0.5, "L": 1.0, "T": 0.8, "H": 0.6, "S": 0.6}   # a igual nombre, una poblacion gana a un arroyo o una escuela
_m = {}

def norm(s): return re.sub(r"\s+", " ", "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn").replace(".", " ").replace("-", " ")).strip()

def fon(s):   # clave por sonido (espanol de Mexico): "tehuistla" = "tehuixtla", "jalizco" = "jalisco", "guajaca" ~ "oaxaca" no (eso lo ve el parecido)
    s = norm(s).replace("ch", "C")
    for a, b in ((r"gu([ei])", r"G\1"), (r"g([ei])", r"j\1"), (r"qu([ei])", r"k\1"), (r"c([ei])", r"s\1"), (r"[zx]", "s"), (r"[cq]", "k"), ("ll", "y"),
                 (r"y(?=[^aeiou]|$)", "i"), ("h", ""), ("v", "b"), ("w", "u"), ("G", "g"), (r"(.)\1+", r"\1"), (" ", "")):   # sin espacios: "Aguas Calientes" = "Aguascalientes"
        s = re.sub(a, b, s)
    return s

def km(la1, lo1, la2, lo2):
    p = math.pi / 180; a = math.sin((la2 - la1) * p / 2) ** 2 + math.cos(la1 * p) * math.cos(la2 * p) * math.sin((lo2 - lo1) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(a))

def _ruta(): import modelos; return modelos.ruta("lugares", "lugares.sqlite")
def _bd():
    if "bd" not in _m:
        con = sqlite3.connect(f"file:{_ruta()}?mode=ro", uri=True, check_same_thread=False)
        reg = {}
        for t, c, n, k in con.execute("SELECT tipo, codigo, nombre, clave FROM region"): reg.setdefault((t, k), set()).add(c)
        nom = {}
        for t, c, n in con.execute("SELECT tipo, codigo, nombre FROM region WHERE nombre IS NOT NULL AND tipo != 'en'"): nom.setdefault(c, n)
        _m["bd"] = (con, reg, nom)
    return _m["bd"]

COLS = "id,nombre,lat,lon,pais,adm1,adm2,clase,codigo,pob,elev,zona,cp"
def _filas(con, sql, args): return [dict(zip(COLS.split(","), r)) for r in con.execute(f"SELECT {COLS} FROM l WHERE {sql}", args)]

def _grandes(con):   # claves por sonido de los nombres principales de lugares de >= 20 mil habitantes (~28 mil; 2 s la primera vez, en _m)
    if "grandes" not in _m: _m["grandes"] = [r[0] for r in con.execute("SELECT DISTINCT k.fon FROM k JOIN l ON l.id=k.id WHERE l.pob>=20000 AND k.principal=1")]
    return _m["grandes"]

def _cands(con, nombre, filtro):   # [(fila, principal, como)] con como = 3 exacto, 2 por sonido, 1 parecido
    out = {}   # exacto Y por sonido siempre: "Aguas Calientes" exacto es un pueblito de Guerrero; por sonido tambien sale la ciudad (y gana por poblacion)
    for como, col, v in ((3, "clave", norm(nombre)), (2, "fon", fon(nombre))):
        for i, pr in con.execute(f"SELECT id, max(principal) FROM k WHERE {col}=? GROUP BY id", (v,)): out.setdefault(i, (pr, como))
    fs = {f["id"]: f for f in _filas(con, f"id IN ({','.join(map(str, out))})", ())} if out else {}
    if not any(filtro(f) for f in fs.values()):   # parecido: mismas 3 primeras letras por sonido
        import difflib
        f0 = fon(nombre); ks = [r[0] for r in con.execute("SELECT DISTINCT fon FROM k WHERE fon >= ? AND fon < ?", (f0[:3], f0[:3] + "\uffff"))]
        for k_ in difflib.get_close_matches(f0, ks, n=5, cutoff=0.84):
            for i, pr in con.execute("SELECT id, max(principal) FROM k WHERE fon=? GROUP BY id", (k_,)): out.setdefault(i, (pr, 1))
        if len(f0) >= 6:
            for k_ in difflib.get_close_matches(f0, _grandes(con), n=3, cutoff=0.86):   # grandes sin pedir las mismas 3 letras; gana el de mas poblacion
                for i, pr in con.execute("SELECT k.id, max(k.principal) FROM k JOIN l ON l.id=k.id WHERE k.fon=? AND l.pob>=20000 GROUP BY k.id", (k_,)): out.setdefault(i, (pr, 1))
        fs = {f["id"]: f for f in _filas(con, f"id IN ({','.join(map(str, out))})", ())} if out else {}
    return [(fs[i], pr, como) for i, (pr, como) in out.items() if i in fs]

PREF = r"^(en |la ciudad de |ciudad de (?=\w+ \w)|el puerto de |el pueblo de |la colonia |colonia |col |el municipio de |municipio de |el estado de (?=\w+ \w)|el parque nacional |parque nacional )"
def ubica(texto, pais=None, todo=False):
    con, reg, nomreg = _bd()
    t = norm(texto); parque = t.startswith(("parque nacional", "el parque nacional"))
    m = re.fullmatch(r"(?:c ?p|codigo postal|zip)?\s*(\d{5})", t)
    if m:   # codigo postal de Mexico
        fs = _filas(con, "cp=? AND pais='MX'", (m[1],))
        if not fs: return None
        d = _arma(fs[0], nomreg, fs[0]["nombre"]); d["colonias"] = [f["nombre"] for f in fs][:20]; return d
    t = re.sub(PREF, "", t); t = ALIAS.get(t, t)
    partes = [p.strip() for p in re.split(r",| en (?=[a-z ]+$)", t) if p.strip()]
    if not partes: return None
    ciudad, extra = ALIAS.get(partes[0], partes[0]), [ALIAS.get(e, e) if e not in ("la", "sf") else e for e in partes[1:]]
    if not extra and not con.execute("SELECT 1 FROM k WHERE clave=? LIMIT 1", (ciudad,)).fetchone():   # "Iguala Guerrero", "paris texas": sin coma, al final van estado y pais (solo si el nombre entero no existe: "Ciudad de Mexico")
        w = ciudad.split()
        while len(w) > 1 and not (extra and con.execute("SELECT 1 FROM k WHERE clave=? LIMIT 1", (" ".join(w),)).fetchone()):
            k = next((k for k in (3, 2, 1) if len(w) > k and any((tp, " ".join(w[-k:])) in reg for tp in ("pais", "adm1"))), None)
            if not k: break
            extra.insert(0, " ".join(w[-k:])); w = w[:-k]
        ciudad = " ".join(w) if extra else ciudad
    codigos = [set().union(*(reg.get((tp, e), set()) for tp in ("pais", "adm1", "adm2"))) for e in extra]
    if any(not cs for cs in codigos):
        if not any(c[2] >= 2 for c in _cands(con, ciudad + " " + " ".join(extra), lambda f: True)): return None   # "Atlantis Guerrero", "Santa Fe, Narnia": no inventar por parecido
        ciudad, codigos = ciudad + " " + " ".join(extra), []   # no era estado ni pais: era parte del nombre ("San Jose del Cabo")
    def cumple(f): return all(f["pais"] in cs or f["adm1"] in cs or f["adm2"] in cs or (f["clase"] == "Z" and any(c.startswith(f["adm1"] + ".") for c in cs)) for cs in codigos)
    cs = [c for c in _cands(con, ciudad + " national park", cumple) if cumple(c[0]) and c[0]["clase"] == "L"] if parque else []   # "parque nacional X" antes que una ciudad que se llame igual
    cs = cs or [c for c in _cands(con, ciudad, cumple) if cumple(c[0])]
    if not cs and codigos:
        cs = [(f, 1, 1) for f in _filas(con, "id IN (SELECT id FROM k WHERE clave >= ? AND clave < ?)", (ciudad + " ", ciudad + " ￿")) if cumple(f)]
    if not cs: return None
    def puntos(c):
        f, pr, como = c
        return math.log(f["pob"] + 1) + 3 * pr + 2 * como + PESO.get(f["clase"], 0.5) + (2.5 if pais and f["pais"] == pais else 0) + (4 if f["codigo"] == "PPLC" else 0) \
            + (1.5 if f["codigo"] == "ADM2" else -4 if f["codigo"] == "ADM1" else 0)
    cs.sort(key=puntos, reverse=True)
    if todo: return [_arma(c[0], nomreg, texto) for c in cs[:10]]
    return _arma(cs[0][0], nomreg, texto, sum(1 for c in cs if c[0]["nombre"] == cs[0][0]["nombre"] and c[0]["adm1"] != cs[0][0]["adm1"] and c[0]["clase"] == "P") + 1)

def _arma(f, nomreg, texto, homonimos=1):
    escrito = re.sub(PREF, "", texto.split(",")[0].strip(), flags=re.I).strip()
    n = ES.get(f["nombre"], f["nombre"]); nombre = escrito if norm(escrito) == norm(n) and escrito != n.lower() and len(escrito) > 3 else n   # "París" como lo escribio, si es el mismo
    est = nomreg.get(f["adm1"], ""); est = "Ciudad de México" if f["adm1"] == "MX.09" else "Estado de México" if f["adm1"] == "MX.15" else est
    mun = f["adm2"] if f["clase"] == "Z" else nomreg.get(f["adm2"], "")
    pais = nomreg.get(f["pais"], f["pais"])
    return dict(id=f["id"], nombre=nombre[:1].upper() + nombre[1:], lat=f["lat"], lon=f["lon"], pais=pais, codigo_pais=f["pais"], estado="" if norm(est) == norm(n) else est,
                municipio="" if norm(mun) == norm(n) else mun, estado_real=est, tipo=f["codigo"], poblacion=f["pob"] or None, altitud_m=f["elev"], zona=f["zona"], cp=f["cp"],
                homonimos=homonimos)

def es_lugar(texto, suelto=False):
    t = re.sub(r"(?i)\b(para visitar|para ir|de vacaciones|please|por favor|porfa)\b|[?¿!¡.]", "", texto).strip(" ,")
    if len(t) < 3: return dict(lugar=False, nombre=None)
    L = ubica(t)
    if not L or L["tipo"] in ("COL", "PPLX"): return dict(lugar=False, nombre=None)
    est, pais = norm(L.get("estado_real") or ""), norm(L.get("pais") or "")
    n = re.sub(r"\s+", " ", " ".join(w for w in norm(t).replace(",", " ").split()))
    con_estado = bool(est) and est in n
    for x in (est, pais):
        if x and (r := re.sub(r"\s+", " ", n.replace(x, " ")).strip()): n = r
    m = norm(L["nombre"]); fa, fb = fon(n), fon(m)
    nombre_ok = n and (n in m or m in n) or con_estado and fa and (fa in fb or fb in fa)
    ok = bool(nombre_ok) and (not suelto or L["codigo_pais"] in ("MX", "US") and (len(t.split()) > 1 or (L["poblacion"] or 0) >= 50000))
    return dict(lugar=ok, nombre=L["nombre"] if ok else None)

RE_EN_LUGAR = re.compile(r"(?i)\b(?:estoy en|estoy ena|vivo en|ando en|desde|en|ena|in)\s+([a-záéíóúñü][\w áéíóúñü.,-]{2,40}?)\s*[?¿!.]*$")
def del_mensaje(mensaje):
    m = RE_EN_LUGAR.search(str(mensaje or "").strip())
    if not m: return None
    L = ubica(m[1])
    return ", ".join(x for x in (L["nombre"], L.get("estado_real"), L["pais"]) if x) if L and (L.get("poblacion") or 0) >= 20000 else None

def cercanos(L, radio_km=30, n=8):   # por tamano Y cercania (poblacion / (km + 5)^2): Cuernavaca a 23 km antes que las alcaldias de la CDMX a 45
    con, reg, nomreg = _bd(); g = radio_km / 111; gl = g / max(0.2, math.cos(L["lat"] * math.pi / 180))
    fs = _filas(con, "clase='P' AND pob > 0 AND lat BETWEEN ? AND ? AND lon BETWEEN ? AND ?", (L["lat"] - g, L["lat"] + g, L["lon"] - gl, L["lon"] + gl))
    fs = [(km(L["lat"], L["lon"], f["lat"], f["lon"]), f) for f in fs]
    fs = sorted([x for x in fs if 0.5 < x[0] <= radio_km and norm(x[1]["nombre"]) != norm(L["nombre"])], key=lambda x: -x[1]["pob"] / (x[0] + 5) ** 2)[:n]
    return [dict(nombre=ES.get(f["nombre"], f["nombre"]), km=round(d), poblacion=f["pob"], estado=nomreg.get(f["adm1"], "")) for d, f in fs]
ES = {"Mexico City": "Ciudad de México"}   # GeoNames trae en ingles el nombre principal de la capital

RUMBOS = (("norte", "north"), ("noreste", "northeast"), ("este", "east"), ("sureste", "southeast"), ("sur", "south"), ("suroeste", "southwest"), ("oeste", "west"), ("noroeste", "northwest"))
def rumbo(a, b, en=False):   # de a hacia b
    y = math.sin((b["lon"] - a["lon"]) * math.pi / 180) * math.cos(b["lat"] * math.pi / 180)
    x = math.cos(a["lat"] * math.pi / 180) * math.sin(b["lat"] * math.pi / 180) - math.sin(a["lat"] * math.pi / 180) * math.cos(b["lat"] * math.pi / 180) * math.cos((b["lon"] - a["lon"]) * math.pi / 180)
    return RUMBOS[round(((math.degrees(math.atan2(y, x)) + 360) % 360) / 45) % 8][en]

def _pais_en(codigo):
    if "en" not in _m: _m["en"] = dict(_bd()[0].execute("SELECT codigo, nombre FROM region WHERE tipo='en'"))
    return _m["en"].get(codigo, codigo)
def _donde(L, en):
    est = L["estado"] or (("state of " if en else "estado de ") + L["estado_real"] if L.get("estado_real") and L["tipo"] != "ADM1" and L["codigo_pais"] in ("MX", "US") and L["tipo"] != "PPLC" else "")
    partes = [p for p in (L["municipio"], est, _pais_en(L["codigo_pais"]) if en else L["pais"]) if p]
    return ", ".join(dict.fromkeys(partes))

def wiki_de(L):   # lo que dice Wikipedia de ESE lugar (si está instalada): mismo nombre y menciona su estado, o su país si es un estado o la capital
    import wikipedia
    con, reg, _ = _bd(); est = norm(L.get("estado_real") or ""); est = {"estado de mexico": "mexico"}.get(est, est); pais = norm(L.get("pais") or ""); cods = reg.get(("adm1", est), set())
    ests = {est} | {x for x, c in ESTADOS_US.items() if f"US.{c}" in cods} if est else set()
    ks = {norm(L["nombre"])} | {k for (k,) in con.execute("SELECT clave FROM k WHERE id=? LIMIT 30", (L.get("id"),))}
    def puntos(r):
        t, par = norm(r[1][:700]), re.search(r"\((.*)\)$", r[0]); return 2 * any(e in t for e in ests) + 2 * bool(par and norm(par[1]) in ests) + (pais in t) + ("(" not in r[0]) * 0.5
    rs = [r for r in wikipedia.por_titulo(ks) if any(e in norm(r[1][:700]) for e in ests) or L["tipo"] in ("ADM1", "PPLC") and pais in norm(r[1][:700])]
    if not rs: return None
    t, x = max(rs, key=puntos); return dict(titulo=t, texto=x)

FUENTE = "GeoNames (CC BY 4.0), copia local; colonias y códigos postales de México: SEPOMEX vía GeoNames"
def usa(lugar, otro=None, cerca=False, radio_km=30, idioma="es", zona=None, pais=None):
    en = str(idioma).lower().startswith(("en", "ing"))
    pais = pais or _pais_de_zona(zona)
    L = ubica(str(lugar), pais)
    if not L: return dict(respuesta_en=f"I couldn't find «{lugar}». Try adding the state or country.", lugar=None, fuente=FUENTE,
                          respuesta=f"I couldn't find «{lugar}». Try adding the state or country." if en else f"No encontré «{lugar}». Prueba agregando el estado o el país.")
    out = dict(lugar=L, fuente=FUENTE)
    w = wiki_de(L)
    if w: out["wiki"] = w   # para el parrafo general del chat (lo usa el servidor y lo quita antes de guardar)
    O = ubica(str(otro), pais) if otro else None
    if O: out.update(otro=O, distancia_km=round(km(L["lat"], L["lon"], O["lat"], O["lon"]), 1))
    if cerca: out["cercanos"] = cercanos(L, float(radio_km or 30))
    out["respuesta"], out["respuesta_en"] = _texto(L, O, otro, out, en), _texto(L, O, otro, out, True)
    return out

def _texto(L, O, otro, out, en):
    tipo = TIPOS.get(L["tipo"], ("lugar", "place"))[en]
    if en: r = [f"{L['nombre']} ({tipo}) is in {_donde(L, en)}."]
    else: r = [f"{L['nombre']} ({tipo}) está en {_donde(L, en)}."]
    if L.get("colonias"): r = [(f"Postal code {L['cp']} ({_donde(L, en)}): " if en else f"Código postal {L['cp']} ({_donde(L, en)}): ") + ", ".join(L["colonias"]) + "."]
    elif L["cp"]: r.append(f"Postal code {L['cp']}." if en else f"Código postal {L['cp']}.")
    if L["poblacion"]: r.append(f"Population: about {L['poblacion']:,}." if en else f"Población: unos {L['poblacion']:,} habitantes.")
    if L["altitud_m"] is not None and L["altitud_m"] > -500: r.append(f"Elevation: {L['altitud_m']:,} m above sea level." if en else f"Altura: {L['altitud_m']:,} m sobre el nivel del mar.")
    if L["zona"]: r.append(f"Time zone: {L['zona']}." if en else f"Zona horaria: {L['zona']}.")
    r.append(f"Coordinates: {L['lat']:.4f}, {L['lon']:.4f}." if en else f"Coordenadas: {L['lat']:.4f}, {L['lon']:.4f}.")
    if L["homonimos"] > 1 and not otro: r.append(f"(There are {L['homonimos']} places with that name; I picked the largest. Add the state to choose another.)" if en else
                                                 f"(Hay {L['homonimos']} lugares con ese nombre; elegí el más poblado. Agrega el estado para elegir otro.)")
    if otro and not O: r.append(f"I couldn't find «{otro}»." if en else f"No encontré «{otro}».")
    elif O:
        d = out["distancia_km"]
        r = [f"From {L['nombre']} ({_donde(L, en)}) to {O['nombre']} ({_donde(O, en)}): {d:,.0f} km in a straight line, heading {rumbo(L, O, True)}. By road it is usually 20–40 % more."
             if en else f"De {L['nombre']} ({_donde(L, en)}) a {O['nombre']} ({_donde(O, en)}): {d:,.0f} km en línea recta, hacia el {rumbo(L, O)}. Por carretera suele ser 20–40 % más."]
    if out.get("cercanos"): r.append(("Nearby towns: " if en else "Poblaciones cercanas: ") + "; ".join(f"{c['nombre']} ({c['km']} km)" for c in out["cercanos"]) + ".")
    return " ".join(r)

def _pais_de_zona(zona):
    z = str(zona or "")
    if z in ("America/Mexico_City", "America/Monterrey", "America/Merida", "America/Cancun", "America/Chihuahua", "America/Hermosillo", "America/Mazatlan",
             "America/Tijuana", "America/Matamoros", "America/Ojinaga", "America/Bahia_Banderas", "America/Ciudad_Juarez"): return "MX"
    if z.startswith(("America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles", "America/Phoenix", "America/Anchorage", "Pacific/Honolulu",
                     "America/Detroit", "America/Indiana", "America/Kentucky", "America/Boise")): return "US"
    return None

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for a, b in (("tehuistla", "Tehuixtla"), ("jalizco", "Jalisco"), ("Yucatán", "yucatan"), ("Villahermosa", "biyaermosa")): assert fon(a) == fon(b), (a, b, fon(a), fon(b))
    import modelos
    if not modelos.instalado("lugares"): print("ok lugares (sin la base)"); sys.exit()
    casos = [("Tehuixtla, Morelos", "MX", "Morelos"), ("tehuistla morelos", "MX", "Morelos"), ("Santa Fe, CDMX", "MX", "Ciudad de México"), ("Marfa, Texas", "US", "Texas"), ("Los Cabos", "MX", "Baja California Sur"),
             ("Real de Catorce", "MX", "San Luis Potosí"), ("colonia Roma, CDMX", "MX", "Ciudad de México"), ("Big Sur", "US", "California"), ("parque nacional Big Bend", "US", "Texas"), ("París", "FR", None), ("Paris Texas", "US", "Texas"),
             ("Iguala Guerrero", "MX", "Guerrero"), ("CP 06700", "MX", "Ciudad de México"), ("Nueva York", "US", None), ("Tokio", "JP", None), ("San José, Costa Rica", "CR", None), ("Bombay", "IN", None), ("Santiago de Chile", "CL", None)]
    mal = [(t, L and (L["nombre"], L["estado"], L["codigo_pais"])) for t, p, e in casos for L in [ubica(t)] if not L or L["codigo_pais"] != p or e and L["estado"] != e]; assert not mal, mal
    assert ubica("Atlantis Guerrero") is None and ubica("Santa Fe, Narnia") is None and 270 < usa("Puebla", otro="Oaxaca")["distancia_km"] < 320 and "Morelos" in usa("Tepoztlán", cerca=True)["respuesta"]
    print("ok lugares |", usa("Real de Catorce")["respuesta"])
