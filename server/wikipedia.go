package main

import (
	"bytes"
	"encoding/json"
	"flag"
	"net/http"
	"regexp"
	"strings"
	"time"
)

var (
	wikiURL     = flag.String("wiki", "http://127.0.0.1:8099/wiki", "referencia de Wikipedia sin internet (trabajador); vacio = apagada")
	rePreguntaD = regexp.MustCompile(`(?i)(^|[¿\s])(qui[eé]n(es)?|qu[eé] (es|son|fue|fueron|significa)|cu[aá]ndo|d[oó]nde|cu[aá]l(es)?|cu[aá]nt[oa]s?|en qu[eé] (a[nñ]o|siglo|estado|pa[ií]s|ciudad)|who|what (is|was|are|were)|when|where|which|how (many|much|tall|old))\b`)
	reNoDatos   = regexp.MustCompile(`(?i)\b(c[oó]digo|funci[oó]n|programa|script|juego|simulaci[oó]n|p[aá]gina|html|imagen|dibuj|foto|video|audio|archivo|tr[aá]duc|resum|clima|d[oó]lar|euro|acciones|precio)`)
)

// pideDato: pregunta corta de conocimiento (no codigo, no pagina, no herramienta con datos del dia)
func pideDato(m string) bool {
	return len(m) < 300 && rePreguntaD.MatchString(m) && !reNoDatos.MatchString(m) && !pideHTML(m) && !reJS.MatchString(m)
}

var clienteWiki = &http.Client{Timeout: 1500 * time.Millisecond}

func notaWiki(msg, idioma string) string {
	if *wikiURL == "" || !pideDato(msg) {
		return ""
	}
	b, _ := json.Marshal(map[string]string{"texto": msg, "idioma": idioma})
	r, err := clienteWiki.Post(*wikiURL, "application/json", bytes.NewReader(b))
	if err != nil {
		return ""
	}
	defer r.Body.Close()
	var x struct{ Texto string }
	if json.NewDecoder(r.Body).Decode(&x) != nil || x.Texto == "" {
		return ""
	}
	return "\n\n[Referencia de Wikipedia (copia local; puede no venir al caso). Si responde la pregunta, usa sus datos en vez de tu memoria; si no viene al caso, ignórala. No la menciones:\n" + x.Texto + "]"
}

var reRelleno = regexp.MustCompile(`(?i)\b(hazme|haz|has|escribe|escr[ií]beme|redacta|crea|make|write|una?|an?|sobre|acerca|about|of|on|del?|de la|en (word|pdf)|in (word|pdf)|por favor|please)\b`)

var clienteWikiTema = &http.Client{Timeout: 8 * time.Second}

func notaWikiTema(msg, idioma string) string {
	if *wikiURL == "" {
		return ""
	}
	tema := strings.TrimSpace(reRelleno.ReplaceAllString(reMonografia.ReplaceAllString(msg, " "), " "))
	b, _ := json.Marshal(map[string]any{"texto": tema, "idioma": idioma, "k": 5, "largo": 1500, "hechos": true})
	r, err := clienteWikiTema.Post(*wikiURL, "application/json", bytes.NewReader(b))
	if err != nil {
		return ""
	}
	defer r.Body.Close()
	var x struct{ Texto string }
	if json.NewDecoder(r.Body).Decode(&x) != nil || x.Texto == "" {
		return ""
	}
	return "\n\n[Referencia de Wikipedia (copia local) para la monografía; usa sus datos y cita los artículos que uses. El tema es el que pidió la persona, con sus mismas palabras: si la referencia trata de otro tema o de uno más general, úsala solo como contexto y no cambies el tema:\n" + x.Texto +
		"\nFin de la referencia. El TEMA de la monografía es «" + tema + "», con esas palabras (el título lo dice); si es un término polémico, explica quién lo usa y por qué, con los hechos y las posturas.]"
}
