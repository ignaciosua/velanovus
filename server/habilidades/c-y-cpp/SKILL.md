---
name: c-y-cpp
description: Escribir, corregir o probar programas en C o C++ (archivos .c, .h, .cpp; no Go, Rust ni Java), sobre todo si se caen, dan basura o manejan memoria.
license: Apache-2.0
---
**Compila siempre así para probar.** Sin esto, un error de memoria puede pasar todas las pruebas y fallar después:

    gcc -g -Wall -Wextra -fsanitize=address,undefined -fno-sanitize-recover=all -o /tmp/p programa.c

**Al escribir**
- Un texto de n letras ocupa n + 1. Antes de poner **cualquier** cosa, también el `'\0'` del final, debe haber lugar: si guardas letra por letra, crece cuando `largo + 1 >= caben`, no cuando `largo == caben`.
- `realloc` y `malloc` llevan `cantidad * sizeof *p`. Guarda lo que da `realloc` en otra variable y revisa que no sea `NULL`.
- Al comparar enteros en `qsort`, no los restes: usa `(a > b) - (a < b)`. Con cero elementos, no llames a `qsort` ni a `memcpy` con `NULL`.
- `getchar` da un `int`. Para `isspace` y parecidas, convierte a `unsigned char`.
- `scanf("%s")`, `gets`, `strcpy` y `sprintf` sin límite: cámbialos.
- Libera todo, también cuando sales por un error.

**Prueba todos los tamaños seguidos, no solo uno grande.** El error suele estar justo cuando se llena (32, 64, 128) y un texto de mil letras no lo muestra:

    for n in $(seq 0 300); do head -c $n /dev/zero | tr '\0' x | /tmp/p >/dev/null 2>/tmp/e || { echo "falla con $n"; head -3 /tmp/e; break; }; done

Prueba además: vacío, solo espacios, sin salto de línea al final, muchos elementos (0, 1, 4, 5, 8, 9, 1000), acentos y empates. Compara la salida con lo que calculaste por otro lado, por ejemplo con Python.
