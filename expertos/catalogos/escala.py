# Real-ESRGAN x4plus: del .pth oficial (se lee como datos, sin ejecutar nada) a una red ONNX.
import os, struct
import numpy as np
def _v(n):   # varint
    o = b""
    while n > 127: o += bytes([n & 127 | 128]); n >>= 7
    return o + bytes([n])
def _c(k, x): return _v(k << 3) + _v(x) if isinstance(x, int) else _v(k << 3 | 2) + _v(len(x)) + x if isinstance(x, bytes) else _c(k, x.encode())   # un campo de protobuf
def _tensor(n, a): return b"".join(_c(1, d) for d in a.shape) + _c(2, {"f": 1, "i": 7}[a.dtype.kind]) + _c(8, n) + _c(9, a.tobytes())
def _attr(n, x): return _c(1, n) + (_v(2 << 3 | 5) + struct.pack("<f", x) + _c(20, 1) if isinstance(x, float) else _c(3, x) + _c(20, 2) if isinstance(x, int) else _c(4, x) + _c(20, 3) if isinstance(x, str) else b"".join(_c(8, i) for i in x) + _c(20, 7))
def _es(n, forma): return _c(1, n) + _c(2, _c(1, _c(1, 1) + _c(2, b"".join(_c(1, _c(1, d) if isinstance(d, int) else _c(2, d)) for d in forma))))
def red(P, bloques=23):   # la arquitectura RRDBNet (BSD-3, xinntao/BasicSR): solo convoluciones, sumas y LeakyReLU
    nodos, inis, k = [], [_tensor("r", np.float32(.2).reshape(())), _tensor("x2", np.array([1, 1, 2, 2], np.float32))], [0]
    def op(t, *e, **a): k[0] += 1; s = f"t{k[0]}"; nodos.append(b"".join(_c(1, x) for x in e) + _c(2, s) + _c(4, t) + b"".join(_c(5, _attr(n, v)) for n, v in a.items())); return s
    def conv(n, x):
        for q in ("weight", "bias"): inis.append(_tensor(f"{n}.{q}", np.ascontiguousarray(P[f"{n}.{q}"], np.float32)))
        return op("Conv", x, n + ".weight", n + ".bias", pads=[1, 1, 1, 1], kernel_shape=[3, 3])
    lr = lambda x: op("LeakyRelu", x, alpha=.2); suma = lambda a, b: op("Add", op("Mul", a, "r"), b)
    x = ini = conv("conv_first", "x")
    for b in range(bloques):
        y = x
        for d in (1, 2, 3):
            c = [y]
            for i in range(1, 5): c.append(lr(conv(f"body.{b}.rdb{d}.conv{i}", op("Concat", *c, axis=1) if len(c) > 1 else c[0])))
            y = suma(conv(f"body.{b}.rdb{d}.conv5", op("Concat", *c, axis=1)), y)
        x = suma(y, x)
    x = op("Add", ini, conv("conv_body", x))
    for n in ("conv_up1", "conv_up2"): x = lr(conv(n, op("Resize", x, "", "x2", mode="nearest", coordinate_transformation_mode="asymmetric", nearest_mode="floor")))
    x = conv("conv_last", lr(conv("conv_hr", x))); nodos.append(_c(1, x) + _c(2, "y") + _c(4, "Identity"))
    g = b"".join(_c(1, n) for n in nodos) + _c(2, "rrdb") + b"".join(_c(5, t) for t in inis) + _c(11, _es("x", [1, 3, "h", "w"])) + _c(12, _es("y", [1, 3, "h4", "w4"]))
    return _c(1, 8) + _c(7, g) + _c(8, _c(1, "") + _c(2, 13))
def construye(d):
    import ecapa
    P = ecapa.pesos(os.path.join(d, "RealESRGAN_x4plus.pth")); P = P.get("params_ema", P)
    with open(f"{d}/escala.tmp", "wb") as f: f.write(red(P))
    os.replace(f"{d}/escala.tmp", f"{d}/escala.onnx")
if __name__ == "__main__":   # sin el modelo: con todos los pesos en cero la red existe, abre y devuelve 4 veces el tamaño
    class Z(dict):
        def __missing__(s, n):
            c, q = n.rsplit(".", 1); u = c.split("conv")[-1]; r = ".rdb" in c
            sal = 3 if c == "conv_last" else 32 if r and u != "5" else 64; ent = 3 if c == "conv_first" else 64 + 32 * (int(u) - 1) if r else 64
            return np.zeros((sal, ent, 3, 3) if q == "weight" else sal, np.float32)
    import onnxruntime as ort; s = ort.InferenceSession(red(Z(), 1), providers=["CPUExecutionProvider"]); assert s.run(None, {"x": np.zeros((1, 3, 8, 10), np.float32)})[0].shape == (1, 3, 32, 40)
