# Lo único que sale a internet desde los expertos. Apagado de fábrica: ajuste «internet» (VELANOVUS_INTERNET=1). Nunca se manda el mensaje entero ni quién eres.
# Solo direcciones públicas (ni este equipo ni tu red), con tope de tamaño, y lo bajado se guarda en la carpeta de datos para no pedirlo otra vez.
import ipaddress, json, os, re, socket, time, urllib.error, urllib.parse, urllib.request
AGENTE = "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"
def activo(): return os.environ.get("VELANOVUS_INTERNET") == "1"
def _ip_publica(ip):
    m = getattr(ip, "ipv4_mapped", None)
    if m is not None: ip = m
    return ip.is_global and not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified)
def publica(url):   # http(s) y su nombre resuelve solo a direcciones públicas
    u = urllib.parse.urlsplit(url)
    if u.scheme not in ("http", "https") or not u.hostname: return False
    try: ips = {ipaddress.ip_address(x[4][0]) for x in socket.getaddrinfo(u.hostname, u.port or (443 if u.scheme == "https" else 80))}
    except (OSError, ValueError): return False
    return bool(ips) and all(_ip_publica(i) for i in ips)
class _Redirige(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, hdrs, nueva):
        if not publica(nueva): raise urllib.error.URLError("redirección a una dirección no pública")
        return super().redirect_request(req, fp, code, msg, hdrs, nueva)
_abre = urllib.request.build_opener(_Redirige).open
def pide(url, maximo=20 << 20, plazo=20, **cab):   # -> (bytes, cabeceras)
    if not activo(): raise PermissionError("internet está apagado: se activa con ./scripts/setup --reconfigure --internet")
    if not publica(url): raise ValueError("dirección no pública")
    with _abre(urllib.request.Request(url, headers={"User-Agent": AGENTE, "Accept-Language": "es-MX,es;q=0.9,en;q=0.5", **cab}), timeout=plazo) as r:
        b = r.read(maximo + 1)
        if len(b) > maximo: raise ValueError("respuesta demasiado grande")
        return b, r.headers
def carpeta(n=""):
    d = os.path.join(os.environ.get("VELANOVUS_DATA") or os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "velanovus", "data"), "internet", n); os.makedirs(d, mode=0o700, exist_ok=True); return d
def guardado(clave, dura, baja):   # (dato, hora en que se bajó): de la copia si tiene menos de `dura` segundos; si la fuente falla, la copia vieja
    f = os.path.join(carpeta(), re.sub(r"[^\w.-]", "_", clave)[:120] + ".json")
    try:
        with open(f, encoding="utf-8") as g: viejo = json.load(g), os.path.getmtime(f)
    except (OSError, ValueError): viejo = None
    if viejo and time.time() - viejo[1] < dura: return viejo
    try: x = baja()
    except Exception as e:
        if viejo: return viejo
        if isinstance(e, PermissionError): raise
        raise RuntimeError(f"la fuente no respondió ({type(e).__name__}); intenta de nuevo en un momento") from e
    with open(f"{f}.{os.getpid()}.tmp", "w", encoding="utf-8") as g: json.dump(x, g, ensure_ascii=False)
    os.replace(f"{f}.{os.getpid()}.tmp", f); return x, time.time()
if __name__ == "__main__":
    import tempfile
    for u in ("http://127.0.0.1:8090/", "http://localhost/", "http://10.1.2.3/", "http://172.16.5.4/", "http://100.64.0.1/", "http://0.0.0.0/", "http://[::1]/", "http://[fe80::1]/", "http://[::ffff:127.0.0.1]/", "http://[::ffff:10.0.0.1]/", "http://169.254.169.254/", "file:///etc/passwd", "ftp://1.1.1.1/"): assert not publica(u), u
    assert publica("https://1.1.1.1/")
    os.environ.pop("VELANOVUS_INTERNET", None)
    try: pide("https://1.1.1.1/"); raise SystemExit("salió a internet apagado")
    except PermissionError: pass
    with tempfile.TemporaryDirectory() as os.environ["VELANOVUS_DATA"]:
        n = []; b = lambda: n.append(1) or {"a": len(n)}; mal = lambda: 1 / 0
        assert guardado("x/y", 60, b)[0] == guardado("x/y", 60, b)[0] == {"a": 1} and guardado("x/y", 0, b)[0] == {"a": 2} == guardado("x/y", 0, mal)[0]
        try: guardado("z", 60, mal); raise SystemExit("falta el error")
        except RuntimeError as e: assert "no respondió" in str(e)
    print("ok internet")
