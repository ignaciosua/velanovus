# Experto EXTERNO clima: en México, el pronóstico oficial del SMN por municipio; en el resto, el modelo europeo ECMWF (por Open-Meteo).
# A internet solo salen las coordenadas del lugar, redondeadas a ~10 km.
import datetime as dt, json, os, re, sys, unicodedata
import numpy as np
DESCRIPCION = ("Clima y pronostico del tiempo de cualquier ciudad del mundo (temperatura maxima y minima, si va a llover, nubes, viento) para hoy, "
               "manana o los proximos dias. En Mexico usa el pronostico oficial del SMN por municipio; en el resto del mundo, el modelo europeo ECMWF.")
ENTRADA = {"lugar": "ciudad o lugar (str; puede llevar estado o pais: 'Paris, Francia', 'San Jose, Costa Rica')",
           "dia": "que dia (opcional): 'hoy', 'mañana', 'pasado mañana', un dia de la semana ('sabado'), una fecha ('2026-11-20' o '20 de noviembre'), 'ahora'; si no, los proximos dias"}
SALIDA = "dict: lugar resuelto, fuente, hora del dato y por dia: maxima y minima (C), cielo, lluvia (mm y probabilidad si la hay), viento (km/h), mas un texto corto"
POR_ELEMENTO = False
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
ALIAS = {"cdmx": "ciudad de mexico", "df": "ciudad de mexico", "distrito federal": "ciudad de mexico", "nyc": "nueva york", "la": "los angeles",
         "edomex": "toluca", "gdl": "guadalajara", "mty": "monterrey"}

def norm(s): return re.sub(r"\s+", " ", "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn").replace(".", " ")).strip()

def ubica(texto, pais=None):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import lugares
    return lugares.ubica(texto, pais)

# ---------- datos: SMN ----------
def _smn():   # todos los municipios de una vez (330 KB): así tampoco sale qué ciudad preguntaste
    import gzip, internet
    def baja():
        b = internet.pide("https://smn.conagua.gob.mx/tools/GUI/webservices/?method=1", 100 << 20, 60)[0]; d = json.loads(gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b)
        if len(d) < 1000 or not {"tmax", "tmin", "nmun", "lat", "lon"} <= set(d[0]): raise ValueError("respuesta rara del SMN")
        return d
    try: return internet.guardado("smn", 3000, baja)
    except PermissionError: raise
    except Exception: return None

def km(a1, o1, a2, o2): return 6371 * 2 * np.arcsin(np.sqrt(np.sin(np.radians(a2 - a1) / 2) ** 2 + np.cos(np.radians(a1)) * np.cos(np.radians(a2)) * np.sin(np.radians(o2 - o1) / 2) ** 2))

def _dias_smn(L):
    s = _smn() if L["codigo_pais"] == "MX" else None
    if s is None: return None
    d, t = s; xy = np.array([[float(x["lat"]), float(x["lon"])] for x in d]); dist = km(L["lat"], L["lon"], xy[:, 0], xy[:, 1]); j = int(dist.argmin())
    if dist[j] > 20: return None
    mun = (d[j]["idmun"], d[j]["ides"]); filas = sorted((x for x in d if (x["idmun"], x["ides"]) == mun), key=lambda x: int(x["ndia"]))
    dias = [dict(fecha=dt.datetime.strptime(x["dloc"][:8], "%Y%m%d").date().isoformat(), max=float(x["tmax"]), min=float(x["tmin"]), cielo=x["desciel"].lower(),
                 lluvia_mm=float(x["prec"]), prob_lluvia=int(float(x["probprec"])), viento_kmh=float(x["velvien"]), viento_dir=x["dirvienc"].lower()) for x in filas]
    emitido = dt.datetime.fromtimestamp(t, dt.timezone.utc)
    return dict(fuente=f"Servicio Meteorológico Nacional (CONAGUA), municipio de {d[j]['nmun']}, {d[j]['nes']}", dato=emitido.strftime("%Y-%m-%d %H:%M UTC"), dias=dias)

# ---------- datos: ECMWF ----------
def cielo(nubes, mm):
    c = "despejado" if nubes < 20 else "parcialmente nublado" if nubes < 50 else "mayormente nublado" if nubes < 80 else "nublado"
    if mm >= 0.5 and nubes < 50: c = "intervalos de sol y nubes"   # llovio fuera de las horas de sol: "despejado, lluvia" se contradecia
    return c + ("" if mm < 0.5 else ", lluvia ligera" if mm < 5 else ", lluvia" if mm < 20 else ", lluvia fuerte")

def _dias_ecmwf(L):
    import internet; from zoneinfo import ZoneInfo
    la, lo = round(L["lat"], 1), round(L["lon"], 1)
    u = f"https://api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}&hourly=temperature_2m,precipitation,cloud_cover,wind_speed_10m&models=ecmwf_ifs025&timezone=UTC&forecast_days=10"
    try: j, t = internet.guardado(f"ecmwf_{la}_{lo}", 3 * 3600, lambda: json.loads(internet.pide(u)[0])["hourly"])
    except PermissionError: raise
    except Exception: return None
    zona = ZoneInfo(L["zona"] or "UTC"); dias = {}; H = []
    for h, *v in zip(*(j[k] for k in ("time", "temperature_2m", "precipitation", "cloud_cover", "wind_speed_10m"))):
        if None not in v: H.append((dt.datetime.fromisoformat(h).replace(tzinfo=dt.timezone.utc).astimezone(zona), *v)); dias.setdefault(H[-1][0].date(), []).append(H[-1])
    if not H: return None
    out = []
    for d, x in sorted(dias.items()):
        if len(x) < 18 and d != min(dias): continue   # día final cortado
        mm = sum(q[2] for q in x); n = float(np.mean([q[3] for q in x if 7 <= q[0].hour <= 19] or [q[3] for q in x]))
        out.append(dict(fecha=d.isoformat(), max=round(max(q[1] for q in x), 1), min=round(min(q[1] for q in x), 1), cielo=cielo(n, mm), lluvia_mm=round(mm, 1), nubes=round(n), viento_kmh=round(max(q[4] for q in x), 1)))
    a = min(H, key=lambda q: abs((q[0] - dt.datetime.now(dt.timezone.utc)).total_seconds()))
    return dict(fuente="ECMWF IFS (modelo europeo, CC BY 4.0), por Open-Meteo.com", dato=dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), dias=out,
                ahora=dict(hora=a[0].strftime("%Y-%m-%d %H:%M"), temp=a[1], nubes=round(a[3]), viento_kmh=a[4]))

# ---------- que dia ----------
def cual_dia(dia, hoy):
    if not dia: return None
    d = norm(str(dia))
    if d in ("hoy", "ahora", "ahorita", "en este momento"): return hoy
    if d in ("manana", "mañana"): return hoy + dt.timedelta(days=1)
    if "pasado manana" in d: return hoy + dt.timedelta(days=2)
    if "fin de semana" in d or d == "finde": return hoy + dt.timedelta(days=(5 - hoy.weekday()) % 7)   # el sabado que viene (hoy si ya es sabado)
    if m := re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", d): return dt.date(int(m[1]), int(m[2]), int(m[3]))
    if m := re.search(r"(\d{1,2}) de (" + "|".join(norm(x) for x in MESES) + ")", d):
        f = dt.date(hoy.year, [norm(x) for x in MESES].index(m[2]) + 1, int(m[1])); return f if f >= hoy - dt.timedelta(days=1) else f.replace(year=hoy.year + 1)
    for i, n in enumerate(DIAS):
        if norm(n) in d: return hoy + dt.timedelta(days=(i - hoy.weekday()) % 7 or (7 if "proximo" in d or "siguiente" in d else 0))
    return None

def _texto(L, r, dias, ahora):
    s = [f"{L['nombre']}, {L['estado'] + ', ' if L['estado'] else ''}{L['pais']}:"]
    if ahora: s.append(f"ahora ({ahora['hora'][11:]}) {ahora['temp']:.0f} °C, nubes {ahora['nubes']} %.")
    for x in dias:
        f = dt.date.fromisoformat(x["fecha"]); p = f" (probabilidad de lluvia {x['prob_lluvia']} %)" if "prob_lluvia" in x else ""
        s.append(f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month - 1]}: máxima {x['max']:.0f} °C, mínima {x['min']:.0f} °C, {x['cielo']}{p}, viento hasta {x['viento_kmh']:.0f} km/h.")
    return " ".join(s) + f" Fuente: {r['fuente']}; dato de {r['dato']}."

def usa(lugar, dia=None):
    if isinstance(lugar, (list, tuple)): lugar = lugar[0] if lugar else ""
    if isinstance(dia, (list, tuple)): dia = dia[0] if dia else None
    if not str(lugar or "").strip(): raise ValueError("falta el lugar: ¿de qué ciudad quieres el clima?")
    L = ubica(str(lugar))
    if L is None and "," in str(lugar):
        L = ubica(str(lugar).split(",")[0]); L = L if L and (L.get("poblacion") or 0) >= 20000 else None
    if L is None: raise ValueError(f"no encontré «{lugar}»: escribe la ciudad (y el país si hay varias con ese nombre)")
    from zoneinfo import ZoneInfo
    hoy = dt.datetime.now(ZoneInfo(L["zona"] or "UTC")).date(); f = cual_dia(dia, hoy)
    es_ahora = str(dia or "").strip().lower() in ("ahora", "ahorita", "en este momento"); smn = _dias_smn(L)
    smn_dias = [x for x in (smn or {}).get("dias", []) if x["fecha"] >= hoy.isoformat()]
    usar_smn = smn_dias and (f is None or f.isoformat() in {x["fecha"] for x in smn_dias})
    ec = None if usar_smn and not es_ahora else _dias_ecmwf(L)   # lo del SMN no necesita la otra fuente
    if smn is None and ec is None: raise RuntimeError("no pude consultar el pronóstico; intenta de nuevo en un momento")
    r = smn if usar_smn else ec
    if r is None: raise RuntimeError("no hay pronóstico para esa fecha")
    dias = [x for x in r["dias"] if x["fecha"] >= hoy.isoformat()]
    if f is not None:
        dias = [x for x in dias if x["fecha"] == f.isoformat()]
        if not dias: raise ValueError(f"solo hay pronóstico hasta el {r['dias'][-1]['fecha']}")
    else: dias = dias[:5]
    ahora = ec["ahora"] if ec and es_ahora else None
    return dict(lugar=", ".join(x for x in (L["nombre"], L["estado"], L["pais"]) if x), lat=L["lat"], lon=L["lon"], fuente=r["fuente"], dato=r["dato"], dias=dias, **({"ahora": ahora} if ahora else {}),
                texto=_texto(L, r, dias, ahora))

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import internet
    h = dt.date(2026, 1, 7); assert cual_dia("mañana", h).day == 8 and cual_dia("sábado", h).day == 10 and cual_dia("20 de noviembre", h) == dt.date(2026, 11, 20) and cual_dia("2026-02-03", h).month == 2 and cual_dia("finde", h).day == 10 and cual_dia("", h) is None
    if "--en-vivo" in sys.argv: print(*(usa(*x)["texto"] for x in (("Monterrey", "mañana"), ("París",), ("Guadalajara", "ahora"), ("Nueva York", "pasado mañana"))), sep="\n")
    MX = dict(nombre="Puebla", estado="", pais="México", codigo_pais="MX", lat=19.04, lon=-98.2, zona="America/Mexico_City"); FR = MX | dict(nombre="París", pais="Francia", codigo_pais="FR", lat=48.85, lon=2.35, zona="Europe/Paris")
    ubica = lambda t, pais=None: {"Puebla": MX, "París": FR}.get(t); n = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    hoy = n.astimezone(dt.timezone(dt.timedelta(hours=-6))).date()
    smn = [dict(idmun="1", ides="21", lat="19.0", lon="-98.2", ndia=str(i), dloc=(hoy + dt.timedelta(days=i)).strftime("%Y%m%d") + "T00", tmax="25", tmin="9", desciel="Despejado", prec="0", probprec="10", velvien="12", dirvienc="Norte", nmun="Puebla", nes="Puebla") for i in range(4)]
    T = [(n.replace(hour=0) + dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(240)]; pedidas = []
    def guardado(k, d, b): pedidas.append(k); return (smn if k == "smn" else dict(time=T, temperature_2m=[10 + i % 24 for i in range(240)], precipitation=[0.5] * 240, cloud_cover=[90] * 240, wind_speed_10m=[7.0] * 240)), n.timestamp()
    internet.guardado = guardado
    r = usa("Puebla", "mañana"); assert r["dias"][0]["max"] == 25 and "CONAGUA" in r["fuente"] and pedidas == ["smn"], (r, pedidas)
    r = usa("París"); assert len(r["dias"]) == 5 and r["dias"][1]["max"] == 33 and r["dias"][1]["cielo"] == "nublado, lluvia" and "Open-Meteo" in r["texto"] and pedidas[-1] == f"ecmwf_{round(48.85, 1)}_{round(2.35, 1)}", (r, pedidas)
    assert "ahora (" in usa("Puebla", "ahora")["texto"]; print("ok clima")
