# Introducciones de Wikipedia (edición «mini» de Kiwix, CC BY-SA 4.0) -> SQLite con índice de texto.
import os, sqlite3, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "externos"))
from wikipedia import PORTAL, texto_html
from catalogos._zim import Zim
def construye(d, minimo=10000):
    z = Zim(f"{d}/datos.zim"); tmp = f"{d}/wiki.db.nuevo"; alias, A = {}, []
    if os.path.exists(tmp): os.remove(tmp)
    for i, esp, ruta, titulo, mime, x in z.entradas():
        if esp not in "AC" or PORTAL.match(titulo): continue
        if mime is None: alias.setdefault(x, []).append(titulo)
        elif mime.startswith("text/html"): A.append((*x, i, titulo))
    db = sqlite3.connect(tmp); db.execute("PRAGMA journal_mode=OFF"); db.execute("PRAGMA synchronous=OFF"); A.sort(); n = 0
    db.execute("CREATE VIRTUAL TABLE w USING fts5(titulo, alias, texto, tokenize='unicode61 remove_diacritics 2')"); actual = lee = None
    for k, p, i, titulo in A:
        if k != actual: actual, lee = k, z.cumulo(k)
        t = texto_html(lee(p).decode("utf-8", "ignore"))
        if len(t) < 40: continue
        db.execute("INSERT INTO w VALUES (?,?,?)", (titulo, " | ".join(alias.get(i, [])[:20]), t)); n += 1
        if n % 100000 == 0 and sys.stderr.isatty(): print(f"\r  {n} / {len(A)}", end="", file=sys.stderr)
    if n < minimo: raise ValueError("wikipedia: the file has too few articles")
    db.commit(); db.close(); os.replace(tmp, f"{d}/wiki.db")
if __name__ == "__main__":   # un ZIM mínimo hecho aquí: dos artículos comprimidos, un portal y una redirección
    import lzma, struct, tempfile
    import wikipedia as W
    hs = [b"<p>El ajolote es un anfibio que vive en los canales de Xochimilco, en la Ciudad de Mexico.</p>", b"<p>Oaxaca es un estado del sur de Mexico, con capital en Oaxaca de Juarez y ocho regiones.</p>"]
    o = [12 + sum(map(len, hs[:i])) for i in range(3)]; cum = b"\x04" + lzma.compress(struct.pack("<3I", *o) + b"".join(hs))
    dir_ = lambda p, t: struct.pack("<HBcIII", 0, 0, b"C", 0, 0, p) + t.encode() + b"\0" + t.encode() + b"\0"
    D = [dir_(0, "Ajolote"), dir_(1, "Oaxaca (estado)"), dir_(1, "Portal:México"), struct.pack("<HBcII", 0xFFFF, 0, b"C", 0, 0) + b"Ambystoma mexicanum\0\0"]
    mime = b"text/html\0\0"; pos = 80 + len(mime); P = []
    for x in D: P.append(pos); pos += len(x)
    purl, pclu = pos, pos + 8 * len(D); cab = struct.pack("<IHH16sIIQQQQIIQ", 72173914, 6, 1, b"", len(D), 1, purl, 0, pclu, 80, 0, 0, pclu + 8 + len(cum))
    with tempfile.TemporaryDirectory() as d:
        with open(f"{d}/datos.zim", "wb") as g: g.write(cab + mime + b"".join(D) + struct.pack(f"<{len(P)}Q", *P) + struct.pack("<Q", pclu + 8) + cum)
        construye(d, 2); W._ruta = lambda idioma: f"{d}/wiki.db"
        assert [r[0] for r in W.busca("¿qué es el Ambystoma mexicanum?")] == ["Ajolote"] and W.por_titulo(["oaxaca"])[0][0] == "Oaxaca (estado)" and "Xochimilco" in W.referencia("ajolote") and not W.busca("portal")
        W._db["es"].close()
