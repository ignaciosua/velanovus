# Efectos de sonido para los juegos: Lumina SFX (https://github.com/LuminaBench/lumina-sfx), unos 2900 sonidos (grabaciones CC0 + sinteticos).
# Licencia: codigo MIT; los sonidos se usan libremente en juegos y apps, pero esta PROHIBIDO ofrecer la coleccion como paquete o usarla para entrenar.
# Por eso cada quien la genera en su equipo y /v1/sonidos da solo los que pide un juego.
#   mp3/<id>.mp3 (mono, 64 kbps)  +  sonidos.json [{id, n, c, t, d, l, o}]  +  vectores.f32 [n, 384] en el mismo orden
# ponytail: sin las etiquetas de oido (AST, pide torch) ni los nombres en espanol (traduce); el servidor ya usa vectores_es.f32 si existe
import json, os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from modelos import guarda
AQUI = os.path.dirname(os.path.abspath(__file__))

def entrada(x): return {"id": x["id"], "n": x["name"], "c": x["category"], "t": x.get("tags", []), "d": round(float(x["durationSec"]), 2), "l": bool(x.get("loopable")), "o": []}
def texto(e): return f"{e['n']}. {e['c']}. {', '.join(e['t'])}"

def render(lumina, ids, mp3, lote=200):   # se puede interrumpir: sigue con los que falten
    os.makedirs(mp3, exist_ok=True); faltan = [i for i in ids if not os.path.exists(f"{mp3}/{i}.mp3")]
    for j in range(0, len(faltan), lote):
        with tempfile.TemporaryDirectory() as tmp:
            r = subprocess.run(["node", "--experimental-strip-types", f"{AQUI}/lumina_render.mjs", lumina, tmp, *faltan[j:j + lote]], capture_output=True, text=True)
            if r.returncode: raise OSError("node: " + r.stderr[-600:])
            def a_mp3(i):
                if not os.path.exists(f"{tmp}/{i}.wav"): return
                subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-y", "-i", f"{tmp}/{i}.wav", "-ac", "1", "-b:a", "64k", f"{tmp}/{i}.mp3"], check=True)
                shutil.move(f"{tmp}/{i}.mp3", f"{mp3}/{i}.mp3.part"); os.replace(f"{mp3}/{i}.mp3.part", f"{mp3}/{i}.mp3")
            with ThreadPoolExecutor(os.cpu_count() or 2) as ex: list(ex.map(a_mp3, faltan[j:j + lote]))
        print(f"  {min(j + lote, len(faltan))}/{len(faltan)} sounds", flush=True)

def construye(d):
    from externos import vectores
    L = json.load(open(f"{d}/git/catalog.json", encoding="utf-8"))["sounds"]; render(f"{d}/git", [x["id"] for x in L], f"{d}/mp3")
    E = [entrada(x) for x in L if os.path.exists(f"{d}/mp3/{x['id']}.mp3")]
    if len(E) < len(L) * 0.98: raise ValueError(f"only {len(E)} of {len(L)} sounds could be rendered")
    guarda(f"{d}/vectores.f32", vectores.usa([texto(e) for e in E], crudo=True)); guarda(f"{d}/sonidos.json", E)

if __name__ == "__main__":
    e = entrada({"id": "a", "name": "Door", "category": "Props", "tags": ["wood", "close"], "durationSec": 0.567}); assert texto(e) == "Door. Props. wood, close" and e["d"] == 0.57 and not e["l"]
    if len(sys.argv) == 3:   # <carpeta de lumina> <destino>: tres sonidos de verdad
        render(sys.argv[1], [x["id"] for x in json.load(open(f"{sys.argv[1]}/catalog.json"))["sounds"][:3]], sys.argv[2]); assert len(os.listdir(sys.argv[2])) == 3
