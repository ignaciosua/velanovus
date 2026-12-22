package main

import (
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestChatBonsai(t *testing.T) {
	antes, antesP := chatBonsai, chatPiensa
	defer func() { chatBonsai, chatPiensa = antes, antesP }()
	var q map[string]any
	l := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		b, _ := io.ReadAll(r.Body)
		q = nil
		json.Unmarshal(b, &q)
		io.WriteString(w, "data: {\"choices\":[{\"delta\":{\"reasoning_content\":\"pienso que...\"}}]}\n\ndata: {\"choices\":[{\"delta\":{\"content\":\"Hola.\"}}]}\n\ndata: [DONE]\n\n")
	}))
	defer l.Close()
	*llmURL = l.URL
	*loraIdentidad = 1
	defer func() { *loraIdentidad = -1 }()
	for _, bonsai := range []bool{false, true} {
		chatBonsai, chatPiensa = bonsai, bonsai
		toks := make(chan string, 64)
		if _, err := flujo(context.Background(), []*mensaje{{Role: "system", Content: sistema}, {Role: "user", Content: "hola"}}, 100, true, "", toks, bonsai); err != nil {
			t.Fatal(err)
		}
		var b strings.Builder
		for x := range toks {
			b.WriteString(x)
		}
		piensa := q["chat_template_kwargs"].(map[string]any)["enable_thinking"].(bool)
		if b.String() != "Hola." || piensa != bonsai || (q["lora"] != nil) == bonsai || (q["temperature"].(float64) == 1.0) != bonsai || (q["max_tokens"].(float64) > 100) != bonsai {
			t.Errorf("bonsai=%v: texto %q, piensa %v, lora %v, temp %v, max %v", bonsai, b.String(), piensa, q["lora"], q["temperature"], q["max_tokens"])
		}
	}
}

func TestChatBonsaiSinPensar(t *testing.T) {
	antes, antesP := chatBonsai, chatPiensa
	defer func() { chatBonsai, chatPiensa = antes, antesP }()
	chatBonsai, chatPiensa = true, false
	var q map[string]any
	l := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		b, _ := io.ReadAll(r.Body)
		q = nil
		json.Unmarshal(b, &q)
		io.WriteString(w, "data: {\"choices\":[{\"delta\":{\"content\":\"Hola.\"}}]}\n\ndata: [DONE]\n\n")
	}))
	defer l.Close()
	*llmURL = l.URL
	*loraIdentidad = 1
	defer func() { *loraIdentidad = -1 }()
	toks := make(chan string, 64)
	flujo(context.Background(), []*mensaje{{Role: "system", Content: sistema}, {Role: "user", Content: "hola"}}, 100, true, "", toks, false)
	for range toks {
	}
	if q["lora"] != nil || q["chat_template_kwargs"].(map[string]any)["enable_thinking"].(bool) || q["temperature"].(float64) != 0.7 || q["max_tokens"].(float64) != 100 {
		t.Errorf("sin pensar: %v", q)
	}
}

func TestReintentaRespuestaVacia(t *testing.T) {
	antesB, antesP := chatBonsai, chatPiensa
	defer func() { chatBonsai, chatPiensa = antesB, antesP }()
	chatBonsai, chatPiensa = true, false
	llamadas := 0
	l := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/v1/chat/completions" {
			io.WriteString(w, `{"tokens":[1,2,3]}`)
			return
		}
		llamadas++
		if llamadas == 1 {
			io.WriteString(w, "data: {\"choices\":[{\"delta\":{\"content\":\"\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n")
			return
		}
		io.WriteString(w, "data: {\"choices\":[{\"delta\":{\"content\":\"Aquí está tu respuesta.\"},\"finish_reason\":\"stop\"}]}\n\ndata: [DONE]\n\n")
	}))
	defer l.Close()
	prev := *llmURL
	*llmURL = l.URL
	defer func() { *llmURL = prev }()
	req := httptest.NewRequest("POST", "/v1/chat", strings.NewReader(`{"mensaje":"explícame qué es un eclipse"}`))
	req.Header.Set("Content-Type", "application/json")
	req.AddCookie(&http.Cookie{Name: "cliente", Value: firma("testvacio")})
	w := httptest.NewRecorder()
	chat(w, req)
	if llamadas != 2 || !strings.Contains(w.Body.String(), "Aquí está tu respuesta.") {
		t.Fatalf("llamadas=%d, cuerpo=%q", llamadas, w.Body.String())
	}
}
