package main

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestCodigoOtroDispositivo(t *testing.T) {
	defer func(c []byte) { clave = c }(clave) // la clave de pruebas de las demas
	clave = []byte("otra clave de pruebas de 32 bytes")[:32]
	w := pideComo("u7", "POST", "/v1/sesion/codigo", "", codigoSesionHTTP, nil)
	var r struct{ Codigo string }
	json.Unmarshal(w.Body.Bytes(), &r)
	if len(r.Codigo) != 8 || strings.ContainsAny(r.Codigo, "0O1IL") {
		t.Fatalf("codigo: %q", r.Codigo)
	}
	w2 := pideComo("u7", "POST", "/v1/sesion/codigo", "", codigoSesionHTTP, nil) // el segundo reemplaza al primero
	var r2 struct{ Codigo string }
	json.Unmarshal(w2.Body.Bytes(), &r2)
	if x := pideComo("u8", "POST", "/v1/sesion/canjea", `{"codigo":"`+r.Codigo+`"}`, canjeaCodigoHTTP, nil); x.Code != 404 {
		t.Fatalf("el codigo viejo sigue valiendo: %d", x.Code)
	}
	cod := strings.ToLower(r2.Codigo[:4]) + "-" + r2.Codigo[4:] // como lo escribe una persona
	x := pideComo("u8", "POST", "/v1/sesion/canjea", `{"codigo":"`+cod+`"}`, canjeaCodigoHTTP, nil)
	if x.Code != 200 || verifica(strings.SplitN(strings.SplitN(x.Header().Get("Set-Cookie"), "=", 2)[1], ";", 2)[0]) != "u7" {
		t.Fatalf("canje: %d %s", x.Code, x.Header().Get("Set-Cookie"))
	}
	if x := pideComo("u9", "POST", "/v1/sesion/canjea", `{"codigo":"`+r2.Codigo+`"}`, canjeaCodigoHTTP, nil); x.Code != 404 {
		t.Fatalf("se pudo usar dos veces: %d", x.Code)
	}
}
