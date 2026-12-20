package main

import (
	"bytes"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"log"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
)

var (
	reCreaDoc   = regexp.MustCompile(`(?i)\b(haz|hazme|has|crea|cr[eé]ame|genera|gen[eé]rame|prepara|prep[aá]rame|arma|[aá]rmame|escribe|escr[ií]beme|redacta|elabora|elab[oó]rame|dame|quiero|necesito|make|create|write|generate|prepare|draft|give me|i need)\b`)
	reFormatoD  = regexp.MustCompile(`(?i)\b(word|docx|pdf|excel|xlsx|hoja de c[aá]lculo|spreadsheet|power ?point|pptx|presentaci[oó]n|diapositivas|slides|slide deck)\b`)
	reConvierte = regexp.MustCompile(`(?i)\b(convierte|convertir|pasa|p[aá]salo|lee|leer|resume|resumir|traduce|traducir|abre|extrae|convert|read|summari[sz]e|translate|open|extract)\b`)
	formatosDoc = map[string]string{"word": "docx", "docx": "docx", "pdf": "pdf", "excel": "xlsx", "xlsx": "xlsx", "hoja de calculo": "xlsx", "hoja de cálculo": "xlsx", "spreadsheet": "xlsx",
		"powerpoint": "pptx", "power point": "pptx", "pptx": "pptx", "presentacion": "pptx", "presentación": "pptx", "diapositivas": "pptx", "slides": "pptx", "slide deck": "pptx"}
)

func formatoPedido(m string, conAdjuntos bool) string {
	if *trabajador == sinExpertos { // nadie puede armar el archivo: el chat contesta con texto
		return ""
	}
	f := reFormatoD.FindString(m)
	if f == "" || !reCreaDoc.MatchString(m) || conAdjuntos && reConvierte.MatchString(m) {
		return ""
	}
	return formatosDoc[strings.ToLower(f)]
}

var reGrafica = regexp.MustCompile(`(?i)\b(gr[aá]fic[ao]s?|graf[ií]ca(me|r)?|chart|plot|diagrama de (barras|pastel|l[ií]neas|dispersi[oó]n)|histograma|pastel|pie chart|bar chart|line chart)\b`)

const notaGrafica = "\n\n[Para la gráfica usa Chart.js, que ya está cargado en la página (no lo importes de internet): un <canvas> y new Chart(canvas, {type, data, options}). " +
	"Ejes con título y unidades, leyenda si hay varias series, título de la gráfica y, si los datos son ilustrativos o aproximados, dilo en una nota debajo. Responde con una sola página HTML.]"

var reMermaid = regexp.MustCompile(`(?i)\b(diagrama (de flujo|de secuencia|de gantt|de procesos?|de clases|entidad|er\b)|flujograma|organigrama|mapa mental|mapa conceptual|gantt|l[ií]nea de tiempo|cronograma|flowchart|org chart|mind ?map|sequence diagram|timeline)\b`)

const notaDiagrama = "\n\n[Para el diagrama usa Mermaid, que ya está cargado en la página (no lo importes de internet): una página HTML con <pre class=\"mermaid\">…</pre> " +
	"(flowchart TD, sequenceDiagram, gantt, mindmap, timeline o classDiagram según el pedido; textos entre comillas si llevan acentos o signos) y al final " +
	"<script>mermaid.initialize({startOnLoad:true})</script>. Responde con una sola página HTML.]"

var reHorizontal = regexp.MustCompile(`(?i)\b(horizontal|landscape|apaisad[ao]|a lo ancho|panor[aá]mic[ao]|widescreen|16:9)\b`)

func notaInfografiaPara(msg string) string {
	n := notaInfografia
	if *carteles {
		n = notaCartel
	}
	if reHorizontal.MatchString(msg) {
		return strings.TrimSuffix(n, "]") + " El usuario la pidió horizontal: escribe <pre class=\"infographic horizontal\"> y <div class=\"cartel horizontal\">.]"
	}
	return n
}

var carteles = flag.Bool("carteles", true, "infografias como cartel de tarjetas (notaCartel, api/ui/cartel.js); false = solo AntV, para medir")

var reInfografia = regexp.MustCompile(`(?i)\b(infograf[ií]as?|infographics?|resumen visual|visual summary)\b`)

// plantillasInfografia: las que se le ofrecen a Bonsai, por proposito (tests/test_infografia.py revisa que existan en infografia.js)
var plantillasInfografia = []string{
	"list-row-horizontal-icon-arrow", "list-grid-badge-card", "list-grid-candy-card-lite", "list-column-vertical-icon-arrow", "list-pyramid-badge-card", "list-sector-plain-text",
	"sequence-steps-badge-card", "sequence-snake-steps-compact-card", "sequence-roadmap-vertical-badge-card", "sequence-ascending-steps", "sequence-funnel-simple", "sequence-pyramid-simple", "sequence-circular-simple",
	"compare-binary-horizontal-badge-card-vs", "compare-binary-horizontal-compact-card-arrow", "compare-swot", "compare-quadrant-quarter-simple-card",
	"hierarchy-tree-curved-line-rounded-rect-node", "hierarchy-mindmap-branch-gradient-capsule-item", "relation-network-icon-badge",
	"chart-column-simple", "chart-bar-plain-text", "chart-line-plain-text", "chart-pie-donut-pill-badge",
}

// antvSintaxis: la sintaxis de AntV Infographic, comun a la infografia sola y al diagrama dentro de un cartel
var antvSintaxis = "infographic <plantilla>\ndata\n  title Título\n  desc Subtítulo de una línea\n  lists\n    - label Punto uno\n      desc Frase de pocas palabras\n      icon <objeto en inglés>\n    - label Punto dos\n      value 42\n      desc …\n      icon <otro objeto>\n" +
	"Campo principal según la plantilla (solo uno): list-* → lists; sequence-* → sequences; compare-* → compares (binary: exactamente 2 raíces, cada una con children de - label; swot: 4 raíces con children; quadrant: 4 raíces); " +
	"hierarchy-* → root con label y children anidados; relation-* → nodes (- id a\n      label …) y relations (a - texto -> b); chart-* → values (- label X\n      value 12). " +
	"value siempre es un número sin unidades (la unidad va en label o desc). icon: el objeto de ESE punto en inglés, 1 o 2 palabras y distinto en cada punto (café → coffee, dormir → moon, teléfono → smartphone, agua → droplet, dinero → wallet); los textos en el idioma del usuario. " +
	"Entre 3 y 7 elementos y textos MUY cortos o se enciman: label de 1 a 3 palabras, desc de 4 a 8 palabras; datos ciertos; si son aproximados o ilustrativos, dilo en el desc de data. " +
	"Plantillas: puntos o consejos → list-row-horizontal-icon-arrow, list-grid-badge-card, list-grid-candy-card-lite, list-column-vertical-icon-arrow; niveles → list-pyramid-badge-card; partes de un todo → list-sector-plain-text; " +
	"pasos o procesos → sequence-steps-badge-card, sequence-snake-steps-compact-card, sequence-ascending-steps; historia o fechas → sequence-roadmap-vertical-badge-card (la fecha en label y el hecho en desc); embudo → sequence-funnel-simple; ciclo → sequence-circular-simple; jerarquía de importancia → sequence-pyramid-simple; " +
	"A contra B → compare-binary-horizontal-badge-card-vs, compare-binary-horizontal-compact-card-arrow; FODA → compare-swot; cuadrantes → compare-quadrant-quarter-simple-card; " +
	"árbol u organización → hierarchy-tree-curved-line-rounded-rect-node; mapa mental → hierarchy-mindmap-branch-gradient-capsule-item; red de relaciones → relation-network-icon-badge; " +
	"cifras → chart-column-simple, chart-bar-plain-text; tendencia → chart-line-plain-text; porcentajes → chart-pie-donut-pill-badge. "

var notaInfografia = "\n\n[Para la infografía usa AntV Infographic, que ya está cargado en la página con sus íconos (no importes nada de internet ni escribas JavaScript): " +
	"una página HTML con <pre class=\"infographic\">…</pre> que contenga SOLO su sintaxis, con sangría de 2 espacios:\n" +
	antvSintaxis + "Si el tema pide varias partes (por ejemplo datos y pasos), pon 2 o 3 <pre class=\"infographic\"> seguidos, cada uno con su plantilla. Responde con una sola página HTML.]"

var notaCartel = "\n\n[Haz la infografía como un CARTEL de tarjetas: una página HTML con este HTML sencillo y SIN <style> ni JavaScript (el diseño, la tipografía, los colores y los íconos ya están cargados en la página):\n" +
	"<div class=\"cartel\">\n  <h1>Título con <mark>palabra clave</mark></h1>\n  <p class=\"sub\">Subtítulo de una línea</p>\n" +
	"  <section class=\"tarjeta\" data-icono=\"<objeto en inglés>\"><h2>Encabezado</h2> contenido </section>\n  …\n  <section class=\"tarjeta resumen\"><h2>En resumen</h2><p>…</p></section>\n</div>\n" +
	"Entre 4 y 7 tarjetas que cuenten el tema completo (qué es, cómo funciona, para qué sirve, datos, ejemplos, pasos, ventajas y riesgos, según el tema), mezclando TIPOS (máximo 2 tarjetas del mismo tipo; varias tarjetas de solo <p> se ven aburridas): " +
	"definición o explicación → <p> de 1 a 3 frases; puntos → <ul class=\"checks\"><li>…</li></ul>; pasos → <ol class=\"pasos\"><li>…</li></ol>; cifras → <div class=\"datos\"><div><b>42%</b><span>qué mide</span></div>…</div>; " +
	"comparación → <div class=\"vs\"><div><h3>A</h3><ul class=\"checks\">…</ul></div><div><h3>B</h3>…</div></div>; cómo se conectan las partes → <div class=\"flujo\"><span data-icono=\"…\">Parte 1</span><span data-icono=\"…\">Parte central</span><div class=\"ramas\"><span data-icono=\"…\">Hijo</span>… (2 a 4)</div></div>; " +
	"etiquetas → <div class=\"chips\"><span>…</span></div>; frase o cita → <blockquote>. Cifras comparables (3 a 8, la misma unidad) → <div class=\"grafica\" data-tipo=\"barras|columnas|lineas|pastel|dona\" data-unidad=\"%\"><span data-valor=\"42\">Etiqueta</span>…</div> (lineas para años o tiempo, pastel o dona para partes de un todo, barras o columnas para comparar; data-valor solo el número); si el tema trae cifras, pon 1 o 2 tarjetas con gráfica junto a las demás. Clases extra de tarjeta: ancha (todo el ancho), contorno (fondo blanco con borde, va bien con flujo), resumen (la última). " +
	"data-icono: el objeto de esa tarjeta en inglés, 1 o 2 palabras (robot, plug, database, heart pulse, leaf, wallet). Textos cortos y concretos, en el idioma del usuario; datos ciertos (si son aproximados, dilo). " +
	"Si el usuario pide un color, agrega data-color=\"lila|azul|verde|durazno|rosa|menta\" al div del cartel. Fechas siempre en orden cronológico. Si el tema tiene una línea de tiempo, un embudo, un ciclo, una pirámide, un mapa mental o cifras para graficar, pon en una tarjeta ancha UN diagrama de AntV Infographic: <pre class=\"infographic\">…</pre> con SOLO su sintaxis, sangría de 2 espacios:\n" +
	antvSintaxis + " Responde con una sola página HTML completa dentro de un bloque ```html (<!doctype html>, <head> con <meta charset=\"utf-8\"> y el cartel en <body>).]"

var reMonografia = regexp.MustCompile(`(?i)\b(monograf[ií]as?|monographs?)\b`)

var reSinTema = regexp.MustCompile(`(?i)\b(hazl[oa]|hazme|haz|has|hace|convi[eé]rtel[oa]|p[aá]sal[oa]|ponl[oa]|dame|quiero|una?|en|como|de|del|sobre|eso|esto|este|esta|ese|esa|lo|la|tema|anterior|mismo|misma|pdf|word|por favor|porfa|monograf[ií]as?|monographs?|make|it|this|that|a|an|into|of|on|about|please)\b|[^\p{L}\p{N}]+`)

func temaMonografia(msg string, previos []string) string {
	if strings.TrimSpace(reSinTema.ReplaceAllString(msg, " ")) != "" || len(previos) == 0 {
		return msg
	}
	return previos[len(previos)-1] + " " + msg
}

var reNombrePropio = regexp.MustCompile(`\p{Lu}[\p{Ll}\p{M}]+(?:\s+(?:de\s+(?:la\s+|los\s+)?|del\s+)?\p{Lu}[\p{Ll}\p{M}]+){1,5}`)

func temaDeLaPlatica(tema string, textos []string) (string, bool) {
	ps := strings.Fields(strings.ToLower(tema))
	if len(ps) == 0 || len(ps) > 2 {
		return tema, false
	}
	cuenta := map[string]int{}
	for _, t := range textos {
		for _, n := range reNombrePropio.FindAllString(t, -1) {
			bajo, todas := " "+strings.ToLower(n)+" ", true
			for _, p := range ps {
				todas = todas && strings.Contains(bajo, " "+p+" ")
			}
			if todas && len(strings.Fields(n)) > len(ps) {
				cuenta[n]++
			}
		}
	}
	mejor := ""
	for n, k := range cuenta {
		if k > cuenta[mejor] || k == cuenta[mejor] && len(n) > len(mejor) {
			mejor = n
		}
	}
	if mejor == "" {
		return tema, false
	}
	return mejor, true
}

func textosRecientes(c *conversacion, n int) []string {
	var out []string
	for i := len(c.Mensajes) - 1; i >= 0 && len(out) < n; i-- {
		if m := c.Mensajes[i]; (m.Role == "user" || m.Role == "assistant") && !m.oculto && m.Content != "" {
			out = append(out, m.Content)
		}
	}
	return out
}

const notaTemaPlatica = "\n\n[El tema es «%s», del que ya hablamos en esta conversación: usa primero los datos que el usuario te dio y lo que ya respondiste; la referencia solo si es de esa misma persona o cosa.]"

const notaMonografia = "\n\n[Escribe una MONOGRAFÍA escolar completa y LARGA en Markdown (al menos 1,000 palabras), sin código ni HTML: " +
	"TEMA POLÉMICO (un personaje, un régimen, una guerra, una ideología o cualquier tema con partidarios y críticos): cuéntalo desde la perspectiva de CADA parte involucrada, " +
	"con HECHOS de cómo lo vivió cada una (por ejemplo, en un régimen: la población que lo apoyó o vivió mejor —empleo, salarios, nivel de vida, obras, orden, orgullo nacional— y los perseguidos, los opositores y los países en guerra; " +
	"en una conquista: los conquistadores, sus aliados y los conquistados). Las secciones de desarrollo se organizan por esas partes o por etapas, y en cada una se dice qué ganó y qué perdió cada parte, con cifras de la referencia. " +
	"Escríbelo como hechos de esa parte («Para los trabajadores alemanes, el desempleo bajó de… a…», «Para los judíos de Alemania, las Leyes de Núremberg de 1935…»), NUNCA como opiniones («los partidarios sostienen», «los críticos señalan», «según esta visión»). " +
	"El texto completo queda 50 % lo que fue bueno para alguna de las partes y 50 % lo que fue malo para alguna: el mismo número de oraciones de cada lado; si un lado tiene más detalle en la referencia, resúmelo en vez de alargarlo. " +
	"No copies párrafos de la referencia: un hecho por oración, con tus palabras. Si la referencia no trae un hecho, no lo inventes. " +
	"Antes de Conclusiones pon «## Balance» con una tabla Markdown «| Parte | Lo que ganó | Lo que perdió |», una fila por parte. " +
	"Después, «## Debates entre historiadores» con 2 o 3 debates reales y conocidos del tema: las dos posturas atribuidas, del mismo largo, sin decir cuál tiene razón. " +
	"No hables de la propia monografía («esta monografía presenta…»). Tono de enciclopedia: sin adjetivos morales (trágico, terrible, nefasto, heroico, glorioso) ni juicios del narrador; Conclusiones: lo que ganó y lo que perdió cada parte, sin moraleja. " +
	"# Título del tema (sin la palabra monografía)\n## Introducción (2 párrafos)\n## 4 o 5 secciones de desarrollo con títulos propios (antecedentes o historia, características, causas, consecuencias, ejemplos, datos, según el tema), " +
	"cada una con 2 o 3 párrafos de 4 a 6 oraciones con datos concretos, y alguna lista o tabla donde ayude\n## Conclusiones (2 párrafos)\n## Referencias\n" +
	"OBLIGATORIO: pon 4 líneas solas con [IMAGEN: escena de 8 a 20 palabras] después del párrafo que ilustran (la primera sirve de portada): escenas con personas, paisajes, animales u objetos; " +
	"NUNCA mapas, documentos, carteles, letreros, portadas, fechas ni nada con letras (el generador escribe letras inventadas); banderas, uniformes y símbolos históricos sí, con su artículo en la ref. " +
	"Si la escena muestra a una persona histórica, un lugar, un monumento, un animal o un objeto concreto, termina la línea con « | ref: » y el título exacto de su artículo de Wikipedia en español, " +
	"por ejemplo [IMAGEN: Benito Juárez firmando leyes en su despacho | ref: Benito Juárez] o [IMAGEN: la Pirámide del Sol al amanecer | ref: Pirámide del Sol]; varias separadas con «;», por ejemplo [IMAGEN: Hitler hablando ante una multitud con banderas nazis | ref: Adolf Hitler; Bandera de la Alemania nazi] (1 dic 2026: se dibuja parecido al real). " +
	"Usa los datos de la referencia de Wikipedia que traten del tema general e ignora artículos de lugares, empresas o casos que no vienen al caso; no inventes fechas, cifras ni autores. " +
	"En Referencias lista solo los artículos de Wikipedia que de verdad usaste como «Wikipedia, artículo «Título»» y obras clásicas del tema solo si estás seguro de que existen. " +
	"El documento con imágenes e infografía se arma solo al terminar: no digas que no puedes crear archivos.]"

var nombreFormato = map[string]string{"docx": "Word", "pdf": "PDF", "xlsx": "Excel", "pptx": "PowerPoint"}

func notaDocumento(f string) string {
	forma := "con títulos (#, ##), párrafos, viñetas y tablas Markdown (| a | b |) si hacen falta"
	switch f {
	case "xlsx":
		forma = "con una o más tablas Markdown (| a | b |): la primera fila son los encabezados; cada tabla será una hoja, con su título ## arriba; números sin texto en las celdas numéricas"
	case "pptx":
		forma = "una diapositiva por título ## (de 4 a 10), cada una con 3 a 6 viñetas cortas; el primer # es la portada"
	}
	return "\n\n[El usuario quiere un archivo " + nombreFormato[f] + ". Escribe aquí el contenido COMPLETO y final del documento en Markdown, " + forma +
		". El sistema lo convierte en " + nombreFormato[f] + " y lo adjunta solo al terminar: no digas que no puedes crear archivos, no uses herramientas, no pongas bloques de código ni expliques cómo hacerlo en otro programa.]"
}

func documentoHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Texto, Formato string
		Monografia     bool
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 400_000)).Decode(&q) != nil || strings.TrimSpace(q.Texto) == "" {
		jsonResp(w, 400, map[string]string{"error": "falta el texto"})
		return
	}
	if nombreFormato[q.Formato] == "" {
		jsonResp(w, 400, map[string]string{"error": "formato no soportado (docx, pdf, xlsx, pptx)"})
		return
	}
	crea := creaDocumento
	if q.Monografia {
		crea = monografiaDoc
	}
	x, err := crea(cliente(r), q.Texto, q.Formato)
	if err != nil {
		jsonResp(w, 503, map[string]string{"error": err.Error()})
		return
	}
	jsonResp(w, 200, map[string]any{"archivo": x["archivo"], "nombre": x["nombre"], "tipo": "archivo", "html": x["html"]})
}

func creaDocumento(cli, texto, formato string) (map[string]any, error) {
	return docTrabajador(cli, map[string]any{"contenido": texto, "formato": formato})
}

// monografiaDoc: el cartel que resume la monografia (Bonsai con notaCartel) y el documento con imagenes en el trabajador
func monografiaDoc(cli, texto, formato string) (map[string]any, error) {
	if formato != "docx" {
		formato = "pdf"
	}
	p := map[string]any{"contenido": texto, "formato": formato, "monografia": true}
	q := "Haz la infografía de esta monografía: un cartel que la resuma para un estudiante (las ideas clave, datos y cifras de la monografía, sin inventar otros)." + notaCartel + "\n\nMonografía:\n" + texto
	if r, err := completa([]*mensaje{{Role: "user", Content: q}}, MaxTokensCodigo); err == nil {
		if m := reCartelResp.FindStringSubmatch(r); m != nil {
			p["cartel"] = paginaSim(m[1], "html")
		}
	}
	x, err := docTrabajador(cli, p)
	if err == nil {
		x["html"] = htmlAlLado(x)
	}
	return x, err
}

func htmlAlLado(x map[string]any) any {
	a, _ := x["archivo"].(string)
	rel := strings.TrimPrefix(a, "/v1/archivos/")
	if a == "" || rel == a || strings.Contains(rel, "..") {
		return nil
	}
	h := strings.TrimSuffix(rel, filepath.Ext(rel)) + ".html"
	if _, err := os.Stat(filepath.Join(*dirAPI, filepath.FromSlash(h))); err != nil {
		return nil
	}
	return enlacePagina(h)
}

func firmaPagina(rel string) string {
	m := hmac.New(sha256.New, clave)
	m.Write([]byte("pagina:" + rel))
	return hex.EncodeToString(m.Sum(nil))[:32]
}

func enlacePagina(rel string) string {
	return (&url.URL{Path: "/p/" + rel}).EscapedPath() + "?f=" + firmaPagina(rel)
}

// GET /p/{cliente}/{ruta...}?f=firma: la página HTML de un documento, para cualquiera con el enlace (CSP sandbox sin scripts)
func paginaHTTP(w http.ResponseWriter, r *http.Request) {
	cli, ruta := r.PathValue("cliente"), r.PathValue("ruta")
	rel := cli + "/" + ruta
	if limpia(cli) != cli || !strings.HasPrefix(ruta, "documentos/") || !strings.HasSuffix(ruta, ".html") || !hmac.Equal([]byte(firmaPagina(rel)), []byte(r.URL.Query().Get("f"))) {
		http.NotFound(w, r)
		return
	}
	p, ok := dentro(dirCliente(cli), ruta)
	if !ok {
		http.NotFound(w, r)
		return
	}
	if t := r.URL.Query().Get("tema"); t == "claro" || t == "oscuro" {
		if b, err := os.ReadFile(p); err == nil {
			w.Header().Set("Content-Type", "text/html; charset=utf-8")
			w.Write(bytes.Replace(b, []byte("<html "), []byte(`<html data-tema="`+t+`" `), 1))
			return
		}
	}
	http.ServeFile(w, r, p)
}

func docTrabajador(cli string, params map[string]any) (map[string]any, error) {
	b, _ := json.Marshal(map[string]any{"id": "doc_" + nuevoID(), "cliente": cli, "experto": "crea_documento", "params": params})
	resp, err := cliHTTP.Post(*trabajador+"/tarea", "application/json", bytes.NewReader(b))
	if err != nil {
		return nil, errors.New("el trabajador no responde")
	}
	defer resp.Body.Close()
	var o struct{ Respuesta any }
	json.NewDecoder(resp.Body).Decode(&o)
	x, _ := o.Respuesta.(map[string]any)
	if x == nil || x["archivo"] == nil {
		return nil, errors.New("no se pudo crear el documento")
	}
	return x, nil
}

var reHechoLinea = regexp.MustCompile(`(?m)^\s*[-*•]\s+(.{15,400})$`)

func hechosParejos(ref string, llama func([]*mensaje, int) (string, error)) string {
	if !strings.Contains(ref, "Hechos con cifras") {
		return ""
	}
	q := "De esta referencia de Wikipedia saca hechos verificables del tema desde la perspectiva de CADA parte involucrada (por ejemplo la población que vivió mejor, los perseguidos, los opositores, los otros países): " +
		"POSITIVOS (lo que alguna parte ganó: empleo, salarios, nivel de vida, obras, economía, educación, salud, orden, orgullo) y NEGATIVOS (lo que alguna parte perdió: vidas, libertad, bienes, derechos). " +
		"Uno por línea, empezando con la parte entre corchetes, por ejemplo «- [trabajadores alemanes] el desempleo bajó de 6 millones en 1933 a…», como hecho (sin «sus partidarios» ni «sus críticos»), con su cifra si la referencia la trae; " +
		"no inventes nada que no esté en la referencia. Hasta 10 de cada uno, en este formato exacto:\nPOSITIVOS:\n- hecho\nNEGATIVOS:\n- hecho\n\nReferencia:\n" + ref
	r, err := llama([]*mensaje{{Role: "user", Content: q}}, 1500)
	if err != nil {
		log.Printf("hechosParejos: %v", err)
		return ""
	}
	i := strings.Index(strings.ToUpper(r), "NEGATIVOS")
	if i < 0 {
		return ""
	}
	pos, neg := reHechoLinea.FindAllStringSubmatch(r[:i], -1), reHechoLinea.FindAllStringSubmatch(r[i:], -1)
	n := min(len(pos), len(neg), 8)
	if n < 3 {
		return ""
	}
	var b strings.Builder
	b.WriteString(fmt.Sprintf("\n\n[HECHOS DE LA MONOGRAFÍA, ya equilibrados (%d positivos y %d negativos): úsalos TODOS, cada uno una vez, repartidos entre las secciones según su etapa, y no agregues otros hechos positivos ni negativos; "+
		"el resto del texto son hechos neutros (fechas, cargos, contexto). La tabla «## Balance» resume estos hechos por parte (%d de cada lado).\nPositivos:\n", n, n, n))
	for _, x := range pos[:n] {
		b.WriteString("- " + strings.TrimSpace(x[1]) + "\n")
	}
	b.WriteString("Negativos:\n")
	for _, x := range neg[:n] {
		b.WriteString("- " + strings.TrimSpace(x[1]) + "\n")
	}
	return b.String() + "]"
}

var reOracion = regexp.MustCompile(`[^.!?\n]+[.!?]`)

func oracionesCuerpo(md string) []string {
	if i := regexp.MustCompile(`(?im)^#+\s*referencias`).FindStringIndex(md); i != nil { // todo el texto (también debates y conclusiones) menos la tabla y las referencias
		md = md[:i[0]]
	}
	var out []string
	for _, o := range reOracion.FindAllString(regexp.MustCompile(`\[IMAGEN[^\]]*\]|(?m)^\|.*$|(?m)^#.*$`).ReplaceAllString(md, ""), -1) {
		if o = strings.TrimSpace(o); len(strings.Fields(o)) >= 5 {
			out = append(out, o)
		}
	}
	return out
}

func cuentaLados(etiquetas string, n int) (b, m int) {
	for _, x := range regexp.MustCompile(`(?m)^\s*(\d+)\W+([BMN])\b`).FindAllStringSubmatch(etiquetas, -1) {
		if i, _ := strconv.Atoi(x[1]); i >= 1 && i <= n {
			switch x[2] {
			case "B":
				b++
			case "M":
				m++
			}
		}
	}
	return
}

func equilibra(md string, llama func([]*mensaje, int) (string, error)) string {
	ors := oracionesCuerpo(md)
	if len(ors) < 10 {
		return md
	}
	var l strings.Builder
	for i, o := range ors {
		fmt.Fprintf(&l, "%d. %s\n", i+1, o)
	}
	juez := "Marca cada oración: B = algo que fue bueno para alguna de las partes (lo que ganó: empleo, salarios, nivel de vida, obras, economía, orden, orgullo, territorio); " +
		"M = algo que fue malo para alguna de las partes (lo que perdió: vidas, libertad, bienes, derechos); N = ni uno ni otro (fechas, cargos, contexto). Responde SOLO una línea por oración: número y letra, por ejemplo «1 N».\n\n" + l.String()
	r, err := llama([]*mensaje{{Role: "user", Content: juez}}, 4*len(ors)+50)
	if err != nil {
		log.Printf("equilibra: %v", err)
		return md
	}
	b, m := cuentaLados(r, len(ors))
	if b+m < 6 || b*100 >= 45*(b+m) && b*100 <= 55*(b+m) {
		return md
	}
	mayor, sobra := "M", m-b
	if b > m {
		mayor, sobra = "B", b-m
	}
	lado := map[int]string{}
	for _, x := range regexp.MustCompile(`(?m)^\s*(\d+)\W+([BMN])\b`).FindAllStringSubmatch(r, -1) {
		if i, _ := strconv.Atoi(x[1]); i >= 1 && i <= len(ors) {
			lado[i-1] = x[2]
		}
	}
	reCifra := regexp.MustCompile(`\d`)
	n := md
	for _, conCifra := range []bool{false, true} {
		for i := len(ors) - 1; i >= 0 && sobra > 0; i-- {
			o := ors[i]
			if lado[i] != mayor || reCifra.MatchString(o) != conCifra {
				continue
			}
			k := strings.Index(n, o)
			if deb := regexp.MustCompile(`(?im)^#+\s*debates`).FindStringIndex(n); k < 0 || deb != nil && k > deb[0] {
				continue // los debates llevan las dos posturas: no se recortan
			}
			ini := strings.LastIndex(n[:k], "\n") + 1 // la oracion no es la primera de su parrafo ni la unica que queda
			fin := strings.Index(n[k+len(o):], "\n")
			if fin < 0 {
				fin = len(n) - k - len(o)
			}
			if strings.TrimSpace(n[ini:k]) == "" || strings.TrimSpace(n[ini:k])+strings.TrimSpace(n[k+len(o):k+len(o)+fin]) == "" {
				continue
			}
			n = n[:k] + strings.TrimLeft(n[k+len(o):], " ")
			sobra--
		}
	}
	if n == md {
		return md
	}
	log.Printf("equilibra: %d bueno / %d malo -> se quitaron %d oraciones de %s (%d -> %d caracteres)", b, m, map[bool]int{true: m - b, false: b - m}[m > b]-sobra, mayor, len(md), len(n))
	return n
}
