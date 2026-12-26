---
name: pruebas
description: Escribir pruebas que de verdad detecten errores, o crear una función o un programa con varias reglas que deben cumplirse también juntas (cálculos, textos, formatos).
license: MIT
adapted-from: tdd, https://github.com/mattpocock/skills (6634aff); test-behavior-not-implementation, https://github.com/backnotprop/pstack (8dc8b6a)
---
Una prueba sirve si falla cuando se rompe lo que ve el usuario, y sigue pasando cuando solo cambia lo de adentro.

1. **Código primero, luego un archivo de pruebas:** implementa la solución y escribe un guion corto que cubra cada regla, borde y error; córrelo y corrige hasta que pase todo.
2. **Prueba por la entrada pública** con datos concretos: lo que regresa, el error que da, el archivo que deja.
3. **Lo esperado sale del pedido**, como un número o texto escrito a mano. Nunca lo calcules con el mismo código que pruebas.
4. **Incluye los bordes:** vacío, cero, uno, el límite exacto, fin de mes y bisiesto (en fechas), repetidos, acentos, un tipo equivocado. Si algo crece o se parte por tamaño (memoria, páginas, lotes), prueba tamaños chicos, el límite y uno grande (>100). Si algo «nunca pasa», prueba un caso donde sí pasa. Si algo puede fallar a la mitad, haz que falle en el último paso y mira qué quedó hecho.
5. **Junta las reglas:** cada una sola puede salir bien y fallar dentro de otra. Mete cada cosa que se acepta en cada lugar donde cabe otra: una operación dentro de un paréntesis, una lista vacía dentro de otra, un filtro con otro. También los errores: provócalos adentro de otra cosa, no solo al principio, y compara el mensaje completo con su número o posición.
6. **Si lo usan varios a la vez**, prueba todas las operaciones mezcladas sobre las mismas pocas claves, con el detector del lenguaje (`go test -race`). Lo compartido se lee y se cambia con el candado puesto: copia el valor antes de soltarlo.
7. **Pruebas cortas en un archivo:** cubre reglas, bordes y errores sin casos repetidos; corrige con editar solo el renglón malo y bórrala al final si no se pidió.
8. Usa la forma y la herramienta de pruebas que ya tiene el proyecto.
