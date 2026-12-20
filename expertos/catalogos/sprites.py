# Biblioteca de pixel art para los juegos 2D: de Pixel Art Atlas 1.4M (CC0, Angais; 16x16, 6194 temas) toma 4 variantes por tema.
#   sprites.json  [{s: tema, c: descripcion, p: ["#rrggbb", ...], x: base64 de 256 indices (0 = transparente)}]  + vectores.f32 [n, 384] en el mismo orden
#   temas.json + temas.f32: se busca primero el tema y luego la variante (server/sprites.go)
import base64, collections, json, os, zipfile, numpy as np
from modelos import guarda

def elige(objetos, tokens, split, n=4, semilla=0):   # n por tema, del entrenamiento, con 30..240 pixeles visibles (ni casi vacios ni cuadros llenos)
    por = collections.defaultdict(list)
    for i, o in enumerate(objetos): por[o].append(i)
    rng = np.random.default_rng(semilla); out = []
    for o in sorted(por):
        ids = np.array(por[o]); rng.shuffle(ids); tomados = []
        for i in ids:
            if split[i] == 0 and 30 <= int((tokens[i] != 0).sum()) <= 240: tomados.append(int(i))
            if len(tomados) == n: break
        out += tomados
    return out

def compacta(fila, paleta):   # 256 indices de la paleta global -> paleta propia (hex) + 256 bytes en base64
    usados = [int(u) for u in np.unique(fila) if u != 0]; local = {u: k + 1 for k, u in enumerate(usados)}
    return ["#%02x%02x%02x" % tuple(int(v) for v in paleta[u]) for u in usados], base64.b64encode(bytes(local.get(int(u), 0) for u in fila)).decode()

def construye(d):
    from externos import vectores
    with zipfile.ZipFile(os.path.join(d, "pixel-art-16x16-1.4m.zip")) as z:
        arr = lambda n: np.load(z.open(n), allow_pickle=False)
        tokens, paleta, split = arr("tokens.npy"), arr("palette.npy"), arr("split.npy"); objetos, capt = json.load(z.open("objects.json")), json.load(z.open("captions.json"))
    ids = elige(objetos, tokens, split); sp = [dict(s=objetos[i], c=capt[i], **dict(zip("px", compacta(tokens[i], paleta)))) for i in ids]; temas = sorted({s["s"] for s in sp})
    print(f"  {len(sp)} sprites, {len(temas)} subjects; computing vectors on the CPU", flush=True)
    guarda(f"{d}/vectores.f32", vectores.usa([f"{s['s']}: {s['c']}" for s in sp], crudo=True)); guarda(f"{d}/temas.f32", vectores.usa(temas, crudo=True))
    guarda(f"{d}/temas.json", temas); guarda(f"{d}/sprites.json", sp)

if __name__ == "__main__":
    t = np.zeros((4, 256), np.uint8); t[0, :100] = 7; t[1, :10] = 7; t[2, :100] = 3; t[3, :100] = 5
    assert elige(["b", "b", "a", "a"], t, [0, 0, 0, 1]) == [2, 0]   # por tema, sin los casi vacios ni los de validacion
    p, x = compacta(t[0], np.arange(30).reshape(10, 3)); assert p == ["#151617"] and base64.b64decode(x) == bytes([1] * 100 + [0] * 156)
