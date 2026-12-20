package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestKitRedesValidacionesYRedireccion(t *testing.T) {
	antesDir, antesTrab := *dirAPI, *trabajador
	defer func() { *dirAPI, *trabajador = antesDir, antesTrab }()

	tmp := t.TempDir()
	*dirAPI = tmp
	cli := "u_kit_demo"
	vidDir := filepath.Join(tmp, cli, "videos_monitos")
	if err := os.MkdirAll(vidDir, 0o755); err != nil {
		t.Fatal(err)
	}
	vidPath := filepath.Join(vidDir, "demo.mp4")
	os.WriteFile(vidPath, []byte("fake-mp4"), 0o644)
	imgPath := filepath.Join(vidDir, "foto.png")
	os.WriteFile(imgPath, []byte("fake-png"), 0o644)

	var recibido map[string]any
	trab := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/kit_redes" {
			http.NotFound(w, r)
			return
		}
		json.NewDecoder(r.Body).Decode(&recibido)
		json.NewEncoder(w).Encode(map[string]any{
			"miniatura_16x9": "/v1/archivos/" + cli + "/kits_redes/m16.png",
			"portada_9x16":   "/v1/archivos/" + cli + "/kits_redes/m9.png",
			"zip":            "/v1/archivos/" + cli + "/kits_redes/kit.zip",
			"es_horizontal":  true,
		})
	}))
	defer trab.Close()
	*trabajador = trab.URL

	llama := func(body string) *httptest.ResponseRecorder {
		r := httptest.NewRequest("POST", "/v1/kit_redes", strings.NewReader(body))
		r = r.WithContext(context.WithValue(r.Context(), claveCtx{}, cli))
		w := httptest.NewRecorder()
		kitRedesHTTP(w, r)
		return w
	}

	if w := llama(`{"archivo":"/v1/archivos/otro_usuario/videos_monitos/demo.mp4"}`); w.Code != 403 {
		t.Fatalf("esperaba 403 para otro cliente, dio %d: %s", w.Code, w.Body.String())
	}
	if w := llama(`{"archivo":"/v1/archivos/` + cli + `/../../etc/passwd"}`); w.Code != 403 {
		t.Fatalf("esperaba 403 para traversal, dio %d", w.Code)
	}
	if w := llama(`{"archivo":"/v1/archivos/` + cli + `/videos_monitos/foto.png"}`); w.Code != 400 {
		t.Fatalf("esperaba 400 para imagen, dio %d", w.Code)
	}
	if w := llama(`{"archivo":"/v1/archivos/` + cli + `/videos_monitos/no_existe.mp4"}`); w.Code != 404 {
		t.Fatalf("esperaba 404 para faltante, dio %d", w.Code)
	}
	w := llama(`{"archivo":"/v1/archivos/` + cli + `/videos_monitos/demo.mp4?v=1","titulo":"Mi video","incluir_short":true}`)
	if w.Code != 200 || !strings.Contains(w.Body.String(), "m16.png") || recibido["video"] != vidPath || recibido["incluir_short"] != true {
		t.Fatalf("respuesta inesperada: %d %s (recibido=%v)", w.Code, w.Body.String(), recibido)
	}

	if limitePorMinuto["POST /v1/kit_redes"] != 4 {
		t.Fatalf("esperaba limite 4/min para POST /v1/kit_redes, dio %d", limitePorMinuto["POST /v1/kit_redes"])
	}
	antesCuota := cuotaClienteMax
	defer func() { cuotaClienteMax = antesCuota }()
	cuotaClienteMax = 10 // menor que fake-mp4 + fake-png + st.Size()
	if w := llama(`{"archivo":"/v1/archivos/` + cli + `/videos_monitos/demo.mp4"}`); w.Code != 413 {
		t.Fatalf("esperaba 413 al rebasar cuota de cliente, dio %d: %s", w.Code, w.Body.String())
	}
}
