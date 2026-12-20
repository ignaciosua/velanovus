# Texto en español -> fonemas para las voces de Kokoro (llama.cpp solo trae el paso del inglés).
# La ortografía del español es regular: bastan reglas. Pronunciación latinoamericana (seseo, yeísmo); lo extranjero se lee como español.
import re
UNI = ("cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciséis diecisiete dieciocho diecinueve veinte veintiuno veintidós "
       "veintitrés veinticuatro veinticinco veintiséis veintisiete veintiocho veintinueve").split()
DEC = "- - - treinta cuarenta cincuenta sesenta setenta ochenta noventa".split()
CEN = "- ciento doscientos trescientos cuatrocientos quinientos seiscientos setecientos ochocientos novecientos".split()
MES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
ATONAS = set("el la los las de del a al en y e o u que con por para se me te le les lo nos su sus mi mis tu tus si ni sin pero como cuando donde".split())
LETRAS = dict(zip("abcdefghijklmnñopqrstuvwxyz", "a be ce de e efe ge hache i jota ka ele eme ene eñe o pe cu erre ese te u uve doble_uve equis ye zeta".split()))

def numero(n):   # 0 <= n < 10^15
    r = lambda cab, x: f"{cab} {numero(x)}" if x else cab
    if n < 30: return UNI[n]
    if n < 100: return DEC[n // 10] + (f" y {UNI[n % 10]}" if n % 10 else "")
    if n == 100: return "cien"
    if n < 1000: return r(CEN[n // 100], n % 100)
    for base, uno, varios in ((10**12, "un billón", "billones"), (10**6, "un millón", "millones"), (1000, "mil", "mil")):
        if n >= base: return r(uno if n < 2 * base else f"{apocope(numero(n // base))} {varios}", n % base)
def apocope(s):   # veintiuno mil -> veintiún mil, treinta y uno -> treinta y un
    return s[:-3] + "ún" if s.endswith("veintiuno") else s[:-1] if s == "uno" or s.endswith(" uno") else s
def cifras(s): return " ".join(UNI[int(c)] for c in s)
def numeral(s):   # 1,250.50 | 1.250,50 | 3.14 | 007
    punto = "punto"
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", s): s = s.replace(",", "")
    elif re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+(,\d+)?", s): s = s.replace(".", "").replace(",", "."); punto = "coma"
    elif "," in s: s = s.replace(",", ".", 1); punto = "coma"
    ent, _, dec = s.partition("."); dec = re.sub(r"\D", "", dec)
    t = cifras(ent) if len(ent) > 15 or len(ent) > 1 and ent[0] == "0" else numero(int(ent))   # códigos y números larguísimos, cifra por cifra
    return t if not dec else f"{t} {punto} {numero(int(dec)) if len(dec) <= 2 and dec[0] != '0' else cifras(dec)}"

NUM = r"\d+(?:[.,]\d+)*"
UNIDAD = {"km": "kilómetros", "kg": "kilogramos", "cm": "centímetros", "mm": "milímetros", "ml": "mililitros", "mg": "miligramos", "g": "gramos", "m": "metros", "l": "litros", "L": "litros",
          "h": "horas", "min": "minutos", "s": "segundos", "GB": "gigabaits", "MB": "megabaits", "TB": "terabaits", "km/h": "kilómetros por hora"}
ABREV = {"Sr": "señor", "Sra": "señora", "Dr": "doctor", "Dra": "doctora", "Lic": "licenciado", "Ing": "ingeniero", "Prof": "profesor", "Ud": "usted", "Uds": "ustedes", "etc": "etcétera", "pág": "página", "núm": "número"}
def _fecha(m, a, me, d): return f"{int(d)} de {MES[int(me) - 1]} de {a}" if 1 <= int(me) <= 12 and 1 <= int(d) <= 31 else m[0]
def _hora(m):
    h, mi = int(m[1]), int(m[2]); t = numero(h).removesuffix("uno") + "una" if h in (1, 21) else numero(h)   # a la una, las veintiuna
    return t + (f" y {numero(mi)}" if mi else "")
def _cantidad(m):
    sig = (m[2] or "").strip(); n = numeral(m[1])
    return (apocope(n) if sig and sig not in ATONAS and sig not in ("por", "más", "menos", "entre", "punto", "igual") else n) + (m[2] or "")   # 21 pesos -> veintiún pesos
REGLAS = [(re.compile(p, re.A), f) for p, f in (
    (r"https?://(?:www\.)?([^\s/)]+)[^\s)]*", lambda m: m[1].replace(".", " punto ")),
    (r"\b(\d{4})-(\d{2})-(\d{2})\b", lambda m: _fecha(m, m[1], m[2], m[3])),
    (r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", lambda m: _fecha(m, m[3], m[2], m[1])),
    (r"\b([01]?\d|2[0-3]):([0-5]\d)(?::[0-5]\d)?\b", _hora),
    (r"\b([apAP])\.?\s?[mM]\.", lambda m: "a eme" if m[1] in "aA" else "pe eme"),
    (rf"\$\s?({NUM})(\s*(?:MXN|USD|pesos|dólares|millones|mil)\b)?", lambda m: f"{m[1]} {m[2].strip()}" if m[2] else m[1] + " pesos"),   # «$» solo = pesos; manda la moneda escrita después
    (rf"€\s?({NUM})|({NUM})\s?€", lambda m: (m[1] or m[2]) + " euros"),
    (r"\bMXN\b", lambda m: "pesos"), (r"\bUSD\b", lambda m: "dólares"), (r"(\d)\s?%", lambda m: m[1] + " por ciento"),
    (r"(\d)\s?°\s?([CF])?", lambda m: m[1] + " grados" + {"C": " Celsius", "F": " Fárenjait"}.get(m[2], "")),
    (r"(\d)\s?(km/h|km|kg|cm|mm|ml|mg|min|GB|MB|TB|[gmlLhs])\b", lambda m: f"{m[1]} {UNIDAD[m[2]]}"),
    (r"(\d)\s*\^\s*(\d)", lambda m: f"{m[1]} a la {m[2]}"), (r"(^|[\s(])[-−](\d)", lambda m: f"{m[1]}menos {m[2]}"), (r"(\d) [-−] (\d)", lambda m: f"{m[1]} menos {m[2]}"),
    (r"(\d)\s?[-–]\s?(\d)", lambda m: f"{m[1]} a {m[2]}"), (r"(\d)\s*/\s*(\d)", lambda m: f"{m[1]} entre {m[2]}"), (r"(\d)\s*\*\s*(\d)", lambda m: f"{m[1]} por {m[2]}"), (r"\+", lambda m: " más "),
    (r"\b(Sra?|Dra?|Lic|Ing|Prof|Uds?|etc|pág|núm)\.", lambda m: ABREV[m[1]]), (r"\b[pP]\. ?[eE][jJ]\.", lambda m: "por ejemplo"),
    (rf"\b({NUM})(\s+[a-záéíóúñü]+)?", _cantidad))]
SIGNOS = {"&": " y ", "@": " arroba ", "=": " igual a ", "×": " por ", "÷": " entre ", "≈": " aproximadamente ", "≤": " menor o igual a ", "≥": " mayor o igual a ", "→": ", ", "–": ", ", "/": " ", "_": " ",
          "*": " ", "#": " ", "|": ", ", "`": "", "~": " "}
ACENTOS = str.maketrans("àèêçöäïôâãõ", "aeesoaioaao")

def _fonos(p):   # letras -> [(fono, vocal, débil, con tilde)]
    if re.match("m[ée]xic|oaxa|texa[sn]", p): p = p.replace("x", "j", 1)
    out, i, n = [], 0, len(p); at = lambda j: p[j] if 0 <= j < n else ""
    suave = lambda c: c != "" and c in "eiéí"; pon = lambda s: out.append((s, False, False, False))
    while i < n:
        c, sig, ant = p[i], at(i + 1), at(i - 1); i += 1
        if c in "aeo": out.append((c, True, False, False))
        elif c in "iuü": out.append(("i" if c == "i" else "u", True, True, False))
        elif c in "áéíóú": out.append(("aeiou"["áéíóú".index(c)], True, False, True))
        elif c == "y": pon("ʝ") if sig and sig in "aeiouáéíóúü" else out.append(("i", True, True, False))
        elif c == "c":
            if sig == "h": pon("ʧ"); i += 1
            elif suave(sig): ant == "s" or pon("s")   # escena
            else: pon("k")
        elif c == "q": pon("k"); i += sig == "u" and suave(at(i + 1))
        elif c == "g":
            if suave(sig): pon("x")
            else: pon("ɡ"); i += sig == "u" and suave(at(i + 1))
        elif c == "l":
            if sig == "l": i += 1; pon("ʝ" if i < n else "l")
            else: pon("l")
        elif c == "r":
            if sig == "r": pon("r"); i += 1
            else: pon("r" if not ant or ant in "nls" else "ɾ")
        elif c == "s":
            if sig == "h" and (i == 1 or i + 1 == n): pon("ʃ"); i += 1   # show, flash; no deshacer
            else: pon("s")
        elif c == "x": i > 1 and pon("k"); pon("s")
        elif c in "ñjzv": pon({"ñ": "ɲ", "j": "x", "z": "s", "v": "b"}[c])
        elif c in "bdfkmnptw": pon(c)
    return out
DIPT = {"ai": "I", "au": "W", "ei": "A", "eu": "eʊ", "oi": "oɪ", "ou": "oʊ"}   # los diptongos de Kokoro
def palabra(p):
    if p.endswith("mente") and len(p) > 7 and p not in ("clemente", "vehemente"): return palabra(p[:-5]) + "mˈente"   # rápida-mente conserva los dos acentos
    ph, out, nucleos, i = _fonos(p), [], [], 0
    while i < len(ph):
        s, vocal, debil, tilde = ph[i]; sig = ph[i + 1] if i + 1 < len(ph) else None; i += 1
        if not vocal: out.append((s, False)); continue
        if debil and sig and sig[1] and sig[0] != s: out.append(({"i": "j", "u": "w"}[s], False)); continue   # bueno, cielo
        nucleos.append(len(out))
        if not debil and sig and sig[2] and (i + 1 == len(ph) or not ph[i + 1][1]): s = DIPT.get(s + sig[0]) or s + {"i": "j", "u": "w"}[sig[0]]; i += 1
        out.append((s, tilde))
    ac = -1
    if nucleos and p not in ATONAS:
        ac = nucleos[-2] if len(nucleos) > 1 and p[-1] in "aeiouns" else nucleos[-1]
        ac = next((k for k in reversed(nucleos) if out[k][1]), ac)
    return "".join(("ˈ" if k == ac else "") + s for k, (s, _) in enumerate(out))
def _lee(m):
    w = m[0]; b = w.lower()
    if 1 < len(w) <= 5 and w == w.upper() and not re.search("[aeiouáéíóú]", b): return " ".join(palabra(x) for c in b if c in LETRAS for x in LETRAS[c].split("_"))   # PDF, GPS; no ONU
    if len(w) == 1 and b in LETRAS and b not in "aeouy": return palabra(LETRAS[b].replace("_", ""))
    return "i" if b == "y" else palabra(b)
def _alofonos(r):   # lo que depende de los vecinos, también entre palabras: b, d, g suaves; n ante p, b, f, k, g, j
    def cerca(i, paso):
        i += paso
        while 0 <= i < len(r) and r[i] in " ˈ": i += paso
        return r[i] if 0 <= i < len(r) else ""
    out = list(r)
    for i, c in enumerate(r):
        if c not in "bdɡn": continue
        a, s = cerca(i, -1), cerca(i, 1); final = i + 1 == len(r) or not r[i + 1].isalpha() and r[i + 1] != "ˈ"
        if c == "n": out[i] = "m" if s and s in "pbf" else "ŋ" if s and s in "kɡx" else c
        elif a.isalpha() and a not in "nmɲ" and not final and not (c == "d" and a == "l"): out[i] = {"b": "β", "d": "ð", "ɡ": "ɣ"}[c]
    return "".join(out)
def fonemas(t):
    import unicodedata
    t = unicodedata.normalize("NFC", t).translate(ACENTOS)
    for r, f in REGLAS: t = r.sub(f, t)
    t = re.sub(r"[^\W\d_]+", _lee, "".join(SIGNOS.get(c, c) for c in t))
    t = "".join(c if c.isalpha() or c.isspace() or c in "ˈ,.;:!?…—" else "," if c in "()[]{}«»“”\"" else "" for c in t)
    return _alofonos(re.sub(r"\s+([,.;:!?…])", r"\1", re.sub(r"\s+", " ", t)).lstrip(" ,.;:")).strip()
if __name__ == "__main__":
    for a, b in {"Perro, pero rojo; alrededor.": "pˈero, peɾo rˈoxo; alreðeðˈoɾ.", "guerra pingüino queso gente": "ɡˈera piŋɡwˈino kˈeso xˈente", "ciudad hay causa rey Uruguay": "sjuðˈad ˈI kˈWsa rˈA uɾuɣwˈI",
                 "país había aéreo continúa": "paˈis aβˈia aˈeɾeo kontinˈua", "México y el examen": "mˈexiko i el eksˈamen", "rápidamente, clemente": "rˈapiðamˈente, klemˈente",
                 "un beso, la deuda, enfermo": "ˈum bˈeso, la ðˈeʊða, emfˈeɾmo", "deshacer show": "desasˈeɾ ʃˈow", "PDF": "pˈe ðe ˈefe"}.items(): assert fonemas(a) == b, (a, fonemas(a), b)
    for a, b in {"2026-12-19": "diecinueve de diciembre de dos mil veintiséis", "$1,250.50": "mil doscientos cincuenta punto cincuenta pesos", "$20 USD": "veinte dólares", "1.250,50 €": "mil doscientos cincuenta coma cincuenta euros",
                 "21 libros": "veintiún libros", "21000000": "veintiún millones", "el 101": "el ciento uno", "15%": "quince por ciento", "17:30": "diecisiete y treinta", "1:00": "una", "-5 °C": "menos cinco grados celsius",
                 "2 + 2 = 4": "dos más dos igual a cuatro", "1990-2015": "mil novecientos noventa a dos mil quince", "007": "cero cero siete", "3.141": "tres mil ciento cuarenta y uno",
                 "3.1416": "tres punto uno cuatro uno seis", "9" * 20: " ".join(["nueve"] * 20)}.items(): assert fonemas(a) == fonemas(b), (a, fonemas(a), fonemas(b))
    for a in ("", "\0", "العربية", "¿¡", "a1-" * 300, "1.2.3,4", "²"): fonemas(a)
    assert fonemas("😀 ***") == ""; print("ok fonetica")
