package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestConFuncionCorregida(t *testing.T) { // la correccion cambia solo el ultimo bloque js; si Bonsai lo reescribe completo, se usa; si no encaja, nada
	resp := "Aqui va:\n```js\nfunction rango(a,b){return []}\n```\nUso: rango(5)"
	r, ok := conFuncionCorregida(resp, "Faltaba el caso de un argumento.\n<<<<<<< BUSCA\nfunction rango(a,b){return []}\n=======\nfunction rango(a,b){return [0]}\n>>>>>>> REEMPLAZA")
	if !ok || r != "Aqui va:\n```js\nfunction rango(a,b){return [0]}\n```\nUso: rango(5)" {
		t.Fatalf("%v %q", ok, r)
	}
	if r, ok := conFuncionCorregida(resp, "Toda nueva:\n```js\nconst rango = () => [1]\n```"); !ok || !strings.Contains(r, "```js\nconst rango = () => [1]\n```\nUso") {
		t.Fatalf("completa: %v %q", ok, r)
	}
	if _, ok := conFuncionCorregida(resp, "<<<<<<< BUSCA\nno existe\n=======\nx\n>>>>>>> REEMPLAZA"); ok {
		t.Fatal("un bloque que no encaja no se aplica")
	}
}

func TestPideArnes(t *testing.T) {
	js := "```js\nfunction f(){}\n```"
	if !pideArnes("hazme slug(texto) en javascript", js) || pideArnes("haz un juego en javascript", "```html\n<html></html>\n```") || pideArnes("hazme slug(texto) en python", js) {
		t.Fatal("solo funciones de JavaScript con su bloque js")
	}
}

func TestCorrigeFuncionHTTP(t *testing.T) { // /v1/simulacion {funcion: true}: Bonsai recibe el error del arnes y la respuesta se reemplaza
	viejo := corrigeHTML
	defer func() { corrigeHTML = viejo }()
	var vio string
	corrigeHTML = func(ms []*mensaje, maxTok int) (string, error) {
		vio = ms[len(ms)-1].Content
		return "Ahora cuenta desde 0.\n<<<<<<< BUSCA\nfunction rango(a,b){return []}\n=======\nfunction rango(a,b){if(b===undefined){b=a;a=0}const r=[];for(let i=a;i<b;i++)r.push(i);return r}\n>>>>>>> REEMPLAZA", nil
	}
	c := &conversacion{ID: "arnes1", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "rango(inicio, fin) en JS: rango(5) = [0,1,2,3,4]"}, {Role: "assistant", Content: "```js\nfunction rango(a,b){return []}\n```", uid: "m1"}}}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	req, _ := http.NewRequest("POST", srv.URL+"/v1/simulacion", strings.NewReader(`{"conversacion":"arnes1","funcion":true,"error":"rango(5) dio [] y el pedido dice [0,1,2,3,4]"}`))
	req.Header.Set("X-Cliente", "ana")
	r, err := http.DefaultClient.Do(req)
	if err != nil || r.StatusCode != 200 {
		t.Fatal(err, r.StatusCode)
	}
	if !strings.Contains(vio, "rango(5) dio []") || !strings.Contains(vio, "BUSCA") || !strings.Contains(c.Mensajes[1].Content, "b=a;a=0") || c.Mensajes[1].uid != "m1" {
		t.Fatalf("%q\n%q", vio, c.Mensajes[1].Content)
	}
}

func TestArreglaNombre(t *testing.T) {
	c := "function aplanaArreglo(a, p) {\n  return a.flatMap(x => Array.isArray(x) && p > 0 ? aplanarArreglo(x, p - 1) : [x]);\n}"
	r, ok := arreglaNombre(c, "aplanaArreglo([1], 1) lanzó ReferenceError: aplanarArreglo is not defined")
	if !ok || strings.Contains(r, "aplanarArreglo") || strings.Count(r, "aplanaArreglo") != 2 {
		t.Fatalf("%v %q", ok, r)
	}
	cir := strings.Replace(c, "aplanarArreglo", "apланаArreglo", 1)
	if r, ok := arreglaNombre(cir, "ReferenceError: apланаArreglo is not defined"); !ok || strings.Contains(r, "ланa") || strings.Count(r, "aplanaArreglo") != 2 {
		t.Fatalf("cirilico: %v %q", ok, r)
	}
	if _, ok := arreglaNombre("function titulo(t){ return pequenas.has(t) }", "ReferenceError: pequenas is not defined"); ok {
		t.Fatal("nada parecido definido (falta declararla): eso lo corrige Bonsai")
	}
}

func TestCorrigeFuncionCompletaSiNoEncaja(t *testing.T) {
	viejo := corrigeHTML
	defer func() { corrigeHTML = viejo }()
	n := 0
	corrigeHTML = func(ms []*mensaje, _ int) (string, error) {
		n++
		if n == 1 {
			return "<<<<<<< BUSCA\nconst otraCosaQueNoEsta = 42;\n=======\nconst x = 1;\n>>>>>>> REEMPLAZA", nil // no esta en el codigo
		}
		if !strings.Contains(ms[len(ms)-1].Content, "COMPLETA") {
			t.Error("la segunda pide la funcion completa")
		}
		return "Listo:\n```js\nfunction rango(a){return [0]}\n```", nil
	}
	c := &conversacion{ID: "arnes2", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "rango(n) en JS"}, {Role: "assistant", Content: "```js\nfunction rango(a,b){return []}\n```"}}}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	req, _ := http.NewRequest("POST", srv.URL+"/v1/simulacion", strings.NewReader(`{"conversacion":"arnes2","funcion":true,"error":"rango(1) dio []"}`))
	req.Header.Set("X-Cliente", "ana")
	if r, err := http.DefaultClient.Do(req); err != nil || r.StatusCode != 200 || n != 2 || c.Mensajes[1].Content != "```js\nfunction rango(a){return [0]}\n```" {
		t.Fatalf("%v %d %q", err, n, c.Mensajes[1].Content)
	}
}
