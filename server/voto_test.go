package main

import (
	"os"
	"strings"
	"testing"
)

func TestPideVotoJS(t *testing.T) {
	viejo := *votoJS
	defer func() { *votoJS = viejo }()
	if *votoJS = 1; pideVotoJS("una función slug(t) en JavaScript", "```js\nf\n```") {
		t.Fatal("con -voto_js 1 no se vota")
	}
	*votoJS = 3
	js := "Aqui:\n```javascript\nfunction slug(t){return t}\n```"
	for _, c := range []struct {
		pedido, resp string
		si           bool
	}{
		{"Necesito una función slug(texto) en JavaScript", js, true},
		{"hazme en js una funcion que sume", js, true},
		{"funcion en node para leer un json", "```js\nconst f=1\n```", true},
		{"hazme una función en Python", "```python\ndef f(): pass\n```", false},
		{"haz una calculadora en javascript", "```html\n<script>let a</script>\n```", false},
		{"en javascript formatea fechas", "```html\n<html></html>\n```\n```js\nf()\n```", false}, // trae pagina: es simulacion
		{"explicame que es javascript", "JavaScript es un lenguaje…", false},
	} {
		if g := pideVotoJS(c.pedido, c.resp); g != c.si {
			t.Errorf("%q: %v", c.pedido, g)
		}
	}
}

func TestFaltanNombres(t *testing.T) {
	if f := faltanNombres("Función en JS agrupaPor(arreglo, clave) que...", "function agruparPor(a, k) {}"); len(f) != 1 || f[0] != "agrupaPor" {
		t.Fatal(f)
	}
	for _, cod := range []string{"function agrupaPor(a,k){}", "const agrupaPor = (a, k) => {}", "let agrupaPor = function(a){}", "var agrupaPor=async function(){}", "class agrupaPor {}"} {
		if f := faltanNombres("agrupaPor(arreglo, clave)", cod); len(f) != 0 {
			t.Errorf("%q: %v", cod, f)
		}
	}
	if f := faltanNombres("sin llamadas en el pedido", "function x(){}"); len(f) != 0 {
		t.Fatal(f)
	}
}

func TestLlamadasPrueba(t *testing.T) {
	ll := llamadasPrueba("Claro:\n```json\n[\"slug('Hola')\", \"slug('')\", \"\", \"" + strings.Repeat("x", 400) + "\"]\n```")
	if len(ll) != 2 || ll[0] != "slug('Hola')" {
		t.Fatal(ll)
	}
	if llamadasPrueba("no hay lista") != nil || llamadasPrueba("[1, 2]") != nil {
		t.Fatal("sin lista de textos no hay llamadas")
	}
}

func TestVotoCambiaLaRespuesta(t *testing.T) { // POST /v1/voto: se guarda la version que eligio el navegador, solo del mismo cliente
	d := t.TempDir()
	*dirAPI, *dirReg = d, d
	defer os.RemoveAll(d)
	c := &conversacion{ID: "cvoto", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "slug(t) en js"}, {Role: "assistant", Content: "v0", uid: "m1"}}}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	votos.Store("m1", []string{"v0", "v1", "v2"})
	if w := pideComo("beto", "POST", "/v1/voto", `{"conversacion":"cvoto","mid":"m1","indice":2}`, votoHTTP, nil); w.Code != 404 || c.Mensajes[1].Content != "v0" {
		t.Fatal("otro cliente no cambia nada", w.Code)
	}
	if w := pideComo("ana", "POST", "/v1/voto", `{"conversacion":"cvoto","mid":"m1","indice":5}`, votoHTTP, nil); w.Code != 404 {
		t.Fatal("indice fuera de rango", w.Code)
	}
	if w := pideComo("ana", "POST", "/v1/voto", `{"conversacion":"cvoto","mid":"m1","indice":2}`, votoHTTP, nil); w.Code != 200 || c.Mensajes[1].Content != "v2" {
		t.Fatal(w.Code, c.Mensajes[1].Content)
	}
}

func TestPideFuncionJS(t *testing.T) {
	for m, si := range map[string]bool{
		"Haz unicosPor(arreglo, clave) en javascript que quite repetidos":                 true,
		"Escribe formatoReloj(segundos) en javascript: 3723 -> '01:02:03'":                true, // nombre( tambien es funcion
		"Necesito una función slug(texto) en JavaScript":                                  true,
		"Hazme una clase Pila en JS con push y pop":                                       true,
		"haz una calculadora en javascript":                                               false,
		"crea un juego en javascript de naves":                                            false,
		"una función en javascript que dibuje un círculo en un canvas":                    false,
		"haz una página con un botón que cuente clics, la función en javascript separada": false,
		"una función en Python que sume":                                                  false,
	} {
		if g := pideFuncionJS(m); g != si {
			t.Errorf("%q: %v", m, g)
		}
	}
	if pideHTML("Necesito una función slug(texto) en JavaScript que quite acentos") {
		t.Fatal("una funcion de JS no es una pagina")
	}
}

func TestConAlias(t *testing.T) { // Bonsai escribe agruparPor cuando se pidio agrupaPor: se agrega el alias, no se pierde la version
	r := "Listo:\n```js\nfunction agruparPor(a, k) { return {} }\n```\nUso: agruparPor(x)"
	g := conAlias("Función en JS agrupaPor(arreglo, clave)", r)
	if !strings.Contains(g, "const agrupaPor = agruparPor;") || len(faltanNombres("agrupaPor(", codigoJS(g))) != 0 || !strings.HasSuffix(g, "```\nUso: agruparPor(x)") {
		t.Fatal(g)
	}
	if conAlias("haz sumaTodo(lista) en js", "```js\nfunction promedio(l){}\n```") != "```js\nfunction promedio(l){}\n```" {
		t.Fatal("un nombre muy distinto no se inventa")
	}
	if distancia("agrupapor", "agruparpor") != 1 || distancia("", "abc") != 3 {
		t.Fatal("distancia")
	}
}
