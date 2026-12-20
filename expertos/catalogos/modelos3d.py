# Catalogo de modelos 3D low poly de Polyfork (https://polyfork.dev; los gratis son CC BY 4.0: cada escena muestra su credito).
# Baja SOLO los textos, una vez y despacio (piden no bajar los archivos en masa): cada GLB se baja la primera vez que un juego lo usa (server/modelos3d.go).
#   catalogo.json  [{id, t: titulo, c: clase, k: kit, m: [x, y, z] metros, tri, rig, ik}]  + vectores.f32 [n, 384] en el mismo orden
import json, time, urllib.error, urllib.request
from modelos import guarda
API = "https://polyfork.dev/api/assets"

def pagina(n, por=100):
    for intento in range(5):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(f"{API}?per_page={por}&page={n}&free=1", headers={"User-Agent": "velanovus (local game builder; catalogue sync, once)"}), timeout=60))
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(10 * (intento + 1))   # piden bajar el ritmo
    raise OSError("polyfork.dev is busy; try again later")

def fila(a):
    m = a.get("size_m") or {}
    return {"id": a["id"], "t": a["title"], "c": a.get("class") or "", "k": a.get("kit") or "", "m": [m.get("x", 0), m.get("y", 0), m.get("z", 0)],
            "tri": a.get("triangles") or 0, "rig": bool(a.get("has_rig")), "ik": a.get("ik_type") or ""}

def construye(d):
    from externos import vectores
    p = pagina(1); filas = {}; total = p["total"]; n = 1
    while True:
        filas.update({a["id"]: fila(a) for a in p["assets"] if a.get("free") and a.get("id") and a.get("title")}); n += 1
        if (n - 1) * 100 >= total: break
        time.sleep(1); p = pagina(n)
    if len(filas) < total * 0.9: raise ValueError(f"incomplete catalogue: {len(filas)} of {total}")
    filas = list(filas.values()); print(f"  {len(filas)} models; computing vectors on the CPU", flush=True)
    guarda(f"{d}/vectores.f32", vectores.usa([f"{f['t']} ({f['c']})" for f in filas], crudo=True)); guarda(f"{d}/catalogo.json", filas)

if __name__ == "__main__":
    f = fila({"id": "a-1", "title": "Car", "size_m": {"x": 2, "y": 1.5, "z": 4}}); assert f["m"] == [2, 1.5, 4] and f["c"] == "" and f["rig"] is False
