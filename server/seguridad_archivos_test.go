package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestLimpiaNombreBloqueaInyeccionShell(t *testing.T) {
	casos := map[string]string{
		"../../etc/pass\x00wd": "passwd",
		"a b.txt":              "a b.txt",
		"a';id;#.gz":           "aid.gz",
		"$(whoami).zip":        "(whoami).zip",
		"`id`|rm -rf.tar":      "idrm -rf.tar",
		"...oculto.txt":        "oculto.txt",
		"///":                  "archivo",
		"cotización (1).pdf":   "cotización (1).pdf",
		`C:\dir\sub\doc.xlsx`:  "doc.xlsx",
	}
	for in, esp := range casos {
		if got := limpiaNombre(in); got != esp {
			t.Errorf("limpiaNombre(%q) = %q, esperaba %q", in, got, esp)
		}
	}
	largo := strings.Repeat("a", 300) + ".pdf"
	if got := limpiaNombre(largo); len([]rune(got)) != 160 || !strings.HasSuffix(got, ".pdf") {
		t.Errorf("nombre largo mal acotado: len=%d got=%q", len([]rune(got)), got)
	}
}

func TestLimitesEndpointsPesadosConfigurados(t *testing.T) {
	for _, ruta := range []string{
		"POST /v1/diseno",
		"POST /v1/fotos",
		"POST /v1/sprites",
		"POST /v1/modelos",
		"POST /v1/kit_redes",
		"POST /v1/video3d",
		"POST /v1/demo",
		"POST /v1/sonidos",
		"POST /v1/reporte",
		"POST /v1/notas",
		"POST /v1/memoria",
		"DELETE /v1/mis-datos",
		"GET /v1/mis-datos",
	} {
		if limitePorMinuto[ruta] <= 0 {
			t.Errorf("falta limitePorMinuto para %s", ruta)
		}
	}
}

func TestServidorHTTPTimeoutsYCacheNoStore(t *testing.T) {
	srv := nuevoServidorHTTP("127.0.0.1:0", http.NotFoundHandler())
	if srv.ReadHeaderTimeout <= 0 || srv.ReadHeaderTimeout > 15*time.Second {
		t.Fatalf("ReadHeaderTimeout inesperado: %v", srv.ReadHeaderTimeout)
	}
	if srv.IdleTimeout <= 0 || srv.MaxHeaderBytes <= 0 {
		t.Fatalf("IdleTimeout=%v MaxHeaderBytes=%d deben ser > 0", srv.IdleTimeout, srv.MaxHeaderBytes)
	}
	if srv.WriteTimeout != 0 {
		t.Fatalf("WriteTimeout debe ser 0 para no cortar SSE del chat, dio %v", srv.WriteTimeout)
	}

	h := seguridad(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(200) }))
	for _, p := range []string{"/v1/conversaciones", "/v1/llave", "/api/v1/models"} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("GET", p, nil))
		if got := w.Header().Get("Cache-Control"); got != "no-store" {
			t.Errorf("Cache-Control en %s = %q, esperaba no-store", p, got)
		}
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, httptest.NewRequest("GET", "/estilos.css", nil))
	if got := w.Header().Get("Cache-Control"); got == "no-store" {
		t.Errorf("estatico /estilos.css no debe llevar Cache-Control: no-store")
	}
}

func TestCabecerasXFFYHostSeguros(t *testing.T) {
	r := httptest.NewRequest("POST", "/v1/chat", nil)
	r.RemoteAddr = *proxyConfiable + ":54321"
	r.Header.Add("X-Forwarded-For", "1.1.1.1, 2.2.2.2")
	r.Header.Add("X-Forwarded-For", "198.51.100.77")
	if got := ipCliente(r); got != "198.51.100.77" {
		t.Fatalf("ipCliente multi-XFF = %q, esperaba 198.51.100.77", got)
	}
	r2 := httptest.NewRequest("POST", "/v1/chat", nil)
	r2.RemoteAddr = "198.51.100.99:4444"
	r2.Header.Set("X-Forwarded-For", "127.0.0.1")
	if got := ipCliente(r2); got != "198.51.100.99" {
		t.Fatalf("ipCliente sin proxy = %q, esperaba 198.51.100.99", got)
	}
	r3 := httptest.NewRequest("POST", "/api/v1/chat/completions", nil)
	r3.RemoteAddr = *proxyConfiable + ":54321"
	r3.Host = "evil.attacker.com"
	if got := hostSeguro(r3); got != "127.0.0.1:8090" {
		t.Fatalf("hostSeguro publico = %q, esperaba 127.0.0.1:8090", got)
	}
	// 4. Host malformado en local cae al default seguro
	r4 := httptest.NewRequest("POST", "/api/v1/chat/completions", nil)
	r4.RemoteAddr = "127.0.0.1:54321"
	r4.Host = "evil.com/path@x"
	if got := hostSeguro(r4); got != "127.0.0.1:8090" {
		t.Fatalf("hostSeguro malformado = %q, esperaba 127.0.0.1:8090", got)
	}
}
