import re

RE_F = re.compile(r"\$\$(.+?)\$\$|\\\[(.+?)\\\]|\\\((.+?)\\\)|\$(?=\S)([^$\n]*?(?:[\\^_=/+<>|]|\d[a-zA-Z](?![a-zA-Z]))[^$\n]*?\S|[^$\s\d])\$(?!\d)", re.S)
M_NS = 'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"'

def une_bloques(md):
    md = re.sub(r"(?m)^[ \t]*\\\[[ \t]*\n(.+?)\n[ \t]*\\\][ \t]*$", lambda m: "$$" + " ".join(m[1].split("\n")) + "$$", md, flags=re.S)   # las marcas solas en su renglon
    return re.sub(r"(?m)^[ \t]*\$\$[ \t]*\n(.+?)\n[ \t]*\$\$[ \t]*$", lambda m: "$$" + " ".join(m[1].split("\n")) + "$$", md, flags=re.S)

def partes(t):
    out, i = [], 0
    for m in RE_F.finditer(t):
        if m.start() > i: out.append((False, t[i:m.start()], False))
        tex = next(g for g in m.groups() if g is not None)
        out.append((True, tex.strip(), m[1] is not None or m[2] is not None)); i = m.end()
    if i < len(t): out.append((False, t[i:], False))
    return out

def sola(t):
    p = [x for x in partes(t.strip()) if x[1].strip()]
    return p[0][1] if len(p) == 1 and p[0][0] else None

def _renglones(tex):   # aligned/gathered/cases sin soporte en mathml2omml: un renglon por \\ sin los &
    m = re.search(r"\\begin\{(aligned|align\*?|gathered|eqnarray\*?|split)\}(.*?)\\end\{\1\}", tex, re.S)
    return [r.replace("&", "").strip() for r in m[2].split("\\\\") if r.strip()] if m else [tex]

def mathml(tex, bloque=False):   # aligned y parecidas: un <math> por renglon
    import latex2mathml.converter as L
    rs = _renglones(tex)
    return ("<br>" if not bloque and len(rs) > 1 else "").join(L.convert(r, display="block" if bloque else "inline") for r in rs)

ANCHOS = str.maketrans("[]{}|", "［］｛｝∣")

def omml(tex):
    import mathml2omml
    out = []
    for r in _renglones(tex):
        r = re.sub(r"\\lim_(\{[^{}]*\}|\S)", r"\\underset{\1}{\\lim}", r)
        r = re.sub(r"(?<!\\)(?<!\\left)(?<!\\right)\|([^|]+?)(?<!\\left)(?<!\\right)\|", lambda m: f"\\left| {m[1]} \\right|", r)
        for _ in range(3): r = re.sub(r"(?<!\\sqrt)(?<!\\left)(?<!\\right)(?<!\\)\[([^\[\]]*)\]", lambda m: f"\\left[ {m[1]} \\right]", r)
        try: o = mathml2omml.convert(mathml(r, False)).replace("<m:oMath>", f"<m:oMath {M_NS}>", 1)
        except Exception: return []
        out.append(o.replace("<m:rad><m:e>", '<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>').replace("\u2061", ""))   # raiz sin indice: Word pide el grado oculto
        out[-1] = re.sub(r"(<m:(sup|sub)>(?:(?!</m:\2>|<m:t>).)*<m:t>)\+(</m:t>(?:(?!<m:t>).)*?</m:\2>)", r"\1＋\3", out[-1])   # a^+ (limite lateral): LibreOffice tomaba el + como suma y se tragaba lo demas
        out[-1] = re.sub(r"<m:t>([^<]*)</m:t>", lambda m: "<m:t>" + m[1].translate(ANCHOS) + "</m:t>", out[-1])   # [ ] { } sueltos (intervalos): de ancho completo
    return [_lim_funcion(o) for o in out]

def _lim_funcion(o):   # lim como funcion de Word (fName = lim con lo de abajo, e = lo que sigue): asi LibreOffice no lo mete en la fraccion
    if "<m:limLow>" not in o: return o
    from lxml import etree
    m = "{http://schemas.openxmlformats.org/officeDocument/2006/math}"
    x = etree.fromstring(o)
    for ll in list(x.iter(m + "limLow")):
        sig, padre = ll.getnext(), ll.getparent()
        if sig is None: continue
        f = etree.Element(m + "func"); fn = etree.SubElement(f, m + "fName"); e = etree.SubElement(f, m + "e")
        padre.replace(ll, f); fn.append(ll); e.append(sig)
    return etree.tostring(x, encoding="unicode")

SIMB = {"sum": "∑", "prod": "∏", "int": "∫", "oint": "∮", "infty": "∞", "partial": "∂", "nabla": "∇", "pm": "±", "mp": "∓", "times": "×", "cdot": "·",
        "div": "÷", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "neq": "≠", "ne": "≠", "approx": "≈", "equiv": "≡", "sim": "∼", "to": "→", "rightarrow": "→",
        "leftarrow": "←", "Rightarrow": "⇒", "Leftrightarrow": "⇔", "in": "∈", "notin": "∉", "subset": "⊂", "cup": "∪", "cap": "∩", "forall": "∀", "exists": "∃",
        "emptyset": "∅", "ldots": "…", "cdots": "⋯", "dots": "…", "circ": "°", "degree": "°", "lim": "lim", "sin": "sin", "cos": "cos", "tan": "tan", "log": "log",
        "ln": "ln", "exp": "exp", "max": "max", "min": "min", "quad": " ", "qquad": "  ", ",": " ", ";": " ", "!": "", "left": "", "right": "",
        "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ", "lambda": "λ", "mu": "μ",
        "nu": "ν", "xi": "ξ", "pi": "π", "rho": "ρ", "sigma": "σ", "tau": "τ", "phi": "φ", "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
        "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Pi": "Π", "Sigma": "Σ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω"}
SUP, SUB = str.maketrans("0123456789+-=()abcdefghijklmnoprstuvwxyz", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻ"), str.maketrans("0123456789+-=()ijknx", "₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎ᵢⱼₖₙₓ")

def unicode(tex):
    t = re.sub(r"\\begin\{([pbvB]?matrix|array)\}(?:\{[^{}]*\})?(.*?)\\end\{\1\}", lambda m: "[" + "; ".join(" ".join(c.strip() for c in r.split("&")) for r in m[2].split("\\\\") if r.strip()) + "]", tex, flags=re.S)
    t = re.sub(r"\\begin\{(\w+\*?)\}(.*?)\\end\{\1\}", lambda m: "; ".join(r.replace("&", "").strip() for r in m[2].split("\\\\") if r.strip()), t, flags=re.S)   # aligned, cases...
    t = re.sub(r"\\sqrt\[([^\]]*)\]\{([^{}]*)\}", lambda m: (m[1].translate(SUP)) + "√(" + m[2] + ")", t)
    for _ in range(4):
        t = re.sub(r"\\[dt]?frac\{([^{}]*)\}\{([^{}]*)\}", lambda m: (m[1] if len(m[1]) == 1 else f"({m[1]})") + "/" + (m[2] if len(m[2]) == 1 else f"({m[2]})"), t)
        t = re.sub(r"\\sqrt\{([^{}]*)\}", r"√(\1)", t)
        t = re.sub(r"\\(?:text|mathrm|mathbf|mathit|operatorname|boldsymbol)\{([^{}]*)\}", r"\1", t)
    t = re.sub(r"\\([A-Za-z]+|[,;!])", lambda m: SIMB.get(m[1], m[1]), t)
    conv = lambda s, tb: s.translate(tb) if all(c in tb_keys(tb) for c in s) else None
    def sube(m, tb, marca):
        s = m[1] if m[1] is not None else m[2]
        r = conv(s, tb)
        return r if r is not None else f"{marca}({s})" if len(s) > 1 else marca + s
    t = re.sub(r"\^\{([^{}]*)\}|\^(\S)", lambda m: sube(m, SUP, "^"), t)
    t = re.sub(r"_\{([^{}]*)\}|_(\S)", lambda m: sube(m, SUB, "_"), t)
    return re.sub(r"\s+", " ", t.replace("{", "").replace("}", "")).strip()

def tb_keys(tb): return {chr(k) for k in tb}

def texto(t, fn=unicode):
    return "".join(fn(x) if f else x for f, x, _ in partes(t))
