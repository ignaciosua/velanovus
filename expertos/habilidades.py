# Skill Caster: elige, entre decenas o millones de habilidades (SKILL.md), las pocas que el agente necesita.
# Recuperar barato y reordenar con lo que más sirve (SkillRouter, arXiv 2603.22455; Comparative Approaches, 2608.06196):
#   1. palabras (SQLite FTS5, BM25) + significado (vectores del nombre, la descripción y el cuerpo) fusionados por RRF;
#   2. se afina solo: con consultas sintéticas que el modelo de chat escribe para TUS habilidades y con lo que de verdad usaste,
#      aprende un ajuste lineal de las consultas (los vectores de las habilidades no cambian) y lo deja solo si mejora en datos
#      apartados (como CompSkill, 2611.01115: correcciones acotadas, validadas antes de usarse);
#   3. lo que usaste y no deshiciste empuja poquito a esa habilidad; lo que deshiciste la baja poquito (con tope).
# Un índice por carpeta de habilidades: SQLite (datos y FTS5) + un archivo de vectores fp16 que solo crece (fila = rowid - 1).
import glob, hashlib, json, os, re, sqlite3, threading, time
import numpy as np

DIR = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "velanovus", "habilidades")
TODAS = 30            # con hasta 30, el agente las ve todas (como maxHabilidades en agente_habilidades.go)
CUERPO = 2500         # caracteres del cuerpo que cuentan para buscar (SkillRouter usa 2,500)
PESO_PAL = 0.25       # lo que pesan las palabras frente al significado: con pedidos en un idioma y habilidades en otro, estorban
GRUESO = 200_000      # con más filas, primera pasada con las primeras 256 dimensiones (Matryoshka) y luego exacta
MIN_RAM = 4           # GB libres para calcular vectores o afinar; con menos, espera (mientras, busca por palabras)
MAX_PARES, MAX_POOL = 4000, 20_000   # tope al afinar: la memoria no crece aunque haya millones de habilidades
LAMBDAS = (1e3, 1e4, 1e5)   # con menos, memoriza y empeora (medido: Hit@1 0.41 -> 0.20)
MIN_AFINAR = 200      # con menos habilidades no hay de dónde aprender
PRE_Q = "Instruct: Given a task description, retrieve the agent skill that helps complete it\nQuery:"
_indices, _candado = {}, threading.Lock()
modelo = None         # función textos, consulta -> vectores normalizados (np.float32), con .dim y .nombre; la pone el trabajador

traduce = None        # función texto -> el mismo pedido en inglés (o None); la pone el trabajador

_EN = set("the and for with this that from when use your you are not into any how what which should need want please my is of to in a an it".split())
_ES = set("el la los las de del que en con para por una un y es mi me como cuando qué cómo quiero necesito hacer sobre este esta al se lo".split())
def ingles(t):   # ¿está más en inglés que en español? Por palabras comunes: barato y basta para decidir si conviene traducir
    ws = re.findall(r"[a-záéíóúñü]+", t.lower()); return sum(w in _EN for w in ws) > sum(w in _ES for w in ws)

_trad = {}
def en_su_idioma(ix, consulta):
    """Con habilidades en inglés y el pedido en español, buscar con el pedido traducido acierta más (medido, pedidos reales: Hit@1 45 -> 62.5 %)."""
    if traduce is None or ingles(consulta): return consulta
    if time.time() - getattr(ix, "_idioma_t", 0) > 600:
        with ix.mu: ds = [d for (d,) in ix.db.execute("select descr from h where vivo=1 order by id limit 200")]
        ix._en, ix._idioma_t = sum(map(ingles, ds)) > len(ds) / 2, time.time()
    if not ix._en: return consulta
    if consulta not in _trad:
        if len(_trad) > 200: _trad.clear()
        try: _trad[consulta] = (traduce(consulta[:1500]) or "").strip()
        except Exception: return consulta   # sin modelo de chat: se busca como siempre
    return _trad[consulta] or consulta

def libre():   # GB de RAM que quedan de verdad; si no se sabe, no se limita
    import modelos
    try: return modelos.memoria()[1]
    except (OSError, KeyError): return float("inf")

def carga_modelo():   # Qwen3-Embedding-0.6B fp16 si está instalado (lotes en la GPU, consultas sueltas en el CPU); si no, e5; si no, solo palabras
    import modelos
    if modelos.instalado("qwen3_emb"):
        import redes; from tokenizers import Tokenizer
        t = Tokenizer.from_file(modelos.ruta("qwen3_emb", "tokenizer.json")); m = modelos.ruta("qwen3_emb", "model_fp16.onnx"); sal = ["last_hidden_state"]; gpu, cpu = redes.Red(m, gpu=True, salidas=sal), redes.Red(m, salidas=sal)   # sin las 56 cachés: son gigas
        def f(textos, consulta):
            out = np.zeros((len(textos), 1024), np.float32); orden = sorted(range(len(textos)), key=lambda i: len(textos[i]))
            r = gpu if len(textos) > 4 and redes._gpu["hay"] else cpu; lote = 16 if r is gpu else 2   # en el CPU, lotes chicos: menos memoria
            for j in range(0, len(textos), lote):
                idx = orden[j:j + lote]; b = [t.encode((PRE_Q if consulta else "") + textos[i]).ids[:512] for i in idx]; L = max(map(len, b))
                ids = np.full((len(b), L), 151643, np.int64); msk = np.zeros_like(ids)
                for i, x in enumerate(b): ids[i, :len(x)] = x; ids[i, len(x) - 1] = 151643; msk[i, :len(x)] = 1   # relleno a la DERECHA: a la izquierda las filas de relleno dan NaN en fp16 y lo contagian
                x = {"input_ids": ids, "attention_mask": msk, "position_ids": np.maximum(np.cumsum(msk, 1) - 1, 0)}
                x.update({i.name: np.zeros((len(b), 8, 0, 128), np.float16) for i in r.s.get_inputs() if i.name.startswith("past_key_values")})
                h = r(**x)[0][np.arange(len(b)), msk.sum(1) - 1].astype(np.float32); out[idx] = h / np.linalg.norm(h, axis=1, keepdims=True)   # el último token real
            return out
        f.dim, f.nombre = 1024, "qwen3-emb-0.6b-fp16"; return f
    if modelos.instalado("e5"):
        import vectores
        f = lambda textos, consulta: vectores.usa(textos, "consulta" if consulta else "pasaje", crudo=True); f.dim, f.nombre = 384, "e5-small"; return f
    return None

def cabecera(t):   # name y description del frontmatter (YAML simple, una línea cada uno), como agente_habilidades.go
    t = t.replace("\r\n", "\n")
    if not t.startswith("---\n") or (f := t.find("\n---", 4)) < 0: return "", "", t
    d = {}
    for l in t[4:f].split("\n"):
        k, _, v = l.partition(":")
        if _: d[k.strip()] = v.strip().strip("\"'")
    return d.get("name", ""), d.get("description", ""), t[f + 4:].lstrip("-\n")

def texto(nombre, desc, cuerpo): return f"{nombre}\n{desc}\n{cuerpo[:CUERPO]}"

class Indice:
    def __init__(s, raiz):
        s.raiz = os.path.realpath(raiz); s.dir = os.path.join(DIR, hashlib.sha256(s.raiz.encode()).hexdigest()[:16]); os.makedirs(s.dir, exist_ok=True)
        s.db = sqlite3.connect(os.path.join(s.dir, "indice.db"), check_same_thread=False); s.mu, s.emb = threading.RLock(), threading.Lock(); s.visto = s.tardo = 0; s.hilo = None
        with s.mu:
            s.db.executescript("""
                create table if not exists h(id integer primary key, ruta text unique, nombre text, descr text, firma text, vivo int default 1, vec int default 0);
                create virtual table if not exists f using fts5(nombre, descr, cuerpo, tokenize='unicode61 remove_diacritics 2');
                create table if not exists ev(t real, consulta text, id int, bueno int);
                create table if not exists sint(id int, consulta text);
                create table if not exists meta(k text primary key, v text);""")
        s.vf = os.path.join(s.dir, "vectores.f16"); s._V = None; s.D = (s.m("modelo") or {}).get("dim", 0)

    def al_modelo(s):   # si cambió el modelo de vectores, los de antes no sirven: se rehacen (y el ajuste, que era para ellos)
        if modelo is None or s.m("modelo") == dict(nombre=modelo.nombre, dim=modelo.dim): return
        with s.mu:
            s._V = None   # Windows no borra un archivo que está mapeado
            for f in (s.vf, os.path.join(s.dir, "ajuste.npy")):
                if os.path.exists(f): os.remove(f)
            s.db.execute("update h set vec=0"); s.db.execute("delete from meta where k='afinado'"); s.db.commit(); s._V = None; s.D = modelo.dim
        s.m("modelo", dict(nombre=modelo.nombre, dim=modelo.dim))

    def m(s, k, v=None):
        with s.mu:
            if v is None: r = s.db.execute("select v from meta where k=?", (k,)).fetchone(); return json.loads(r[0]) if r else None
            s.db.execute("insert or replace into meta values(?,?)", (k, json.dumps(v))); s.db.commit()

    def revisa(s):   # escanea la carpeta: altas, cambios y bajas; los vectores se calculan aparte (embebe)
        if time.time() - s.visto < 20 * s.tardo: return   # una carpeta enorme se revisa menos seguido
        t0 = time.time(); hay = {}
        try: es = os.scandir(s.raiz)
        except OSError: es = []
        for e in es:
            f = os.path.join(e.path, "SKILL.md")
            try:
                st = os.stat(f)
                if (e.is_symlink() or os.path.islink(f)) and not os.path.realpath(f).startswith(s.raiz + os.sep): continue   # un enlace que sale de la carpeta no cuenta
                hay[f] = f"{st.st_mtime_ns}:{st.st_size}"
            except OSError: continue
        with s.mu:
            viejos = {r: (i, fi) for i, r, fi in s.db.execute("select id, ruta, firma from h where vivo=1")}
            for r, (i, fi) in viejos.items():
                if hay.get(r) != fi: s.db.execute("update h set vivo=0, ruta=? where id=?", (f"{r}#{i}", i)); s.db.execute("delete from f where rowid=?", (i,))
            s.db.commit()
        nuevos = [(r, fi) for r, fi in hay.items() if r not in viejos or viejos[r][1] != fi]
        for j in range(0, len(nuevos), 500):   # por partes: mientras, se puede buscar
            filas = []
            for r, fi in nuevos[j:j + 500]:
                try:
                    with open(r, encoding="utf-8", errors="replace") as g: n, d, cu = cabecera(g.read(200_000))
                except OSError: continue
                n = n or os.path.basename(os.path.dirname(r))
                if re.fullmatch(r"[a-z0-9][a-z0-9-]{0,63}", n) and d: filas.append((r, n, d[:1024], fi, cu[:CUERPO]))   # el estándar: name en minúsculas y description obligatoria
            with s.mu:
                for r, n, d, fi, cu in filas:
                    i = s.db.execute("insert into h(ruta, nombre, descr, firma) values(?,?,?,?)", (r, n, d, fi)).lastrowid
                    s.db.execute("insert into f(rowid, nombre, descr, cuerpo) values(?,?,?,?)", (i, n.replace("-", " "), d, cu))
                s.db.commit()
        s.visto = time.time(); s.tardo = s.visto - t0

    def total(s):
        with s.mu: return s.db.execute("select count(*) from h where vivo=1").fetchone()[0]

    def embebe(s, lote=16):   # vectores de las filas nuevas, en orden de id: el archivo solo crece
        if modelo is None: return 0
        with s.emb: return s._embebe(lote)

    def _embebe(s, lote):   # un solo hilo a la vez: dos escribirían las mismas filas
        hechos = 0
        if os.path.exists(s.vf):   # si se cortó a medias: fuera la fila incompleta; las completas sin marcar, marcadas
            t = os.path.getsize(s.vf); n = t // (2 * s.D)
            if t % (2 * s.D): s._V = None; os.truncate(s.vf, n * 2 * s.D)   # Windows no corta un archivo que está mapeado
            with s.mu: s.db.execute("update h set vec=1 where vivo=1 and vec=0 and id<=?", (n,)); s.db.commit()
        while libre() >= MIN_RAM:
            with s.mu:
                n = os.path.getsize(s.vf) // (2 * s.D) if os.path.exists(s.vf) else 0
                fs = s.db.execute("select h.id, h.nombre, h.descr, f.cuerpo from h left join f on f.rowid=h.id where h.id>? order by h.id limit ?", (n, lote)).fetchall()
            if not fs: return hechos
            v = np.zeros((fs[-1][0] - n, s.D), np.float16)   # los ids que faltan (bajas) quedan en cero
            vivos = [x for x in fs if x[3] is not None]
            if vivos: v[[x[0] - n - 1 for x in vivos]] = modelo([texto(x[1], x[2], x[3]) for x in vivos], False).astype(np.float16)
            with open(s.vf, "ab") as g: g.write(v.tobytes())
            with s.mu: s.db.executemany("update h set vec=1 where id=?", [(x[0],) for x in vivos]); s.db.commit(); s._V = None
            hechos += len(fs)
        return hechos

    def V(s):
        if s._V is None and s.D and os.path.exists(s.vf) and (n := os.path.getsize(s.vf) // (2 * s.D)): s._V = np.memmap(s.vf, np.float16, "r", shape=(n, s.D))
        return s._V

    def densa(s, q, k=100):   # producto punto en bloques; con muchas filas, primero 256 dimensiones y luego exacto sobre los mejores
        V = s.V()
        if V is None: return []
        if len(V) > GRUESO and s.D >= 512:
            q2 = q[:256] / np.linalg.norm(q[:256]); sc = np.concatenate([V[j:j + 65536, :256].astype(np.float32) @ q2 for j in range(0, len(V), 65536)])
            top = np.argpartition(-sc, min(len(sc) - 1, 4 * k))[:4 * k]; ex = V[top].astype(np.float32) @ q; o = top[np.argsort(-ex)]
        else:
            sc = np.concatenate([V[j:j + 65536].astype(np.float32) @ q for j in range(0, len(V), 65536)]); o = np.argsort(-sc)[:4 * k]
        with s.mu: vivos = {i for (i,) in s.db.execute(f"select id from h where vivo=1 and id in ({','.join(str(int(x) + 1) for x in o)})")} if len(o) else set()
        return [int(x) + 1 for x in o if int(x) + 1 in vivos][:k]

    def palabras(s, consulta, k=100):
        ws = [w for w in re.findall(r"\w+", consulta.lower()) if len(w) > 2][:64]
        if not ws: return []
        with s.mu:
            try: return [r[0] for r in s.db.execute("select rowid from f where f match ? order by bm25(f, 5.0, 3.0, 1.0) limit ?", (" OR ".join(f'"{w}"' for w in ws), k))]
            except sqlite3.OperationalError: return []

    def ajuste(s):   # el ajuste lineal aprendido (afina); None si no hay o no mejoró
        f = os.path.join(s.dir, "ajuste.npy")
        if not hasattr(s, "_W") or s._Wt != (os.path.getmtime(f) if os.path.exists(f) else 0):
            s._Wt = os.path.getmtime(f) if os.path.exists(f) else 0; s._W = np.load(f) if s._Wt else None
        return s._W

    def empujes(s, ids):   # lo que usaste y no deshiciste: +; lo que deshiciste: −. Encogido hacia 0 y con tope
        if not ids: return {}
        with s.mu: rs = s.db.execute(f"select id, sum(bueno), count(*) from ev where id in ({','.join(map(str, ids))}) group by id").fetchall()
        return {i: 0.004 * (2 * b - n) / (n + 3) for i, b, n in rs}

    def busca(s, consulta, k=5, qv=None):
        ls = [s.palabras(consulta)]
        if qv is not None and s.V() is not None:
            W = s.ajuste(); q = qv @ W if W is not None else qv; ls.append(s.densa(q / np.linalg.norm(q)))
        p = {}
        nv = len(s.V()) if len(ls) > 1 else 0   # las que aún no tienen vector: las palabras valen por las dos
        for L, w in zip(ls, (PESO_PAL, 1)):
            for r, i in enumerate(L): p[i] = p.get(i, 0) + (w if i <= nv else 1 + w) / (60 + r + 1)
        for i, b in s.empujes(list(p)).items(): p[i] += b
        top = sorted(p, key=lambda i: -p[i])[:k]
        with s.mu: d = {i: (n, de, r) for i, n, de, r in s.db.execute(f"select id, nombre, descr, ruta from h where id in ({','.join(map(str, top)) or 0})")}
        return [dict(id=i, nombre=d[i][0], descripcion=d[i][1], ruta=d[i][2], puntaje=round(p[i], 5)) for i in top if i in d]

    def todas(s, k=TODAS):
        with s.mu: return [dict(id=i, nombre=n, descripcion=d, ruta=r) for i, n, d, r in s.db.execute("select id, nombre, descr, ruta from h where vivo=1 order by nombre limit ?", (k,))]

def indice(raiz):
    r = os.path.realpath(raiz)
    with _candado:
        if r not in _indices: _indices[r] = Indice(r)
        return _indices[r]

def _al_dia(ix, espera):   # revisa y calcula vectores en otro hilo; espera un poco: con pocas habilidades ya está; con muchas, busca con lo que haya
    with _candado:
        if ix.hilo is None or not ix.hilo.is_alive():
            ix.al_modelo(); ix.hilo = threading.Thread(target=lambda: (ix.revisa(), ix.embebe()), daemon=True); ix.hilo.start()
    ix.hilo.join(espera)

def busca(raices, consulta, k=5):
    """Las k habilidades más útiles para la consulta entre las de las carpetas (la primera gana si dos se llaman igual).
    Con TODAS o menos en total, todas. Devuelve {total, habilidades, listas (cuántas tienen vector)}."""
    ixs = [indice(r) for r in raices if os.path.isdir(r)]
    for ix in ixs: _al_dia(ix, 5)
    total = sum(ix.total() for ix in ixs)
    if total <= TODAS: hs = [h for ix in ixs for h in ix.todas()]
    else:
        hs, qv = [], {}
        for ix in ixs:
            q = en_su_idioma(ix, consulta)
            if q not in qv: qv[q] = modelo([q], True)[0] if modelo is not None else None
            hs += ix.busca(q, k, qv[q])
        hs.sort(key=lambda h: -h["puntaje"])
    vistos, r = set(), []
    for h in hs:
        if h["nombre"] not in vistos: vistos.add(h["nombre"]); r.append(h)
    return dict(total=total, habilidades=r[:max(k, TODAS) if total <= TODAS else k])

def evento(raiz, consulta, ruta, bueno):   # el agente cargó una habilidad (bueno=1 si no se deshizo; 0 si se deshizo)
    ix = indice(raiz)
    with ix.mu:
        r = ix.db.execute("select id from h where ruta=? and vivo=1", (ruta,)).fetchone()
        if r and not bueno: ix.db.execute("delete from ev where id=? and consulta=? and bueno=1", (r[0], consulta[:2000]))   # se deshizo: no cuenta como acierto
        if r: ix.db.execute("insert into ev values(?,?,?,?)", (time.time(), consulta[:2000], r[0], int(bool(bueno)))); ix.db.commit()

def olvida(antes=None):   # los pedidos guardados para aprender: los de antes de esa fecha (30 días) o, sin fecha, todos y lo aprendido de ellos
    for f in glob.glob(os.path.join(DIR, "*", "indice.db")):
        db = sqlite3.connect(f)
        try:
            db.execute("pragma secure_delete=on"); db.execute("delete from ev where t<?", (antes or 1e18,))
            if antes is None:
                db.execute("delete from meta where k='afinado'"); a = os.path.join(os.path.dirname(f), "ajuste.npy")
                if os.path.exists(a): os.remove(a)
            db.commit()
        finally: db.close()

def estado(raices):
    out = []
    for r in raices:
        if not os.path.isdir(r): continue
        ix = indice(r); _al_dia(ix, 2)
        with ix.mu: t, v, e = ix.db.execute("select count(*), sum(vec), (select count(*) from ev) from h where vivo=1").fetchone()
        out.append(dict(carpeta=ix.raiz, total=t, con_vector=v or 0, eventos=e, afinado=ix.m("afinado")))
    return out

# --- afinado: W (D×D, empieza en la identidad) tal que q·W acerque cada consulta a su habilidad y la aleje de las que se le parecen ---
def entrena(Q, C, pasos=150, tau=0.05, lam=1e3, lr=2e-3, lote=256, semilla=0):
    """Q: [m, D] consultas; C: [m, 1+H, D] la habilidad correcta en [:, 0] y H negativos difíciles. InfoNCE + λ‖W−I‖² con Adam."""
    rng = np.random.default_rng(semilla); D = Q.shape[1]; W = np.eye(D, dtype=np.float32); m1 = np.zeros_like(W); m2 = np.zeros_like(W)
    for t in range(1, pasos + 1):
        b = rng.choice(len(Q), min(lote, len(Q)), replace=False); q, c = Q[b], C[b]
        z = np.einsum("bd,bhd->bh", q @ W, c) / tau; z -= z.max(1, keepdims=True); p = np.exp(z); p /= p.sum(1, keepdims=True)
        p[:, 0] -= 1; g = q.T @ np.einsum("bh,bhd->bd", p, c) / (tau * len(b)) + 2 * lam * (W - np.eye(D, dtype=np.float32)) / len(Q)
        m1 = 0.9 * m1 + 0.1 * g; m2 = 0.999 * m2 + 0.001 * g * g; W -= lr * (m1 / (1 - 0.9 ** t)) / (np.sqrt(m2 / (1 - 0.999 ** t)) + 1e-8)
    return W

def negativos(Q, pos, V, H=31, parecido=0.92):   # los más parecidos que no son la respuesta; fuera los casi iguales a ella (falsos negativos, SkillRouter)
    C = np.zeros((len(Q), H + 1, V.shape[1]), np.float32)
    for j, (q, p) in enumerate(zip(Q, pos)):
        sc = V @ q; o = np.argsort(-sc)[:H * 3]; vp = V[p]
        o = [i for i in o if i != p and float(V[i] @ vp) < parecido][:H]
        C[j, 0] = vp; C[j, 1:1 + len(o)] = V[o]
    return C

def acierto(Q, pos, V, W=None):   # Hit@1 y R@5 buscando entre TODAS las habilidades
    q = Q @ W if W is not None else Q; q = q / np.linalg.norm(q, axis=1, keepdims=True); top = np.argsort(-(q @ V.T), 1)[:, :5]
    return float(np.mean(top[:, 0] == pos)), float(np.mean([p in t for p, t in zip(pos, top)]))

PIDE_SINT = ("Te doy una habilidad (instrucciones para un agente que trabaja en una carpeta). Escribe 3 pedidos distintos que un usuario "
             "le haría al agente y que necesiten esta habilidad: uno corto en español, uno detallado en español y uno en inglés. "
             "No uses el nombre de la habilidad. Solo los 3 pedidos, uno por línea, sin numerar.")

def afina(ix, escribe, max_hab=600, minimo=1.0):
    """Escribe consultas sintéticas para las habilidades que no tienen (escribe: lista de textos -> lista de respuestas del modelo de chat),
    junta las reales (cargadas y no deshechas), entrena W con el 60 % de las habilidades, elige λ con otro 20 % y lo deja solo si en el 20 % restante
    Hit@1 sube al menos `minimo` puntos sin bajar R@5. Devuelve el resumen (también queda en meta 'afinado')."""
    t0 = time.time(); ix.embebe(); V = ix.V()
    if V is None or ix.total() < MIN_AFINAR or libre() < MIN_RAM: return None
    with ix.mu:
        sin = [r for r in ix.db.execute("select h.id, h.nombre, h.descr, f.cuerpo from h join f on f.rowid=h.id where h.vivo=1 and h.vec=1 "
                                        "and h.id not in (select id from sint) order by random() limit ?", (max_hab,))]
    for j in range(0, len(sin), 32):
        rs = escribe([texto(n, d, c)[:1500] for _, n, d, c in sin[j:j + 32]])
        with ix.mu:
            for (i, n, _, _), r in zip(sin[j:j + 32], rs):
                for l in (r or "").splitlines():
                    l = re.sub(r"^\s*([-*•]|\d+[.)])\s*", "", l).strip()
                    if 8 <= len(l) <= 600 and n not in l.lower(): ix.db.execute("insert into sint values(?,?)", (i, l))
            ix.db.commit()
    with ix.mu:
        pares = ix.db.execute("select id, consulta from (select e.id, e.consulta, 0 o from ev e join h on h.id=e.id where h.vivo=1 and h.vec=1 and e.bueno=1 union all "
                              "select s.id, s.consulta, 1 from sint s join h on h.id=s.id where h.vivo=1 and h.vec=1) order by o, random() limit ?", (MAX_PARES,)).fetchall()   # primero las reales
        otras = [i for (i,) in ix.db.execute("select id from h where vivo=1 and vec=1 order by random() limit ?", (MAX_POOL,))]
    if len(pares) < 100: return None
    ids = np.array([i for i, _ in pares]); pool = np.union1d(ids, otras); Vf = np.asarray(V[pool - 1], np.float32); Q = modelo([q for _, q in pares], True)
    hab = np.unique(ids); np.random.default_rng(1).shuffle(hab); n = len(hab) // 5; pos = np.searchsorted(pool, ids)
    juez, elige = np.isin(ids, hab[:n]), np.isin(ids, hab[n:2 * n]); ent = ~(juez | elige); C = negativos(Q[ent], pos[ent], Vf); mejor = None
    for lam in LAMBDAS:   # cuánto se puede apartar de la identidad: se elige con unas habilidades y se juzga con otras
        W = entrena(Q[ent], C, lam=lam); a = acierto(Q[elige], pos[elige], Vf, W)
        if mejor is None or a > mejor[0]: mejor = (a, lam, W)
    lam, W = mejor[1:]; a0, a1 = acierto(Q[juez], pos[juez], Vf), acierto(Q[juez], pos[juez], Vf, W)
    usa = (a1[0] - a0[0]) * 100 >= minimo and a1[1] >= a0[1]
    if usa:
        W = entrena(Q, negativos(Q, pos, Vf), lam=lam)   # ya validado: el definitivo aprende de todo
        tmp = os.path.join(ix.dir, f"ajuste.{os.getpid()}.npy"); np.save(tmp, W.astype(np.float32)); os.replace(tmp, os.path.join(ix.dir, "ajuste.npy"))
    r = dict(cuando=time.strftime("%Y-%m-%d %H:%M"), t=t0, consultas=len(pares), habilidades=int(len(hab)), total=ix.total(), segundos=round(time.time() - t0),
             antes=dict(hit1=round(a0[0], 3), r5=round(a0[1], 3)), despues=dict(hit1=round(a1[0], 3), r5=round(a1[1], 3)), se_usa=bool(usa), lam=lam)
    ix.m("afinado", r); return r

def toca_afinar(ix):   # cuándo vale la pena: suficientes habilidades y, desde la última vez, 10 % nuevas o 20 usos reales nuevos
    n = ix.total()
    if n < MIN_AFINAR: return False
    a = ix.m("afinado")
    if not a: return True
    with ix.mu: e = ix.db.execute("select count(*) from ev where t>?", (a["t"],)).fetchone()[0]
    return n - a["total"] >= max(50, a["total"] // 10) or e >= 20

if __name__ == "__main__":   # con un modelo de mentira (bolsa de palabras): índice, cambios, búsqueda, eventos, cambio de modelo y afinado
    import shutil, tempfile; tmp = tempfile.mkdtemp(); DIR = os.path.join(tmp, "datos")
    def falso(dim):
        def f(ts, consulta):
            v = np.zeros((len(ts), dim), np.float32)
            for i, t in enumerate(ts):
                for w in re.findall(r"\w+", t.lower()): v[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % dim] += 1
            return v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6)
        f.dim, f.nombre = dim, f"falso{dim}"; return f
    def hab(raiz, n, d, c="Pasos."):
        os.makedirs(f"{raiz}/{n}", exist_ok=True); open(f"{raiz}/{n}/SKILL.md", "w").write(f"---\nname: {n}\ndescription: {d}\n---\n{c}\n")
    R = f"{tmp}/skills"; modelo = falso(64)
    for i in range(5): hab(R, f"h{i}", f"cosa {i}")
    hab(R, "Mala", "nombre con mayúscula"); hab(R, "sin-desc", ""); os.symlink("/etc", f"{R}/fuera")
    r = busca([R], "lo que sea"); assert r["total"] == 5 and len(r["habilidades"]) == 5, r   # pocas: todas
    temas = ["facturas pdf contabilidad", "fotos recortar redimensionar", "git ramas conflictos", "docker contenedores imagen", "correo smtp enviar",
             "sql consultas índices", "audio ruido limpiar", "video subtítulos srt", "excel tablas fórmulas", "traducir documentos idioma",
             "tests pytest cobertura", "kubernetes despliegue pods", "mapas coordenadas rutas", "cron tareas programadas"]
    for i in range(5, 25): hab(R, f"h{i}", f"cosa {i}")
    for j, t in enumerate(temas): hab(R, f"tema-{j}", f"Ayuda con {t}", f"Usa herramientas de {t}.")
    ix = indice(R); ix.visto = 0; r = busca([R], "tengo conflictos entre ramas de git"); assert r["total"] == 39 and r["habilidades"][0]["nombre"] == "tema-2", r
    assert busca([R], "subtítulos srt")["habilidades"][0]["nombre"] == "tema-7"
    hab(R, "tema-2", "Ayuda con jardinería plantas"); shutil.rmtree(f"{R}/tema-7"); ix.visto = 0   # cambia una y se borra otra
    r = busca([R], "conflictos ramas git"); assert r["total"] == 38 and r["habilidades"][0]["nombre"] != "tema-2" and "tema-7" not in [h["nombre"] for h in r["habilidades"]], r
    assert busca([R], "jardinería plantas")["habilidades"][0]["nombre"] == "tema-2" and ix.V().shape[1] == 64
    h0 = busca([R], "docker contenedores")["habilidades"]; evento(R, "docker", h0[0]["ruta"], True); assert ix.empujes([h0[0]["id"]])[h0[0]["id"]] > 0
    evento(R, "docker", h0[0]["ruta"], False); assert ix.empujes([h0[0]["id"]])[h0[0]["id"]] < 0   # se deshizo
    open(ix.vf, "ab").write(b"xxx"); hab(R, "corte", "Ayuda con cerámica"); ix.visto = 0; assert busca([R], "cerámica")["habilidades"][0]["nombre"] == "corte" and os.path.getsize(ix.vf) % 128 == 0   # archivo cortado a medias: se repara
    evento(R, "docker", h0[0]["ruta"], True); n = lambda: ix.db.execute("select count(*) from ev").fetchone()[0]
    olvida(time.time() - 86400); assert n() == 2; olvida(); assert n() == 0   # 30 días, y "borrar todos mis datos"
    modelo = falso(32); busca([R], "docker"); assert ix.V().shape[1] == 32 and ix.m("modelo")["dim"] == 32   # cambió el modelo: vectores rehechos
    assert ingles("Use this when you need to edit PDF files") and not ingles("quiero editar los pdf de mi carpeta") and not ingles("hola")
    R3 = f"{tmp}/ingles"; veces = []; traduce = lambda t: veces.append(t) or "merge conflicts in git branches"
    for i in range(40): hab(R3, f"e{i}", f"Use this when you need help with the topic{i}")
    hab(R3, "git-help", "Resolve merge conflicts between the git branches"); q3 = "quiero arreglar las ramas que chocan"
    assert busca([R3], q3)["habilidades"][0]["nombre"] == "git-help" and busca([R3], q3) and veces == [q3]   # se traduce una sola vez
    busca([R3], "help with the topic3"); busca([R], "quiero cerámica"); assert len(veces) == 1; traduce = None   # ni lo que ya está en inglés ni con habilidades en español
    real = libre; libre = lambda: 1; hab(R, "nueva", "Ayuda con astronomía telescopios"); ix.visto = 0   # sin RAM: no calcula vectores, pero la encuentra por palabras
    n0 = len(ix.V()); assert busca([R], "astronomía telescopios")["habilidades"][0]["nombre"] == "nueva" and len(ix.V()) == n0 and afina(ix, None) is None
    libre = real; MAX_POOL, MAX_PARES = 150, 400; R2 = f"{tmp}/muchas"   # afina entero, con un conjunto más chico que la carpeta
    for i in range(260): hab(R2, f"m{i}", f"palabra{i} otra{i * 7}")
    ix2 = indice(R2); ix2.revisa(); ix2.al_modelo(); r = afina(ix2, lambda ts: [f"necesito {t.split()[1]} por favor\nquiero algo de {t.split()[2]}" for t in ts])
    assert r and r["consultas"] == 400 and r["total"] == 260 and not toca_afinar(ix2), r
    # afinado: consultas que nombran la habilidad con sinónimos que el modelo no conoce; W aprende a acercarlas
    rng = np.random.default_rng(0); D, n = 48, 300; V = rng.normal(size=(n, D)).astype(np.float32); V /= np.linalg.norm(V, axis=1, keepdims=True)
    M = rng.normal(size=(D, D)).astype(np.float32) * 0.15 + np.eye(D, dtype=np.float32); pos = np.repeat(np.arange(n), 4)
    Q = V[pos] @ np.linalg.inv(M) + rng.normal(size=(len(pos), D)).astype(np.float32) * 0.05; Q /= np.linalg.norm(Q, axis=1, keepdims=True)
    e = np.arange(len(pos)) % 4 != 0; W = entrena(Q[e], negativos(Q[e], pos[e], V), lam=1)
    a0, a1 = acierto(Q[~e], pos[~e], V), acierto(Q[~e], pos[~e], V, W); assert a1[0] > a0[0] + 0.3, (a0, a1)
    [i.db.close() for i in _indices.values()]; shutil.rmtree(tmp, ignore_errors=True); print(f"ok habilidades (afinado: Hit@1 {a0[0]:.2f} -> {a1[0]:.2f})")
