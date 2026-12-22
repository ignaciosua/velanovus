package main

import (
	"context"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

// Si el modelo falla, se dice por qué: ni una respuesta en blanco ni un «500».
func TestErrorDelModelo(t *testing.T) {
	lleno := `{"error":{"code":500,"message":"decode() failed: vk::Device::allocateMemory: ErrorOutOfDeviceMemory","type":"server_error"}}`
	antes := *llmURL
	defer func() { *llmURL = antes }()
	for i, c := range []struct {
		codigo       int
		cuerpo, dice string
	}{
		{500, lleno, sinMemoria},
		{200, "data: " + lleno + "\n\n", sinMemoria},
		{400, `{"error":{"message":"the request exceeds the available context size"}}`, "exceeds the available context"},
		{502, "<html>", "502"},
	} {
		s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.WriteHeader(c.codigo)
			io.WriteString(w, c.cuerpo)
		}))
		*llmURL = s.URL
		pide := []*mensaje{{Role: "system", Content: "x"}, {Role: "user", Content: "hola"}}
		toks := make(chan string, 8)
		if _, err := flujo(context.Background(), pide, 50, false, "", toks, false); err == nil || !strings.Contains(err.Error(), c.dice) {
			t.Errorf("%d, chat: %v", i, err)
		}
		if _, _, err := pideAgente(context.Background(), pide, nil); c.codigo != 200 && (err == nil || !strings.Contains(err.Error(), c.dice)) {
			t.Errorf("%d, agente: %v", i, err)
		}
		s.Close()
	}
}
