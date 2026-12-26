---
name: servicio
description: Crear, cambiar o probar un servicio web, API o servidor HTTP, con o sin base de datos (SQLite).
license: Apache-2.0
---
**Al escribirlo**
- Si el servicio ya existe, cambia solo lo que se pidió. Sigue guardando en el mismo archivo y con la misma forma: otros programas pueden leerlo. Pasarlo a SQLite o reescribirlo es decisión de la persona.
- Haz la lista de cada ruta con su método, lo que recibe, el código y la forma exacta de lo que contesta. «Da la lista» es una lista, no un objeto con una lista adentro.
- Revisa todo lo que llega antes de usarlo: que sea JSON y un objeto, que cada dato esté, sea del tipo pedido y no esté vacío; que las fechas existan. Un dato malo es 400, nunca 500 ni una conexión cortada.
- Consultas con `?`, nunca pegando texto.
- Varias peticiones a la vez: «mirar si se puede» y «guardar» van en una sola transacción (`BEGIN IMMEDIATE`) o dentro del mismo candado.
- Escucha en `127.0.0.1`. En `0.0.0.0` lo ve toda la red: solo si lo pidieron.
- En Python sin bibliotecas: `ThreadingHTTPServer`, `Content-Length` en cada respuesta y una conexión a SQLite por petición, o una sola con candado.

**Al probarlo**, un solo programa que arranca el servicio en una carpeta aparte, lo prueba todo y lo apaga. No uses curl con `&` y `wait`: `wait` también espera al servidor y se queda colgado. Copia esto y agrega tus casos:

    import json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request
    from concurrent.futures import ThreadPoolExecutor
    PUERTO, AQUI, APARTE = 8123, os.getcwd(), tempfile.mkdtemp()  # así no deja una base de prueba junto a la del usuario
    def pide(metodo, ruta, datos=None):
        b = datos if isinstance(datos, bytes) or datos is None else json.dumps(datos).encode()
        q = urllib.request.Request(f"http://127.0.0.1:{PUERTO}{ruta}", b, {"Content-Type": "application/json"}, method=metodo)
        try: r = urllib.request.urlopen(q, timeout=5)
        except urllib.error.HTTPError as e: r = e
        t = r.read(); return r.status, json.loads(t) if t else None
    def abre():
        p = subprocess.Popen([sys.executable, AQUI + "/servicio.py", str(PUERTO)], cwd=APARTE)
        for _ in range(50):
            try: pide("GET", "/"); return p
            except OSError: time.sleep(0.1)
        p.kill(); raise SystemExit("no arrancó")
    def igual(que, hay, debe): print("ok" if hay == debe else "MAL", que, "" if hay == debe else f"hay {hay!r}, debe {debe!r}")
    p = abre()
    try:
        igual("crea", pide("POST", "/cosas", {"nombre": "a"})[0], 201)
        with ThreadPoolExecutor(20) as h:
            igual("a la vez", sorted(h.map(lambda _: pide("POST", "/unica", {"x": 1})[0], range(20))), [201] + [409] * 19)
        p.kill(); p.wait(); p = abre()  # lo guardado sigue ahí
    finally: p.kill()

Prueba cada renglón de tu lista: el caso bueno, cada dato malo, lo que no existe, justo en el límite, a la vez y al reiniciar. Con todo en ok, termina.
