---
name: pdf
description: Crear un PDF para imprimir o enviar (cotización, recibo, informe), y unir, separar o leer archivos PDF.
license: MIT
adapted-from: pdf, https://github.com/NousResearch/hermes-agent (fefaa46)
---
**Crear:** un solo programa corto con reportlab, usando `platypus`, que acomoda el texto y pasa de página solo.

    from reportlab.lib.pagesizes import letter
    from reportlab.lib.units import inch
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    d = SimpleDocTemplate("salida.pdf", pagesize=letter, leftMargin=0.8*inch, rightMargin=0.8*inch, title="…")
    d.build([Paragraph("Título", getSampleStyleSheet()["Title"]), Spacer(1, 12), tabla])

- Tabla: anchos que sumen menos que la página (6.9 pulgadas en carta), encabezado con color, cantidades a la derecha y `repeatRows=1`. Un texto largo dentro de una celda va en `Paragraph`, para que no se salga.
- Las fuentes básicas escriben acentos y ñ, pero no emojis ni otros alfabetos.
- Calcula los importes con `Decimal` y redondea a 2 decimales; escribe `$1,234.50`.
- Si reportlab no está, haz un Word y conviértelo: `soffice --headless --convert-to pdf archivo.docx`.

**Leer:** `pypdfium2.PdfDocument(ruta)[0].get_textpage().get_text_range()`. Si sale vacío es una imagen: pídeselo a los expertos.
**Unir o separar:** `n = pypdfium2.PdfDocument.new(); n.import_pages(otro, [0, 2]); n.save(ruta)`. Las páginas empiezan en 0. Guarda siempre en un archivo nuevo.

**Comprueba una vez y termina:** lee el texto del PDF y mira que estén los nombres, los totales y la cantidad de páginas. Imprime solo lo necesario, nunca el PDF completo.
