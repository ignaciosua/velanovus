---
name: otra-suposicion
description: Salir de un atasco cuando varios arreglos fallan igual: encontrar la suposición equivocada que comparten.
momento: dos-fallas
license: MIT
adapted-from: attack-the-premise, https://github.com/backnotprop/pstack (8dc8b6a); systematic-debugging, https://github.com/obra/superpowers (522986d)
---
Dos arreglos con la misma falla casi siempre comparten una suposición falsa. No escribas otro arreglo todavía.

1. **Deshaz lo que no sirvió.** No acumules arreglos.
2. **Escribe en una frase lo que todos daban por cierto.** Por ejemplo: «el archivo que edito es el que se ejecuta», «la función recibe un número», «el error está en este módulo».
3. **Compruébalo directamente** con algo que saldría distinto si fuera falso: imprime la ruta, el tipo y el valor; pon un error a propósito y mira si aparece; corre el caso más pequeño.
4. **Mira qué comparten las fallas**, no solo la última: mismo dato, mismo orden, misma configuración, algo guardado de antes.
5. Si la suposición era falsa, empieza de nuevo desde lo que acabas de ver. Si era cierta, escribe la siguiente y compruébala.
