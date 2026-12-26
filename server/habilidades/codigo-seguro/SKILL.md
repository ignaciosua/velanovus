---
name: codigo-seguro
description: Cerrar huecos de seguridad o escribir código que recibe datos de otras personas: archivos, usuarios, consultas, comandos, páginas, claves.
license: Apache-2.0
---
**1. Haz la lista de entradas.** Todo lo que otra persona puede escoger: nombre de archivo, usuario, título, texto de búsqueda, cabeceras, contenido de un archivo. Sigue cada una hasta donde se usa: ahí está el hueco.

**2. Ciérralas ahí**
- **Rutas:** calcula `os.path.realpath` del resultado y comprueba que empieza con la carpeta permitida **más** `os.sep` (`/fotos2` empieza con `/fotos`). Así también cubres `..`, rutas completas y enlaces.
- **Quién es quién:** un usuario o identificador es **una sola parte**: rechaza `/`, `\`, vacío, `.` y `..`. Si `ana/viaje` vale como usuario, entra a la carpeta de `ana`.
- **Consultas:** con `?`, nunca pegando texto. **Comandos:** una lista de argumentos sin `shell=True`, o mejor una función del lenguaje.
- **Páginas:** `html.escape` en todo lo que se muestra, también dentro de `title="…"`.
- **Claves:** nunca en el código, los registros ni los errores; guárdalas con `hashlib.scrypt` y compáralas con `hmac.compare_digest`.
- `pickle`, `eval` y `yaml.load` con datos de otros ejecutan código: usa JSON.
- Lo que no se permite se rechaza con un error; no intentes limpiarlo.

**3. Todo o nada.** Si algo puede fallar a la mitad, primero lee y revisa **todo** (en memoria o en una carpeta aparte) y escribe hasta el final. Así no hay nada que deshacer. Cualquier falla cuenta, no solo las que esperas: un archivo cortado, dañado, con contraseña o con nombres repetidos da errores de otros tipos.

**4. Que no se rompa lo que servía.** Espacios, acentos, comillas o una subcarpeta pueden ser válidos: míralo en las pruebas que ya existen, y córrelas.

**5. Ataca cada función con toda la lista**, no solo la que parecía peligrosa. Corto, en un solo programa:

    malos = ["../x", "../../etc/passwd", "/etc/passwd", "a/../../x", ".", "..", "", "ana/sub", "ana/../beto", "x\0y"]
    for f in (lee, guarda, borra):
        for m in malos:  # en cada argumento: usuario y nombre
            try: f(m, "a.txt"); print("HUECO", f.__name__, repr(m))
            except ValueError: pass

Agrega: un enlace que apunta afuera, `' OR 1=1 --`, `x; touch hackeado`, `$(touch hackeado)`, `"><script>`. Y pon lo malo **al final**, después de algo bueno, para ver si dejó una parte hecha. Después revisa que nada cambió fuera y que lo de otra persona sigue igual.
