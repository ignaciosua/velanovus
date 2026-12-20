package main

import (
	"encoding/json"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestModoEscolar(t *testing.T) {
	viejo := *dirAPI
	defer func() { *dirAPI = viejo }()
	*dirAPI = t.TempDir()
	pide := func(cuerpo string) map[string]bool {
		m := "GET"
		if cuerpo != "" {
			m = "POST"
		}
		q := httptest.NewRequest(m, "/v1/privacidad", strings.NewReader(cuerpo))
		q.Header.Set("X-Cliente", "nina")
		w := httptest.NewRecorder()
		privacidadHTTP(w, q)
		var r map[string]bool
		json.NewDecoder(w.Body).Decode(&r)
		return r
	}
	if r := pide(""); r["escolar"] || !r["entrenar"] {
		t.Fatalf("de entrada: %v", r)
	}
	if r := pide(`{"escolar": true}`); !r["escolar"] || r["entrenar"] {
		t.Fatalf("encender el modo escolar apaga el entrenamiento: %v", r)
	}
	if r := pide(`{"entrenar": true}`); r["entrenar"] || !r["escolar"] {
		t.Fatalf("en modo escolar no se vuelve a entrenar, y entrenar no toca el modo: %v", r)
	}
	if r := pide(`{"escolar": false}`); r["escolar"] || r["entrenar"] {
		t.Fatalf("apagarlo no enciende el entrenamiento: %v", r)
	}
	if r := pide(`{"entrenar": true}`); !r["entrenar"] {
		t.Fatalf("fuera del modo escolar se puede entrenar: %v", r)
	}
	if notaEscolarPara(false) != "" || !strings.Contains(notaEscolarPara(true), "MODO ESCOLAR") || !strings.Contains(notaEscolar, "adulto de confianza") {
		t.Error("nota")
	}
}
