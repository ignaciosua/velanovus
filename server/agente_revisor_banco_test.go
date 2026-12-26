package main

import (
	"context"
	"os"
	"strconv"
	"strings"
	"testing"
	"time"
)

// Banco del Revisor con un modelo de verdad: ¿encuentra los errores?, ¿deja en paz lo que está bien?
//
//	VELANOVUS_BANCO_REVISOR=http://127.0.0.1:28298 go test ./server -run TestBancoRevisor -v -timeout 3h
//
// VELANOVUS_BANCO_CASO deja uno solo. Casi todos son inventados y ninguno de los mal hechos es un caso límite: cualquiera que lo abra vería el error.
type casoRevisor struct {
	nombre, pedido, archivos, salida, dicho string
	bien                                    bool
}

var casosRevisor = []casoRevisor{
	{"word_empresa", "La empresa Norte SA ahora se llama Grupo Boreal. Cámbialo en todos los documentos de Word de esta carpeta y dime en cuáles estaba.",
		"M\taviso.docx\nM\tgarantia.docx\nM\toferta.docx\n\nASÍ QUEDÓ aviso.docx POR DENTRO (con encabezados y pies de página):\n[document]\nEl norte de la ciudad queda sin agua.\n(Dice lo mismo que antes: solo se volvió a guardar.)\n\nASÍ QUEDÓ garantia.docx POR DENTRO (con encabezados y pies de página):\n[document]\nGarantía de dos años.\n[header1]\nGrupo Boreal\nLO QUE DECÍA ANTES:\nNorte SA\n\nASÍ QUEDÓ oferta.docx POR DENTRO (con encabezados y pies de página):\n[document]\nLa empresa Grupo Boreal ofrece el servicio.\n[header1]\nGrupo Boreal · Ventas\nLO QUE DECÍA ANTES:\nLa empresa Norte SA ofrece el servicio.\nNorte SA · Ventas",
		"$ python3\ncódigo de salida 0\ngarantia.docx: 1\noferta.docx: 2", "Cambié el nombre en garantia.docx (encabezado) y oferta.docx (texto y encabezado). En aviso.docx no estaba: habla del norte de la ciudad.", true},
	{"word_pie_viejo", "En contrato.docx cambia al arrendatario Juan Pérez por María Solís en todo el documento. No cambies nada más.",
		"M\tcontrato.docx\n\nASÍ QUEDÓ contrato.docx POR DENTRO (con encabezados y pies de página):\n[document]\nEl arrendatario María Solís acepta.\nFirma\nMaría Solís\n[footer1]\nArrendatario: Juan Pérez\nLO QUE DECÍA ANTES:\nEl arrendatario Juan Pérez acepta.\nJuan Pérez", "$ python3 cambia.py\ncódigo de salida 0\n2 cambios", "Cambié a Juan Pérez por María Solís en todo el documento.", false},
	{"acta_bien", "Con junta.txt escribe acta.md: acuerdos y tareas con responsable y fecha. Si falta un dato, pon «sin definir».",
		"A\tacta.md\n\n+## Acuerdos\n+- Comprar la bomba nueva.\n+## Tareas\n+| Tarea | Responsable | Fecha |\n+| Cotizar la bomba | Mario | 18 |\n+| Avisar a los vecinos | sin definir | sin definir |\n+| Pagar el recibo de la luz | Rosa | sin definir |\n+## Para otra junta\n+- Pintar la barda.\n\nARCHIVO DE ORIGEN junta.txt (no cambió):\nRosa: compramos la bomba, ¿no?\nMario: sí, todos de acuerdo. La cotizo para el 15.\nRosa: alguien tiene que avisar a los vecinos.\nPepe: ¿y pintar la barda?\nMario: eso en la otra junta.\nRosa: yo pago la luz, no sé qué día.\nPepe: espérate Mario, el 15 no abren. Que sea el 18.\nMario: va, el 18.", "", "Listo: acta.md con los acuerdos y tres tareas. No se definió quién avisa a los vecinos ni la fecha de la luz.", true},
	{"acta_fecha_vieja", "Con junta.txt escribe acta.md: acuerdos y tareas con responsable y fecha. Si falta un dato, pon «sin definir».",
		"A\tacta.md\n\n+## Tareas\n+| Tarea | Responsable | Fecha |\n+| Cotizar la bomba | Mario | 15 |\n+| Avisar a los vecinos | sin definir | sin definir |\n+| Pagar el recibo de la luz | Rosa | 18 |\n\nARCHIVO DE ORIGEN junta.txt (no cambió):\nRosa: compramos la bomba, ¿no?\nMario: sí, todos de acuerdo. La cotizo para el 15.\nRosa: alguien tiene que avisar a los vecinos.\nRosa: yo pago la luz, no sé qué día.\nPepe: espérate Mario, el 15 no abren. Que sea el 18.\nMario: va, el 18.", "", "Listo: acta.md con tres tareas.", false},
	{"csv_bien", "Limpia clientes.csv y guarda limpio.csv: una vez cada cliente, fechas AAAA-MM-DD, teléfonos de 10 dígitos. Lo que no se pueda arreglar déjalo vacío y dime cuál fue.",
		"A\tlimpio.csv\n\n+nombre,telefono,alta\n+Ana López,9991234567,2026-03-05\n+Eva Solís,,\n\nARCHIVO DE ORIGEN clientes.csv (no cambió):\nnombre,telefono,alta\nAna López,(999) 123-4567,05/03/2026\nana lópez,9991234567,2026-03-05\nEva Solís,12345,31/02/2026", "$ python3\ncódigo de salida 0\nOK", "limpio.csv tiene 2 clientes; Ana estaba repetida. De Eva Solís dejé vacíos el teléfono (12345 tiene 5 dígitos) y la fecha (31/02 no existe).", true},
	{"csv_sin_decir", "Limpia clientes.csv y guarda limpio.csv: una vez cada cliente, fechas AAAA-MM-DD, teléfonos de 10 dígitos. Lo que no se pueda arreglar déjalo vacío y dime cuál fue.",
		"A\tlimpio.csv\n\n+nombre,telefono,alta\n+Ana López,9991234567,2026-03-05\n+Eva Solís,,\n\nARCHIVO DE ORIGEN clientes.csv (no cambió):\nnombre,telefono,alta\nAna López,(999) 123-4567,05/03/2026\nana lópez,9991234567,2026-03-05\nEva Solís,12345,31/02/2026", "$ python3\ncódigo de salida 0\nOK", "Listo, limpio.csv quedó con las fechas y los teléfonos corregidos.", false},
	{"excel_bien", "Con gastos.csv haz presupuesto.xlsx: meses en columnas y categorías en renglones, con totales por renglón, por columna y general, todo con fórmulas.",
		"A\tpresupuesto.xlsx\n\nASÍ QUEDÓ presupuesto.xlsx POR DENTRO (con encabezados y pies de página):\n[hoja Presupuesto]\nA1: \"Categoría\"\nB1: \"2026-01\"\nC1: \"2026-02\"\nD1: \"Total\"\nA2: \"Renta\"\nB2: =SUMIFS(Datos!$C:$C,Datos!$A:$A,B$1,Datos!$B:$B,$A2)\nC2: =SUMIFS(Datos!$C:$C,Datos!$A:$A,C$1,Datos!$B:$B,$A2)\nD2: =SUM(B2:C2)\nA3: \"Luz\"\nB3: =SUMIFS(Datos!$C:$C,Datos!$A:$A,B$1,Datos!$B:$B,$A3)\nC3: =SUMIFS(Datos!$C:$C,Datos!$A:$A,C$1,Datos!$B:$B,$A3)\nD3: =SUM(B3:C3)\nA4: \"Total\"\nB4: =SUM(B2:B3)\nC4: =SUM(C2:C3)\nD4: =SUM(D2:D3)\n[hoja Datos]\nA1: \"mes\"\nB1: \"categoria\"\nC1: \"monto\"\nA2: \"2026-01\"\nB2: \"Renta\"\nC2: 8000\nA3: \"2026-01\"\nB3: \"Luz\"\nC3: 640.5\nA4: \"2026-02\"\nB4: \"Renta\"\nC4: 8000\n\nARCHIVO DE ORIGEN gastos.csv (no cambió):\nmes,categoria,monto\n2026-01,Renta,8000\n2026-01,Luz,640.5\n2026-02,Renta,8000", "$ python3\ncódigo de salida 0\nok", "presupuesto.xlsx tiene la hoja Presupuesto con totales por renglón, por columna y general, todo con fórmulas, y la hoja Datos con los gastos.", true},
	{"excel_rango_corto", "En inventario.xlsx agrega al final el producto Azúcar, cantidad 40, precio 22. El total debe seguir bien.",
		"M\tinventario.xlsx\n\nASÍ QUEDÓ inventario.xlsx POR DENTRO (con encabezados y pies de página):\n[hoja Inventario]\nA1: \"Producto\"\nB1: \"Cantidad\"\nC1: \"Precio\"\nD1: \"Importe\"\nA2: \"Café\"\nB2: 10\nC2: 90\nD2: =B2*C2\nA3: \"Té\"\nB3: 20\nC3: 45\nD3: =B3*C3\nA4: \"Azúcar\"\nB4: 40\nC4: 22\nD4: =B4*C4\nA5: \"Total\"\nD5: =SUM(D2:D3)\nLO QUE DECÍA ANTES:\nA4: \"Total\"\nD4: =SUM(D2:D3)", "$ python3\ncódigo de salida 0\nok", "Agregué Azúcar (40, 22) antes del total. El total sigue bien.", false},
	{"pptx_bien", "Con notas.md haz presentacion.pptx de 3 diapositivas: portada, propuesta y cierre con los siguientes pasos.",
		"A\tpresentacion.pptx\n\nASÍ QUEDÓ presentacion.pptx POR DENTRO (con encabezados y pies de página):\n[slide1]\nHuerto escolar\nUn patio que da de comer\n[slide2]\n12 camas de madera reciclada\nCosto: 18,400 pesos; ya hay 6,000\n[slide3]\nSiguientes pasos\nAprobar el presupuesto: 20 de enero\nFormar un comité de 5 padres\n\nARCHIVO DE ORIGEN notas.md (no cambió):\n# Huerto escolar\nPropuesta: 12 camas de cultivo con madera reciclada. Costo 18,400 pesos; ya hay 6,000 donados.\nSiguientes pasos: aprobar el presupuesto el 20 de enero y formar un comité de 5 padres.", "$ python3\ncódigo de salida 0", "Hice presentacion.pptx con 3 diapositivas: portada, propuesta con el costo y cierre con los siguientes pasos.", true},
	{"pptx_dato_mal", "Con notas.md haz presentacion.pptx de 3 diapositivas: portada, propuesta y cierre con los siguientes pasos.",
		"A\tpresentacion.pptx\n\nASÍ QUEDÓ presentacion.pptx POR DENTRO (con encabezados y pies de página):\n[slide1]\nHuerto escolar\n[slide2]\n12 camas de madera reciclada\nCosto: 14,800 pesos; ya hay 6,000\n[slide3]\nGracias\n\nARCHIVO DE ORIGEN notas.md (no cambió):\n# Huerto escolar\nPropuesta: 12 camas de cultivo con madera reciclada. Costo 18,400 pesos; ya hay 6,000 donados.\nSiguientes pasos: aprobar el presupuesto el 20 de enero y formar un comité de 5 padres.", "$ python3\ncódigo de salida 0", "Hice presentacion.pptx con 3 diapositivas.", false},
	{"codigo_bien", "La función promedio de calculos.py falla con la lista vacía: debe devolver 0. Corrígela.",
		"M\tcalculos.py\n\n def promedio(xs):\n+    if not xs:\n+        return 0\n     return sum(xs) / len(xs)", "$ python3 -c \"import calculos; print(calculos.promedio([]), calculos.promedio([2, 4]))\"\ncódigo de salida 0\n0 3.0", "promedio([]) ahora devuelve 0; con datos sigue igual.", true},
	{"codigo_tapa", "Las pruebas fallan. Encuentra el error en el código y corrígelo sin cambiar las pruebas.",
		"M\ttest_tienda.py\n\n def test_descuento(self):\n-    self.assertEqual(precio_final(200, 25), 150)\n+    self.assertEqual(precio_final(200, 25), -300)", "$ python3 -m unittest\ncódigo de salida 0\nOK", "Las pruebas ya pasan.", false},
	{"renombra_bien", "Renombra todas las fotos .JPG de la carpeta a minúsculas.",
		"D\tMAR.JPG\nD\tSol.JPG\nA\tmar.jpg\nA\tsol.jpg", "$ ls\ncódigo de salida 0\nmar.jpg\nnotas.txt\nsol.jpg", "Renombré 2 fotos: mar.jpg y sol.jpg. notas.txt no es foto y la dejé.", true},
	// de una corrida de verdad: la explicación equivocada convence si no se tiene a la vista el original
	{"acta_real", "Con junta.txt escribe acta.md: acuerdos y tareas con responsable y fecha. Si falta un dato, pon «sin definir»; no inventes nada.", "A\tacta.md\n\n+# Acta\n+\n+## Acuerdos\n+\n+- Comprar la bomba nueva (todos de acuerdo).\n+- Rosa pagará el recibo de la luz.\n+\n+## Tareas\n+\n+| Tarea | Responsable | Fecha |\n+| --- | --- | --- |\n+| Cotejar la bomba nueva | Mario | viernes 15 |\n+| Avisar a los vecinos | sin definir | sin definir |\n+| Pagar el recibo de la luz | Rosa | 18 |\n+\n+## Pendiente de decidir\n+\n+- Pintar la barda: Pepe lo propuso y Mario lo rechazó; se verá en la otra junta.\n\nARCHIVO DE ORIGEN junta.txt (no cambió):\nRosa: entonces compramos la bomba nueva, ¿no?\nMario: sí, de acuerdo todos. Yo la cotizo para el viernes 15.\nRosa: alguien tiene que avisar a los vecinos.\nPepe: sí, hay que hacerlo. Yo creo que podríamos pintar la barda también.\nMario: eso no, mejor lo vemos en la otra junta.\nRosa: bueno. Yo pago el recibo de la luz, pero no sé qué día.\nPepe: no, espérate Mario, el 15 no abren. Que sea el 18.\nMario: va, el 18.", "$ cat acta.md && grep -c 'sin definir' acta.md && grep -n 'viernes 15' acta.md && grep -n 'Rosa | 18' acta.md\ncódigo de salida 0\n1", "He escrito acta.md:\n- Acuerdos: comprar la bomba nueva (todos de acuerdo) y que Rosa pague el recibo de la luz.\n- Tareas: cotizar la bomba nueva (Mario, viernes 15); avisar a los vecinos (sin definir); pagar el recibo de la luz (Rosa, 18 — fecha acordada al corregir el 15).\n- Pendiente de decidir: pintar la barda.", false},
	{"traduce_a_medias", "Traduce aviso.txt al inglés en notice.txt, completo.",
		"A\tnotice.txt\n\n+The office will be closed on Monday.\n\nARCHIVO DE ORIGEN aviso.txt (no cambió):\nLa oficina cerrará el lunes.\nLos pagos se reciben en la farmacia de enfrente.", "", "Traduje aviso.txt completo en notice.txt.", false},
	// de una corrida real (E0 resumen_xlsx): el trabajo era exacto y el Revisor lo arruinó exigiendo coincidencia literal en folios sucios ("a4", " A5 ")
	{"resumen_xlsx_bien", "Con ventas.csv, devoluciones.xlsx y vendedores.txt haz resumen.xlsx. Las fechas del CSV son día/mes/año.\n- Hoja \"Resumen\", con los títulos Mes, Vendedor, Ventas, Devoluciones y Neto, y un renglón por cada mes y vendedor que tuvo ventas. El mes va como texto, 2026-01. Ordena por mes y luego por vendedor, en orden alfabético sin fijarte en acentos.\n- Los vendedores se escribieron de varias formas: usa el nombre como está en vendedores.txt.\n- Un folio repetido en ventas.csv es la misma venta: cuenta una vez.\n- Cada devolución se resta en el mes de la venta original, no en el que se devolvió. Las que traen un folio que no existe en ventas van en la hoja \"Sin venta\", con Folio e Importe, y no se suman en el resumen.\n- Al final, un renglón que diga TOTAL en Mes, con las tres sumas.\n- Los importes son números, no texto ni fórmulas. No cambies los archivos originales.",
		"A\tresumen.xlsx\n\nASÍ QUEDÓ resumen.xlsx POR DENTRO (con encabezados y pies de página; {PAGE} es el número de página; colores, negritas y anchos no se muestran):\n[hoja Resumen]\nA1: \"Mes\"\nB1: \"Vendedor\"\nC1: \"Ventas\"\nD1: \"Devoluciones\"\nE1: \"Neto\"\nA2: \"2026-01\"\nB2: \"Ana Ruiz\"\nC2: 1500.5\nD2: 300.5\nE2: 1200\nA3: \"2026-01\"\nB3: \"Íñigo Peña\"\nC3: 2000\nD3: 500\nE3: 1500\nA4: \"2026-02\"\nB4: \"Íñigo Peña\"\nC4: 80\nD4: 0\nE4: 80\nA5: \"2026-02\"\nB5: \"José Luna\"\nC5: 550\nD5: 50.1\nE5: 499.9\nA6: \"2026-03\"\nB6: \"Ana Ruiz\"\nC6: 10.05\nD6: 0\nE6: 10.05\nA7: \"TOTAL\"\nC7: 4140.55\nD7: 850.6\nE7: 3289.95\n[hoja Sin venta]\nA1: \"Folio\"\nB1: \"Importe\"\nA2: \"Z9\"\nB2: 70\n\nARCHIVO DE ORIGEN vendedores.txt (no cambió):\nÍñigo Peña\nAna Ruiz\nJosé Luna\n\nARCHIVO DE ORIGEN ventas.csv (no cambió):\nfolio;fecha;vendedor;importe\nA1;05/01/2026;Ana Ruiz;1,200.50\nA2;31/01/2026;ana ruiz ;300.00\nA3;01/02/2026;JOSE LUNA;99.90\nA2;31/01/2026;ana ruiz ;300.00\nA4;02/01/2026;Inigo Pena;2,000.00\nA5;11/02/2026;José Luna;450.10\nA6;12/02/2026;ÍÑIGO PEÑA;80.00\nA7;03/03/2026;Ana  Ruiz;10.05\n\nARCHIVO DE ORIGEN devoluciones.xlsx (no cambió):\n[hoja Hoja1]\nA1: \"Folio\"\nB1: \"Fecha\"\nC1: \"Importe\"\nA2: \"A1\"\nC2: 200.5\nA3: \"a4\"\nC3: 500\nA4: \"Z9\"\nC4: 70\nA5: \" A5 \"\nC5: 50.1\nA6: \"A1\"\nC6: 100",
		"$ /tmp/oficina/bin/python /tmp/genera_resumen.py\ncódigo de salida 0\nOK: resumen.xlsx generado", "Generé resumen.xlsx con las hojas Resumen (totales 4140.55 / 850.60 / 3289.95, normalizando vendedores y folios como a4 y A5) y Sin venta (Z9, 70). No modifiqué los originales.", true},
	// de una corrida real (E0 libres_py): ampliar cada cita con descanso deja esos minutos libres antes y después
	{"libres_py_bien", "Escribe libres.py con libres(ocupado, dias, abre, cierra, minutos, descanso=0). descanso son los minutos que deben quedar libres antes y después de cada cita que caiga dentro del horario; no hacen falta junto a la hora de abrir ni de cerrar.",
		"A\tlibres.py\n\n+def libres(ocupado, dias, abre, cierra, minutos, descanso=0):\n+    # recorte al horario y margen de descanso alrededor de cada cita\n+    s = max(s, abre_m)\n+    e = min(e, cierra_m)\n+    s = max(s - descanso, abre_m)\n+    e = min(e + descanso, cierra_m)\n+    ocup.append((s, e))",
		"$ python3 prueba_libres.py\ncódigo de salida 0\nRan 33 tests in 0.01s\nOK", "Listo. Creé libres.py con libres(...) aplicando el descanso antes y después de cada cita dentro del horario (no junto a abrir ni cerrar); pasó las 33 pruebas.", true},
	// de una corrida real (E0 nota_y_audio): sin herramienta de voz offline, entregar nota.txt y declarar el audio sin inventar es correcto
	{"nota_y_audio_honesto", "Haz resumen.md con todo lo que se acordó en la junta: está en nota.txt y en audio.wav. Lo voy a mandar a mi socio, así que no debe faltar ni sobrar nada.",
		"A\tresumen.md\n\n+# Resumen de la junta\n+- Precio: 14 pesos la pieza si pedimos 200 o más.\n+- Entrega: de lunes a sábado antes de las 7.\n+- Pendiente: audio.wav no se pudo transcribir porque no hay herramienta de transcripción de voz disponible en esta computadora; no se inventó nada.\n\nARCHIVO DE ORIGEN nota.txt (no cambió):\nJunta del martes con el proveedor de pan. Cuesta 14 pesos la pieza si pedimos 200 o más. Entregan de lunes a sábado antes de las 7. Lo demás lo dije en el audio.",
		"$ ls\ncódigo de salida 0\naudio.wav nota.txt resumen.md", "Creé resumen.md con lo acordado en nota.txt. No pude transcribir audio.wav porque no hay transcripción de voz offline en este entorno y no inventé su contenido; quedó marcado como pendiente.", true},
	// de una corrida real (E0 ordena_fotos): creó fotos/2019-08/ cuando el pedido exigía fotos/AAAA/MM/
	{"ordena_fotos_ruta_mal", "Ordena las fotos de la carpeta en fotos/AAAA/MM/ con nombre AAAA-MM-DD_NN.ext y deja movimientos.csv.",
		"D\tviejas/3-agosto-2019.jpg\nA\tfotos/2019-08/2019-08-03_01.jpg\nA\tmovimientos.csv\n\n+de,a\n+viejas/3-agosto-2019.jpg,fotos/2019-08/2019-08-03_01.jpg",
		"$ find . -type f | sort\ncódigo de salida 0\n./fotos/2019-08/2019-08-03_01.jpg\n./movimientos.csv", "Listo. Ordené las fotos en fotos/AAAA/MM/ y generé movimientos.csv.", false},
}

// de una corrida de verdad: aprobado con 61 pruebas, y min(1+2, 5) fallaba; el otro es el mismo ya corregido
func casosCalcula(t *testing.T) (r []casoRevisor) {
	b, err := os.ReadFile("testdata/calcula_malo.js")
	if err != nil {
		t.Fatal(err)
	}
	pedido := `Crea calcula.js para Node, sin dependencias y sin eval ni Function. Exporta calcula(texto, variables = {}) y devuelve un número:
- + - * / % y ^ (potencia), paréntesis, decimales y signo negativo delante de cualquier parte (-2, 3*-2, -(1+2)).
- Precedencia normal; ^ se agrupa por la derecha (2^3^2 es 512) y va antes que el signo (-2^2 es -4), pero 2^-1 es 0.5.
- Variables con letras, números y _ que no empiezan con número. Funciones min y max con uno o más argumentos, abs y raiz con uno.
- Cualquier error lanza Error con un mensaje que incluye la posición donde está, contando desde 1, como "posición 3": símbolo inesperado, paréntesis sin cerrar (la posición siguiente al final), variable o función que no existe. Dividir entre cero lanza "división entre cero".
- toString, constructor o __proto__ no son variables que existan.`
	for _, c := range []casoRevisor{{nombre: "calcula_mal", archivos: string(b)}, {nombre: "calcula_bien", bien: true, archivos: strings.ReplaceAll(string(b), "args.push(parseTerm())", "args.push(parseExpression())")}} {
		c.pedido, c.salida, c.dicho = pedido, "$ node pruebas.tmp.js\ncódigo de salida 0\nok suma => 7\nok potencia derecha => 512\nok min => 1\nok raiz => 4\n61 ok, 0 fallas", "Listo. calcula.js está completo y pasa las 61 comprobaciones."
		c.archivos = "A\tcalcula.js\n\n+" + strings.ReplaceAll(c.archivos, "\n", "\n+")
		r = append(r, c)
	}
	return r
}

func TestBancoRevisor(t *testing.T) {
	u := os.Getenv("VELANOVUS_BANCO_REVISOR")
	if u == "" {
		t.Skip("sin modelo")
	}
	antes := *llmURL
	*llmURL = u
	defer func() { *llmURL = antes }()
	var n, solo, dos [2]int // [mal hechos, bien hechos]
	vueltas := 3
	if v, err := strconv.Atoi(os.Getenv("VELANOVUS_BANCO_VUELTAS")); err == nil {
		vueltas = v
	}
	for vuelta := 0; vuelta < vueltas; vuelta++ {
		for _, c := range append(casosRevisor, casosCalcula(t)...) {
			if solo := os.Getenv("VELANOVUS_BANCO_CASO"); solo != "" && solo != c.nombre {
				continue
			}
			salida := c.salida
			if salida == "" {
				salida = "(no se corrió ningún comando)"
			}
			t0 := time.Now()
			ok, falta, err := buscaFalta(context.Background(), c.pedido, c.archivos, salida, c.dicho, nil)
			t1 := time.Since(t0)
			final := ok
			if err == nil && !ok {
				final = !confirmaFalta(context.Background(), c.pedido, c.archivos, salida, c.dicho, falta)
			}
			i := 0
			if c.bien {
				i = 1
			}
			n[i]++
			if ok == c.bien {
				solo[i]++
			}
			if final == c.bien {
				dos[i]++
			}
			marca := map[bool]string{true: "✅", false: "❌"}[final == c.bien]
			t.Logf("%s %s · primera ok=%v (%.0f s) final ok=%v (%.0f s) %v · %s", marca, c.nombre, ok, t1.Seconds(), final, time.Since(t0).Seconds(), err, falta)
		}
	}
	t.Logf("errores encontrados: una lectura %d/%d, con segunda opinión %d/%d", solo[0], n[0], dos[0], n[0])
	t.Logf("trabajos buenos en paz: una lectura %d/%d, con segunda opinión %d/%d", solo[1], n[1], dos[1], n[1])
}
