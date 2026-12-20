package main

import (
	"fmt"
	"os"
	"strings"
	"testing"
)

func TestCiclado(t *testing.T) {
	var b strings.Builder
	for i := 0; b.Len() < 6000; i++ {
		fmt.Fprintf(&b, "const ripeStrawberry%sColor = '#%02x0000';\n", strings.Repeat("Shadow", 2+i/6), i%256)
	}
	if !ciclado(b.String()) {
		t.Fatal("no detecto el ciclo")
	}
	c, _ := os.ReadFile("ui/tactil.js")
	if u := string(c[:1400]); ciclado(u+u) || !ciclado(u+u+u) {
		t.Fatal("una carta repetida tres veces es ciclo; dos no")
	}
	for _, f := range []string{"ui/tactil.js", "ui/sonda.js", "ui/ajusta.js"} { // codigo normal: no es ciclo
		c, err := os.ReadFile(f)
		if err != nil {
			t.Fatal(err)
		}
		for i := 2500; i <= len(c); i += 500 {
			if ciclado(string(c[:i])) {
				t.Fatalf("%s: falso ciclo en %d", f, i)
			}
		}
	}
	if ciclado(strings.Repeat("x", 100)) {
		t.Fatal("texto corto")
	}
}

func TestPedidoDelJuegoYOtroJuego(t *testing.T) {
	h := "```html\n<canvas></canvas>\n```"
	ms := []*mensaje{{Role: "user", Content: "hola"}, {Role: "assistant", Content: "hola"}, {Role: "user", Content: "haz un juego de una nave"}, {Role: "assistant", Content: h},
		{Role: "user", Content: "la nave no se mueve"}, {Role: "assistant", Content: h}}
	if p := pedidoDelJuego(ms, 5, "la nave no se mueve"); p != "haz un juego de una nave" {
		t.Fatal(p)
	}
	if p := pedidoDelJuego(ms[:2], 1, "hola"); p != "hola" {
		t.Fatal(p)
	}
	nave := `sprite("spaceship") sprite("asteroid") sprite('star')`
	if !otroJuego(nave, `sprite("farmer") sprite("carrot") sprite("spaceship")`) || otroJuego(nave, `sprite("spaceship") sprite("star")`) || otroJuego(`sprite("a")`, "") {
		t.Fatal("otroJuego")
	}
}

func TestGuardadaComo(t *testing.T) {
	a := &archivoConv{N: 3, Nombre: "juego.html"}
	if g := guardadaComo("en", a); g != "\n\nI saved the corrected version as #3 juego.html." {
		t.Fatal(g)
	}
	if g := guardadaComo("", a); g != "\n\nGuardé la versión corregida como #3 juego.html." {
		t.Fatal(g)
	}
}
