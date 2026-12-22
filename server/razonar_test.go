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
	chatBonsai, chatPiensa = true, true
	var mu sync.Mutex
	var piensa []bool
	var ult map[string]any
	modelo := "Ternary-Bonsai-2.5-27B-Q2_0.gguf"
	l := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/v1/models" {
			json.NewEncoder(w).Encode(map[string]any{"data": []any{map[string]any{"id": "/modelos/" + modelo}}})
			return
		}
		b, _ := io.ReadAll(r.Body)
		var q map[string]any
		json.Unmarshal(b, &q)
		if q["stream"] == true {
			k, _ := q["chat_template_kwargs"].(map[string]any)
			mu.Lock()
			piensa = append(piensa, k["enable_thinking"] == true)
			ult = q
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
	si, no := true, false
	for _, c := range []struct {
		modelo                string
		razonar               *bool
		voz, piensa           bool
		temp, topP, presencia float64
	}{
		{"Ternary-Bonsai-2.5-27B-Q2_0.gguf", nil, false, true, 1, 0.95, 0}, // sin decir nada, razona
		{"Ternary-Bonsai-2-4B-Q2_0.gguf", &si, false, true, 1, 0.95, 1},
		{"Ternary-Bonsai-2-4B-Q2_0.gguf", &no, false, false, 0.7, 0.8, 1.5},
		{"Ternary-Bonsai-2.5-27B-Q2_0.gguf", nil, true, true, 1, 0.95, 0}, // hablando, también
		{"otro-modelo.gguf", nil, false, false, 0.3, 0, 0},                // sus ajustes no son los de Bonsai
	} {
		piensa, modelo, modeloVisto.nombre = nil, c.modelo, ""
		p := map[string]any{"mensaje": "cual es la capital de Australia", "max_tokens": 256, "voz": c.voz}
		if c.razonar != nil {
			p["razonar"] = *c.razonar
		}
		b, _ := json.Marshal(p)
		req, _ := http.NewRequest("POST", srv.URL+"/v1/chat", bytes.NewReader(b))
		req.Header.Set("X-Cliente", "rz")
		r, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		leeSSE(t, r.Body)
		r.Body.Close()
		if len(piensa) == 0 || piensa[0] != c.piensa {
			t.Errorf("%+v: enable_thinking en los pedidos = %v", c, piensa)
			continue
		}
		f := func(k string) float64 { v, _ := ult[k].(float64); return v }
		if f("temperature") != c.temp || f("top_p") != c.topP || f("presence_penalty") != c.presencia {
			t.Errorf("%+v: ajustes %v", c, ult)
		}
		if tope := f("thinking_budget_tokens"); c.piensa && (tope < 8192 || f("max_tokens")-tope != 256) {
			t.Errorf("%+v: sin lugar para razonar y contestar: %v", c, ult)
		}
	}
}
