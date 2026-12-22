---
name: que-puede-romper
description: Revisar qué más puede romper un cambio antes de darlo por bueno: quién lo usa, qué formato cambia, qué deja de funcionar.
momento: cambio-delicado
license: MIT
adapted-from: blast-radius, https://github.com/backnotprop/pstack (8dc8b6a); ponytail, https://github.com/DietrichGebert/ponytail (c018488)
---
Cambiaste varias partes. Antes de seguir, busca lo que se rompe en otro lugar.

1. **Busca a todos los que usan lo que cambiaste:** funciones, nombres, archivos, columnas, claves de configuración, textos. También en pruebas, scripts, plantillas y documentos.
2. **Busca lo que un nombre no muestra:** datos ya guardados con el formato anterior, valores escritos como texto, algo que lee el mismo archivo, el orden en que se ejecuta.
3. **Encuentra el dato del que depende que sea seguro.** Por ejemplo: «nadie más llama a esta función con dos argumentos».
4. **Pruébalo corriendo código real**, no razonando: un script corto o las pruebas que ya existen.
5. **Arregla lo que encontraste** en todos los lugares, no solo en el que se ve.
