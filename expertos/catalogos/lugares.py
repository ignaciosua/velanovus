# Índice de lugares (SQLite) a partir de GeoNames (CC BY 4.0) y los nombres de países en español de Unicode CLDR.
import io, json, os, sqlite3, sys, zipfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "externos"))
from lugares import ESTADOS_MX, ESTADOS_US, fon, norm
# que se indexa de Mexico y Estados Unidos (de 2.8 millones de entradas: sin escuelas, iglesias, arroyos ni pozos)
CODIGOS = {"P": None, "A": {"ADM1", "ADM2"}, "L": {"PRK", "RESN", "RESF", "AREA"}, "T": {"MT", "PK", "VLC", "BCH", "ISL", "CNYN", "DSRT", "CAPE", "MTS"},
           "H": {"LK", "LKS", "BAY", "FLLS", "LGN", "RSV", "GLF"}, "S": {"ANS", "RUIN", "AIRP", "MUS", "HSTS", "MNMT", "CSTL", "PYR", "ZOO", "STDM"}}
PAISES = ("MX", "US")   # con todos sus lugares; del resto del mundo, las ciudades de más de 5 mil habitantes
def _lineas(f, dentro=None):
    if dentro is None:
        with open(f, encoding="utf-8") as g: yield from g
    else:
        with zipfile.ZipFile(f) as z, z.open(dentro) as g: yield from io.TextIOWrapper(g, encoding="utf-8")
def construye(d, paises=PAISES):
    with open(f"{d}/territories.json", encoding="utf-8") as g: es = json.load(g)["main"]["es"]["localeDisplayNames"]["territories"]
    salida = f"{d}/lugares.sqlite"; tmp = salida + ".nuevo"
    if os.path.exists(tmp): os.remove(tmp)
    con = sqlite3.connect(tmp)
    con.executescript("""CREATE TABLE l(id INTEGER PRIMARY KEY, nombre TEXT, lat REAL, lon REAL, pais TEXT, adm1 TEXT, adm2 TEXT, clase TEXT, codigo TEXT,
                         pob INTEGER, elev INTEGER, zona TEXT, cp TEXT);
                         CREATE TABLE k(clave TEXT, fon TEXT, id INTEGER, principal INTEGER);
                         CREATE TABLE region(tipo TEXT, codigo TEXT, nombre TEXT, clave TEXT);""")
    for l in _lineas(f"{d}/countryInfo.txt"):
        if l.startswith("#"): continue
        c = l.split("\t"); nom = es.get(c[0], c[4])
        con.execute("INSERT INTO region VALUES('en',?,?,'')", (c[0], c[4]))
        for n in {c[0], c[4], nom}: con.execute("INSERT INTO region VALUES('pais',?,?,?)", (c[0], nom, norm(n)))
    for l in _lineas(f"{d}/admin1CodesASCII.txt"):
        k, n, a, _ = l.rstrip("\n").split("\t")
        for x in {n, a} | ({k.split(".")[1]} if k.startswith("US.") else set()):   # "TX", "CA": solo en Estados Unidos
            con.execute("INSERT INTO region VALUES('adm1',?,?,?)", (k, n, norm(x)))
    for x, c in ESTADOS_MX.items(): con.execute("INSERT INTO region VALUES('adm1',?,?,?)", (f"MX.{c}", None, x))
    for x, c in ESTADOS_US.items(): con.execute("INSERT INTO region VALUES('adm1',?,?,?)", (f"US.{c}", None, x))
    for l in _lineas(f"{d}/admin2Codes.txt"):
        k, n, a, _ = l.rstrip("\n").split("\t")
        if k[:2] in paises:
            for x in {n, a}: con.execute("INSERT INTO region VALUES('adm2',?,?,?)", (k, n, norm(x)))
    def fila(c, clase=None, codigo=None):
        cur = con.execute("INSERT INTO l(nombre,lat,lon,pais,adm1,adm2,clase,codigo,pob,elev,zona) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                          (c[1], float(c[4]), float(c[5]), c[8], f"{c[8]}.{c[10]}", f"{c[8]}.{c[10]}.{c[11]}" if c[11] else "", clase or c[6], codigo or c[7],
                           int(c[14] or 0), int(c[15] or c[16] or 0) if (c[15] or c[16] or "").lstrip("-").isdigit() and int(c[15] or c[16]) > -9999 else None, c[17]))
        for n in {c[1], c[2], *c[3].split(",")}:
            if n and not n.isupper() and len(n) > 1: con.execute("INSERT INTO k VALUES(?,?,?,?)", (norm(n), fon(n), cur.lastrowid, n in (c[1], c[2])))
    for l in _lineas(f"{d}/cities5000.zip", "cities5000.txt"):
        c = l.rstrip("\n").split("\t")
        if c[8] not in paises: fila(c)
    for p in paises:
        for l in _lineas(f"{d}/{p}.zip", f"{p}.txt"):
            c = l.rstrip("\n").split("\t")
            if c[6] in CODIGOS and (CODIGOS[c[6]] is None or c[7] in CODIGOS[c[6]]): fila(c)
    adm1 = {norm(n): k for k, n, x in con.execute("SELECT codigo, nombre, clave FROM region WHERE tipo='adm1' AND codigo LIKE 'MX.%' AND nombre IS NOT NULL")}
    adm1.update({k_: f"MX.{c}" for k_, c in ESTADOS_MX.items()})
    adm1["ciudad de mexico"] = "MX.09"
    vistos = set()
    if "MX" in paises:   # colonias: pais, cp, colonia, estado, cod, municipio, cod, ..., lat, lon, precision
        for l in _lineas(f"{d}/postal_MX.zip", "MX.txt"):
            c = l.rstrip("\n").split("\t")
            if len(c) < 11 or not c[9]: continue
            e = adm1.get(norm(c[3]))
            if not e or (c[2], c[1]) in vistos: continue
            vistos.add((c[2], c[1]))
            cur = con.execute("INSERT INTO l(nombre,lat,lon,pais,adm1,adm2,clase,codigo,pob,elev,zona,cp) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                              (c[2], float(c[9]), float(c[10]), "MX", e, c[5], "Z", "COL", 0, None, None, c[1]))
            con.execute("INSERT INTO k VALUES(?,?,?,1)", (norm(c[2]), fon(c[2]), cur.lastrowid))
    con.executescript("""CREATE INDEX kc ON k(clave); CREATE INDEX kf ON k(fon); CREATE INDEX lc ON l(cp); CREATE INDEX ll ON l(lat, lon);
                         CREATE INDEX rc ON region(clave); CREATE INDEX rk ON region(codigo);""")
    con.commit(); n = con.execute("SELECT count(*) FROM l").fetchone()[0]; con.close()
    if n < 100000 and paises == PAISES: raise ValueError("lugares: the GeoNames files look incomplete")
    os.replace(tmp, salida)
if __name__ == "__main__":
    import tempfile
    def zi(f, n, *filas):
        with zipfile.ZipFile(f, "w") as z: z.writestr(n, "".join("\t".join(map(str, x)) + "\n" for x in filas))
    def g(i, n, alt, la, lo, cl, co, p, a1, a2, pob, z): return (i, n, n, alt, la, lo, cl, co, p, "", a1, a2, "", "", pob, "", 10, z, "2026-01-01")
    with tempfile.TemporaryDirectory() as d:
        w = lambda n, t: open(f"{d}/{n}", "w", encoding="utf-8").write(t)
        w("territories.json", json.dumps({"main": {"es": {"localeDisplayNames": {"territories": {"MX": "México", "US": "Estados Unidos", "FR": "Francia"}}}}}))
        w("countryInfo.txt", "#x\n" + "".join(f"{c}\tx\t1\tx\t{n}\tcapital\n" for c, n in (("MX", "Mexico"), ("US", "United States"), ("FR", "France"))))
        w("admin1CodesASCII.txt", "MX.17\tMorelos\tMorelos\t1\nMX.09\tMexico City\tMexico City\t2\nUS.TX\tTexas\tTexas\t3\nFR.11\tÎle-de-France\tIle-de-France\t4\n"); w("admin2Codes.txt", "MX.17.001\tTepoztlán\tTepoztlan\t9\n")
        zi(f"{d}/cities5000.zip", "cities5000.txt", g(1, "Paris", "París", 48.85, 2.35, "P", "PPLC", "FR", "11", "", 2138551, "Europe/Paris"))
        zi(f"{d}/MX.zip", "MX.txt", g(2, "Tepoztlán", "", 18.98, -99.1, "P", "PPLA2", "MX", "17", "001", 14130, "America/Mexico_City"), g(3, "Cuernavaca", "", 18.92, -99.23, "P", "PPLA", "MX", "17", "", 338650, "America/Mexico_City"), g(4, "Pozo seco", "", 18.9, -99.2, "H", "WLL", "MX", "17", "", 0, ""))
        zi(f"{d}/US.zip", "US.txt", g(5, "Paris", "", 33.66, -95.55, "P", "PPLA2", "US", "TX", "", 24782, "America/Chicago"))
        zi(f"{d}/postal_MX.zip", "MX.txt", ("MX", "06700", "Roma Norte", "Ciudad de México", "09", "Cuauhtémoc", "015", "", "", 19.41, -99.16, 4))
        PAISES = None; construye(d, ("MX", "US")); import lugares as L; L._ruta = lambda: f"{d}/lugares.sqlite"
        u = lambda t: (lambda x: x and (x["nombre"], x["pais"], x["estado"]))(L.ubica(t))
        assert u("París") == ("París", "Francia", "Île-de-France") and u("paris texas") == ("Paris", "Estados Unidos", "Texas") and u("tepostlan") == ("Tepoztlán", "México", "Morelos") and u("Pozo seco") is None and L.ubica("CP 06700")["colonias"] == ["Roma Norte"], (u("París"), u("paris texas"), u("tepostlan"))
        r = L.usa("Tepoztlán", cerca=True); assert r["cercanos"][0]["nombre"] == "Cuernavaca" and "Morelos" in r["respuesta"] and "France" in L.usa("París", idioma="en")["respuesta"], r
        assert 14 < L.usa("Tepoztlán", "Cuernavaca")["distancia_km"] < 17 and L.del_mensaje("¿lloverá? estoy en cuernavaca") == "Cuernavaca, Morelos, México"; L._m["bd"][0].close()
