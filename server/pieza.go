package main

import (
	"bytes"
	"crypto/sha1"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"image"
	"image/jpeg"
	_ "image/png"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strings"
)

var (
	reMenu         = regexp.MustCompile(`(?i)\bmen(u\b|us\b|ú|ús)|\bcarta de (vinos|comida|bebidas|postres|platillos)\b`)
	reNoMenu       = regexp.MustCompile(`(?i)men[uú] (desplegable|hamburguesa|de navegaci|lateral|contextual|principal|de opciones|del juego)|dropdown|navbar|sidebar|hamburger menu|p[aá]gina web|sitio web|website|landing|web ?page|\bapp\b|aplicaci[oó]n|semanal|dieta|\bdiet|meal plan|plan de alimentaci|nutri|bajar de peso|keto|calor[ií]as|recetas? de|configuraci|men[uú] (de )?inicio|windows|celular|tel[eé]fono|excel|\bword\b|herramientas|python|consola|terminal|programa|c[oó]digo|\bbot\b|^\s*[¿]?\s*(qu[eé]|cu[aá]l|cu[aá]nto|d[oó]nde|what|which|how much|where)\s`)
	reHoja         = regexp.MustCompile(`(?i)\b((hojas?|fichas?) de (trabajo|ejercicios|actividades|repaso|tarea)|worksheets?|(ejercicios|problemas|preguntas|actividades|ex[aá]men\w*|quiz|operaciones|sumas|restas|multiplicaciones|divisiones|lecturas?|dictados?)[^.?!\n]{0,40}\bpara imprimir|(ejercicios|actividades|preguntas) imprimibles?|printable (worksheets?|exercises|quiz|test|exam|activities))\b`)
	reExamen       = regexp.MustCompile(`(?i)\b(ex[aá]men(es)?|exams?|quiz(zes)?|cuestionarios?|evaluaci[oó]n|pop quiz|test de [a-zñáéíóú]+|prueba (de|sobre) [a-zñáéíóú]+)\b`)
	reNoHoja       = regexp.MustCompile(`(?i)interactiv|en l[ií]nea|online|p[aá]gina web|sitio web|website|web ?page|\bapp\b|aplicaci[oó]n|juego|\bgame|c[oó]digo|\bcode\b|python|javascript|unit test|unitari|pytest|\bjest\b|personalidad|personality|\bmenu|\bmen[uú]\b|espectacular|billboard|\bword\b|docx|excel|powerpoint|google forms|moodle|kahoot|^\s*[¿]?\s*(c[oó]mo|qu[eé]|cu[aá]ndo|d[oó]nde|por qu[eé]|how|what|when|where|why)\s`)
	reCreaHoja     = regexp.MustCompile(`(?i)\b(haz|hazme|hacer|crea|cr[eé]ame|dise[ñn]a\w*|genera\w*|prepara\w*|prep[aá]rame|elabora\w*|dame|escribe\w*|redacta\w*|arma\w*|make|create|design|generate|prepare|write|give me|necesito|quiero|need|want)\b`)
	reSitio        = regexp.MustCompile(`(?i)\b(sitios? ?web|p[aá]ginas? (web|de internet)|website|landing( page)?|web ?page|(un|el|mi|una|a|an|my) (sitio|portafolio|portfolio|blog|tienda (en l[ií]nea|online)|online store)|p[aá]gina (de inicio )?(de|para) (un|una|el|la|mi|mis|nuestr[oa]s?)|site)\b`)
	reNoSitio      = regexp.MustCompile(`(?i)j(ue|eu|ie)g(o|uito|ito)s?\b|\b(mini|video)?games?\b|simula|animaci|animat|gr[aá]fic[ao]s?\b|\bcharts?\b|\bgraphs?\b|\b3d\b|three|canvas|calculadora|calculator|reloj|clock`)
	reEspectacular = regexp.MustCompile(`(?i)\b(billboards?|espectaculares|(un|el|anuncio|panel|letrero|cartel|publicidad)( publicitario)? espectacular|valla publicitaria|anuncio de carretera|panor[aá]mico publicitario)\b`)
)

const notaMenu = "\n\n[Haz el MENÚ como una página HTML con este HTML sencillo, SIN <style> ni JavaScript (el diseño, la tipografía y las fotos ya están en la página):\n" +
	"<div class=\"cartel\">\n  <h1>Nombre del lugar con <mark>palabra clave</mark></h1>\n  <p class=\"sub\">Frase corta del lugar</p>\n" +
	"  <img class=\"foto\" data-foto=\"<foto apetitosa de la comida o del lugar, descrita EN INGLÉS>\">\n" +
	"  <section class=\"tarjeta\" data-icono=\"<objeto en inglés>\"><h2>Sección</h2>\n    <img class=\"foto\" data-foto=\"<un platillo de esta sección, EN INGLÉS>\">\n" +
	"    <ul class=\"precios\"><li><span>Platillo</span><b>precio</b><small>descripción corta</small></li>…</ul></section>\n  …\n" +
	"  <section class=\"tarjeta resumen\"><h2>Horario y pedidos</h2><p>…</p></section>\n</div>\n" +
	"De 3 a 6 secciones con 3 a 8 platillos cada una; 1 o 2 secciones con foto (máximo 4 fotos en total). Precios realistas en la moneda del lugar (pesos mexicanos si el usuario escribe en español y no dice otra cosa; dólares si escribe en inglés). " +
	"TODO el texto visible (títulos, platillos, descripciones, horario) en el idioma del usuario; solo data-foto y data-icono en inglés. Si el usuario dio platillos, precios o nombre, usa los suyos; si no dio nombre, inventa uno del giro (nunca Velanovus). " +
	"Las fotos: comida o lugar, sin letreros ni texto. Responde con el HTML en un bloque ```html y una frase corta.]"

const notaSitio = "\n\n[Haz el SITIO WEB como UNA página HTML completa con Tailwind (<script src=\"https://unpkg.com/@tailwindcss/browser@4\"></script>) y Basecoat, " +
	"los componentes de shadcn en HTML (<link rel=\"stylesheet\" href=\"basecoat.css\"> y <script src=\"basecoat.js\" defer></script>; ya están en la página, sin red). " +
	"Usa sus componentes: botones <a class=\"btn\" data-variant=\"primary|secondary|outline|ghost\" data-size=\"lg\">; tarjetas <div class=\"card\"><header><h3>Título</h3><p>subtítulo</p></header><section>…</section><footer>…</footer></div>; " +
	"<span class=\"badge\">; formularios con <label class=\"label\"> y <input class=\"input\"> / <textarea class=\"textarea\">; <table class=\"table\">; preguntas frecuentes con <details><summary>. " +
	"Color de la marca según el giro: <style>:root{--primary:#hex;--primary-foreground:#fff}</style> y úsalo también en la portada.\n" +
	"TIPOGRAFÍA (ya incluidas, sin red; ninguna otra): una para títulos y otra para el texto según el giro, en el <style> con font-family: " +
	"'Playfair Display' o 'DM Serif Display' (restaurantes, hoteles, bodas, elegante), 'Merriweather' o 'Lora' (despachos, escuelas, editorial), " +
	"'Montserrat' o 'Poppins' (negocios, gimnasios, tiendas, eventos), 'Space Grotesk' (tecnología, apps, agencias) e 'Inter' (texto general).\n" +
	"FOTOS: <img data-foto=\"<foto descrita EN INGLÉS, sin texto ni letreros>\" alt=\"…\" class=\"w-full h-64 object-cover rounded-xl\">: una en la portada y 2 o 3 más (máximo 4); se generan solas, NO pongas src ni URLs de imágenes. " +
	"ICONOS: <i data-icono=\"<nombre de Lucide en inglés: phone, map-pin, clock, star, scissors…>\"></i> en servicios, características y contacto; sin emojis, sin SVG a mano y sin sprite().\n" +
	"Secciones: barra de navegación, portada con foto, frase y botón de acción, servicios o productos en tarjetas (con precios si aplica), nosotros, testimonios, contacto (dirección, teléfono, horario y formulario) y pie. " +
	"Que se vea bien en celular (una columna, nada más ancho que la pantalla). TODO el texto visible en el idioma del usuario; solo data-foto y data-icono en inglés. Si el usuario no dio nombre, inventa uno del giro. " +
	"Velanovus eres tú, el asistente: NUNCA escribas «Velanovus» en la página (ni como nombre del negocio, ni en el texto, ni en el pie). " +
	"Responde con el HTML en un bloque ```html y una frase corta.]"

const notaEspectacular = "\n\n[Haz el ESPECTACULAR (anuncio de carretera, horizontal 3:1) como una página HTML con este HTML sencillo, SIN <style> ni JavaScript (el diseño, la tipografía y la foto ya están en la página):\n" +
	"<div class=\"espectacular\" data-foto=\"<foto de fondo EN INGLÉS: el producto o servicio que se anuncia en primer plano a la derecha (para llantas: llantas nuevas; para un gimnasio: alguien entrenando), con espacio libre a la izquierda, sin texto>\">\n" +
	"  <h1>Frase de 2 a 5 palabras con <mark>la palabra clave</mark></h1>\n  <p>Una línea de apoyo</p>\n  <span class=\"oferta\"><la oferta o promoción que dio el usuario></span>\n" +
	"  <div class=\"marca\">Nombre del negocio<small>teléfono, ubicación o sitio</small></div>\n</div>\n" +
	"Un espectacular se lee en 3 segundos: muy poco texto. Si el usuario no dio una oferta o promoción, no pongas la línea de oferta (no la inventes). Si no dio el nombre del negocio, inventa uno del giro (nunca Velanovus). Todo el texto en el idioma del usuario. " +
	"Responde con el HTML en un bloque ```html y una frase corta.]"

const notaHoja = "\n\n[Haz la HOJA DE TRABAJO o EXAMEN para imprimir como una página HTML con este HTML sencillo, SIN <style> ni JavaScript (el diseño en blanco y negro para imprimir ya está en la página):\n" +
	"<div class=\"hoja-trabajo\">\n  <h1>Título del tema</h1>\n  <p class=\"sub\">Materia · grado</p>\n  <div class=\"alumno\"><span>Nombre:</span><span>Grupo:</span><span>Fecha:</span></div>\n" +
	"  <p class=\"instrucciones\">Instrucciones generales cortas</p>\n  <section><h2>I. Nombre de la sección</h2>\n    <ol class=\"preguntas\">\n" +
	"      <li>Pregunta de opción múltiple<ol class=\"opciones\"><li>…</li><li>…</li><li>…</li><li>…</li></ol></li>\n" +
	"      <li>Frase para completar con un <span class=\"linea\"></span> hueco</li>\n      <li>Pregunta abierta<div class=\"renglones\" data-n=\"3\"></div></li>\n" +
	"      <li>Problema con operaciones<div class=\"caja\"></div></li>\n    </ol></section>\n  …\n" +
	"  <section class=\"clave\"><h2>Clave de respuestas</h2><ol><li>b) …</li><li>100</li>…</ol></section>\n</div>\n" +
	"Las etiquetas de arriba son solo el formato: el contenido es del tema que pidió el usuario. De 2 a 4 secciones con distintos tipos de pregunta, 8 a 20 preguntas en total (o las que pida el usuario), numeradas seguidas (la clave usa los mismos números). " +
	"Adecuado al grado que dice el usuario (si no lo dice, primaria media); para kinder y 1.º de primaria: pocas palabras, letra grande, preguntas de encerrar, unir o contar. " +
	"Las respuestas DEBEN ser correctas: revisa cada cuenta antes de escribirla en la clave. La clave SIEMPRE al final y nunca dentro de las preguntas. " +
	"Matemáticas: potencias sencillas con <sup> y fracciones sencillas con <span class=\"frac\"><i>3</i><i>4</i></span>; sumatorias, raíces, integrales, límites, sistemas de ecuaciones o fórmulas con varias partes en LaTeX entre \\( y \\) (por ejemplo \\( \\sum_{i=1}^{5} i^2 \\) o \\( \\sqrt{49} \\)), nunca con $. " +
	"Todo el texto en el idioma del usuario. Responde con el HTML en un bloque ```html y una frase corta.]"

var (
	reCreaPieza  = regexp.MustCompile(`(?i)^\s*(por favor\s+)?(haz|hazme|haga|crea|cr[eé]ame|dise[ñn]a|dise[ñn]ame|genera|quiero|necesito|ahora|otro|otra|make|create|design|generate|i need|i want|now|another)\s`)
	reEditaPieza = regexp.MustCompile(`(?i)\b(m[aá]s|more|este|ese|esta|esa|mismo|misma|this|that|same|it|lo|la|cambia\w*|agrega\w*|quita\w*|pon\w*|edita\w*|corrige|modifica\w*|change|add|remove|edit|fix)\b`)
)

// piezaNueva: el mensaje pide un menu o espectacular NUEVO (despues de otra pagina de la conversacion no es una edicion de ella)
func piezaNueva(m string) bool {
	return (notaPieza(m) != "" || reCosaNueva.MatchString(m)) && reCreaPieza.MatchString(m) && !reEditaPieza.MatchString(m)
}

var reCosaNueva = regexp.MustCompile(`(?i)^\s*(por favor\s+)?\S+\s+(una?|otr[oa]|a|an|another)\s+(\S+\s+)?(gr[aá]fic[ao]|chart|graph|plot|juego|game|simulaci[oó]n|simulation|p[aá]gina|page|website|sitio|calculadora|calculator|animaci[oó]n|animation|quiz|presentaci[oó]n|presentation|reloj|clock|mapa|map)\b`)

// notaPieza: la nota del menu o del espectacular que pide el mensaje, o ""
func notaPieza(m string) string {
	switch {
	case *sitiosBC && esSitio(m):
		return notaSitio
	case reEspectacular.MatchString(m):
		return notaEspectacular
	case esHoja(m):
		return notaHoja
	case reMenu.MatchString(m) && !reNoMenu.MatchString(m):
		return notaMenu
	}
	return ""
}

func esSitio(m string) bool {
	return reSitio.MatchString(m) && !reNoSitio.MatchString(m) && (reOrden.MatchString(m) || reCreaHoja.MatchString(m))
}

// esHoja: hoja de trabajo o examen para imprimir (crear un examen cuenta; preguntar por uno no)
func esHoja(m string) bool {
	return !reNoHoja.MatchString(m) && (reHoja.MatchString(m) || reExamen.MatchString(m) && reCreaHoja.MatchString(m))
}

// fotos: data-foto="..." del HTML; las de .espectacular van en 3:1 y las demas en 16:9 (img.foto las recorta con object-fit)
type fotoPedida struct{ D, F string }

var (
	reDataFoto = regexp.MustCompile(`<[a-zA-Z][^>]*?\bdata-foto=("([^"]{1,300})"|'([^']{1,300})')[^>]*>`)
	reClaseEsp = regexp.MustCompile(`\bclass=["'][^"']*\bespectacular\b`)
)

const maxFotos = 8

func fotosDe(code string) []fotoPedida {
	out, vistos := []fotoPedida{}, map[string]bool{}
	for _, m := range reDataFoto.FindAllStringSubmatch(code, -1) {
		d, f := strings.TrimSpace(m[2]+m[3]), "16:9"
		if reClaseEsp.MatchString(m[0]) {
			f = "3:1"
		}
		if d != "" && !vistos[f+d] && len(out) < maxFotos {
			out, vistos[f+d] = append(out, fotoPedida{d, f}), true
		}
	}
	return out
}

func rutaFoto(p fotoPedida) string {
	h := sha1.Sum([]byte(p.F + "|" + p.D))
	return filepath.Join(*dirAPI, "_fotos", hex.EncodeToString(h[:10])+".jpg")
}

func fotosPagina(cli string, ps []fotoPedida, genera bool) (map[string]string, error) {
	out, falta := map[string]string{}, map[string][]fotoPedida{}
	for _, p := range ps {
		if b, err := os.ReadFile(rutaFoto(p)); err == nil {
			out[p.D] = "data:image/jpeg;base64," + base64.StdEncoding.EncodeToString(b)
		} else {
			falta[p.F] = append(falta[p.F], p)
		}
	}
	if !genera || len(falta) == 0 {
		return out, nil
	}
	var errG error
	for _, semilla := range []int{3, 11} { // otra semilla para las que no salieron (el filtro de imagenes explicitas rechazo un sillon de dentista)
		errG = generaFotos(cli, falta, semilla, out)
		quedan := map[string][]fotoPedida{}
		for f, fs := range falta {
			for _, p := range fs {
				if out[p.D] == "" {
					quedan[f] = append(quedan[f], p)
				}
			}
		}
		if falta = quedan; len(falta) == 0 {
			break
		}
	}
	if len(out) == 0 && errG == nil && len(ps) > 0 {
		errG = errors.New("no se pudieron generar las fotos")
	}
	return out, errG
}

func generaFotos(cli string, falta map[string][]fotoPedida, semilla int, out map[string]string) error {
	errG := generaLote(cli, falta, semilla, out)
	for f, fs := range falta {
		for _, p := range fs {
			if _, ok := out[p.D]; !ok && len(fs) > 1 {
				errG = generaLote(cli, map[string][]fotoPedida{f: {p}}, semilla, out)
			}
		}
	}
	return errG
}

func generaLote(cli string, falta map[string][]fotoPedida, semilla int, out map[string]string) error {
	var errG error
	for f, fs := range falta {
		ds := make([]string, len(fs))
		for i, p := range fs {
			ds[i] = "Professional advertising photo: " + p.D + ". No text, no letters, no words, no logos, no signs."
		}
		b, _ := json.Marshal(map[string]any{"id": "foto_" + nuevoID(), "cliente": cli, "experto": "genera_imagen", "params": map[string]any{"descripciones": ds, "formato": f, "idioma": "en", "semilla": semilla}})
		resp, err := cliHTTP.Post(*trabajador+"/tarea", "application/json", bytes.NewReader(b))
		if err != nil {
			errG = errors.New("el trabajador no responde")
			continue
		}
		var o struct {
			Respuesta []struct{ Nombre string }
		}
		json.NewDecoder(resp.Body).Decode(&o)
		resp.Body.Close()
		for i, r := range o.Respuesta {
			if i >= len(fs) || !strings.HasSuffix(r.Nombre, ".png") || strings.Contains(r.Nombre, "..") {
				continue
			}
			if j, err := aJPEG(filepath.Join(*dirAPI, cli, r.Nombre), rutaFoto(fs[i])); err == nil {
				out[fs[i].D] = "data:image/jpeg;base64," + base64.StdEncoding.EncodeToString(j)
			}
		}
	}
	return errG
}

func aJPEG(png, destino string) ([]byte, error) {
	f, err := os.Open(png)
	if err != nil {
		return nil, err
	}
	defer f.Close()
	im, _, err := image.Decode(f)
	if err != nil {
		return nil, err
	}
	var b bytes.Buffer
	if err := jpeg.Encode(&b, im, &jpeg.Options{Quality: 82}); err != nil {
		return nil, err
	}
	os.MkdirAll(filepath.Dir(destino), 0o755)
	return b.Bytes(), os.WriteFile(destino, b.Bytes(), 0o644)
}

func fotosHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct{ HTML string }
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 400_000)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "JSON invalido"})
		return
	}
	out, err := fotosPagina(cliente(r), fotosDe(q.HTML), true)
	if err != nil && len(out) == 0 {
		jsonResp(w, 503, map[string]string{"error": err.Error()})
		return
	}
	jsonResp(w, 200, out)
}

func disenoHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct{ HTML, Formato string }
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 400_000)).Decode(&q) != nil || !reCartelSim.MatchString(q.HTML) || (q.Formato != "png" && q.Formato != "pdf") {
		jsonResp(w, 400, map[string]string{"error": "falta el diseño (cartel, menú o espectacular) o el formato (png, pdf)"})
		return
	}
	x, err := docTrabajador(cliente(r), map[string]any{"contenido": paginaSim(q.HTML, "html"), "formato": q.Formato, "diseno_html": true})
	if err != nil {
		jsonResp(w, 503, map[string]string{"error": err.Error()})
		return
	}
	jsonResp(w, 200, map[string]any{"archivo": x["archivo"], "nombre": x["nombre"], "tipo": "archivo"})
}

var (
	sitiosBC     = flag.Bool("sitios", true, "sitios web con Basecoat + fotos de FLUX + iconos Lucide (notaSitio); false = como antes, para medir")
	revisaClaves = flag.Bool("revisa_clave", true, "segunda vuelta de Bonsai (pensando) sobre la clave de las hojas de trabajo (pieza.go); false = sin revision, para medir")
	reHojaResp   = regexp.MustCompile(`(?s)` + "```html\\s*\\n(.*?class=[\"'][^\"']*\\bhoja-trabajo\\b.*?)```")
	reClave      = regexp.MustCompile(`(?s)(<section[^>]*class=["'][^"']*\bclave\b[^>]*>.*?<ol[^>]*>)(.*?)(</ol>)`)
	reLiClave    = regexp.MustCompile(`(?s)<li[^>]*>.*?</li>`)
	reOlRevisada = regexp.MustCompile(`(?s)<ol[^>]*>(.*?)</ol>`)
)

func revisaClave(pedido, resp string, llama func([]*mensaje, int) (string, error)) string {
	h := reHojaResp.FindStringSubmatchIndex(resp)
	if h == nil {
		return resp
	}
	hoja := resp[h[2]:h[3]]
	k := reClave.FindStringSubmatchIndex(hoja)
	if k == nil {
		return resp
	}
	clave := hoja[k[4]:k[5]]
	n := len(reLiClave.FindAllString(clave, -1))
	if n == 0 {
		return resp
	}
	q := fmt.Sprintf("Eres un maestro que revisa la clave de respuestas de una hoja de trabajo antes de imprimirla. Pedido original: %s\n\n"+
		"Preguntas (HTML; se numeran seguidas de 1 a %d en el orden en que aparecen, aunque cada sección empiece su lista):\n%s\n\n"+
		"Clave actual (PUEDE TENER ERRORES):\n<ol>%s</ol>\n\n"+
		"Resuelve TÚ cada pregunta, una por una, haciendo las cuentas con cuidado y comprobando el resultado (sustituye las soluciones en la ecuación, revisa unidades). "+
		"Si una pregunta está mal planteada (falta un dibujo o un dato, o ninguna opción es correcta), pon la mejor respuesta y al final «(revisar la pregunta)». "+
		"Responde SOLO con la clave corregida: una lista <ol> con exactamente %d <li>, en el mismo orden, idioma y formato que la clave actual (con la letra de la opción en las de opción múltiple).",
		pedido, n, hoja[:k[0]], clave, n)
	r, err := llama([]*mensaje{{Role: "user", Content: q}}, 3000) // completaPiensa suma 4096 de pensamiento
	if err != nil {
		log.Printf("revisaClave: %v", err)
		return resp
	}
	o := reOlRevisada.FindAllStringSubmatch(r, -1)
	if len(o) == 0 || len(reLiClave.FindAllString(o[len(o)-1][1], -1)) != n || strings.Contains(o[len(o)-1][1], "<script") {
		log.Printf("revisaClave: revision descartada : %s", deTexto(r))
		return resp // ponytail: sin segundo intento; queda la clave original
	}
	nueva := hoja[:k[4]] + o[len(o)-1][1] + hoja[k[5]:]
	return resp[:h[2]] + nueva + resp[h[3]:]
}

var reNombreNegocio = regexp.MustCompile(`^[\p{L}0-9][\p{L}0-9 &'.-]{1,38}$`)

func sinVelanovus(pedido, resp string, llama func([]*mensaje, int) (string, error)) string {
	if !strings.Contains(strings.ToLower(resp), "velanovus") || strings.Contains(strings.ToLower(pedido), "velanovus") {
		return resp
	}
	r, err := llama([]*mensaje{{Role: "user", Content: "Inventa el nombre comercial (2 o 3 palabras, sin comillas ni explicación, en el idioma del pedido) para este negocio: " + pedido}}, 16)
	n := strings.Trim(strings.TrimSpace(strings.SplitN(r, "\n", 2)[0]), "\"'«».*")
	if err != nil || !reNombreNegocio.MatchString(n) || strings.Contains(strings.ToLower(n), "velanovus") {
		return resp
	}
	return regexp.MustCompile(`(?i)velanovus`).ReplaceAllLiteralString(resp, n)
}
