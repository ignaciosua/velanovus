package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestPideDato(t *testing.T) {
	si := []string{"¿cuál es la capital de Nayarit?", "quien fue Benito Juárez", "¿en qué año cayó Tenochtitlan?", "who was Nikola Tesla?"}
	no := []string{"hola", "haz un juego de naves", "¿cuál es el clima en Puebla?", "función en JS que sume", "¿a cómo está el dólar?", "genera una imagen de un gato", strings.Repeat("quién ", 80)}
	for _, m := range si {
		if !pideDato(m) {
			t.Errorf("deberia pedir dato: %q", m)
		}
	}
	for _, m := range no {
		if pideDato(m) {
			t.Errorf("no deberia pedir dato: %q", m)
		}
	}
}

func TestNotaWikiFallaSinRomper(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`{"texto":"### Nayarit\nCapital: Tepic."}`))
	}))
	defer srv.Close()
	viejo := *wikiURL
	defer func() { *wikiURL = viejo }()
	*wikiURL = srv.URL
	if n := notaWiki("¿cuál es la capital de Nayarit?", "es"); !strings.Contains(n, "Tepic") {
		t.Fatal("sin la referencia:", n)
	}
	if n := notaWiki("hola", "es"); n != "" {
		t.Fatal("charla no lleva referencia")
	}
	*wikiURL = "http://127.0.0.1:1/nada"
	if n := notaWiki("¿quién fue Juárez?", "es"); n != "" {
		t.Fatal("si el servicio no responde, sin referencia")
	}
}
