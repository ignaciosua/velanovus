package main

import (
	"flag"
	"fmt"
	"log"
	"net/http"
	"regexp"
	"strings"
	"time"
)

var arnesJS = flag.Bool("arnes_js", true, "probar en el navegador las funciones de JavaScript contra los ejemplos del pedido y corregirlas (api/ui/arnes.js)")

func pideArnes(pedido, resp string) bool {
	return *arnesJS && reJS.MatchString(pedido) && !pideHTML(pedido) && reBloqueJS.MatchString(resp) && !strings.Contains(resp, "```html")
}

const notaCorrigeFuncion = "Probé tu código y falló: %s. Corrígelo cambiando SOLO los renglones necesarios: NO lo reescribas completo. " +
	"Devuelve únicamente los cambios, en uno o más bloques con este formato exacto:\n<<<<<<< BUSCA\n(renglones completos copiados EXACTOS del código actual, " +
	"los mínimos para que sean únicos)\n=======\n(los renglones nuevos)\n>>>>>>> REEMPLAZA\nAntes de los bloques, una frase de lo que corregiste; después, nada más."

// conFuncionCorregida: la respuesta con el ultimo bloque js cambiado por los bloques de la correccion (o por el bloque js completo si Bonsai
// la reescribio); ok=false si no se pudo aplicar
func conFuncionCorregida(resp, corr string) (string, bool) {
	ms := reBloqueJS.FindAllStringSubmatchIndex(resp, -1)
	if len(ms) == 0 {
		return "", false
	}
	m := ms[len(ms)-1]
	cod, ok := aplicaBloques(resp[m[2]:m[3]], corr)
	if !ok && !strings.Contains(corr, "<<<<<<<") {
		if nuevo := codigoJS(corr); nuevo != "" { // la escribio completa de todos modos: se usa
			cod, ok = strings.TrimRight(nuevo, "\n")+"\n", true
		}
	}
	if !ok {
		return "", false
	}
	return resp[:m[2]] + cod + resp[m[3]:], true
}

const notaCorrigeFuncionCompleta = "Probé tu código y falló: %s. Corrígelo y escribe la función COMPLETA corregida en un solo bloque ```js. " +
	"Antes del bloque, una frase de lo que corregiste."

var cirilico = strings.NewReplacer("а", "a", "б", "b", "в", "v", "г", "g", "д", "d", "е", "e", "з", "z", "и", "i", "й", "i", "к", "k", "л", "l", "м", "m",
	"н", "n", "о", "o", "п", "p", "р", "r", "с", "s", "т", "t", "у", "u", "ф", "f", "х", "h", "А", "A", "Е", "E", "О", "O", "Р", "P", "С", "C", "Т", "T", "Н", "H", "К", "K", "М", "M")

var reNoDefinido = regexp.MustCompile(`([\p{L}_$][\p{L}\p{N}_$]*) is not defined`)

func arreglaNombre(codigo, error string) (string, bool) {
	m := reNoDefinido.FindStringSubmatch(error)
	if m == nil {
		return "", false
	}
	x := m[1]
	for _, d := range reDefJS.FindAllStringSubmatch(codigo, -1) {
		if y := d[1]; y != x && len(y) >= 5 && distancia(strings.ToLower(cirilico.Replace(x)), strings.ToLower(y)) <= 2 {
			re := regexp.MustCompile(`(^|[^\p{L}\p{N}_$])` + regexp.QuoteMeta(x) + `([^\p{L}\p{N}_$]|$)`)
			return re.ReplaceAllString(codigo, "${1}"+y+"${2}"), true
		}
	}
	return "", false
}

// corrigeFuncion: /v1/simulacion con funcion=true (con c.mu tomado). n: la ultima respuesta
func corrigeFuncion(w http.ResponseWriter, c *conversacion, n int, error, cli, id string, rev int) {
	resp := c.Mensajes[n].Content
	if !reBloqueJS.MatchString(resp) || strings.TrimSpace(error) == "" {
		jsonResp(w, 409, map[string]string{"error": "la ultima respuesta no tiene una funcion de JavaScript"})
		return
	}
	todos := c.todos()
	ms := []*mensaje{todos[0]}
	pedido := ""
	for i := n - 1; i >= 0; i-- {
		if c.Mensajes[i].Role == "user" {
			ms, pedido = append(ms, c.Mensajes[i]), c.Mensajes[i].Content
			break
		}
	}
	ms = append(ms, c.Mensajes[n], &mensaje{Role: "user", Content: fmt.Sprintf(notaCorrigeFuncion, recorta(error, 800))})
	t0 := time.Now()
	nuevo, ok, modo := "", false, "nombre"
	if bs := reBloqueJS.FindAllStringSubmatchIndex(resp, -1); len(bs) > 0 {
		b := bs[len(bs)-1]
		if cod, si := arreglaNombre(resp[b[2]:b[3]], error); si {
			nuevo, ok = resp[:b[2]]+cod+resp[b[3]:], true
		} else if cod, si := arreglaDeclaracionJS(resp[b[2]:b[3]], error); si {
			nuevo, ok, modo = resp[:b[2]]+cod+resp[b[3]:], true, "declaracion"
		}
	}
	if !ok {
		modo = "bloques"
		if corr, err := corrigeHTML(ms, 2048); err == nil {
			nuevo, ok = conFuncionCorregida(resp, corr)
		}
	}
	if !ok { // los bloques no encajaron: una funcion es corta, se pide completa (las simulaciones hacen lo mismo)
		modo = "completa"
		ms[len(ms)-1] = &mensaje{Role: "user", Content: fmt.Sprintf(notaCorrigeFuncionCompleta, recorta(error, 800))}
		if corr, err := corrigeHTML(ms, 2048); err == nil {
			nuevo, ok = conFuncionCorregida(resp, corr)
		}
	}
	if ok {
		nuevo = conAlias(pedido, nuevo)
	} else {
		modo = "fallo"
	}
	log.Printf("arnes js: corrige (%s) en %.1f s", modo, time.Since(t0).Seconds())
	registra("correcciones-"+time.Now().Format("2006-01-02")+".jsonl", map[string]any{"cliente": cli, "conversacion": id, "rev": rev, "tipo": "funcion_js",
		"error": recorta(error, 600), "modo": modo,
		"s":      time.Since(t0).Round(100 * time.Millisecond).Seconds(),
		"pedido": recorta(pedido, 600), "codigo": corta(codigoJS(nuevo), 4000)})
	if !ok {
		jsonResp(w, 502, map[string]string{"error": "no se pudo corregir"})
		return
	}
	c.Mensajes[n] = &mensaje{Role: "assistant", Content: nuevo, tokens: tokens(nuevo), uid: c.Mensajes[n].uid}
	c.guarda()
	jsonResp(w, 200, map[string]any{"texto": nuevo})
}
