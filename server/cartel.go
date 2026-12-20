package main

import (
	"flag"
	"log"
	"regexp"
	"strings"
)

var revisaCarteles = flag.Bool("revisa_cartel", true, "segunda pasada de Bonsai sobre el cartel (cartel.go); false = sin revision, para medir")

var (
	reCartelResp = regexp.MustCompile(`(?s)` + "```html\\s*\\n(.*?class=[\"'][^\"']*\\bcartel\\b.*?)```")
	reTarjeta    = regexp.MustCompile(`class=["'][^"']*\btarjeta\b`)
)

const listaCartel = `Revisa este cartel de infografía como editor y devuélvelo corregido. Lista de cotejo, tarjeta por tarjeta y del cartel completo:
1. Cada tarjeta usa el TIPO que mejor muestra su contenido: cifras que se comparan → grafica (barras/columnas para comparar, lineas para años o tiempo, pastel o dona para partes de un todo); un proceso → ol class="pasos"; ventajas o puntos → ul class="checks"; dos opciones → vs; partes que se conectan → flujo con ramas; 1 a 3 cifras sueltas → datos; una idea → p corto. Cambia el tipo si otro lo muestra mejor.
2. El cartel cuenta el tema de principio a fin en un orden lógico (qué es → cómo funciona o por qué → datos → qué hacer → resumen), sin tarjetas repetidas ni que digan lo mismo, y con 4 a 7 tarjetas.
3. Datos ciertos y coherentes entre tarjetas (si una dice 30 % la otra no dice 40 % de lo mismo), fechas en orden cronológico; si un dato es aproximado, dilo; quita lo que no sea seguro.
4. Textos cortos y concretos en el idioma del pedido; títulos de tarjeta de 1 a 4 palabras; data-icono en inglés y que represente esa tarjeta.
5. Solo las clases del cartel, sin <style> ni JavaScript.
Responde SOLO con la página completa corregida dentro de un bloque ` + "```html" + `, sin explicar los cambios.`

// revisaCartel: la respuesta con el cartel revisado, o la misma si no hay cartel o la revision no sirve
func revisaCartel(pedido, resp string, llama func([]*mensaje, int) (string, error)) string {
	m := reCartelResp.FindStringSubmatchIndex(resp)
	if m == nil {
		return resp
	}
	orig := resp[m[2]:m[3]]
	q := listaCartel + "\n\nGuía de las piezas del cartel:" + notaCartel + "\n\nPedido del usuario: " + pedido + "\n\nCartel actual:\n```html\n" + orig + "```"
	r, err := llama([]*mensaje{{Role: "user", Content: q}}, MaxTokensCodigo)
	if err != nil {
		log.Printf("revisaCartel: %v", err)
		return resp
	}
	n := reCartelResp.FindStringSubmatch(r)
	if n == nil {
		log.Printf("revisaCartel: sin cartel en la revision : %s", deTexto(r))
		return resp
	}
	if len(n[1]) < len(orig)/2 || len(reTarjeta.FindAllString(n[1], -1)) < 3 || strings.Count(n[1], "<script") > strings.Count(orig, "<script") {
		log.Printf("revisaCartel: revision descartada (%d contra %d caracteres, %d tarjetas)", len(n[1]), len(orig), len(reTarjeta.FindAllString(n[1], -1)))
		return resp // ponytail: si la revision sale cortada o rara se queda el original; sin segundo intento
	}
	return resp[:m[2]] + n[1] + resp[m[3]:]
}
