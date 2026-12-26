---
name: excel
description: Crear o cambiar un archivo de Excel (.xlsx): tablas, fórmulas, totales, formatos y gráficas.
license: Apache-2.0
adapted-from: xlsx, https://github.com/anthropics/skills (c82f95b)
---
Un solo programa corto con openpyxl. No construyas el archivo a mano.

**Si el archivo ya existe:** ábrelo con `load_workbook(ruta)` (nunca con `data_only=True` si vas a guardar: borra las fórmulas). Mira primero celdas, fórmulas y formatos. Cambia solo lo pedido.
- Columna nueva: copia a su encabezado y a sus celdas la letra, el relleno y los bordes de la columna de al lado.
- Fila nueva dentro de una tabla: va antes del total. Copia el formato y la fórmula de la fila de arriba, y corrige el rango del total. `insert_rows` no corrige fórmulas.

**Si es nuevo:**
- Números como `float` o `int` y fechas como `datetime`, sin `$` ni comas; el formato va aparte: `c.number_format = '"$"#,##0.00'` o `'dd/mm/yyyy'`. En una fecha como 05/11, mira otras filas para saber cuál es el día.
- Dentro del archivo las funciones van siempre en inglés y con comas, aunque el usuario tenga Excel en español: `AVERAGE`, `IF`, `SUM`, `VLOOKUP`; nunca `PROMEDIO`, `SI`, `SUMA`. Excel las traduce al mostrarlas.
- Los totales, con fórmula: `=SUMIFS(Ventas!D:D,Ventas!B:B,A2)`, no con el resultado pegado (salvo que el pedido pida valores numéricos sin fórmulas). Hoja con espacios: `'Mi hoja'!A1`. Usa funciones que existan en todo Excel; evita XLOOKUP, FILTER y UNIQUE.
- Encabezado en negrita, `ws.freeze_panes = "A2"` y ancho de columna según el texto.

**Comprueba una vez y termina:** ábrelo con leer y mira que estén todas las filas, que los números no sean texto y que cada fórmula apunte a las celdas correctas. openpyxl no calcula: es normal que una fórmula salga sin resultado, Excel la calcula al abrir. Suma los datos en Python si quieres decir el total.
