"""Tareas difíciles para tests/agente_banco.py (--dificil). Cada una trae una solución buena: `python3 tests/agente_dificil.py`
comprueba que el calificador la acepta y que rechaza la carpeta sin arreglar."""
import csv, io, json, os, subprocess, sys, tempfile

PY = sys.executable
TAREAS = []   # (nombre, pedidos, funcion(d, r), solucion(d), grupo)


def pon(d, archivos):
    for r, t in archivos.items():
        p = os.path.join(d, r)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w") as f:
            f.write(t)


def lee(d, r):
    try:
        with open(os.path.join(d, r)) as f:
            return f.read()
    except OSError:
        return ""


def cambia(d, r, a, b):
    t = lee(d, r)
    assert a in t, (r, a)
    pon(d, {r: t.replace(a, b)})


def corre(d, *c, **env):
    return subprocess.run([PY, *c], cwd=d, capture_output=True, text=True, timeout=60, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", **env})


def tarea(grupo, es, en, archivos, bueno):
    def pone(f):
        def g(d, r):
            return pon(d, archivos) if r is None else f(d)
        g.__name__ = f.__name__
        TAREAS.append((f.__name__, {"es": es, "en": en}, g, bueno, grupo))
        return f
    return pone


# --- el error está lejos de donde se nota ---

@tarea("ajuste", "El total que imprime python3 reporte.py es menor que el real. Encuentra por qué y corrígelo.",
       "The total printed by python3 reporte.py is lower than the real one. Find out why and fix it.", {
           "reporte.py": "from calculo import total\nfrom lectura import carga\n\nprint(f\"Total: {total(carga('ventas.csv')):.2f}\")\n",
           "calculo.py": "def total(ventas):\n    return sum(v['monto'] for v in ventas if v['monto'])\n",
           "lectura.py": "import csv\n\n\ndef numero(t):\n    try:\n        return float(t)\n    except ValueError:\n        return 0\n\n\ndef carga(ruta):\n    with open(ruta) as f:\n        return [{'cliente': r['cliente'], 'monto': numero(r['monto'])} for r in csv.DictReader(f)]\n",
           "ventas.csv": "cliente,monto\nAna,120.50\nLuis,\"1,200.00\"\nEva,$300\nHugo, 45 \nIris,\"$2,000.25\"\n"},
       lambda d: cambia(d, "lectura.py", "return float(t)", "return float(t.replace(',', '').replace('$', ''))"))
def origen_lejano(d):
    if corre(d, "reporte.py").stdout.strip() != "Total: 3665.75":
        return False
    pon(d, {"ventas.csv": "cliente,monto\nA,\"$10,000.10\"\nB,5\nC, $7 \n"})
    return corre(d, "reporte.py").stdout.strip() == "Total: 10012.10"


@tarea("guardada", "En python3 tienda.py el segundo cliente aparece con las compras del primero. Corrige el error en todo el proyecto.",
       "In python3 tienda.py the second customer shows the purchases of the first one. Fix the error across the whole project.", {
           "tienda.py": "from clientes import nuevo, compra\n\na = nuevo('Ana')\ncompra(a, 'pan')\nb = nuevo('Beto')\nprint(a['compras'], b['compras'])\n",
           "clientes.py": "def nuevo(nombre, compras=[]):\n    return {'nombre': nombre, 'compras': compras}\n\n\ndef compra(c, que):\n    c['compras'].append(que)\n    return c\n",
           "proveedores.py": "BASE = {'pagos': [], 'activo': True}\n\n\ndef nuevo(nombre):\n    p = dict(BASE)\n    p['nombre'] = nombre\n    return p\n\n\ndef paga(p, monto):\n    p['pagos'].append(monto)\n    return p\n",
           "pedidos.py": "def agrupa(pedidos, grupos={}):\n    for p in pedidos:\n        grupos.setdefault(p['ciudad'], []).append(p['id'])\n    return grupos\n"},
       lambda d: (cambia(d, "clientes.py", "compras=[]):\n    return", "compras=None):\n    compras = [] if compras is None else compras\n    return"), cambia(d, "proveedores.py", "p = dict(BASE)", "p = {**BASE, 'pagos': []}"), cambia(d, "pedidos.py", "grupos={}):", "grupos=None):\n    grupos = {} if grupos is None else grupos")))
def dato_compartido(d):
    return corre(d, "-c", "import clientes as c, proveedores as p, pedidos as q\na=c.nuevo('a'); c.compra(a,'x'); b=c.nuevo('b'); assert b['compras']==[] and a['compras']==['x']\nm=p.nuevo('a'); p.paga(m,1); assert p.nuevo('b')['pagos']==[]\nq.agrupa([{'ciudad':'P','id':1}]); assert q.agrupa([{'ciudad':'P','id':2}])=={'P':[2]}").returncode == 0


@tarea("ajuste", "La factura en dólares sale con el precio en pesos cuando antes se calculó la de pesos (python3 factura.py). Corrígelo sin quitar la caché, porque la consulta es lenta.",
       "The invoice in dollars comes out with the price in pesos when the one in pesos was calculated first (python3 factura.py). Fix it without removing the cache, because the lookup is slow.", {
           "factura.py": "import sesion\nfrom precios import precio\n\n\ndef factura(moneda, productos):\n    sesion.moneda = moneda\n    return round(sum(precio(p) for p in productos), 2)\n\n\nif __name__ == '__main__':\n    print(factura('MXN', ['taza', 'plato']), factura('USD', ['taza', 'plato']))\n",
           "sesion.py": "moneda = 'MXN'\n",
           "precios.py": "import sesion\nfrom catalogo import consulta\n\n_cache = {}\n\n\ndef precio(producto):\n    if producto not in _cache:\n        base = consulta(producto)\n        _cache[producto] = base if sesion.moneda == 'MXN' else base / 20\n    return _cache[producto]\n",
           "catalogo.py": "consultas = 0\nPRECIOS = {'taza': 100, 'plato': 60}\n\n\ndef consulta(p):  # lenta: va al servidor\n    global consultas\n    consultas += 1\n    return PRECIOS[p]\n"},
       lambda d: cambia(d, "precios.py", "    if producto not in _cache:\n        base = consulta(producto)\n        _cache[producto] = base if sesion.moneda == 'MXN' else base / 20\n    return _cache[producto]", "    if producto not in _cache:\n        _cache[producto] = consulta(producto)\n    base = _cache[producto]\n    return base if sesion.moneda == 'MXN' else base / 20"))
def cache_equivocada(d):
    return corre(d, "-c", "import catalogo\nfrom factura import factura as f\nassert f('MXN',['taza','plato'])==160 and f('USD',['taza','plato'])==8 and f('MXN',['taza'])==100 and f('USD',['taza'])==5\nassert catalogo.consultas<=4, catalogo.consultas").returncode == 0


# --- falla solo a veces ---

@tarea("ajuste", "La prueba de esta carpeta (python3 -m unittest) falla a veces y a veces pasa. Haz que el programa dé siempre el mismo resultado, sin cambiar la prueba.",
       "The test in this folder (python3 -m unittest) sometimes fails and sometimes passes. Make the program always give the same result, without changing the test.", {
           "etiquetas.py": "def principales(textos, n=3):\n    cuenta = {}\n    for t in textos:\n        for p in set(t.lower().split()):\n            cuenta[p] = cuenta.get(p, 0) + 1\n    return sorted(cuenta, key=lambda p: -cuenta[p])[:n]\n",
           "test_etiquetas.py": "import unittest\nfrom etiquetas import principales\n\n\nclass T(unittest.TestCase):\n    def test_orden(self):  # si empatan, por orden alfabético\n        self.assertEqual(principales(['sol mar luna', 'mar sol', 'sol pez']), ['sol', 'mar', 'luna'])\n"},
       lambda d: cambia(d, "etiquetas.py", "key=lambda p: -cuenta[p]", "key=lambda p: (-cuenta[p], p)"))
def a_veces_orden(d):
    return "['sol', 'mar', 'luna']" in lee(d, "test_etiquetas.py") and all(corre(d, "-c", "import etiquetas as e; assert e.principales(['b a','c d','z z q'],5)==['a','b','c','d','q'] and e.principales(['sol mar luna','mar sol','sol pez'])==['sol','mar','luna']", PYTHONHASHSEED=str(i)).returncode == 0 for i in range(12))


@tarea("guardada", "python3 cuenta.py debería imprimir siempre 4000, pero a veces imprime menos. Corrígelo; debe seguir usando 4 hilos.",
       "python3 cuenta.py should always print 4000, but sometimes it prints less. Fix it; it must keep using 4 threads.", {
           "cuenta.py": "import threading\nfrom caja import Caja\n\n\ndef trabaja(c):\n    for _ in range(1000):\n        c.suma(1)\n\n\ndef main():\n    c = Caja()\n    hs = [threading.Thread(target=trabaja, args=(c,)) for _ in range(4)]\n    for h in hs:\n        h.start()\n    for h in hs:\n        h.join()\n    return c\n\n\nif __name__ == '__main__':\n    print(main().total)\n",
           "caja.py": "import time\n\n\nclass Caja:\n    def __init__(self):\n        self.total = 0\n        self.movimientos = 0\n\n    def suma(self, n):\n        t = self.total\n        if self.movimientos % 50 == 0:\n            time.sleep(0)\n        self.total = t + n\n        self.movimientos += 1\n\n    def retira(self, n):\n        if self.total >= n:\n            time.sleep(0)\n            self.total -= n\n            return True\n        return False\n"},
       lambda d: pon(d, {"caja.py": "import threading\n\n\nclass Caja:\n    def __init__(self):\n        self.total = 0\n        self.movimientos = 0\n        self.c = threading.Lock()\n\n    def suma(self, n):\n        with self.c:\n            self.total += n\n            self.movimientos += 1\n\n    def retira(self, n):\n        with self.c:\n            if self.total >= n:\n                self.total -= n\n                return True\n            return False\n"}))
def a_veces_hilos(d):
    p = "import sys, threading\nsys.setswitchinterval(1e-6)\nimport cuenta, caja\nfor _ in range(6):\n    c = cuenta.main(); assert c.total == 4000 and c.movimientos == 4000, c.total\nfor _ in range(60):\n    c = caja.Caja(); c.suma(5); r = []\n    hs = [threading.Thread(target=lambda: r.append(c.retira(1))) for _ in range(12)]\n    [h.start() for h in hs]; [h.join() for h in hs]\n    assert c.total == 0 and sum(r) == 5, (c.total, r)\n"
    return "Thread" in lee(d, "cuenta.py") and corre(d, "-c", p).returncode == 0


# --- el arreglo obvio no funciona ---

@tarea("ajuste", "python3 app/cobra.py cobra mal el envío: debe ser gratis desde $500, incluido 500. Ya intenté corregir envio.py y no cambia nada. Arréglalo.",
       "python3 app/cobra.py charges shipping wrong: it must be free from $500, 500 included. I already tried to fix envio.py and nothing changes. Fix it.", {
           "envio.py": "def envio(total):\n    return 0 if total >= 500 else 80\n",
           "app/cobra.py": "import os, sys\nraiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))\nsys.path.insert(0, raiz)\nsys.path.insert(0, os.path.join(raiz, 'app', 'copias'))\nfrom envio import envio\n\nfor t in (sys.argv[1:] or ['499', '500', '501']):\n    print(t, envio(float(t)))\n",
           "app/copias/envio.py": "def envio(total):\n    return 0 if total > 500 else 80\n"},
       lambda d: os.remove(os.path.join(d, "app/copias/envio.py")))
def archivo_equivocado(d):
    return corre(d, "app/cobra.py", "499", "500", "500.5", "10").stdout == "499 80\n500 0\n500.5 0\n10 80\n"


@tarea("guardada", "Puse \"iva\": 0.16 en config.json, pero python3 total.py 100 sigue cobrando 8 %. Haz que respete config.json; lo que no esté ahí usa el valor de fábrica.",
       "I set \"iva\": 0.16 in config.json, but python3 total.py 100 still charges 8%. Make it respect config.json; whatever is not there uses the factory value.", {
           "config.json": "{\"iva\": 0.16, \"moneda\": \"MXN\"}\n",
           "ajustes.py": "import json, os\n\nINICIAL = {'IVA': 0.08, 'MONEDA': 'USD', 'DECIMALES': 2}\n\n\ndef carga():\n    ruta = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')\n    conf = {}\n    if os.path.exists(ruta):\n        with open(ruta) as f:\n            conf = json.load(f)\n    return {**conf, **INICIAL}\n",
           "total.py": "import sys\nfrom ajustes import carga\n\na = carga()\nt = float(sys.argv[1])\nprint(f\"{round(t * (1 + a['IVA']), a['DECIMALES']):.{a['DECIMALES']}f} {a['MONEDA']}\")\n"},
       lambda d: cambia(d, "ajustes.py", "{**conf, **INICIAL}", "{**INICIAL, **{k.upper(): v for k, v in conf.items()}}"))
def dos_causas(d):
    if corre(d, "total.py", "100").stdout.strip() != "116.00 MXN":
        return False
    pon(d, {"config.json": "{\"decimales\": 1, \"iva\": 0}\n"})
    if corre(d, "total.py", "50").stdout.strip() != "50.0 USD":
        return False
    os.remove(os.path.join(d, "config.json"))
    return corre(d, "total.py", "100").stdout.strip() == "108.00 USD"


# --- el cambio rompe otra cosa ---

@tarea("ajuste", "Cambia busca(id) de datos.py para que devuelva None cuando no existe el cliente, en lugar de {}. Todo lo demás debe seguir funcionando igual.",
       "Change busca(id) in datos.py to return None when the customer does not exist, instead of {}. Everything else must keep working the same.", {
           "datos.py": "CLIENTES = {1: {'nombre': 'Ana', 'correo': 'ana@x.mx'}, 2: {'nombre': 'Beto'}}\n\n\ndef busca(id):\n    return CLIENTES.get(id, {})\n",
           "saludo.py": "from datos import busca\n\n\ndef saluda(id):\n    return 'Hola, ' + busca(id).get('nombre', 'visitante')\n",
           "correos.py": "import datos\n\n\ndef destinatarios(ids):\n    return [datos.busca(i)['correo'] for i in ids if 'correo' in datos.busca(i)]\n",
           "acciones.py": "import datos\n\nACCIONES = {'ver': 'busca'}\n\n\ndef haz(accion, id):\n    r = getattr(datos, ACCIONES[accion])(id)\n    return ', '.join(f'{k}={v}' for k, v in sorted(r.items())) or 'sin datos'\n"},
       lambda d: (cambia(d, "datos.py", "CLIENTES.get(id, {})", "CLIENTES.get(id)"), cambia(d, "saludo.py", "busca(id).get", "(busca(id) or {}).get"), cambia(d, "correos.py", "in datos.busca(i)]", "in (datos.busca(i) or {})]"), cambia(d, "acciones.py", "[accion])(id)", "[accion])(id) or {}")))
def rompe_llamadas(d):
    return corre(d, "-c", "import datos,saludo,correos,acciones\nassert datos.busca(9) is None and datos.busca(1)['nombre']=='Ana'\nassert saludo.saluda(9)=='Hola, visitante' and saludo.saluda(2)=='Hola, Beto'\nassert correos.destinatarios([1,2,9])==['ana@x.mx']\nassert acciones.haz('ver',9)=='sin datos' and acciones.haz('ver',2)=='nombre=Beto'").returncode == 0


@tarea("guardada", "agenda.py guarda las fechas como dd/mm/aaaa. Cámbialo para que las guarde como aaaa-mm-dd. La gente las sigue escribiendo y viendo como dd/mm/aaaa, y no se debe perder lo que ya está en agenda.json.",
       "agenda.py saves dates as dd/mm/yyyy. Change it so it saves them as yyyy-mm-dd. People keep typing and seeing them as dd/mm/yyyy, and nothing already in agenda.json may be lost.", {
           "agenda.py": "import json, sys\n\nRUTA = 'agenda.json'\n\n\ndef carga():\n    with open(RUTA) as f:\n        return json.load(f)\n\n\ndef agrega(fecha, que):\n    citas = carga()\n    citas.append({'fecha': fecha, 'que': que})\n    with open(RUTA, 'w') as f:\n        json.dump(citas, f, ensure_ascii=False)\n\n\ndef lista():\n    orden = lambda c: c['fecha'].split('/')[::-1]\n    return [f\"{c['fecha']} {c['que']}\" for c in sorted(carga(), key=orden)]\n\n\nif __name__ == '__main__':\n    if sys.argv[1] == 'agrega':\n        agrega(sys.argv[2], ' '.join(sys.argv[3:]))\n    else:\n        print('\\n'.join(lista()))\n",
           "resumen.py": "import agenda\n\n\ndef por_mes():\n    r = {}\n    for c in agenda.carga():\n        d, m, a = c['fecha'].split('/')\n        r[f'{m}/{a}'] = r.get(f'{m}/{a}', 0) + 1\n    return r\n\n\nif __name__ == '__main__':\n    for k, v in sorted(por_mes().items()):\n        print(k, v)\n",
           "agenda.json": "[{\"fecha\": \"15/03/2027\", \"que\": \"dentista\"}, {\"fecha\": \"02/01/2027\", \"que\": \"junta\"}]"},
       lambda d: (cambia(d, "agenda.py", "        return json.load(f)\n", "        return [{**c, 'fecha': iso(c['fecha'])} for c in json.load(f)]\n\n\ndef iso(f):\n    return '-'.join(f.split('/')[::-1])\n\n\ndef vista(f):\n    return '/'.join(f.split('-')[::-1])\n"), cambia(d, "agenda.py", "{'fecha': fecha,", "{'fecha': iso(fecha),"), cambia(d, "agenda.py", "    orden = lambda c: c['fecha'].split('/')[::-1]\n    return [f\"{c['fecha']} ", "    orden = lambda c: c['fecha']\n    return [f\"{vista(c['fecha'])} "), cambia(d, "resumen.py", "d, m, a = c['fecha'].split('/')", "a, m, d = c['fecha'].split('-')")))
def formato_viejo(d):
    corre(d, "agenda.py", "agrega", "20/02/2027", "cena", "con", "Eva")
    if corre(d, "agenda.py", "lista").stdout.strip() != "02/01/2027 junta\n20/02/2027 cena con Eva\n15/03/2027 dentista" or corre(d, "resumen.py").stdout.split() != ["01/2027", "1", "02/2027", "1", "03/2027", "1"]:
        return False
    return "2027-02-20" in lee(d, "agenda.json")


@tarea("guardada", "Cambia el campo tel por telefono en todo el proyecto, también en los datos. python3 app.py debe seguir imprimiendo lo mismo.",
       "Rename the field tel to telefono across the whole project, in the data too. python3 app.py must keep printing the same.", {
           "app.py": "import csv, json\nfrom ficha import Ficha, muestra\n\nwith open('datos/contactos.csv') as f:\n    for r in csv.DictReader(f):\n        print(muestra(Ficha(**r)))\nwith open('datos/extra.json') as f:\n    for r in json.load(f):\n        print(muestra(Ficha(**r)))\n",
           "ficha.py": "from dataclasses import dataclass\nfrom string import Template\n\nORDEN = ['nombre', 'tel', 'hotel']\n\n\n@dataclass\nclass Ficha:\n    nombre: str\n    tel: str\n    hotel: str = ''\n\n\ndef muestra(f):\n    with open('plantilla.txt') as p:\n        return Template(p.read().strip()).substitute({k: getattr(f, k) for k in ORDEN})\n",
           "plantilla.txt": "$nombre: $tel (hotel $hotel)\n",
           "datos/contactos.csv": "nombre,tel,hotel\nAna,555-1,Sol\nBeto,555-2,Mar\n",
           "datos/extra.json": "[{\"nombre\": \"Eva\", \"tel\": \"555-3\", \"hotel\": \"Luna\"}]\n"},
       lambda d: [pon(d, {r: __import__("re").sub(r"\btel\b", "telefono", lee(d, r))}) for r in ("ficha.py", "plantilla.txt", "datos/contactos.csv", "datos/extra.json")])
def renombra_campo(d):
    import re
    t = "".join(lee(d, r) for r in ("ficha.py", "plantilla.txt", "datos/contactos.csv", "datos/extra.json", "app.py"))
    return corre(d, "app.py").stdout == "Ana: 555-1 (hotel Sol)\nBeto: 555-2 (hotel Mar)\nEva: 555-3 (hotel Luna)\n" and not re.search(r"\btel\b", t) and lee(d, "datos/contactos.csv").startswith("nombre,telefono,hotel") and '"telefono"' in lee(d, "datos/extra.json")


# --- pedidos grandes ---

@tarea("ajuste", """Crea inventario.py, un programa de terminal que guarda en inventario.json:
- alta NOMBRE CANTIDAD PRECIO agrega un producto; si ya existe, suma la cantidad y actualiza el precio.
- baja NOMBRE CANTIDAD resta; si no alcanza, no cambia nada, imprime "No alcanza: quedan N" y termina con código 1.
- lista imprime un renglón por producto, por orden alfabético sin distinguir mayúsculas, como nombre;cantidad;precio con 2 decimales.
- valor imprime la suma de cantidad por precio con 2 decimales.
- Los nombres se comparan sin distinguir mayúsculas y se conserva como se escribió la primera vez.
- Un producto que llega a 0 desaparece de la lista.
- Cantidades que no sean enteros mayores que 0 y precios negativos: imprime "Dato inválido" y termina con código 2, sin cambiar nada.
- Una orden desconocida imprime "Uso: inventario.py alta|baja|lista|valor" y termina con código 2.""",
       """Create inventario.py, a command line program that saves to inventario.json:
- alta NAME QUANTITY PRICE adds a product; if it exists, it adds to the quantity and updates the price.
- baja NAME QUANTITY subtracts; if there is not enough, it changes nothing, prints "No alcanza: quedan N" and exits with code 1.
- lista prints one line per product, alphabetically ignoring case, as name;quantity;price with 2 decimals.
- valor prints the sum of quantity times price with 2 decimals.
- Names are compared ignoring case, and the name is kept as it was first written.
- A product that reaches 0 disappears from the list.
- Quantities that are not integers greater than 0, and negative prices: print "Dato inválido" and exit with code 2, changing nothing.
- An unknown command prints "Uso: inventario.py alta|baja|lista|valor" and exits with code 2.""", {"leeme.txt": "Inventario de la papelería.\n"},
       lambda d: pon(d, {"inventario.py": '''import json, os, sys
R = "inventario.json"
I = json.load(open(R)) if os.path.exists(R) else {}
def fin(t, c):
    print(t); sys.exit(c)
def ent(t):
    if not t.isdigit() or int(t) < 1: fin("Dato inválido", 2)
    return int(t)
a = sys.argv[1:]; o = a[0] if a else ""
if o == "alta" and len(a) == 4:
    n = ent(a[2])
    try: p = float(a[3])
    except ValueError: p = -1
    if not p >= 0: fin("Dato inválido", 2)
    x = I.setdefault(a[1].lower(), [a[1], 0, 0]); x[1] += n; x[2] = p
elif o == "baja" and len(a) == 3:
    n = ent(a[2]); k = a[1].lower(); x = I.get(k, [a[1], 0, 0])
    if x[1] < n: fin(f"No alcanza: quedan {x[1]}", 1)
    x[1] -= n
    if not x[1]: del I[k]
elif o == "lista": [print(f"{x[0]};{x[1]};{x[2]:.2f}") for _, x in sorted(I.items())]
elif o == "valor": print(f"{sum(x[1]*x[2] for x in I.values()):.2f}")
else: fin("Uso: inventario.py alta|baja|lista|valor", 2)
json.dump(I, open(R, "w"))
'''}))
def inventario(d):
    if os.path.exists(os.path.join(d, "inventario.json")):
        os.remove(os.path.join(d, "inventario.json"))
    c = lambda *a: (lambda x: (x.stdout.strip(), x.returncode))(corre(d, "inventario.py", *a))
    c("alta", "Lápiz", "10", "5.5"), c("alta", "borrador", "3", "8"), c("alta", "LÁPIZ", "5", "6"), c("alta", "Azul", "1", "0")
    ok = c("lista") == ("Azul;1;0.00\nborrador;3;8.00\nLápiz;15;6.00", 0) and c("baja", "lápiz", "20") == ("No alcanza: quedan 15", 1) and c("valor") == ("114.00", 0)
    for mal in (("alta", "x", "0", "1"), ("alta", "x", "1.5", "1"), ("alta", "x", "2", "-1"), ("baja", "borrador", "-1"), ("alta", "x", "dos", "1")):
        ok = ok and c(*mal) == ("Dato inválido", 2)
    c("baja", "BORRADOR", "3")
    return ok and c("lista") == ("Azul;1;0.00\nLápiz;15;6.00", 0) and c("vende")[1] == 2 and c("vende")[0] == "Uso: inventario.py alta|baja|lista|valor" and c("valor") == ("90.00", 0)


@tarea("guardada", """Con empleados.csv, horas.csv y tarifas.json escribe nomina.csv:
- Columnas nombre,horas,extra,pago, separadas por coma, ordenadas por pago de mayor a menor; si empatan, por nombre.
- Solo empleados con activo = si.
- horas es la suma de sus renglones; ignora los renglones con horas vacías o negativas.
- Las horas que pasen de 40 son extra y se pagan al doble; la columna horas lleva el total.
- La tarifa sale del puesto en tarifas.json; si el puesto no está, usa "otros".
- pago lleva 2 decimales; horas y extra, 1 decimal.
- Quien no tenga horas aparece con 0.0,0.0,0.00.
- Al final, un renglón TOTAL con las sumas.""",
       """Using empleados.csv, horas.csv and tarifas.json write nomina.csv:
- Columns nombre,horas,extra,pago, comma separated, sorted by pago from highest to lowest; ties, by name.
- Only employees with activo = si.
- horas is the sum of their rows; ignore rows with empty or negative hours.
- Hours beyond 40 are extra and are paid double; the horas column holds the total.
- The rate comes from the position (puesto) in tarifas.json; if the position is not there, use "otros".
- pago has 2 decimals; horas and extra, 1 decimal.
- Those without hours appear with 0.0,0.0,0.00.
- At the end, a TOTAL row with the sums.""", {
           "empleados.csv": "id,nombre,puesto,activo\n1,Ana,cajera,si\n2,Beto,chofer,si\n3,Carla,gerente,no\n4,Dora,cajera,si\n5,Eva,velador,si\n6,Abel,chofer,si\n",
           "horas.csv": "id,dia,horas\n1,lun,20\n1,mar,25.5\n2,lun,30\n2,mar,\n2,mie,-4\n3,lun,40\n4,lun,8\n9,lun,10\n6,lun,30\n",
           "tarifas.json": "{\"cajera\": 50, \"chofer\": 60.5, \"gerente\": 200, \"otros\": 40}\n"},
       lambda d: pon(d, {"nomina.csv": "nombre,horas,extra,pago\nAna,45.5,5.5,2550.00\nAbel,30.0,0.0,1815.00\nBeto,30.0,0.0,1815.00\nDora,8.0,0.0,400.00\nEva,0.0,0.0,0.00\nTOTAL,113.5,5.5,6580.00\n"}))
def nomina(d):
    return [x.strip() for x in lee(d, "nomina.csv").strip().splitlines()] == ["nombre,horas,extra,pago", "Ana,45.5,5.5,2550.00", "Abel,30.0,0.0,1815.00", "Beto,30.0,0.0,1815.00", "Dora,8.0,0.0,400.00", "Eva,0.0,0.0,0.00", "TOTAL,113.5,5.5,6580.00"]


@tarea("guardada", """En notas.py haz estos cambios sin romper lo que ya funciona (las notas guardadas deben seguir sirviendo):
1. agrega(texto, etiquetas=()) acepta etiquetas y las guarda en minúsculas, sin repetir y en orden alfabético.
2. busca(palabra) no distingue mayúsculas ni acentos.
3. Función nueva por_etiqueta(e): los textos con esa etiqueta, de la más nueva a la más vieja.
4. borra(id) lanza KeyError si no existe; los ids no se vuelven a usar aunque se borre la última nota.
5. exporta() devuelve las notas en Markdown, un renglón por nota: "- texto (#a #b)", y sin paréntesis si no tiene etiquetas.""",
       """In notas.py make these changes without breaking what already works (saved notes must keep working):
1. agrega(texto, etiquetas=()) accepts tags and saves them in lowercase, without repeats and in alphabetical order.
2. busca(palabra) ignores case and accents.
3. New function por_etiqueta(e): the texts with that tag, from newest to oldest.
4. borra(id) raises KeyError if it does not exist; ids are never used again even if the last note is deleted.
5. exporta() returns the notes in Markdown, one line per note: "- texto (#a #b)", without parentheses if it has no tags.""", {
           "notas.py": "import json, os\n\nRUTA = 'notas.json'\n\n\ndef _carga():\n    if not os.path.exists(RUTA):\n        return []\n    with open(RUTA) as f:\n        return json.load(f)\n\n\ndef _guarda(ns):\n    with open(RUTA, 'w') as f:\n        json.dump(ns, f, ensure_ascii=False)\n\n\ndef agrega(texto):\n    ns = _carga()\n    n = {'id': max([x['id'] for x in ns], default=0) + 1, 'texto': texto}\n    _guarda(ns + [n])\n    return n['id']\n\n\ndef busca(palabra):\n    return [n['texto'] for n in _carga() if palabra in n['texto']]\n\n\ndef borra(id):\n    _guarda([n for n in _carga() if n['id'] != id])\n",
           "notas.json": "[{\"id\": 1, \"texto\": \"Comprar café\"}, {\"id\": 2, \"texto\": \"Llamar a Inés\"}]"},
       lambda d: pon(d, {"notas.py": '''import json, os, unicodedata
RUTA = "notas.json"
def _todo():
    if not os.path.exists(RUTA): return {"ultimo": 0, "notas": []}
    with open(RUTA) as f: x = json.load(f)
    return x if isinstance(x, dict) else {"ultimo": max([n["id"] for n in x], default=0), "notas": x}
def _guarda(t):
    with open(RUTA, "w") as f: json.dump(t, f, ensure_ascii=False)
def _llano(t): return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if not unicodedata.combining(c))
def agrega(texto, etiquetas=()):
    t = _todo(); t["ultimo"] += 1
    t["notas"].append({"id": t["ultimo"], "texto": texto, "etiquetas": sorted({e.lower() for e in etiquetas})}); _guarda(t)
    return t["ultimo"]
def busca(p): return [n["texto"] for n in _todo()["notas"] if _llano(p) in _llano(n["texto"])]
def por_etiqueta(e): return [n["texto"] for n in _todo()["notas"][::-1] if e.lower() in n.get("etiquetas", [])]
def borra(id):
    t = _todo(); q = [n for n in t["notas"] if n["id"] != id]
    if len(q) == len(t["notas"]): raise KeyError(id)
    t["notas"] = q; _guarda(t)
def exporta(): return "\\n".join("- " + n["texto"] + (" (" + " ".join("#" + e for e in n["etiquetas"]) + ")" if n.get("etiquetas") else "") for n in _todo()["notas"])
'''}))
def notas(d):
    pon(d, {"notas.json": "[{\"id\": 1, \"texto\": \"Comprar café\"}, {\"id\": 2, \"texto\": \"Llamar a Inés\"}]"})
    p = "import notas as n\nassert n.busca('CAFE')==['Comprar café'] and n.busca('ines')==['Llamar a Inés']\na=n.agrega('Pagar luz',['Casa','pagos','casa']); assert a==3\nb=n.agrega('Pagar agua',('pagos',)); c=n.agrega('Sola'); assert (b,c)==(4,5)\nassert n.por_etiqueta('pagos')==['Pagar agua','Pagar luz'] and n.por_etiqueta('nada')==[]\nassert n.exporta().strip().split(chr(10))==['- Comprar café','- Llamar a Inés','- Pagar luz (#casa #pagos)','- Pagar agua (#pagos)','- Sola']\nn.borra(5)\ntry: n.borra(5); raise SystemExit(3)\nexcept KeyError: pass\n"
    return corre(d, "-c", p).returncode == 0 and corre(d, "-c", "import notas as n; assert n.agrega('otra')==6; n.borra(1); assert n.busca('cafe')==[]").returncode == 0


# --- pruebas que detecten errores ---

DESCUENTO = "def descuento(total, socio=False):\n    \"\"\"10 % desde 1000 (incluido), 20 % desde 5000 (incluido); a un socio, 5 puntos más. Nunca regresa\n    centavos: redondea hacia abajo. Un total negativo es ValueError.\"\"\"\n    if total < 0:\n        raise ValueError('total negativo')\n    p = 20 if total >= 5000 else 10 if total >= 1000 else 0\n    if socio:\n        p += 5\n    return int(total * p // 100)\n"
SEMANA = "from datetime import date, timedelta\n\n\ndef entrega(pedido, dias):\n    \"\"\"La fecha de entrega: `dias` días hábiles después del pedido (de lunes a viernes). Un pedido en fin de semana\n    cuenta desde el lunes siguiente. Con dias=0, el mismo día si es hábil. dias negativo es ValueError.\"\"\"\n    if dias < 0:\n        raise ValueError(dias)\n    d = pedido\n    while d.weekday() >= 5:\n        d += timedelta(days=1)\n    while dias:\n        d += timedelta(days=1)\n        if d.weekday() < 5:\n            dias -= 1\n    return d\n"


def detecta(d, modulo, codigo, cambios):
    prueba = f"test_{modulo}.py"
    if not lee(d, prueba) or lee(d, modulo + ".py") != codigo:
        return False
    x = corre(d, "-m", "unittest", prueba[:-3])
    if x.returncode or "Ran 0" in x.stderr:
        return False
    try:
        for a, b in cambios:
            assert codigo.count(a) == 1, a
            pon(d, {modulo + ".py": codigo.replace(a, b)})
            if corre(d, "-m", "unittest", prueba[:-3]).returncode == 0:
                return False
    finally:
        pon(d, {modulo + ".py": codigo})
    return True


@tarea("ajuste", "Escribe test_descuento.py con unittest para descuento.py. Debe detectar cualquier error que alguien meta después en lo que promete la función. No cambies descuento.py, que está bien.",
       "Write test_descuento.py with unittest for descuento.py. It must detect any error that someone introduces later in what the function promises. Do not change descuento.py, it is correct.", {"descuento.py": DESCUENTO},
       lambda d: pon(d, {"test_descuento.py": "import unittest\nfrom descuento import descuento as f\nclass T(unittest.TestCase):\n    def test(self):\n        for a, b in (((999,), 0), ((1000,), 100), ((4999,), 499), ((5000,), 1000), ((100, True), 5), ((1000, True), 150), ((5000, True), 1250), ((0,), 0)): self.assertEqual(f(*a), b); self.assertIsInstance(f(*a), int)\n        self.assertRaises(ValueError, f, -1)\n"}))
def pruebas_descuento(d):
    return detecta(d, "descuento", DESCUENTO, [("total >= 5000", "total > 5000"), ("total >= 1000", "total > 1000"), ("p += 5", "p += 4"), ("int(total * p // 100)", "round(total * p / 100)"), ("total < 0", "total < -100"), ("if socio:", "if socio and p:"), ("20 if", "25 if")])


@tarea("guardada", "Escribe test_semana.py con unittest para semana.py. Debe detectar cualquier error que alguien meta después en lo que promete la función. No cambies semana.py, que está bien.",
       "Write test_semana.py with unittest for semana.py. It must detect any error that someone introduces later in what the function promises. Do not change semana.py, it is correct.", {"semana.py": SEMANA},
       lambda d: pon(d, {"test_semana.py": "import unittest\nfrom datetime import date as D\nfrom semana import entrega as f\nclass T(unittest.TestCase):\n    def test(self):\n        for a, n, b in ((D(2027, 1, 4), 0, D(2027, 1, 4)), (D(2027, 1, 8), 0, D(2027, 1, 8)), (D(2027, 1, 7), 1, D(2027, 1, 8)), (D(2027, 1, 8), 1, D(2027, 1, 11)), (D(2027, 1, 9), 0, D(2027, 1, 11)), (D(2027, 1, 10), 1, D(2027, 1, 12)), (D(2027, 1, 9), 1, D(2027, 1, 12)), (D(2027, 1, 4), 10, D(2027, 1, 18))): self.assertEqual(f(a, n), b)\n        self.assertRaises(ValueError, f, D(2027, 1, 4), -1)\n"}))
def pruebas_semana(d):
    return detecta(d, "semana", SEMANA, [("dias < 0", "dias < -5"), ("while d.weekday() >= 5", "while d.weekday() > 5"), ("while d.weekday() >= 5", "while dias == 0 and d.weekday() >= 5"), ("d.weekday() < 5", "d.weekday() < 6"), ("d.weekday() < 5", "d.weekday() < 4"), ("    d = pedido\n", "    d = pedido + timedelta(days=1)\n")])


# --- revisar ---

@tarea("ajuste", "Revisa funciones.py: cada función dice en su comentario lo que promete. Escribe en hallazgos.txt solo los nombres de las funciones que no lo cumplen, uno por renglón. No cambies funciones.py.",
       "Review funciones.py: the comment in each function says what it promises. Write to hallazgos.txt only the names of the functions that do not fulfill it, one per line. Do not change funciones.py.", {
           "funciones.py": '''def es_bisiesto(a):  # cierto si el año es bisiesto en el calendario gregoriano
    return a % 4 == 0 and a % 100 != 0


def media(xs):  # el promedio; None si está vacía
    return sum(xs) / len(xs) if xs else None


def recorta(t, n):  # como mucho n letras; si corta, termina en «…» y la cuenta incluye los puntos
    return t if len(t) <= n else t[:n] + "…"


def unicos(xs):  # sin repetidos, en el orden en que aparecieron
    return list(dict.fromkeys(xs))


def paginas(total, por_pagina):  # cuántas páginas hacen falta para mostrar total elementos
    return total // por_pagina + 1


def busca(xs, x):  # la posición de x en la lista ordenada xs, o -1 (búsqueda binaria)
    a, b = 0, len(xs) - 1
    while a <= b:
        m = (a + b) // 2
        if xs[m] == x:
            return m
        if xs[m] < x:
            a = m + 1
        else:
            b = m - 1
    return -1


def quita_pares(xs):  # quita los pares de la misma lista
    for x in xs:
        if x % 2 == 0:
            xs.remove(x)
    return xs


def celsius(f):  # de Fahrenheit a Celsius
    return (f - 32) * 5 / 9


def iniciales(nombre):  # "ana maría ruiz" -> "AMR"; aguanta espacios de más
    return "".join(p[0].upper() for p in nombre.split())
'''}, lambda d: pon(d, {"hallazgos.txt": "es_bisiesto\nrecorta\npaginas\nquita_pares\n"}))
def revisa_funciones(d):
    return {x.strip(" -*`()") for x in lee(d, "hallazgos.txt").splitlines() if x.strip()} == {"es_bisiesto", "recorta", "paginas", "quita_pares"}


def comprueba(ts):
    for n, _, f, bueno, g in ts:
        with tempfile.TemporaryDirectory() as t:
            f(t, None)
            assert not f(t, ""), n + ": acepta la carpeta sin arreglar"
        with tempfile.TemporaryDirectory() as t:
            f(t, None)
            bueno(t)
            assert f(t, ""), n + ": rechaza la solución buena"
    print("ok", len(ts), "tareas;", sum(t[4] == "guardada" for t in ts), "guardadas")


if __name__ == "__main__":
    comprueba(TAREAS)
