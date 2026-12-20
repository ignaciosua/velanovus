package main

import "testing"

func TestUsuarioPrevio(t *testing.T) {
	c := &conversacion{Mensajes: []*mensaje{{Role: "user", Content: "que dice el articulo 36 en mexico"}, {Role: "assistant", Content: "¿De qué ley?"},
		{Role: "user", Content: "oculto", oculto: true}, {Role: "user", Content: "de la constitucion"}}}
	if p := usuarioPrevios(c, 2); len(p) != 1 || p[0] != "que dice el articulo 36 en mexico" {
		t.Fatal(p)
	}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: "¿y el 37?"})
	if p := usuarioPrevios(c, 2); len(p) != 2 || p[0] != "que dice el articulo 36 en mexico" || p[1] != "de la constitucion" { // del mas viejo al mas reciente
		t.Fatal(p)
	}
	if len(usuarioPrevios(&conversacion{Mensajes: []*mensaje{{Role: "user", Content: "hola"}}}, 2)) != 0 {
		t.Fatal("sin turno anterior")
	}
}
