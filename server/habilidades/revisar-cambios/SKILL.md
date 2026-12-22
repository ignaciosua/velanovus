---
name: revisar-cambios
description: Revisar código o cambios de otra persona y reportar problemas concretos, sin arreglarlos si no lo piden.
license: MIT
adapted-from: code-review, https://github.com/mattpocock/skills (6634aff); interrogate, https://github.com/backnotprop/pstack (8dc8b6a)
---
Haz dos revisiones por separado y repórtalas por separado: una puede estar bien y la otra mal.

**A. ¿Hace lo que se pidió?** Lista lo pedido y busca cada punto en el código: lo que falta, lo que está a medias, lo que parece hecho pero está mal, y lo que nadie pidió.

**B. ¿Está bien hecho?** Busca con intención de encontrar fallas:
- entradas vacías, cero, negativas, enormes, repetidas o de otro tipo;
- límites corridos por uno, comparaciones al revés, redondeos;
- errores que se callan, archivos o datos que se pierden;
- lo que viene de afuera usado sin revisar: rutas, comandos, consultas;
- quién más usa lo que cambió; reglas del proyecto que no se siguen.

**Comprueba antes de reportar.** Corre un caso que muestre cada falla. Si no pudiste, dilo. No inventes problemas para llenar la lista.

Reporta de más a menos grave: archivo y renglón, con qué dato falla, qué pasa y qué debería pasar.
