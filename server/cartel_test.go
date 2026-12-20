package main

import (
	"errors"
	"strings"
	"testing"
)

func TestRevisaCartel(t *testing.T) { // se queda la revision solo si es un cartel completo; si no, el original
	card := `<section class="tarjeta"><h2>x</h2><p>texto del bloque</p></section>`
	orig := "Aqui va:\n```html\n<!doctype html><div class=\"cartel\"><h1>A</h1>" + strings.Repeat(card, 4) + "</div>\n```\nListo."
	bien := "```html\n<!doctype html><div class=\"cartel\"><h1>A</h1>" + strings.Repeat(strings.Replace(card, "<p>", `<ul class="checks"><li>`, 1), 4) + "</div>\n```"
	pide := func(r string, err error) func([]*mensaje, int) (string, error) {
		return func(m []*mensaje, _ int) (string, error) {
			if !strings.Contains(m[0].Content, "Pedido del usuario: tema") || !strings.Contains(m[0].Content, "class=\"cartel\"><h1>A") {
				t.Error("la revision no recibe el pedido y el cartel")
			}
			return r, err
		}
	}
	if r := revisaCartel("tema", orig, pide(bien, nil)); !strings.Contains(r, `class="checks"`) || !strings.HasPrefix(r, "Aqui va:") || !strings.HasSuffix(r, "Listo.") {
		t.Error("no tomo la revision o perdio el texto de alrededor:", r)
	}
	for _, malo := range []string{"no se", "```html\n<div class=\"cartel\"><h1>A</h1></div>\n```", "```html\n<div class=\"cartel\">" + strings.Repeat(card, 4) + "<script>x</script></div>\n```"} {
		if revisaCartel("tema", orig, pide(malo, nil)) != orig {
			t.Error("tomo una revision mala:", malo)
		}
	}
	if revisaCartel("tema", orig, pide("", errors.New("caido"))) != orig {
		t.Error("con error debe quedar el original")
	}
	if revisaCartel("tema", "sin cartel", func([]*mensaje, int) (string, error) { t.Error("llamo sin cartel"); return "", nil }) != "sin cartel" {
		t.Error("cambio una respuesta sin cartel")
	}
}
