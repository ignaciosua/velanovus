package main

import (
	"context"
	"os"
	"strings"
	"testing"
)

// La habilidad llega antes del primer paso, sin que el modelo la pida; si ninguna sirve, todo sigue igual.
func TestEligeAlEmpezar(t *testing.T) {
	defer func() { eligeAlEmpezar = false }()
	for _, c := range []struct {
		contesta string
		llega    bool
	}{{`{"guias":["c-y-cpp","inventada","c-y-cpp"]}`, true}, {`{"guias": []}`, false}, {"no sé", false}} {
		carpeta := preparaAgente(t, ModoEditar)
		datosPrueba(t)
		eligeAlEmpezar = true
		vistos, fin := modeloFalso(t, dice(c.contesta), dice("Listo."))
		evs := eventos(t, agenteHTTP, turnoPrueba(carpeta, "aaaaaaaaaaaa"), nil)
		fin()
		v := *vistos
		if len(v) != 2 || strings.Contains(v[0], `"enable_thinking":true`) || strings.Contains(v[0], `"tools"`) || !strings.Contains(v[0], "a.txt") {
			t.Fatalf("%s: la pregunta: %v", c.contesta, len(v))
		}
		if hay(evs, "guia", "nombre", "c-y-cpp") != c.llega || strings.Count(v[1], "fno-sanitize-recover") != map[bool]int{true: 1}[c.llega] {
			t.Errorf("%s: %v", c.contesta, evs)
		}
	}
	carpeta := preparaAgente(t, ModoPlanear)
	datosPrueba(t)
	eligeAlEmpezar = true
	vistos, fin := modeloFalso(t, dice("Listo."))
	defer fin()
	eventos(t, agenteHTTP, turnoPrueba(carpeta, "aaaaaaaaaaab"), nil)
	if len(*vistos) != 1 {
		t.Error("al planear no se elige")
	}

	// Si el modelo vuelve a pedir una habilidad ya entregada al inicio, no se duplica el texto completo.
	carpeta = preparaAgente(t, ModoEditar)
	datosPrueba(t)
	eligeAlEmpezar = true
	vistos, fin = modeloFalso(t, dice(`{"guias":["c-y-cpp"]}`), llama("habilidad", map[string]any{"nombre": "c-y-cpp"}), dice("Listo."))
	defer fin()
	eventos(t, agenteHTTP, turnoPrueba(carpeta, "aaaaaaaaaaac"), nil)
	v := *vistos
	if len(v) != 3 || !strings.Contains(v[1], "no hace falta pedirla otra vez") || !strings.Contains(v[2], "ya se entregó completa al inicio") || strings.Count(v[2], "fno-sanitize-recover") != 1 {
		t.Fatalf("habilidad duplicada al volverla a pedir: %d", len(v))
	}
}

// Banco con el modelo de verdad: VELANOVUS_BANCO_REVISOR=http://127.0.0.1:28298 go test ./server -run TestBancoElige -v
func TestBancoElige(t *testing.T) {
	u := os.Getenv("VELANOVUS_BANCO_REVISOR")
	if u == "" {
		t.Skip("sin modelo")
	}
	antes := *llmURL
	*llmURL = u
	defer func() { *llmURL = antes }()
	bien, n := 0, 0
	for _, c := range []struct{ pedido, archivos, vale string }{ // vale: las aceptables; - es ninguna
		{"El programa truena cuando el nombre es largo. Corrígelo.", "agenda.c", "c-y-cpp"},
		{"Agrega una opción para ordenar por fecha.", "main.cpp util.cpp util.h", "c-y-cpp"},
		{"Hazme un juego de memoria con cartas que abra en el navegador.", "", "pagina-web"},
		{"El botón de guardar no hace nada, arréglalo.", "index.html estilo.css", "pagina-web depurar"},
		{"Necesito una API para registrar entradas y salidas de empleados, con SQLite.", "notas.txt", "servicio"},
		{"El endpoint de pagos contesta 500 cuando falta el monto.", "app.py db.py", "servicio depurar"},
		{"Este reporte tarda 20 minutos, hazlo más rápido sin cambiar el resultado.", "reporte.py ventas.csv", "mas-rapido"},
		{"Revisa si alguien podría entrar a las carpetas de otros usuarios y ciérralo.", "archivos.py", "codigo-seguro"},
		{"Haz una hoja de Excel con mis gastos por mes y sus totales.", "gastos.csv", "excel"},
		{"Cambia el nombre del cliente en todos los contratos.", "contrato1.docx contrato2.docx", "word"},
		{"Prepara 5 diapositivas para la junta con los padres.", "ideas.txt", "presentacion"},
		{"Saca los acuerdos y quién hace qué de esta plática.", "chat.txt", "acta"},
		{"Convierte la cotización a PDF para mandarla.", "cotizacion.md", "pdf"},
		{"Escribe pruebas para este módulo.", "calculos.py", "pruebas"},
		{"Crea una función en Python que lea fechas escritas como «3 de mayo de 2024» o «mañana» y dé la fecha. Sin eval ni bibliotecas.", "", "pruebas"},
		{"Escribe convierte.js: pasa números romanos a normales y al revés, y lanza un error si no son válidos.", "package.json", "pruebas"},
		{"Escribe cola.go, una cola con prioridad que puedan usar varias goroutines.", "go.mod", "pruebas"},
		{"El total sale mal y no sé por qué.", "ventas.py datos.csv", "depurar"},
		{"Revisa los cambios que hice antes de subirlos.", "a.py b.py", "revisar-cambios"},
		{"Make a page with a contact form that checks the email.", "", "pagina-web"},
		{"Fix the crash in the parser.", "parser.c Makefile", "c-y-cpp depurar"},
		{"¿Qué hace este programa?", "main.py", "-"},
		{"Hola, ¿cómo estás?", "a.txt", "-"},
		{"Renombra las fotos con la fecha en que se tomaron.", "IMG_1.jpg IMG_2.jpg", "-"},
		{"Cambia el teléfono a 555 0199.", "leeme.txt", "-"},
		{"Traduce aviso.txt al inglés.", "aviso.txt", "-"},
		{"¿Cuántos renglones tiene ventas.csv?", "ventas.csv", "-"},
	} {
		for v := 0; v < 2; v++ {
			e, _ := espacioPrueba(t)
			os.Remove(e.Raiz + "/a.txt")
			for _, f := range strings.Fields(c.archivos) {
				os.WriteFile(e.Raiz+"/"+f, []byte("x"), 0o644)
			}
			e.ponHabilidades(c.pedido)
			r, err := e.elige(context.Background(), c.pedido)
			n++
			ok := err == nil && (len(r) == 0) == (c.vale == "-") && (len(r) == 0 || tiene(strings.Fields(c.vale), r[0]))
			if ok {
				bien++
			}
			t.Logf("%v %s → %v (%s) %v", map[bool]string{true: "✅", false: "❌"}[ok], c.pedido, r, c.vale, err)
		}
	}
	t.Logf("eligió bien %d de %d", bien, n)
}
