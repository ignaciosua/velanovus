# Memoria de arreglos (server/arreglos.go): de las correcciones de ESTA instalacion se quedan los arreglos POR BLOQUES de un error de JavaScript cuya
# conversacion despues paso la prueba del navegador (resultado "ok" sin otra correccion en medio). Se rehace completa en cada arranque del trabajador:
# lo que la persona borra o pide no usar (entrenar = false) desaparece tambien de aqui. Empieza vacia.
import glob, json, os

def arreglos(filas):   # filas en orden de tiempo -> [(error, bloques)] de los que pasaron
    ultimo, out = {}, []
    for f in filas:
        c = f.get("conversacion")
        if not c or f.get("entrenar") is False: continue
        if "resultado" in f:
            a = ultimo.pop(c, None)
            if a and f["resultado"] == "ok": out.append(a)
        else:
            ok = f.get("modo") == "bloques" and f.get("bloques") and f.get("error") and f.get("tipo") not in ("termina", "acomodo", "vacio", "cortada")
            ultimo[c] = (f["error"], f["bloques"]) if ok else None   # otra correccion: la anterior no bastó
    return list(dict.fromkeys(out))

def construye(base):
    filas = []
    for p in sorted(glob.glob(os.path.join(base, "registros", "correcciones-*.jsonl"))):
        for l in open(p, encoding="utf-8", errors="ignore"):
            try: filas.append(json.loads(l))
            except ValueError: pass
    xs = arreglos(sorted((f for f in filas if isinstance(f, dict)), key=lambda f: f.get("t", ""))); sal = os.path.join(base, "datos", "aprendido", "arreglos.jsonl")
    if not xs: return os.path.exists(sal) and os.remove(sal)
    os.makedirs(os.path.dirname(sal), exist_ok=True)
    with open(sal + ".tmp", "w", encoding="utf-8") as f: f.writelines(json.dumps({"error": e, "arreglo": b}, ensure_ascii=False) + "\n" for e, b in xs)
    os.replace(sal + ".tmp", sal)

if __name__ == "__main__":
    import tempfile
    c = lambda k, **x: dict(conversacion=k, t=str(x.pop("t")), **x); b = dict(modo="bloques", error="x is not defined", bloques="B")
    L = [c("1", t=1, **b), c("1", t=2, resultado="ok"), c("2", t=1, **b | {"bloques": "C"}), c("2", t=2, modo="completa", error="y"), c("2", t=3, resultado="ok"),
         c("3", t=1, entrenar=False, **b | {"bloques": "D"}), c("3", t=2, entrenar=False, resultado="ok")]
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(d + "/registros"); r = d + "/registros/correcciones-2026-01-01.jsonl"; s = d + "/datos/aprendido/arreglos.jsonl"
        open(r, "w").write("\n".join(map(json.dumps, L)) + "\nroto{\n"); construye(d); assert [json.loads(l) for l in open(s)] == [{"error": "x is not defined", "arreglo": "B"}]
        open(r, "w").close(); construye(d); assert not os.path.exists(s)   # borrado en los registros: borrado aqui
