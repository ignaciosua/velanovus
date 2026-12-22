# Experto EXTERNO descomprime: zip, tar y gz/xz/bz2 con la biblioteca estándar. Lo de adentro no se cree: ni rutas fuera de la carpeta, ni enlaces, ni bombas.
import bz2, gzip, lzma, os, shutil, sys, tarfile, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DESCRIPCION = "Descompresor: abre archivos comprimidos (zip, tar, tar.gz, tar.xz, gz, xz, bz2) y pasa AVIF/WebP a PNG y Opus a WAV."
ENTRADA = {"rutas": "archivos comprimidos ADJUNTOS: una ruta (texto) o lista de rutas (datos)"}
SALIDA = "por archivo: ruta de lo descomprimido y metodo"
POR_ELEMENTO = False
JAULA = True
MAX_BYTES, MAX_ARCHIVOS = 2 * 2**30, 10000
def _dentro(nombre, d):   # ruta segura dentro de d, o None si no hay nada que escribir
    n = nombre.replace("\\", "/"); p = [x for x in n.split("/") if x not in ("", ".")]
    if "\0" in n or n.startswith("/") or ":" in (n if os.name == "nt" else n[:3]) or any(not x.strip(". ") for x in p): raise ValueError(f"el archivo comprimido trae una ruta que sale de su carpeta: {nombre[:80]}")
    return os.path.join(d, *p) if p else None
def _copia(f, destino, llevo):   # con tope: el tamaño que declara un comprimido puede mentir
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    with open(destino, "xb") as g:
        while b := f.read(1 << 20):
            llevo += len(b)
            if llevo > MAX_BYTES: raise ValueError(f"lo que hay dentro pasa de {MAX_BYTES / 2**30:.1f} GB")
            g.write(b)
    return llevo
def _abre(r, d):   # -> método
    import programas.archivos as A
    llevo = n = 0
    def mas():
        nonlocal n; n += 1
        if n > MAX_ARCHIVOS: raise ValueError(f"trae más de {MAX_ARCHIVOS} archivos")
    if zipfile.is_zipfile(r):
        with zipfile.ZipFile(r) as z:
            for i in z.infolist():
                mas(); p = _dentro(i.filename, d)
                if i.flag_bits & 1: raise ValueError("el zip tiene contraseña")
                if not p or i.is_dir() or (i.external_attr >> 16) & 0o170000 == 0o120000: continue   # los enlaces no se crean
                with z.open(i) as f: llevo = _copia(f, A._libre(p), llevo)
        return "zip"
    try: t = tarfile.open(r, "r:*")
    except tarfile.TarError: t = None
    if t:
        with t:
            for i in t:
                mas(); p = _dentro(i.name, d)
                if p and i.isfile(): llevo = _copia(t.extractfile(i), A._libre(p), llevo)
        return "tar"
    e = os.path.splitext(r)[1].lower()
    if e not in (".gz", ".xz", ".bz2"): raise ValueError(f"no sé abrir {e or 'ese archivo'}: puedo con zip, tar, gz, xz y bz2")   # ponytail: 7z, rar y zst pedirían programas o paquetes aparte
    with {".gz": gzip, ".xz": lzma, ".bz2": bz2}[e].open(r) as f: _copia(f, os.path.join(d, os.path.splitext(os.path.basename(r))[0]), 0)
    return e[1:]
def uno(r, jaula=None):
    import programas.archivos as A
    b, e = os.path.splitext(os.path.basename(r)); e = e.lower(); c = os.path.join(jaula, "descomprimidos") if jaula else os.path.dirname(os.path.abspath(r)); os.makedirs(c, exist_ok=True)
    if e in (".avif", ".webp"):
        from PIL import Image
        with Image.open(r) as im: im.save(s := A._libre(f"{c}/{b}.png"))
        return dict(ruta=r, salida=s, metodo=f"{e[1:]} -> PNG")
    if e == ".opus":
        import subprocess
        s = A._libre(f"{c}/{b}.wav"); subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file,pipe", "-i", r, s], check=True, timeout=600); return dict(ruta=r, salida=s, metodo="Opus -> WAV")
    d = A._libre(os.path.join(c, b[:-4] if b.lower().endswith(".tar") else b)); os.makedirs(d)
    try: met = _abre(r, d)
    except (zipfile.BadZipFile, tarfile.TarError, EOFError, lzma.LZMAError, OSError, NotImplementedError) as x: shutil.rmtree(d, ignore_errors=True); raise ValueError(f"el archivo está dañado o no es lo que dice: {x}") from None
    except BaseException: shutil.rmtree(d, ignore_errors=True); raise
    return dict(ruta=r, salida=d, metodo=met, archivos=sum(len(f) for _, _, f in os.walk(d)))
def usa(rutas, jaula=None): return [uno(str(r), jaula) for r in ([rutas] if isinstance(rutas, str) else rutas)]
if __name__ == "__main__":
    import io, tempfile, warnings; warnings.simplefilter("ignore")   # el zip con nombres repetidos es a propósito
    with tempfile.TemporaryDirectory() as t:
        def hace(n, *xs):
            with zipfile.ZipFile(f"{t}/{n}", "w", zipfile.ZIP_DEFLATED) as z: [z.writestr(a, b) for a, b in xs]
            return f"{t}/{n}"
        r = usa(hace("bien.zip", ("a/b.txt", "hola"), ("a/b.txt", "otra")), jaula=t)[0]; assert r["archivos"] == 2 and open(f"{r['salida']}/a/b.txt").read() == "hola", r
        with tarfile.open(f"{t}/x.tar.gz", "w:gz") as z:
            i = tarfile.TarInfo("enlace"); i.type = tarfile.SYMTYPE; i.linkname = "/etc/passwd"; z.addfile(i); i = tarfile.TarInfo("n.txt"); i.size = 4; z.addfile(i, io.BytesIO(b"hola"))
        r = usa(f"{t}/x.tar.gz", jaula=t)[0]; assert os.listdir(r["salida"]) == ["n.txt"] and os.path.basename(r["salida"]) == "x", r
        with gzip.open(f"{t}/nota.txt.gz", "wb") as f: f.write(b"hola")
        assert open(usa(f"{t}/nota.txt.gz", jaula=t)[0]["salida"] + "/nota.txt").read() == "hola"
        MAX_BYTES = 1 << 21; open(f"{t}/roto.zip", "wb").write(b"PK\3\4nada"); antes = sorted(os.listdir(f"{t}/descomprimidos"))
        for mal in (hace("fuera.zip", ("../../fuera.txt", "x")), hace("raiz.zip", ("/etc/x", "x")), hace("win.zip", ("C:\\x", "x")), hace("bomba.zip", ("b", b"\0" * (3 << 20))), f"{t}/roto.zip"):
            try: usa(mal, jaula=t); raise AssertionError(mal)
            except ValueError: pass
        assert sorted(os.listdir(f"{t}/descomprimidos")) == antes and not os.path.exists(f"{t}/fuera.txt")
    print("ok descomprime")
