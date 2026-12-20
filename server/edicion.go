package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

var reFalla = regexp.MustCompile(`(?i)no (funciona|sirve|jala|se puede|carga|se mueve|avanza|deja)|arregl|corrig|atora|atasc|traba|congel|bug|error|falla|broken|does ?n.?t work|not working|\bfix|stuck|freez`)

var reBloqueEd = regexp.MustCompile(`(?s)<<<<<<<[ \t]*\w*[ \t]*\n(.*?)\n?=======[ \t]*\n(.*?)\n?>>>>>>>[ \t]*\w*`)

const notaEdicion = "\n\n[Si piden cambiar el texto, documento, tabla o codigo de tu respuesta anterior, o el archivo que se muestra, cambia SOLO lo indispensable. " +
	"No lo repitas completo: devuelve unicamente los cambios, en uno o mas bloques con este formato exacto:\n<<<<<<< BUSCA\n" +
	"(renglones completos copiados EXACTOS del texto actual, los minimos para que sean unicos)\n=======\n(los renglones nuevos)\n>>>>>>> REEMPLAZA\n" +
	"Para agregar algo, pon en BUSCA el renglon junto al que va y repitelo en el reemplazo con lo nuevo; para quitar, deja vacio el reemplazo. " +
	"Antes de los bloques, una frase de lo que cambiaste; despues, nada mas. Si piden algo nuevo y distinto, o es solo una pregunta, contesta normal.]"

// aplicaBloques: el codigo con los bloques aplicados; ok=false si no hay bloques, alguno no encaja de forma unica o ninguno cambia nada
func aplicaBloques(codigo, texto string) (string, bool) {
	bs := reBloqueEd.FindAllStringSubmatch(texto, -1)
	if len(bs) == 0 {
		return "", false
	}
	cambia := false
	for _, b := range bs {
		busca, nuevo := b[1], b[2]
		cambia = cambia || strings.TrimSpace(busca) != strings.TrimSpace(nuevo)
		switch {
		case busca != "" && strings.Count(codigo, busca) == 1:
			codigo = strings.Replace(codigo, busca, nuevo, 1)
		case strings.TrimSpace(busca) != "" && strings.Count(codigo, strings.TrimSpace(busca)) == 1:
			codigo = strings.Replace(codigo, strings.TrimSpace(busca), strings.TrimSpace(nuevo), 1)
		default: // por lineas, sin espacios al final de cada una
			lc, lb := strings.Split(codigo, "\n"), strings.Split(strings.Trim(busca, "\n"), "\n")
			hit := -1
			for i := 0; i+len(lb) <= len(lc); i++ {
				igual := true
				for j := range lb {
					if strings.TrimRight(lc[i+j], " \t") != strings.TrimRight(lb[j], " \t") {
						igual = false
						break
					}
				}
				if igual {
					if hit >= 0 {
						return "", false
					}
					hit = i
				}
			}
			var arreglaNum bool
			if hit < 0 {
				if hit, arreglaNum = parecido(lc, lb); hit < 0 {
					return "", false
				}
			}
			if arreglaNum { // el numero de la lista lo conserva del original
				if mo, mb := reNumLista.FindString(lc[hit]), reNumLista.FindString(lb[0]); mo != "" && mb != "" && strings.HasPrefix(nuevo, mb) {
					nuevo = mo + strings.TrimPrefix(nuevo, mb)
				}
			}
			codigo = strings.Join(append(append(append([]string{}, lc[:hit]...), strings.Split(nuevo, "\n")...), lc[hit+len(lb):]...), "\n")
		}
	}
	return codigo, cambia
}

var reHTMLBloque = regexp.MustCompile("(?s)```html\n(.*?)```")
var reBloqueCod = regexp.MustCompile("(?s)```([\\w+#.-]*)\n(.*?)```")

// artefacto: lo que se edita por bloques. Codigo (bloque ``` de la ultima respuesta), documento (la ultima respuesta larga sin codigo)
// o archivo de texto de la conversacion (#n). arma: el texto que se guarda con el contenido ya editado.
type artefacto struct {
	base    string
	lang    string
	archivo *archivoConv // si es un archivo de la conversacion
	prosa   bool         // explicacion (respuesta entera sin codigo a algo que no pedia crear un documento): solo se edita con una orden de cambio (pideEditarProsa)
}

func (a artefacto) arma(explica, nuevo string) string {
	if a.lang == "" {
		return nuevo
	}
	return strings.TrimSpace(explica + "\n\n```" + a.lang + "\n" + nuevo + "```")
}

func (c *conversacion) ultimoArtefacto() (artefacto, bool) {
	vistas := 0
	for i := len(c.Mensajes) - 1; i >= 0; i-- {
		m := c.Mensajes[i]
		if m.Role == "user" {
			continue
		}
		if m.Role == "tool" {
			return artefacto{}, false
		}
		if m.Role != "assistant" || m.oculto || strings.TrimSpace(m.Content) == "" || len(m.ToolCalls) > 0 {
			continue
		}
		var mejor []string
		for _, b := range reBloqueCod.FindAllStringSubmatch(m.Content, -1) {
			if len(b[2]) > len(mejor) {
				mejor = b
			}
		}
		if mejor != nil {
			lang := mejor[1]
			if lang == "" {
				lang = "text"
			}
			return artefacto{base: mejor[2], lang: lang}, true
		}
		if strings.Count(m.Content, "```") == 0 && len([]rune(m.Content)) >= 300 {
			return artefacto{base: m.Content, prosa: !c.pedidoAntes(i)}, true
		}
		if vistas++; vistas >= 3 {
			return artefacto{}, false
		}
	}
	return artefacto{}, false
}

func (c *conversacion) pedidoAntes(i int) bool {
	for j := i - 1; j >= 0; j-- {
		if m := c.Mensajes[j]; m.Role == "user" && !m.oculto {
			return reCreaTexto.MatchString(m.Content)
		}
	}
	return false
}

var reCreaTexto = regexp.MustCompile(`(?i)(^|[\s¡¿,])(escribe|escr[ií]be\w+|redacta|red[aá]cta\w+|haz|hazme|crea|cr[eé]ame|genera|elabora|prepara|arma|ar[mm]ame|write|draft|create|make|compose)\b`)

var reEditaProsa = regexp.MustCompile(`(?i)(^|[\s¡,.;:])(cambia|cámbia\w+|corrige|corríge\w+|quita|quíta\w+|elimina|elimína\w+|borra|bórra\w+|agrega|agréga\w+|añade|añáde\w+|pon|ponle|reemplaza|sustituye|modifica|actualiza|edita|arregla|renombra|reescribe|reescríbe\w+|resume|resúme\w+|acorta|acórta\w+|alarga|mejora|mejóra\w+|traduce|tradúce\w+|hazl[oa]|hazme(lo|la)|déjal[oa]|que sea|que diga|más (corto|largo|breve|formal|informal|sencillo|claro|amable)|menos (formal|largo)|change|fix|remove|delete|add|replace|edit|update|rename|rewrite|shorten|make it)\b`)

var rePuedesCambiar = regexp.MustCompile(`(?i)^\W*(me\s+)?(puedes|podr[ií]as|podr[ií]a|can you|could you)\s+(me\s+)?(cambi|correg|quit|elimin|borr|agreg|añad|pon|reemplaz|modific|actualiz|edit|arregl|reescrib|resum|acort|alarg|mejor|traduc|hacer(lo|la)|change|fix|remove|add|rewrite|shorten|make)`)

func noEsEdicion(msg string, conAdjuntos bool) bool {
	if reCambio.MatchString(msg) || rePuedesCambiar.MatchString(msg) || reFallaArtefacto.MatchString(msg) || reParteArtefacto.MatchString(msg) {
		return false
	}
	return conAdjuntos || reCreaNueva.MatchString(msg) || esPregunta(msg)
}

var reCreaNueva = regexp.MustCompile(`(?i)^\W*(por favor\s+|ahora\s+)?((me\s+)?(puedes|podr[ií]as)\s+)?(crea|cr[eé]ame|crear|genera|gen[eé]rame|generar|haz|hazme|hacer|arma|[aá]rmame|armar|dibuja|dib[uú]jame|dibujar|escribe|escr[ií]beme|escribir|create|generate|make|draw|write)\s+(una?|otr[oa]s?|unos|unas|a|an|another)\b`)
var reFallaArtefacto = regexp.MustCompile(`(?i)\b(haz|has|hacer|hagas|make)\s+que\b|\bno\s+(se\s+)?(mueve|mueven|funciona|salta|sirve|ve|ven|veo|carga|aparece|aparecen|sale|salen|hace|deja|puedo|jala)\b|\b(correg\w*|error|bug|falla|roto|rota|atora|atorad[ao]|congela|traba|sigue mal|est[aá] mal|doesn'?t work|broken)\b`)
var reParteArtefacto = regexp.MustCompile(`(?i)\b(el|la|los|las|del|al|tu|este|esta|ese|esa)\s+(juego|simulaci[oó]n|p[aá]gina|men[uú]|cards?|tarjetas?|fondo|bot[oó]n(es)?|nave|personaje|jugador|mapa|gr[aá]fica|tabla|c[oó]digo|dise[nñ]o|sitio|pantalla|nivel|escena|animaci[oó]n)\b`)

func pideEditarProsa(msg string) bool {
	return !esPregunta(msg) && reEditaProsa.MatchString(msg) || rePuedesCambiar.MatchString(msg)
}

var reCambio = regexp.MustCompile(`(?i)\b(cambi|corrig|corrij|quit|elimin|borr|agreg|añad|anad|pon|reemplaz|sustitu|modific|actualiz|edit|arregl|renombr|change|fix|remove|delete|add|replace|edit|update|rename)\w*`)
var reNumArch = regexp.MustCompile(`#(\d+)`)
var reExtTexto = regexp.MustCompile(`(?i)\.(srt|vtt|txt|md|csv|tsv|json|py|js|html?|css|xml|ya?ml|ini|sql)$`)

func (c *conversacion) archivoAEditar(msg string) (artefacto, bool) {
	m := reNumArch.FindStringSubmatch(msg)
	if m == nil || !reCambio.MatchString(msg) {
		return artefacto{}, false
	}
	n, _ := strconv.Atoi(m[1])
	as := c.porNumero([]int{n})
	if len(as) == 0 || !reExtTexto.MatchString(as[0].Nombre) {
		return artefacto{}, false
	}
	b, err := os.ReadFile(as[0].ruta)
	if err != nil || len(b) > 40<<10 {
		return artefacto{}, false
	}
	return artefacto{base: string(b), lang: strings.TrimPrefix(strings.ToLower(filepath.Ext(as[0].Nombre)), "."), archivo: as[0]}, true
}

// guardaVersion: el archivo editado como archivo nuevo de la conversacion (el original no se toca)
func (c *conversacion) guardaVersion(a *archivoConv, contenido string) (*archivoConv, error) {
	ext := filepath.Ext(a.Nombre)
	base := reNumFinal.ReplaceAllString(strings.TrimSuffix(strings.TrimSuffix(a.Nombre, ext), "_editado"), "")
	ruta := filepath.Join(filepath.Dir(a.ruta), fmt.Sprintf("%s_editado_%d%s", base, time.Now().UnixNano()%1e6, ext))
	if err := os.WriteFile(ruta, []byte(contenido), 0o644); err != nil {
		return nil, err
	}
	return c.agrega(ruta, base+"_editado"+ext, "edicion"), nil
}

func cambiosDe(texto string) []map[string]string {
	var out []map[string]string
	for _, b := range reBloqueEd.FindAllStringSubmatch(texto, -1) {
		out = append(out, map[string]string{"antes": b[1], "despues": b[2]})
	}
	return out
}

// ultimoHTML: el html de la ultima respuesta con codigo ("" si no hay)
func (c *conversacion) ultimoHTML() string {
	for i := len(c.Mensajes) - 1; i >= 0; i-- {
		if m := c.Mensajes[i]; m.Role == "assistant" && !m.oculto && strings.TrimSpace(m.Content) != "" {
			if r := reHTMLBloque.FindStringSubmatch(m.Content); r != nil {
				return r[1]
			}
			return ""
		}
	}
	return ""
}

var piensaDibujo = flag.Bool("piensa_dibujo", true, "con el dibujo de la simulacion, la correccion razona (t_dibujo.py)")

const marcaDibujo = "[La simulacion corriendo en el navegador del usuario."

func notaDibujo(d string) string {
	return "\n\n[La simulacion corriendo en el navegador del usuario. " + corta(d, 3000) + "\nCalcula las coordenadas nuevas con estos numeros para que quede como pide el usuario.]"
}

// notaObservacion: lo que vio sonda.js al correr el juego (variables a los 0.3 y 1.5 s, que cambia con cada tecla y con un clic)
func notaObservacion(o string) string {
	return "\n\n[Lo que vio el navegador al correr el juego:\n" + recorta(strings.TrimSpace(o), 3000) + "]"
}

const pideDemo = "Este es un juego en html:\n```html\n%s```\nEscribe SOLO un bloque ```js con const DEMO = [...] de 3 a 6 pasos que muestren como se juega, cada uno " +
	"{tecla: \"ArrowUp\" (o \" \" para espacio, o \"clic\" con x e y entre 0 y 1), ms: cuanto se mantiene, espera: \"lo que debe pasar\"}, usando las teclas que de verdad usa el codigo. Nada mas."

var reDemo = regexp.MustCompile(`const DEMO\s*=\s*\[[\s\S]*?\];?`)
var demos sync.Map

var pideDemoLLM = func(codigo string) (string, error) {
	return completaT([]*mensaje{{Role: "user", Content: fmt.Sprintf(pideDemo, codigo)}}, 400, 0.3)
}

func demoHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct{ Conversacion string }
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<12)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "JSON invalido"})
		return
	}
	cli := cliente(r)
	convsMu.Lock()
	c := convs[q.Conversacion]
	convsMu.Unlock()
	if c == nil || c.Cliente != cli {
		jsonResp(w, 404, map[string]string{"error": "no existe"})
		return
	}
	c.mu.Lock()
	codigo, pedido := c.ultimoHTML(), ""
	for i := len(c.Mensajes) - 1; i >= 0 && pedido == ""; i-- {
		if c.Mensajes[i].Role == "user" {
			pedido = c.Mensajes[i].Content
		}
	}
	c.mu.Unlock()
	if codigo == "" || !reJuego.MatchString(pedido) && !strings.Contains(codigo, "keydown") {
		jsonResp(w, 200, map[string]string{"demo": ""}) // solo juegos (o algo que se controla con teclas)
		return
	}
	if d, ok := demos.Load(codigo); ok {
		jsonResp(w, 200, map[string]string{"demo": d.(string)})
		return
	}
	t, err := pideDemoLLM(codigo)
	d := reDemo.FindString(t)
	if err != nil || d == "" {
		jsonResp(w, 200, map[string]string{"demo": ""})
		return
	}
	demos.Store(codigo, d) // ponytail: sin limite (un guion corto por juego distinto); LRU si crece
	jsonResp(w, 200, map[string]string{"demo": d})
}

var reNumLista = regexp.MustCompile(`^\s*\d+[.)]\s`)

func parecido(lc, lb []string) (int, bool) {
	busca := strings.Join(lb, "\n")
	if len([]rune(busca)) < 12 || len(lb) > len(lc) {
		return -1, false
	}
	mejor, segundo, hit := 0.0, 0.0, -1
	for i := 0; i+len(lb) <= len(lc); i++ {
		r := similitud(strings.Join(lc[i:i+len(lb)], "\n"), busca)
		if r > mejor {
			mejor, segundo, hit = r, mejor, i
		} else if r > segundo {
			segundo = r
		}
	}
	if mejor < 0.9 || mejor-segundo < 0.05 {
		return -1, false
	}
	return hit, reNumLista.ReplaceAllString(lc[hit], "") == reNumLista.ReplaceAllString(lb[0], "")
}

// similitud: 1 - distancia de Levenshtein / largo mayor (por runas)
func similitud(a, b string) float64 {
	ra, rb := []rune(a), []rune(b)
	if len(ra) == 0 && len(rb) == 0 {
		return 1
	}
	prev, cur := make([]int, len(rb)+1), make([]int, len(rb)+1)
	for j := range prev {
		prev[j] = j
	}
	for i := 1; i <= len(ra); i++ {
		cur[0] = i
		for j := 1; j <= len(rb); j++ {
			c := 1
			if ra[i-1] == rb[j-1] {
				c = 0
			}
			cur[j] = min(prev[j]+1, cur[j-1]+1, prev[j-1]+c)
		}
		prev, cur = cur, prev
	}
	return 1 - float64(prev[len(rb)])/float64(max(len(ra), len(rb)))
}

func explicaBreve(t string) string {
	if i := strings.Index(t, "<<<<<<<"); i >= 0 {
		t = t[:i]
	}
	t = strings.TrimSpace(t)
	if len([]rune(t)) <= 300 && !strings.Contains(t, "```") {
		return t
	}
	ps := strings.Split(t, "\n\n")
	for i := len(ps) - 1; i >= 0; i-- {
		if p := strings.TrimSpace(ps[i]); p != "" && !strings.Contains(p, "```") && !strings.Contains(p, "`  ") && len([]rune(p)) <= 300 {
			return p
		}
	}
	return ""
}

var reMarcaRota = regexp.MustCompile(`(?m)^[ \t]*<{3,}`)

func intentaBloques(t string) bool {
	return strings.Contains(t, "<<<<<<<") || reMarcaRota.MatchString(t)
}

func peticionCompleta(pet, msg string) string {
	p, m := palabrasSimples(pet), palabrasSimples(msg)
	if len(p) < 2 || len(m) <= len(p)+1 || strings.Join(m[:len(p)], " ") != strings.Join(p, " ") {
		return pet
	}
	if r := m[len(p)]; r == "y" || r == "e" || r == "and" || r == "luego" || r == "despues" || r == "then" {
		return msg
	}
	return pet
}

func palabrasSimples(s string) []string {
	s = strings.NewReplacer("á", "a", "é", "e", "í", "i", "ó", "o", "ú", "u", "ü", "u", "ñ", "n").Replace(strings.ToLower(s))
	return strings.FieldsFunc(s, func(r rune) bool { return !(r >= 'a' && r <= 'z' || r >= '0' && r <= '9') })
}

func soloMarcaRota(t string) bool {
	t = strings.TrimSpace(t)
	return t != "" && strings.Trim(t, "<=>\n \t") == ""
}

const notaSinMarcas = "\n\n[Tu respuesta anterior a este mensaje fue solo «<<<<<<». Esto es un pedido nuevo: escribe la respuesta completa (si es codigo, completo en un solo bloque html), sin marcas de edicion.]"
