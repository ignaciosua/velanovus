package main

import (
	"net"
	"net/http"
	"testing"
	"time"
)

// escuchaEn atiende en todas las direcciones dadas, y devuelve el error de la primera que no puede abrir.
func TestEscuchaEnVarias(t *testing.T) {
	libre := func() string { l, _ := net.Listen("tcp", "127.0.0.1:0"); d := l.Addr().String(); l.Close(); return d }
	a, b := libre(), libre()
	h := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("ok")) })
	go escuchaEn([]string{a, " " + b}, h)
	for _, d := range []string{a, b} {
		var err error
		for i := 0; i < 50; i++ {
			var r *http.Response
			if r, err = http.Get("http://" + d); err == nil {
				r.Body.Close()
				break
			}
			time.Sleep(20 * time.Millisecond)
		}
		if err != nil {
			t.Fatalf("no atiende en %s: %v", d, err)
		}
	}
	if err := escuchaEn([]string{a}, h); err == nil { // ya ocupada
		t.Fatal("esperaba error al repetir una direccion ocupada")
	}
}
