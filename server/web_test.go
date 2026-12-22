package main

import (
	"bytes"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

// Velanovus Web: el chat manda el texto con la llave y muestra el stream; el agente y los adjuntos no salen.
func TestChatWeb(t *testing.T) {
	var vio struct {
		auth   string
		cuerpo map[string]any
	}
	codigo := 200
	web := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		vio.auth = r.Header.Get("Authorization")
		json.NewDecoder(r.Body).Decode(&vio.cuerpo)
		if r.URL.Path != "/api/v1/chat/completions" || codigo != 200 {
			w.WriteHeader(max(codigo, 404))
			io.WriteString(w, `{"error":{"message":"límite de la llave"}}`)
			return
		}
		for _, p := range []string{"Ho", "la"} {
			io.WriteString(w, `data: {"choices":[{"delta":{"content":"`+p+`"}}]}`+"\n\n")
		}
		io.WriteString(w, "data: [DONE]\n\n")
	}))
	defer web.Close()
	webAPI, webLlave = web.URL+"/api/v1", "vn-prueba"
	defer func() { webAPI, webLlave = "", "" }()
	*dirReg, *dirAPI = t.TempDir(), t.TempDir()
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	pide := func(ruta, cuerpo string) string {
		q, _ := http.NewRequest("POST", srv.URL+ruta, strings.NewReader(cuerpo))
		q.Header.Set("X-Cliente", firma("uweb1"))
		q.Header.Set("Content-Type", "application/json")
		r, err := http.DefaultClient.Do(q)
		if err != nil {
			t.Fatal(err)
		}
		defer r.Body.Close()
		b, _ := io.ReadAll(r.Body)
		return string(b)
	}

	if b := pide("/v1/chat", `{"mensaje":"hola","max_tokens":64}`); !strings.Contains(b, `data: "Ho"`) || !strings.Contains(b, "event: fin") {
		t.Fatalf("sin stream: %s", b)
	}
	if vio.auth != "Bearer vn-prueba" || vio.cuerpo["model"] != "velanovus-razona" {
		t.Fatalf("pedido: %q %v", vio.auth, vio.cuerpo)
	}
	codigo = 429
	if b := pide("/v1/chat", `{"mensaje":"otra","max_tokens":64}`); !strings.Contains(b, "límite de la llave") {
		t.Fatalf("el error de la web no llega: %s", b)
	}
	if b := pide("/v1/chat", `{"mensaje":"con archivo","archivos":[1]}`); !strings.Contains(b, "no se mandan") {
		t.Fatalf("un adjunto salió: %s", b)
	}
	q, _ := http.NewRequest("POST", srv.URL+"/v1/agente", bytes.NewReader([]byte(`{"carpeta":"/tmp","mensajes":[{"role":"user","content":"x"}]}`)))
	q.Header.Set("X-Cliente", firma("uweb1"))
	if r, _ := http.DefaultClient.Do(q); r.StatusCode != 409 {
		t.Fatalf("el agente corrió en modo web: %d", r.StatusCode)
	}
	r, _ := http.Get(srv.URL + "/v1/salud")
	var s map[string]any
	json.NewDecoder(r.Body).Decode(&s)
	if s["web"] != true {
		t.Fatalf("salud no dice web: %v", s)
	}
}
