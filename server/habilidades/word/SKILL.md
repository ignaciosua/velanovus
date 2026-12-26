---
name: word
description: Crear o cambiar un documento de Word (.docx): cartas, contratos, informes, tablas, reemplazar nombres o cantidades.
license: Apache-2.0
adapted-from: docx, https://github.com/anthropics/skills (c82f95b)
---
Un solo programa corto con python-docx.

**Cambiar uno que ya existe.** Primero léelo completo con leer: muestra también encabezados y pies de página. Un nombre puede estar en párrafos, tablas, encabezado y pie: recórrelos todos.

    def parrafos(d):
        partes = [d] + [x for s in d.sections for x in (s.header, s.footer, s.first_page_header, s.first_page_footer)]
        for x in partes:
            yield from x.paragraphs
            for t in x.tables:
                for f in t.rows:
                    for c in f.cells: yield from c.paragraphs

- Guarda solo los archivos que de verdad cambiaron.
- Word parte una frase en pedazos (`runs`) con su propio formato. Si el texto no está completo en uno, escribe lo nuevo en el primer pedazo donde empieza y quita solo esas letras de los demás. Nunca asignes `p.text`: borra las negritas.

**Crear uno nuevo.** Usa los estilos de Word (`Title`, `Heading 1`, `List Bullet`) y una tabla con `style="Table Grid"`, encabezado en negrita y cantidades a la derecha. Tamaño carta: `section.page_width = Inches(8.5)`, `page_height = Inches(11)`. Una carta lleva lugar y fecha, destinatario, saludo, asunto claro en el primer párrafo, despedida y firma. No inventes datos: lo que falte, ponlo entre corchetes y dilo.

El número de página es un campo; así, sin inventar otras etiquetas:

    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    p = d.sections[0].footer.paragraphs[0]; p.add_run("Página ")
    n = OxmlElement("w:fldSimple"); n.set(qn("w:instr"), "PAGE"); p._p.append(n)

**Comprueba una vez y termina:** léelo con leer. El número de página se lee {PAGE}; si dice «1», está mal. Lo nuevo está, lo viejo no aparece en ninguna parte (tampoco en el pie) y las sumas son correctas.
