# Experto EXTERNO separa_musica: HTDemucs (42M; MIT) separa voz, bateria, bajo y resto de una cancion o de un audio con musica de fondo. ONNX, en la GPU si la hay.
import os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
DESCRIPCION = "Separacion de musica (HTDemucs): separa la voz de la musica de fondo, o una cancion en voz, bateria, bajo y otros instrumentos (karaoke, quitar la musica de un video antes de transcribirlo)."
ENTRADA = {"audios": "audios adjuntos a SEPARAR (ondas 16 kHz o rutas de archivo)", "fuente": "'vocals' (voz, por defecto), 'drums', 'bass', 'other' o 'musica' (todo menos la voz)"}
SALIDA = "por audio la fuente pedida (arreglo float32 a 16 kHz)"
POR_ELEMENTO = True
FUENTES = ["drums", "bass", "other", "vocals"]   # orden de salida de la red
MAX_MIN, SR, T = 10, 44100, 343980   # la red recibe siempre 7.8 s a 44.1 kHz
PASO = T * 3 // 4   # trozos encimados 25 %, como demucs.apply
PESO = np.minimum(np.arange(1, T + 1), np.arange(T, 0, -1)).astype(np.float32) / (T // 2)
_m = {}
def _red():
    import modelos, redes
    if not _m: _m["r"] = redes.Red(modelos.ruta("separa_musica", "htdemucs.onnx"), gpu=True)
    return _m["r"]
def separa(x, pesos):   # onda mono a 44.1 kHz -> mezcla de las fuentes segun sus pesos
    out, suma = np.zeros(len(x), np.float32), np.zeros(len(x), np.float32)
    for i in range(0, max(1, len(x)), PASO):
        c = x[i:i + T]; n = len(c); izq = (T - n) // 2   # el trozo corto va centrado, con silencio a los lados
        y = _red()(mix=np.broadcast_to(np.pad(c, (izq, T - n - izq)), (1, 2, T)).astype(np.float32))[0][0]
        out[i:i + n] += np.tensordot(pesos, y.mean(1), 1)[izq:izq + n] * PESO[:n]; suma[i:i + n] += PESO[:n]
        if i + T >= len(x): break
    return out / np.maximum(suma, 1e-9)
def usa(audios, fuente="vocals"):
    import audio
    from limpia_voz import _remuestrea
    if fuente not in FUENTES + ["musica"]: raise ValueError(f"separa_musica: fuente debe ser vocals, drums, bass, other o musica, no {fuente!r}")
    pesos = np.array([f == fuente or (fuente == "musica" and f != "vocals") for f in FUENTES], np.float32)
    if isinstance(audios, (str, np.ndarray)) and np.ndim(audios) < 2: audios = [audios]
    ws = [audio.lee(a, SR) if isinstance(a, str) else _remuestrea(np.asarray(a, np.float32).reshape(-1), 16000, SR) for a in audios]
    if any(len(w) > (MAX_MIN * 60 + 1) * SR for w in ws): raise ValueError(f"separa_musica: maximo {MAX_MIN} minutos por audio")
    out = []
    for w, a in zip(ws, audios):
        y = _remuestrea(separa(w, pesos), SR, 16000); n = round(len(w) * 16000 / SR) if isinstance(a, str) else np.size(a)
        out.append(np.pad(y[:n], (0, max(0, n - len(y)))))
    return out
if __name__ == "__main__":
    import modelos, time
    class Falsa:   # reparte la mezcla en partes conocidas: los trozos se deben volver a unir sin costuras
        def __call__(self, mix): return [np.stack([mix[0] * p for p in (.1, .2, .3, .4)])[None]]
    _m["r"] = Falsa(); x = np.random.default_rng(0).standard_normal(T * 2 + 999).astype(np.float32)
    for n in (1000, T, T + 1, len(x)): assert np.allclose(separa(x[:n], np.array([0, 0, 0, 1], np.float32)), x[:n] * .4, atol=1e-5), n
    assert np.allclose(separa(x, np.array([1, 1, 1, 0], np.float32)), x * .6, atol=1e-5); _m.clear()
    import habla
    if modelos.instalado("separa_musica") and habla.disponible():
        from limpia_voz import sisdr
        v = habla.usa(["Good morning, today we will review the progress of the project and the delivery dates of every team."])[0]; habla.apaga()
        t = np.arange(len(v)) / 16000; golpe = np.exp(-12 * (t % .5)); m = sum(np.sin(2 * np.pi * f * t) + .5 * np.sin(4 * np.pi * f * t) for f in (110, 220, 277.2, 329.6)) * golpe
        m = (m * np.sqrt((v ** 2).mean() / (m ** 2).mean())).astype(np.float32); t0 = time.time(); y = usa([v + m])[0]; z = usa([v + m], "musica")[0]
        print(f"voz {sisdr(v + m, v):.1f} -> {sisdr(y, v):.1f} dB, musica -> {sisdr(z, m):.1f} dB, {len(v) / 16000:.1f} s de audio dos veces en {time.time() - t0:.1f} s")
        assert len(y) == len(v) and sisdr(y, v) > 5 and sisdr(z, m) > 5
    print("ok separa_musica")
