package main

import (
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestIPCliente(t *testing.T) {
	r := httptest.NewRequest("POST", "/v1/chat", nil)
	r.RemoteAddr = "192.0.2.1:5555"
	r.Header.Set("X-Forwarded-For", "1.1.1.1, 200.1.2.3")
	if g := ipCliente(r); g != "200.1.2.3" {
		t.Fatalf("por el tunel: %q", g)
	}
	r.RemoteAddr = "198.51.100.9:5555"
	if g := ipCliente(r); g != "198.51.100.9" {
		t.Fatalf("XFF de quien no es el droplet: %q", g)
	}
}

func TestVentana(t *testing.T) {
	v := &ventana{n: map[string]int{}}
	t0 := time.Now()
	for i := 0; i < 3; i++ {
		if !v.permite("a", "POST /v1/chat", 3, t0) {
			t.Fatal("dentro del limite")
		}
	}
	if v.permite("a", "POST /v1/chat", 3, t0) || !v.permite("b", "POST /v1/chat", 3, t0) || !v.permite("a", "POST /v1/voz", 3, t0) {
		t.Fatal("el limite es por IP y por ruta")
	}
	if !v.permite("a", "POST /v1/chat", 3, t0.Add(time.Minute)) {
		t.Fatal("al minuto se reinicia")
	}
}

func TestPorIP(t *testing.T) {
	limites = &ventana{n: map[string]int{}}
	h := porIP(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(200) }))
	pide := func(remota, ruta string) int {
		r := httptest.NewRequest("POST", ruta, nil)
		r.RemoteAddr = remota
		r.Header.Set("X-Forwarded-For", "200.1.2.3")
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w.Code
	}
	for i := 0; i < limitePorMinuto["POST /v1/sesion"]; i++ {
		pide("192.0.2.1:1", "/v1/sesion")
	}
	if c := pide("192.0.2.1:1", "/v1/sesion"); c != 429 {
		t.Fatalf("pasado el limite: %d", c)
	}
	if c := pide("127.0.0.1:1", "/v1/sesion"); c != 200 {
		t.Fatalf("este equipo no se limita: %d", c)
	}
	if c := pide("192.0.2.1:1", "/v1/estado"); c != 200 {
		t.Fatalf("rutas sin limite: %d", c)
	}
}
