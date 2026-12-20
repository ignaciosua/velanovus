# Lector secuencial de archivos ZIM (openZIM, el formato de Kiwix): solo lo que hace falta para recorrer los artículos una vez. Formato: https://wiki.openzim.org/wiki/ZIM_file_format
import lzma, struct
def _zstd(b):
    try: from compression import zstd   # Python 3.14
    except ImportError:
        import subprocess; return subprocess.run(["zstd", "-dcq"], input=b, capture_output=True, check=True).stdout
    return zstd.decompress(b)
class Zim:
    def __init__(s, ruta):
        s.f = open(ruta, "rb"); c = s.f.read(80); magia, s.mayor, _, _, s.n, s.nc, s.purl, _, s.pclu, pmime, _, _, s.suma = struct.unpack("<IHH16sIIQQQQIIQ", c)
        if magia != 72173914 or s.mayor not in (5, 6): raise ValueError("no es un archivo ZIM conocido")
        s.f.seek(pmime); s.mimes = s.f.read(min(65536, s.purl - pmime if s.purl > pmime else 65536)).split(b"\0\0")[0].decode().split("\0")
    def _lee(s, pos, n): s.f.seek(pos); return s.f.read(n)
    def entradas(s):   # (índice, espacio, ruta, título, mime o None, (cúmulo, pieza) o índice al que redirige)
        P = struct.unpack(f"<{s.n}Q", s._lee(s.purl, 8 * s.n))
        for i in sorted(range(s.n), key=P.__getitem__):   # en el orden del archivo
            b = s._lee(P[i], 4096); m, _, esp = struct.unpack_from("<HBc", b); red = m == 0xFFFF
            if not red and m >= len(s.mimes): continue
            j = 12 if red else 16; u, t = b[j:].split(b"\0")[:2]; u = u.decode("utf-8", "replace"); t = t.decode("utf-8", "replace") or u
            yield i, esp.decode("latin-1"), u, t, None if red else s.mimes[m], struct.unpack_from("<I", b, 8)[0] if red else struct.unpack_from("<II", b, 8)
    def cumulo(s, k):   # -> función pieza -> bytes
        a = struct.unpack("<Q", s._lee(s.pclu + 8 * k, 8))[0]; b = struct.unpack("<Q", s._lee(s.pclu + 8 * k + 8, 8))[0] if k + 1 < s.nc else 0
        x = s._lee(a, (b - a) if b > a else 64 << 20); tipo, ancho = x[0] & 15, 8 if x[0] & 16 else 4
        d = x[1:] if tipo in (0, 1) else lzma.LZMADecompressor().decompress(x[1:]) if tipo == 4 else _zstd(x[1:]) if tipo == 5 else None
        if d is None: raise ValueError(f"compresión {tipo} desconocida")
        n = int.from_bytes(d[:ancho], "little") // ancho; o = struct.unpack_from(f"<{n}{'Q' if ancho == 8 else 'I'}", d); return lambda p: d[o[p]:o[p + 1]]
