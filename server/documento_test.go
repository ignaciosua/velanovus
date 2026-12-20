package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestFormatoPedido(t *testing.T) {
	casos := map[string]string{
		"hazme un Word con mi currículum":                    "docx",
		"crea una cotización en PDF para un cliente":         "pdf",
		"genera un Excel con mis gastos del mes":             "xlsx",
		"prepárame una presentación de 5 diapositivas de IA": "pptx",
		"make a PowerPoint about the solar system":           "pptx",
		"¿qué es un PDF?":                                    "",
		"hola":                                               "",
		"hazme un resumen del clima":                         "",
	}
	for m, f := range casos {
		if g := formatoPedido(m, false); g != f {
			t.Errorf("%q: %q, se esperaba %q", m, g, f)
		}
	}
	if formatoPedido("resume este PDF y dame un Word", true) != "" {
		t.Error("con adjunto y verbo de leer/convertir no es crear")
	}
	if formatoPedido("hazme un Word con lo de este archivo", true) != "docx" {
		t.Error("con adjunto pero pidiendo crear si")
	}
	if !strings.Contains(notaDocumento("pptx"), "diapositiva") || !strings.Contains(notaDocumento("xlsx"), "hoja") {
		t.Error("nota sin la forma del formato")
	}
}

func TestDocumentoHTTP(t *testing.T) {
	var pedido map[string]any
	trab := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		json.NewDecoder(r.Body).Decode(&pedido)
		w.Write([]byte(`{"respuesta":{"archivo":"/v1/archivos/u1/documentos/CV.docx","tipo":"archivo","nombre":"documentos/CV.docx"}}`))
	}))
	defer trab.Close()
	viejo := *trabajador
	defer func() { *trabajador = viejo }()
	*trabajador = trab.URL
	w := httptest.NewRecorder()
	documentoHTTP(w, httptest.NewRequest("POST", "/v1/documento", strings.NewReader(`{"texto":"# CV","formato":"docx"}`)))
	if w.Code != 200 || !strings.Contains(w.Body.String(), "CV.docx") || pedido["experto"] != "crea_documento" {
		t.Fatal(w.Code, w.Body.String(), pedido)
	}
	for _, b := range []string{`{"texto":"","formato":"docx"}`, `{"texto":"x","formato":"exe"}`} {
		w = httptest.NewRecorder()
		documentoHTTP(w, httptest.NewRequest("POST", "/v1/documento", strings.NewReader(b)))
		if w.Code != 400 {
			t.Error("deberia rechazar", b, w.Code)
		}
	}
}

func TestGrafica(t *testing.T) {
	for _, m := range []string{"haz una gráfica de las ventas por mes", "grafica la población de México desde 1950", "make a bar chart of fruit sales", "un histograma de estaturas"} {
		if !reGrafica.MatchString(m) {
			t.Error("deberia ser grafica:", m)
		}
	}
	for _, m := range []string{"haz un juego de naves", "¿qué es la fotosíntesis?", "un diagrama de flujo del proceso"} {
		if reGrafica.MatchString(m) {
			t.Error("no es grafica:", m)
		}
	}
}

func TestDiagrama(t *testing.T) {
	for _, m := range []string{"haz un diagrama de flujo para pedir un préstamo", "organigrama de una empresa pequeña", "un mapa mental sobre la fotosíntesis", "cronograma de un proyecto de 3 meses", "make a flowchart of a login"} {
		if !reMermaid.MatchString(m) {
			t.Error("deberia ser diagrama:", m)
		}
	}
	if reMermaid.MatchString("haz una gráfica de barras") || reMermaid.MatchString("hola") {
		t.Error("no es diagrama")
	}
}

func TestInfografia(t *testing.T) {
	for _, m := range []string{"hazme una infografía del ciclo del agua", "Infografias de nutrición", "make an infographic about the moon", "un resumen visual de la Revolución"} {
		if !reInfografia.MatchString(m) {
			t.Error("deberia ser infografia:", m)
		}
	}
	for _, m := range []string{"haz una gráfica de barras", "¿qué es la infraestructura?", "haz un diagrama de flujo"} {
		if reInfografia.MatchString(m) {
			t.Error("no es infografia:", m)
		}
	}
	if !strings.Contains(notaInfografia, `<pre class=\"infographic\">`) && !strings.Contains(notaInfografia, `<pre class="infographic">`) {
		t.Error("la nota no dice como se escribe")
	}
	if strings.Contains(notaInfografiaPara("infografía del ciclo del agua"), "horizontal\\\"") || !strings.Contains(notaInfografiaPara("infografía horizontal del agua"), `class="infographic horizontal"`) ||
		!strings.Contains(notaInfografiaPara("a landscape infographic"), "horizontal") || !strings.HasSuffix(notaInfografiaPara("infografía apaisada"), "]") {
		t.Error("vertical por defecto; horizontal solo si se pide")
	}
	if !strings.Contains(notaCartel, `class="cartel"`) || !strings.Contains(notaCartel, "```html") || !strings.Contains(notaCartel, "infographic <plantilla>") {
		t.Error("la nota del cartel no dice como se escribe o perdio la sintaxis de AntV")
	}
	if ca := bibliotecasSim(`<div class="cartel" data-tema="lila"><h1>x</h1></div>`); !strings.Contains(ca, "Nunito") || !strings.Contains(ca, "__ICONOS") || strings.Contains(ca, "@antv/infographic") {
		t.Error("el cartel lleva su fuente e iconos, y AntV solo si tiene un diagrama")
	}
	ig := bibliotecasSim(`<pre class="infographic">infographic list-grid-badge-card</pre>`)
	if !strings.Contains(ig, "window.__ICONOS") || !strings.Contains(ig, "AntVInfographic") {
		t.Error("la pagina compartida no trae la infografia")
	}
	if bibliotecasSim("<p>hola</p>") != "" || !strings.Contains(bibliotecasSim("new Chart(c, {})"), "Chart") || bibliotecasSim("<pre class=mermaid>graph TD</pre>") == "" {
		t.Error("bibliotecas de mas o de menos")
	}
	if strings.Count(ig, "</script") != strings.Count(ig, "<script>") { // un </script dentro de una biblioteca cerraria la etiqueta antes
		t.Error("</script sin escapar dentro de las bibliotecas")
	}
}

func TestMonografia(t *testing.T) {
	for _, m := range []string{"hazme una monografía del ciclo del agua", "Monografia sobre la Revolución Mexicana en Word", "write a monograph about whales"} {
		if !reMonografia.MatchString(m) {
			t.Error("deberia ser monografia:", m)
		}
	}
	if reMonografia.MatchString("hazme una infografía del agua") || reMonografia.MatchString("una geografía de México") {
		t.Error("no es monografia")
	}
	for _, x := range []string{"[IMAGEN:", "## Referencias", "Wikipedia", "no digas que no puedes", "Debates entre historiadores", "## Balance", "| Parte | Lo que ganó | Lo que perdió |", "perspectiva de CADA parte", "50 % lo que fue bueno", "los partidarios sostienen", "No copies párrafos", "sin moraleja"} {
		if !strings.Contains(notaMonografia, x) {
			t.Error("la nota no pide:", x)
		}
	}
}

func TestHtmlAlLado(t *testing.T) {
	viejo := *dirAPI
	defer func() { *dirAPI = viejo }()
	*dirAPI = t.TempDir()
	os.MkdirAll(filepath.Join(*dirAPI, "ana", "documentos"), 0o755)
	x := map[string]any{"archivo": "/v1/archivos/ana/documentos/Tema.pdf"}
	if htmlAlLado(x) != nil {
		t.Fatal("sin .html no hay enlace")
	}
	os.WriteFile(filepath.Join(*dirAPI, "ana", "documentos", "Tema.html"), []byte("<p>x</p>"), 0o644)
	h, _ := htmlAlLado(x).(string)
	if !strings.HasPrefix(h, "/p/ana/documentos/Tema.html?f=") {
		t.Fatal(h)
	}
	pide := func(u string) int {
		w := httptest.NewRecorder()
		r := httptest.NewRequest("GET", u, nil)
		m := http.NewServeMux()
		m.HandleFunc("GET /p/{cliente}/{ruta...}", paginaHTTP)
		m.ServeHTTP(w, r)
		return w.Code
	}
	os.WriteFile(filepath.Join(*dirAPI, "ana", "documentos", "Tema.pdf"), []byte("%PDF"), 0o644)
	if pide(h) != 200 || pide(strings.Replace(h, "?f=", "?f=0", 1)) != 404 || pide("/p/ana/documentos/Tema.pdf?f="+firmaPagina("ana/documentos/Tema.pdf")) != 404 {
		t.Fatal("enlace de pagina")
	}
	os.WriteFile(filepath.Join(*dirAPI, "ana", "documentos", "Tema.html"), []byte(`<html lang="es"><p>x</p></html>`), 0o644)
	cuerpo := func(u string) string {
		w := httptest.NewRecorder()
		m := http.NewServeMux()
		m.HandleFunc("GET /p/{cliente}/{ruta...}", paginaHTTP)
		m.ServeHTTP(w, httptest.NewRequest("GET", u, nil))
		return w.Body.String()
	}
	if !strings.HasPrefix(cuerpo(h+"&tema=oscuro"), `<html data-tema="oscuro" lang="es">`) || strings.Contains(cuerpo(h+`&tema="><script>`), "data-tema") || strings.Contains(cuerpo(h), "data-tema") {
		t.Fatal("tema de la pagina")
	}
	if htmlAlLado(map[string]any{"archivo": "/v1/archivos/../x.pdf"}) != nil || htmlAlLado(map[string]any{}) != nil {
		t.Fatal("rutas raras")
	}
}

func TestHechosParejos(t *testing.T) {
	falso := func(r string) func([]*mensaje, int) (string, error) {
		return func([]*mensaje, int) (string, error) { return r, nil }
	}
	r := "POSITIVOS:\n- Se construyeron 3,000 km de autopistas hasta 1938\n- El desempleo bajó de 6 millones a 300 mil\n- Se creó el Volkswagen Tipo 1 en 1938\n- Se aprobó una ley de protección animal en 1933\n" +
		"NEGATIVOS:\n- Unos 6 millones de judíos fueron asesinados en el Holocausto\n- La guerra causó entre 55 y 60 millones de muertos\n- Las Leyes de Núremberg de 1935 quitaron la ciudadanía a los judíos\n"
	h := hechosParejos("x Hechos con cifras x", falso(r))
	if strings.Count(h, "\n- ") != 6 || !strings.Contains(h, "3 positivos y 3 negativos") || strings.Contains(h, "protección animal") {
		t.Fatal(h)
	}
	if hechosParejos("referencia sin la sección", falso(r)) != "" || hechosParejos("Hechos con cifras", falso("POSITIVOS:\n- uno largo de mas de quince\nNEGATIVOS:\n- otro largo de mas de quince")) != "" {
		t.Fatal("solo en temas polémicos y con al menos 3 de cada uno")
	}
}

func TestEquilibra(t *testing.T) {
	md := "# Tema\n\n## Uno\n\nPara los trabajadores el empleo subió mucho ese año. Para los obreros hubo vacaciones pagadas ese verano. Para las familias hubo autos baratos ese año.\n\n" +
		"Para los perseguidos hubo muchas muertes ese año. Murieron 6 millones de personas en los campos. Para los opositores hubo cárcel y exilio largo. Para los países vecinos hubo guerra larga y dura. " +
		"Para los judíos hubo leyes de exclusión total. Murieron 55 millones de personas en la guerra. Para los gitanos hubo persecución en todo el país. Para los sindicatos hubo disolución forzada.\n\n" +
		"## Referencias\n\n- Wikipedia\n"
	if n := len(oracionesCuerpo(md)); n != 11 {
		t.Fatal("oraciones", n)
	}
	juez := func(r string) func([]*mensaje, int) (string, error) {
		return func([]*mensaje, int) (string, error) { return r, nil }
	}
	r := equilibra(md, juez("1 B\n2 B\n3 B\n4 M\n5 M\n6 M\n7 M\n8 M\n9 M\n10 M\n11 M\n"))
	if len(oracionesCuerpo(r)) != 6 || !strings.Contains(r, "6 millones") || !strings.Contains(r, "55 millones") || !strings.Contains(r, "Para los perseguidos hubo muchas muertes") || !strings.Contains(r, "autos baratos") {
		t.Fatal("deberian quedar 3 y 3, con las cifras y la primera del parrafo:\n", r)
	}
	if equilibra(md, juez("1 B\n2 B\n3 B\n4 B\n5 B\n6 M\n7 M\n8 M\n9 M\n10 M\n11 M\n")) != md {
		t.Fatal("parejo (5 y 6): no se toca")
	}
}

func TestTemaMonografia(t *testing.T) {
	if m := temaMonografia("hazlo monografia", []string{"dame un texto del genocidio palestino"}); !strings.HasPrefix(m, "dame un texto del genocidio palestino") {
		t.Fatal(m)
	}
	if m := temaMonografia("haz una monografía de los volcanes de México", []string{"hola"}); m != "haz una monografía de los volcanes de México" {
		t.Fatal("con tema propio se queda:", m)
	}
	if temaMonografia("hazla monografía en pdf", nil) != "hazla monografía en pdf" {
		t.Fatal("sin mensaje anterior")
	}
}

func TestSinExpertosNoPrometeArchivos(t *testing.T) {
	viejo := *trabajador
	defer func() { *trabajador = viejo }()
	m := "hazme un Word con la receta del mole"
	if *trabajador = "http://127.0.0.1:8"; formatoPedido(m, false) != "docx" {
		t.Error("con expertos se crea el Word")
	}
	if *trabajador = sinExpertos; formatoPedido(m, false) != "" {
		t.Error("sin expertos nadie puede crear el archivo")
	}
}
