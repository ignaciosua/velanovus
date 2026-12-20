package main

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"sync"
	"testing"
)

func TestRazonar(t *testing.T) {
	antes, antesP := chatBonsai, chatPiensa
	defer func() { chatBonsai, chatPiensa = antes, antesP }()
	chatBonsai, chatPiensa = true, false
	var mu sync.Mutex
	var piensa []bool
	var temp float64
	l := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		b, _ := io.ReadAll(r.Body)
		var q map[string]any
		json.Unmarshal(b, &q)
		if q["stream"] == true {
			k, _ := q["chat_template_kwargs"].(map[string]any)
			mu.Lock()
			piensa = append(piensa, k["enable_thinking"] == true)
			temp, _ = q["temperature"].(float64)
			mu.Unlock()
			io.WriteString(w, "data: {\"choices\":[{\"delta\":{\"content\":\"Hola.\"}}]}\n\ndata: [DONE]\n\n")
			return
		}
		json.NewEncoder(w).Encode(map[string]any{"choices": []any{map[string]any{"message": map[string]any{"content": "ok"}}}})
	}))
	defer l.Close()
	*llmURL = l.URL
	w := trabajadorFalso()
	defer w.Close()
	*trabajador = w.URL
	tokSistema = tokens(sistema)
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	for _, rz := range []bool{false, true} {
		piensa = nil
		b, _ := json.Marshal(map[string]any{"mensaje": "cual es la capital de Australia", "max_tokens": 256, "razonar": rz})
		req, _ := http.NewRequest("POST", srv.URL+"/v1/chat", bytes.NewReader(b))
		req.Header.Set("X-Cliente", "rz")
		r, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		leeSSE(t, r.Body)
		r.Body.Close()
		if len(piensa) == 0 || piensa[0] != rz {
			t.Errorf("razonar=%v: enable_thinking en los pedidos = %v", rz, piensa)
		}
		if rz && temp != 0.6 {
			t.Errorf("razonar: temperatura %v, se espera 0.6", temp)
		}
	}
}

func TestTempPiensa(t *testing.T) {
	if tempPiensa(false, false) != 0 || tempPiensa(true, false) != 0.6 || tempPiensa(false, true) != 1.0 || tempPiensa(true, true) != 0.6 {
		t.Error("tempPiensa")
	}
}
