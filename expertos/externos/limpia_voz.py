# Experto EXTERNO limpia_voz: DeepFilterNet3 (2.1M; MIT/Apache-2.0), ONNX oficial en el CPU: quita ruido de fondo de la voz, para ESCUCHAR mejor.
# Medido en el proyecto original: NO ayuda a transcribir (el filtro también se come voz). No encadenarlo antes de futo.
# El espectro, los rasgos y el filtro de alrededor siguen a libDF (48 kHz, ventana de Vorbis de 20 ms cada 10 ms, 32 bandas ERB).
import os, subprocess, sys, threading, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DESCRIPCION = "Limpieza de ruido en audios de voz (DeepFilterNet3): quita ruido de fondo, ventiladores, trafico o murmullo para ESCUCHAR mejor una grabacion. No sirve para transcribir mejor (para eso usar futo directo)."
ENTRADA = {"audios": "audios adjuntos a LIMPIAR (ondas 16 kHz o rutas de archivo)", "atenuacion": "dB maximos de ruido a quitar (opcional; sin limite)"}
SALIDA = "por audio el audio limpio (arreglo float32 a 16 kHz)"
POR_ELEMENTO = True
MAX_MIN, N, H, NDF = 5, 960, 480, 96
V = np.sin(.5 * np.pi * np.sin(np.pi * (np.arange(N) + .5) / N) ** 2)
_m = {}; _carga = threading.Lock()
def _bandas():   # ancho de cada banda ERB, con 2 frecuencias como mínimo
    erb = lambda f: 9.265 * np.log1p(f / (24.7 * 9.265)); out, prev, sobra = [], 0, 0
    for i in range(1, 33):
        fb = int(round(24.7 * 9.265 * (np.exp(erb(24000) / 32 * i / 9.265) - 1) / 50)); n = fb - prev - sobra; sobra = max(0, 2 - n); out.append(max(2, n)); prev = fb
    out[-1] += 481 - sum(out); return np.array(out)
B = _bandas(); INI = np.r_[0, np.cumsum(B)[:-1]]
def _red():
    import modelos, redes
    with _carga:
        if not _m:
            for n in ("enc", "erb_dec", "df_dec"): _m[n] = redes.sesion(modelos.ruta("limpia_voz", n + ".onnx"))
    return _m
def _remuestrea(w, a, b): return np.frombuffer(subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(a), "-ac", "1", "-i", "-", "-f", "f32le", "-ar", str(b), "-"], input=w.astype("<f4").tobytes(), capture_output=True, check=True).stdout, np.float32)
def espectro(x):   # el primer cuadro mira medio hop de silencio, como en tiempo real
    x = np.pad(x, (H, -len(x) % H + N)); return np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x, N)[::H] * V, axis=1).astype(np.complex64) / N
def onda(E, n):
    y = np.fft.irfft(E * N, N, axis=1) * V; s = np.zeros((len(y) + 1) * H); s[:-H] += y[:, :H].ravel(); s[H:] += y[:, H:].ravel(); return s[H:H + n].astype(np.float32)
def _media(x, s, a=.99):   # media que olvida poco a poco, cuadro por cuadro
    out = np.empty_like(x)
    for t in range(len(x)): s = x[t] * (1 - a) + s * a; out[t] = s
    return out
def limpia(x, atenuacion=None):   # 48 kHz -> 48 kHz
    r = _red(); E = espectro(x); T = len(E); adelanta = lambda f: np.concatenate([f[2:], np.zeros_like(f[:2])])   # las redes ven 2 cuadros hacia adelante
    e = 10 * np.log10(np.add.reduceat(np.abs(E) ** 2, INI, axis=1) / B + 1e-10); e = (e - _media(e, np.linspace(-60, -90, 32))) / 40
    c = E[:, :NDF]; c = c / np.sqrt(_media(np.abs(c), np.linspace(.001, .0001, NDF)))
    s = dict(zip([o.name for o in r["enc"].get_outputs()], r["enc"].run(None, {"feat_erb": adelanta(e)[None, None].astype(np.float32), "feat_spec": adelanta(np.stack([c.real, c.imag], 1)).transpose(1, 0, 2)[None].astype(np.float32)})))
    m, = r["erb_dec"].run(["m"], {k: s[k] for k in ("emb", "e3", "e2", "e1", "e0")}); k, = r["df_dec"].run(["coefs"], {"emb": s["emb"], "c0": s["c0"]})
    Y = E * np.repeat(m.reshape(T, 32), B, axis=1); k = k.reshape(T, NDF, 5, 2); P = np.pad(E[:, :NDF], ((2, 2), (0, 0)))
    Y[:, :NDF] = sum(P[i:i + T] * (k[:, :, i, 0] + 1j * k[:, :, i, 1]) for i in range(5))   # voz: filtro complejo de 5 cuadros; agudos: ganancia por banda
    if atenuacion: g = 10 ** (-abs(float(atenuacion)) / 20); Y = E * g + Y * (1 - g)
    return onda(Y, len(x))
def usa(audios, atenuacion=None):
    import audio
    ws = audio.ondas(audios)
    if any(len(w) > (MAX_MIN * 60 + 1) * 16000 for w in ws): raise ValueError(f"limpia_voz: máximo {MAX_MIN} minutos por audio")
    out = []
    for w in ws: y = _remuestrea(limpia(_remuestrea(w, 16000, 48000), atenuacion), 48000, 16000)[:len(w)] if len(w) else w; out.append(np.pad(y, (0, len(w) - len(y))))
    return out
def sisdr(y, x): x, y = x - x.mean(), y - y.mean(); a = (y @ x) / (x @ x); return 10 * np.log10(((a * x) ** 2).sum() / ((y - a * x) ** 2).sum())
if __name__ == "__main__":
    r = np.random.default_rng(0); x = r.standard_normal(50000).astype(np.float32); assert B.sum() == 481 and np.abs(onda(espectro(x), len(x)) - x).max() < 1e-4   # ida y vuelta exacta
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import habla
    if habla.disponible():
        v = habla.usa(["Good morning, today we will review the progress of the project and the delivery dates."])[0]; habla.apaga()
        s = v + r.standard_normal(len(v)).astype(np.float32) * np.sqrt((v ** 2).mean() / 10 ** .5); y = usa([s])[0]; print(f"ruido a 5 dB: {sisdr(s, v):.1f} -> {sisdr(y, v):.1f} dB"); assert sisdr(y, v) > sisdr(s, v) + 5
    print("ok limpia_voz")
