package main

import "testing"

func TestCambiaDibujo(t *testing.T) {
	faro := listaArchivos([]*archivoConv{{N: 1, Nombre: "faro.png", Tipo: "imagen", Origen: "genera_imagen", Nota: "1024x1024 px, colores: rojo 40%"}})
	nota := listaArchivos([]*archivoConv{{N: 1, Nombre: "faro.png", Tipo: "imagen", Origen: "genera_imagen"}, {N: 2, Nombre: "nota.mp3", Tipo: "audio", Origen: "subido"}})
	for _, c := range []struct {
		antes, m, lista string
		quiere          bool
	}{
		{"", "que el faro sea azul", faro, true}, {"", "ahora que sea de noche", faro, true}, {"", "make it night", faro, true},
		{"", "¿qué es un faro?", faro, false}, {"", "que es un faro", faro, false}, {"", "gracias", faro, false},
		{"", "que el faro sea azul", "", false}, {"", "que sea más corto", nota, false},
		{"```html\n<b>hola</b>\n```", "que el fondo sea azul", faro, false},
	} {
		ms := []*mensaje{{Role: "system"}, {Role: "assistant", Content: c.antes}, {Role: "user", Content: c.m}}
		if got := cambiaDibujo(ms, c.lista); got != c.quiere {
			t.Errorf("%q: %v, quiero %v", c.m, got, c.quiere)
		}
	}
}
