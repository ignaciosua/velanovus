package main

import (
	"io"
	"net"
	"net/http"
	"strings"
	"testing"
	"time"
)

// El servicio aparece 1.5 s despues de la peticion (como el trabajador al reiniciarse): la API espera y manda el mismo cuerpo
func TestEsperaReinicio(t *testing.T) {
	l, _ := net.Listen("tcp", "127.0.0.1:0")
	dir := l.Addr().String()
	l.Close()
	go func() {
		time.Sleep(1500 * time.Millisecond)
		l2, err := net.Listen("tcp", dir)
		if err != nil {
			return
		}
		http.Serve(l2, http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { b, _ := io.ReadAll(r.Body); w.Write(b) }))
	}()
	c := &http.Client{Transport: reintenta{http.DefaultTransport}}
	r, err := c.Post("http://"+dir+"/tarea", "application/json", strings.NewReader(`{"x":1}`))
	if err != nil {
		t.Fatal(err)
	}
	b, _ := io.ReadAll(r.Body)
	if string(b) != `{"x":1}` {
		t.Fatalf("cuerpo: %q", b)
	}
	viejo := esperaReinicio
	esperaReinicio = 0 // sin espera: falla en seguida (lo que usan las pruebas sin trabajador)
	defer func() { esperaReinicio = viejo }()
	l3, _ := net.Listen("tcp", "127.0.0.1:0")
	d3 := l3.Addr().String()
	l3.Close()
	if _, err := c.Get("http://" + d3 + "/salud"); err == nil {
		t.Fatal("sin servicio debe fallar")
	}
}
