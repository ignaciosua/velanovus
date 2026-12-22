---
name: depurar
description: Encontrar y arreglar la causa de un error, una prueba que falla o un resultado equivocado. Úsala antes de proponer un arreglo.
momento: falla
license: MIT
adapted-from: diagnosing-bugs, https://github.com/mattpocock/skills (6634aff); systematic-debugging, https://github.com/obra/superpowers (522986d); fix-root-causes, https://github.com/backnotprop/pstack (8dc8b6a)
---
No arregles hasta poder decir qué pasa y por qué.

1. **Reproduce.** Consigue un solo comando que muestre justo la falla que se reportó, no otra parecida. Si solo falla a veces, repítelo muchas veces hasta que falle seguido.
2. **Lee todo el error.** Archivo, renglón y valor. ¿Está mal el código o la prueba? Decide por lo que pidió el usuario, no por lo más fácil de cambiar.
3. **Sigue el dato malo hacia atrás.** ¿Quién lo produjo? ¿Quién se lo pasó? Llega al primer lugar donde algo salió mal: rara vez es donde truena.
4. **Escribe de 2 a 4 causas posibles** y qué verías si cada una fuera cierta. Compruébalas imprimiendo valores reales, una por una. No supongas.
5. **Arregla el origen, con un solo cambio.** ¿Ese valor debería poder existir? Si no, revisar o ignorar el valor donde truena solo esconde el error.
6. **Busca el mismo error en otros lugares** y a todos los que usan lo que cambiaste.
7. **Comprueba:** el comando del paso 1 ya pasa y las demás pruebas también. Quita lo que pusiste para investigar.

Si el arreglo no funcionó, deshazlo antes de probar otro.
