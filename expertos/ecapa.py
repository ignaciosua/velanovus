# ECAPA-TDNN de SpeechBrain (Apache-2.0) en numpy: la red de los expertos idioma y hablantes, con sus pesos oficiales y sin PyTorch.
import collections, pickle, zipfile, numpy as np
def pesos(f):   # lee un .ckpt de PyTorch como datos: solo arreglos; cualquier otra clase se rechaza (un pickle puede traer código)
    z = zipfile.ZipFile(f); raiz = next(n for n in z.namelist() if n.endswith("/data.pkl"))[:-8]; tipos = {"FloatStorage": np.dtype("<f4"), "LongStorage": np.dtype("<i8")}
    def arma(st, ini, forma, pasos, *_):
        x = st[ini:ini + int(np.prod(forma, dtype=int))].reshape(forma)
        if tuple(pasos) != tuple(int(np.prod(forma[k + 1:], dtype=int)) for k in range(len(forma))): raise pickle.UnpicklingError("orden de memoria no esperado")
        return x
    class Lector(pickle.Unpickler):
        def find_class(self, m, n):
            if (m, n) == ("torch._utils", "_rebuild_tensor_v2"): return arma
            if (m, n) == ("collections", "OrderedDict"): return collections.OrderedDict
            if m == "torch" and n in tipos: return tipos[n]
            raise pickle.UnpicklingError(f"no permitido: {m}.{n}")
        def persistent_load(self, p): return np.frombuffer(z.read(f"{raiz}data/{p[2]}"), p[1])
    with z.open(raiz + "data.pkl") as g: return Lector(g).load()

def rasgos(X, n_mels):   # [lote, muestras] -> [lote, mel, cuadros]: fbank en dB (25 ms cada 10 ms, ventana de Hamming), sin la media de la frase
    V = .54 - .46 * np.cos(2 * np.pi * np.arange(400) / 400); X = np.pad(X, ((0, 0), (200, 200)))
    e = np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(X, 400, axis=1)[:, ::160] * V, axis=2)) ** 2
    hz = 700 * (10 ** (np.linspace(0, 2595 * np.log10(1 + 8000 / 700), n_mels + 2) / 2595) - 1); p = (np.linspace(0, 8000, 201)[None] - hz[1:-1, None]) / np.diff(hz)[:-1, None]
    d = 10 * np.log10(np.maximum(e @ np.maximum(0, np.minimum(p + 1, 1 - p)).T, 1e-10)); d = np.maximum(d, d.max((1, 2), keepdims=True) - 80)
    return (d - d.mean(1, keepdims=True)).astype(np.float32).transpose(0, 2, 1)

def norma(w, n, x): m, v, a, b = (w[f"{n}.norm.{k}"][:, None] for k in ("running_mean", "running_var", "weight", "bias")); return (x - m) / np.sqrt(v + 1e-5) * a + b
class Red:
    def __init__(self, f): self.w = pesos(f); self.mels = self.w["blocks.0.conv.conv.weight"].shape[1]
    def conv(self, n, x, d=1):   # convolución con relleno en espejo
        W, b = self.w[n + ".conv.weight"], self.w[n + ".conv.bias"]; k = W.shape[2]; m, T = d * (k - 1) // 2, x.shape[2]
        if k == 1: return W[:, :, 0] @ x + b[:, None]
        x = np.pad(x, ((0, 0), (0, 0), (m, m)), "reflect"); return sum(W[:, :, i] @ x[:, :, i * d:i * d + T] for i in range(k)) + b[:, None]
    def bn(self, n, x): return norma(self.w, n, x)
    def capa(self, n, x, d=1): return self.bn(n + ".norm", np.maximum(self.conv(n + ".conv", x, d), 0))
    def __call__(self, X):   # [lote, muestras a 16 kHz] -> [lote, huella]
        x = self.capa("blocks.0", rasgos(X, self.mels)); L = []
        for b, d in ((1, 2), (2, 3), (3, 4)):
            n = f"blocks.{b}."; y = self.capa(n + "tdnn1", x); P = np.split(y, 8, 1); R = [P[0]]
            for i in range(1, 8): R.append(self.capa(f"{n}res2net_block.blocks.{i - 1}", P[i] + (R[-1] if i > 1 else 0), d))
            y = self.capa(n + "tdnn2", np.concatenate(R, 1)); s = np.maximum(self.conv(n + "se_block.conv1", y.mean(2, keepdims=True)), 0)
            x = x + y / (1 + np.exp(-self.conv(n + "se_block.conv2", s))); L.append(x)
        x = self.capa("mfa", np.concatenate(L, 1)); est = lambda p: ((m := (p * x).sum(2, keepdims=True)), np.sqrt(np.maximum((p * (x - m) ** 2).sum(2, keepdims=True), 1e-12)))
        m, s = est(1 / x.shape[2]); u = np.ones((1, 1, x.shape[2]), np.float32); a = self.conv("asp.conv", np.tanh(self.capa("asp.tdnn", np.concatenate([x, m * u, s * u], 1))))
        a = np.exp(a - a.max(2, keepdims=True)); return self.conv("fc", self.bn("asp_bn", np.concatenate(est(a / a.sum(2, keepdims=True)), 1)))[:, :, 0]
