---
name: presentacion
description: Crear una presentación de PowerPoint (.pptx) con diapositivas claras y bien acomodadas.
license: Apache-2.0
adapted-from: pptx, https://github.com/anthropics/skills (c82f95b)
---
Primero arma el guion: una idea por diapositiva y la cantidad exacta pedida. Cada título dice una idea concreta basada solo en los datos (no inventes generalizaciones), en menos de 60 letras. La última cierra con siguientes pasos o resumen; pon fechas y responsables **solo si están en los datos**.

Separa contenido y dibujo al correr el comando: guarda los textos en `/tmp/contenido.json` y el dibujo en `/tmp/dibuja.py` (`/tmp` dura todo el encargo). Al corregir un título o dato, cambia solo `/tmp/contenido.json` y corre `/tmp/dibuja.py`. Copia estas funciones tal cual: las medidas ya llenan la hoja.

    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import MSO_ANCHOR
    FUERTE, FONDO, OSCURO, CLARO = "1F4E79", "F4F6F8", "222222", "FFFFFF"
    p = Presentation(); p.slide_width, p.slide_height = Inches(13.333), Inches(7.5)
    def hoja(fondo=FONDO):
        s = p.slides.add_slide(p.slide_layouts[6]); s.background.fill.solid(); s.background.fill.fore_color.rgb = RGBColor.from_string(fondo); return s
    def cuadro(s, x, y, w, h, renglones, pt, color=OSCURO, negrita=False, relleno=None, centro=True):
        c = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        if relleno: c.fill.solid(); c.fill.fore_color.rgb = RGBColor.from_string(relleno)
        t = c.text_frame; t.word_wrap = True; t.auto_size = 0; t.margin_left = t.margin_right = Inches(0.25 if relleno else 0); t.margin_top = Inches(0 if centro else 0.25); t.vertical_anchor = MSO_ANCHOR.MIDDLE if centro else MSO_ANCHOR.TOP
        for i, r in enumerate([renglones] if isinstance(renglones, str) else renglones):
            q = t.paragraphs[0] if i == 0 else t.add_paragraph(); q.space_after = Pt(pt / 2)
            z = q.add_run(); z.text = r; z.font.size = Pt(pt); z.font.bold = negrita; z.font.color.rgb = RGBColor.from_string(color)
    def portada(titulo, abajo):
        s = hoja(FUERTE); cuadro(s, 0.8, 1.8, 11.7, 2.4, titulo, 54, CLARO, True); cuadro(s, 0.8, 4.3, 11.7, 1.2, abajo, 26, CLARO)
    def titulo(s, t, color=FUERTE): cuadro(s, 0.8, 0.5, 11.7, 1.4, t, 36, color, True)
    def numero(t, dato, explica):  # un dato importante, enorme, con su explicación al lado
        s = hoja(); titulo(s, t); cuadro(s, 0.8, 2.2, 5.6, 4.4, dato, 96, CLARO, True, FUERTE); cuadro(s, 6.8, 2.2, 5.7, 4.4, explica, 28)
    def tarjetas(t, xs):  # de 2 a 4: (encabezado, [renglones], color)
        s = hoja(); titulo(s, t); w = (11.7 - 0.4 * (len(xs) - 1)) / len(xs)
        for i, (e, rs, color) in enumerate(xs):
            x = 0.8 + i * (w + 0.4); cuadro(s, x, 2.2, w, 1.1, e, 26, CLARO, True, color); cuadro(s, x, 3.3, w, 3.3, rs, 22, OSCURO, False, CLARO, False)
    def lista(t, rs):  # hasta 5 renglones
        s = hoja(); titulo(s, t); h = 4.6 / len(rs)
        for i, r in enumerate(rs): cuadro(s, 0.8, 2.1 + i * h, 0.15, h - 0.2, "", 12, CLARO, False, FUERTE); cuadro(s, 1.1, 2.1 + i * h, 11.4, h - 0.2, r, 26, OSCURO, False, CLARO)

- `FUERTE` es un color oscuro que vaya con el tema. Si algo tiene su propio color (un bote verde, un equipo rojo), usa ese en su tarjeta.
- Renglones de unas 8 palabras. En `tarjetas`, no más de 4 renglones cada una.
- Al final, `p.save(...)`.

**Comprueba una vez y termina:** léela con leer: la cantidad de diapositivas y todos los datos del pedido.
