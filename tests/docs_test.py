#!/usr/bin/env python3
"""Local links and anchors of the docs lead somewhere, and the files and functions the glossary names exist."""
import glob, os, re, sys
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); mal = []
lee = lambda p: open(os.path.join(R, p), encoding="utf-8").read()
def anclas(t):
    t = re.sub(r"```.*?```", "", t, flags=re.S)
    return {re.sub(r"[^\w\- ]", "", h.lower()).strip().replace(" ", "-") for h in re.findall(r"^#+ (.+)$", t, re.M)}
for p in ["README.md", "README.es.md", "AGENTS.md", "SECURITY.md", *glob.glob("docs/*.md", root_dir=R)]:
    for f, a in re.findall(r"\]\(([^)#\s]*)(?:#([^)\s]+))?\)", lee(p)):
        if "://" in f or f.startswith("mailto:"): continue
        d = os.path.normpath(os.path.join(os.path.dirname(p), f)) if f else p
        if not os.path.exists(os.path.join(R, d)): mal.append(f"{p}: {d} does not exist")
        elif a and a not in anclas(lee(d)): mal.append(f"{p}: {d} has no section #{a}")
g = lee("docs/glosario.md")
for c in set(re.findall(r"`((?:server|expertos|scripts|programas|externos)/[^`]*)`", g)):
    c = c if c.split("/")[0] in ("server", "expertos", "scripts") else "expertos/" + c
    if not glob.glob(os.path.join(R, c)): mal.append(f"glossary: {c} does not exist")
codigo = "".join(open(f, encoding="utf-8").read() for f in glob.glob(R + "/expertos/*.py") + glob.glob(R + "/server/*.go"))
for f in set(re.findall(r"`(\w+)\(\)`", g)):
    if not re.search(rf"(def|func) {f}\(", codigo): mal.append(f"glossary: {f}() does not exist")
import json; tipos = [e["tipo"] for e in json.loads(lee("expertos/expertos.json")).values()]
n = f"Hay {len(tipos)}: {tipos.count('programa')} son"
if n not in g: mal.append(f"glossary: the number of experts changed ({n})")
sys.exit("\n".join(mal)) if mal else print("ok docs")
