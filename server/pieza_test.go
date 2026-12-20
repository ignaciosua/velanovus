package main

import (
	"encoding/json"
	"errors"
	"image"
	"image/png"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"
)

func TestNotaPieza(t *testing.T) {
	menu := []string{"Hazme un menú para mi taquería con precios", "Diseña el menú de una cafetería: bebidas calientes, frías y postres",
		"Make a menu for an Italian restaurant with prices", "menu de mi restaurante de mariscos", "Haz la carta de vinos de mi bar", "Menú para mi marisquería en Veracruz"}
	esp := []string{"Haz un anuncio espectacular para una pizzería con promoción 2x1 los martes", "Crea un espectacular para una tienda de llantas en carretera",
		"Design a billboard ad for a gym opening", "diseña una valla publicitaria para mi inmobiliaria"}
	nada := []string{"haz una página web de restaurante con menú desplegable", "menú semanal de comidas para bajar de peso", "una foto espectacular de un atardecer",
		"crea un juego con menú principal", "qué hay en el menú de McDonald's", "hazme un menú de opciones en python", "el partido fue espectacular",
		"¿cómo cambio el menú de inicio de Windows?", "un bot de Telegram con menú"}
	for _, m := range menu {
		if notaPieza(m) != notaMenu {
			t.Errorf("menu no detectado: %q", m)
		}
	}
	for _, m := range esp {
		if notaPieza(m) != notaEspectacular {
			t.Errorf("espectacular no detectado: %q", m)
		}
	}
	for _, m := range nada {
		if n := notaPieza(m); n != "" && n != notaSitio {
			t.Errorf("no es menu ni espectacular: %q", m)
		}
	}
	if notaDeSprites(&conversacion{}, "Hazme un menú para mi taquería con precios") != "" {
		t.Error("un menu no lleva sprites")
	}
	if !pideHTML("Crea un espectacular para una tienda de llantas en carretera") {
		t.Error("el espectacular debe ser pagina (sin FLUX con letras)")
	}
}

func TestFotosDe(t *testing.T) {
	h := `<div class="espectacular" data-foto="new tires stacked"><h1>x</h1></div><img class="foto" data-foto='tacos al pastor'><img data-foto="tacos al pastor">`
	fs := fotosDe(h)
	if len(fs) != 2 || fs[0] != (fotoPedida{"new tires stacked", "3:1"}) || fs[1] != (fotoPedida{"tacos al pastor", "16:9"}) {
		t.Fatalf("fotosDe: %+v", fs)
	}
	muchas := strings.Repeat(`<img data-foto="a">`, 3)
	for i := 0; i < 20; i++ {
		muchas += `<img data-foto="plato ` + string(rune('a'+i)) + `">`
	}
	if len(fotosDe(muchas)) != maxFotos {
		t.Error("tope de fotos por pagina")
	}
	viejo := *dirAPI
	defer func() { *dirAPI = viejo }()
	*dirAPI = t.TempDir()
	p := fotoPedida{"tacos al pastor", "16:9"}
	if d, err := fotosPagina("", []fotoPedida{p}, false); err != nil || len(d) != 0 { // sin cache y sin generar: nada, sin error (pagina compartida)
		t.Fatalf("sin cache: %v %v", d, err)
	}
	os.MkdirAll(filepath.Dir(rutaFoto(p)), 0o755)
	os.WriteFile(rutaFoto(p), []byte("jpg"), 0o644)
	if d, _ := fotosPagina("", []fotoPedida{p}, false); d[p.D] != "data:image/jpeg;base64,anBn" {
		t.Fatalf("de la cache: %v", d)
	}
	if rutaFoto(p) == rutaFoto(fotoPedida{p.D, "3:1"}) {
		t.Error("el formato es parte de la llave")
	}
	if !strings.Contains(paginaSim(`<div class="espectacular" data-foto="tacos al pastor"></div>`, "html"), "window.__FOTOS") {
		t.Error("la pagina compartida trae las fotos")
	}
}

func TestDisenoValida(t *testing.T) { // sin cartel/espectacular o con otro formato: 400 sin llamar al trabajador
	for _, b := range []string{`{"html":"<p>hola</p>","formato":"png"}`, `{"html":"<div class=\"cartel\"></div>","formato":"docx"}`, `nada`} {
		w := httptest.NewRecorder()
		disenoHTTP(w, httptest.NewRequest("POST", "/v1/diseno", strings.NewReader(b)))
		if w.Code != 400 {
			t.Errorf("%s -> %d", b, w.Code)
		}
	}
}

func TestPiezaNueva(t *testing.T) {
	for m, nueva := range map[string]bool{"Hazme un menú para mi cafetería con precios": true, "Crea un espectacular para una tienda de llantas": true,
		"Make a billboard for my bakery": true, "ahora un menú para una pizzería": true,
		"cambia el precio del taco en el menú": false, "hazme el menú más bonito": false, "agrega postres al menú": false, "hazme un juego de naves": true} {
		if piezaNueva(m) != nueva {
			t.Errorf("%q: %v", m, !nueva)
		}
	}
}

func TestNotaHoja(t *testing.T) {
	si := []string{"Hazme una hoja de trabajo de fracciones para 4o de primaria", "Crea un examen de biología sobre la célula para secundaria",
		"Mi hijo va en 3ro, hazme un examen de multiplicaciones", "Prepárame un cuestionario de historia de México con 10 preguntas",
		"Make a worksheet on the water cycle for 2nd grade", "Create a quiz about the solar system for middle school", "ejercicios de sumas para imprimir para kinder",
		"Dame una ficha de repaso de verbos en inglés", "Hazme un examen de 2 páginas de geometría", "Make a vocabulary worksheet with 10 words"}
	no := []string{"¿Cómo estudio para el examen de física?", "¿Qué entra en el examen de admisión de la UNAM?", "Hazme un quiz interactivo de capitales",
		"Crea un juego de preguntas de ciencias", "haz las pruebas unitarias de esta función", "Hazme un examen en Word de química", "hazme un test de personalidad",
		"Hazme un menú para mi taquería con precios", "mañana tengo examen, explícame las derivadas", "Make a quiz app in javascript", "hazme una imagen de un gato para imprimir"}
	for _, m := range si {
		if notaPieza(m) != notaHoja {
			t.Errorf("hoja no detectada: %q", m)
		}
	}
	for _, m := range no {
		if notaPieza(m) == notaHoja {
			t.Errorf("no es hoja: %q", m)
		}
	}
	if !pideHTML("Hazme una hoja de trabajo de fracciones") || notaDeSprites(&conversacion{}, "Hazme una hoja de trabajo de fracciones") != "" {
		t.Error("la hoja es pagina, sin sprites")
	}
	if !reCartelSim.MatchString(`<div class="hoja-trabajo">`) || reCartelSim.MatchString(`<div class="hoja">`) {
		t.Error("la hoja se imprime con /v1/diseno (y una clase hoja de un juego no)")
	}
}

func TestRevisaClave(t *testing.T) { // la clave se cambia solo si la revision trae el mismo numero de respuestas; lo demas queda igual
	resp := "Listo:\n```html\n<div class=\"hoja-trabajo\"><h1>T</h1><section><ol class=\"preguntas\"><li>2+2</li><li>3x3</li></ol></section>" +
		"<section class=\"clave\"><h2>Clave</h2><ol><li>5</li><li>9</li></ol></section></div>\n```\nSuerte."
	var vio string
	bien := func(m []*mensaje, _ int) (string, error) {
		vio = m[0].Content
		return "Revisé:\n<ol><li>4</li><li>9</li></ol>", nil
	}
	r := revisaClave("hoja de sumas", resp, bien)
	if !strings.Contains(r, "<ol><li>4</li><li>9</li></ol></section></div>") || !strings.HasPrefix(r, "Listo:\n```html\n<div class=\"hoja-trabajo\"><h1>T</h1>") || !strings.HasSuffix(r, "```\nSuerte.") {
		t.Fatalf("revisada: %s", r)
	}
	if !strings.Contains(vio, "2+2") || strings.Contains(vio, "class=\"clave\"") || !strings.Contains(vio, "exactamente 2 <li>") {
		t.Errorf("la revision ve las preguntas, no la seccion de la clave, y sabe cuantas son: %s", vio)
	}
	for _, mala := range []string{"<ol><li>4</li></ol>", "no sé", "<ol><li>4</li><li><script>x</script></li></ol>"} {
		if revisaClave("x", resp, func([]*mensaje, int) (string, error) { return mala, nil }) != resp {
			t.Errorf("revision rara cambia la clave: %q", mala)
		}
	}
	if revisaClave("x", resp, func([]*mensaje, int) (string, error) { return "", errors.New("caido") }) != resp {
		t.Error("con error queda la original")
	}
	sin := "```html\n<div class=\"hoja-trabajo\"><ol class=\"preguntas\"><li>a</li></ol></div>\n```"
	if revisaClave("x", sin, func([]*mensaje, int) (string, error) { t.Error("sin clave no llama"); return "", nil }) != sin {
		t.Error("sin clave no cambia")
	}
}

func TestPiezaNuevaCodigo(t *testing.T) {
	for m, ok := range map[string]bool{
		"haz una grafica de barras con ventas 3, 7 y 5 de enero, febrero y marzo": true,
		"make a bar chart of sales":        true,
		"crea otro juego de naves":         true,
		"haz que el pendulo sea mas largo": false,
		"hazme un boton para reiniciar":    false,
		"haz una grafica mas grande":       false,
		"cambia la grafica a pastel":       false,
	} {
		if piezaNueva(m) != ok {
			t.Error(m)
		}
	}
}

func TestEsSitio(t *testing.T) {
	si := []string{"Crea un sitio web para un restaurante de mariscos", "haz el sitio de una pizzería con promociones", "crea un portafolio para una fotógrafa",
		"Make a website for a bakery", "Create a landing page for a yoga studio", "haz una página web de restaurante con menú desplegable", "construye una tienda en línea de tenis",
		"haz la página de un despacho de abogados con servicios y contacto", "crea una página para un restaurante de sushi", "crea una página de inicio para un gimnasio", "Make a portfolio site for a graphic designer"}
	no := []string{"haz un juego de naves en una página web", "crea una simulación del sistema solar en mi sitio web", "¿cuál es el mejor sitio web para comprar boletos?",
		"busca el sitio web del SAT", "haz una gráfica de ventas para mi página web", "Hazme un menú para mi taquería con precios", "haz un resumen de este blog", "haz una página para practicar sumas con un juego", "crea la página de un juego de memoria"}
	for _, m := range si {
		if notaPieza(m) != notaSitio || !pideHTML(m) || notaDeSprites(&conversacion{}, m) != "" {
			t.Errorf("sitio sin su nota, sin pagina o con sprites: %q", m)
		}
	}
	for _, m := range no {
		if notaPieza(m) == notaSitio {
			t.Errorf("no es sitio: %q", m)
		}
	}
	if !strings.Contains(notaSitio, "basecoat.css") || !strings.Contains(notaSitio, "data-foto") || !strings.Contains(notaSitio, "data-icono") || !strings.Contains(notaSitio, "NUNCA escribas «Velanovus»") {
		t.Error("la nota pide Basecoat, fotos, iconos y un nombre que no sea Velanovus")
	}
	for _, f := range regexp.MustCompile(`'([A-Z][A-Za-z ]+)'`).FindAllStringSubmatch(notaSitio, -1) { // cada tipografia ofrecida viene en ui/fuentes.json
		if fuentesDe("font-family:'"+f[1]+"'") == "" {
			t.Errorf("tipografia sin archivo: %s", f[1])
		}
	}
	if fuentesDe("<p>hola</p>") != "" || !strings.Contains(fuentesDe(`font-family:"playfair display"`), "data:font/woff2") {
		t.Error("solo las tipografias que la pagina nombra")
	}
	if !strings.Contains(paginaSim(`<link rel="stylesheet" href="basecoat.css"><div class="card"><i data-icono="phone"></i></div>`, "html"), "window.__ICONOS") ||
		strings.Contains(paginaSim(`<link rel="stylesheet" href="basecoat.css"><p>x</p>`, "html"), `href="basecoat.css"`) {
		t.Error("la pagina compartida trae Basecoat, sitio.js y los iconos en linea, sin la etiqueta que pediria la red")
	}
}

func TestFotosDeUnaEnUnaSiElLoteFalla(t *testing.T) {
	viejoD, viejoT := *dirAPI, *trabajador
	defer func() { *dirAPI, *trabajador = viejoD, viejoT }()
	*dirAPI = t.TempDir()
	os.MkdirAll(filepath.Join(*dirAPI, "c", "imagenes"), 0o755)
	png := filepath.Join(*dirAPI, "c", "imagenes", "x.png")
	f, _ := os.Create(png)
	pngEncode(f)
	f.Close()
	lotes := []int{}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var q struct {
			Params struct{ Descripciones []string }
		}
		json.NewDecoder(r.Body).Decode(&q)
		n := len(q.Params.Descripciones)
		lotes = append(lotes, n)
		if n > 1 {
			w.Write([]byte(`{"error":"OutOfMemoryError"}`))
			return
		}
		w.Write([]byte(`{"respuesta":[{"nombre":"imagenes/x.png"}]}`))
	}))
	defer srv.Close()
	*trabajador = srv.URL
	ps := []fotoPedida{{"beach " + nuevoID(), "16:9"}, {"ramen " + nuevoID(), "16:9"}, {"cabin " + nuevoID(), "16:9"}}
	out, _ := fotosPagina("c", ps, true)
	if len(out) != 3 || len(lotes) != 4 || lotes[0] != 3 {
		t.Fatalf("fotos %d, lotes %v", len(out), lotes)
	}
}

func pngEncode(f *os.File) { png.Encode(f, image.NewRGBA(image.Rect(0, 0, 4, 4))) }

func TestSinVelanovus(t *testing.T) {
	resp := "```html\n<title>Velanovus | Tenis</title><h1>Eleva tu juego con VELANOVUS</h1>\n```"
	nombre := func(string) func([]*mensaje, int) (string, error) {
		return func(m []*mensaje, _ int) (string, error) { return "«Paso Firme»\nexplicacion", nil }
	}
	if r := sinVelanovus("crea una tienda de tenis", resp, nombre("")); strings.Contains(strings.ToLower(r), "velanovus") || strings.Count(r, "Paso Firme") != 2 {
		t.Fatal(r)
	}
	if sinVelanovus("haz el sitio de Velanovus", resp, nombre("")) != resp {
		t.Error("si el usuario lo pidio, se queda")
	}
	for _, malo := range []string{"", "Velanovus Sport", "<script>x</script>", strings.Repeat("a", 60)} {
		if sinVelanovus("x", resp, func([]*mensaje, int) (string, error) { return malo, nil }) != resp {
			t.Errorf("nombre raro cambia la pagina: %q", malo)
		}
	}
	if sinVelanovus("x", "<h1>Paso Firme</h1>", func([]*mensaje, int) (string, error) { t.Error("sin Velanovus no llama"); return "", nil }) != "<h1>Paso Firme</h1>" {
		t.Error("sin Velanovus no cambia")
	}
}
