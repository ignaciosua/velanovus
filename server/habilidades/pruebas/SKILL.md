---
name: pruebas
description: Escribir pruebas que de verdad detecten errores, o hacer algo nuevo empezando por la prueba.
license: MIT
adapted-from: tdd, https://github.com/mattpocock/skills (6634aff); test-behavior-not-implementation, https://github.com/backnotprop/pstack (8dc8b6a)
---
Una prueba sirve si falla cuando se rompe lo que ve el usuario, y sigue pasando cuando solo cambia lo de adentro.

1. **Una a la vez:** escribe la prueba, mírala fallar por la razón correcta, escribe lo mínimo para que pase, y sigue con la próxima.
2. **Prueba por la entrada pública** con datos concretos: lo que regresa, el error que da, el archivo que deja.
3. **Lo esperado sale del pedido**, como un número o texto escrito a mano. Nunca lo calcules con el mismo código que pruebas.
4. **Incluye los bordes:** vacío, cero, uno, el límite exacto, repetidos, acentos, un tipo equivocado. Si algo «nunca pasa», prueba también un caso donde sí pasa.
5. **Comprueba que detecta:** rompe el código a propósito, mira que la prueba falle, y déjalo como estaba.
6. Usa la forma y la herramienta de pruebas que ya tiene el proyecto.
