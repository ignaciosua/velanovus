package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestAnonimiza(t *testing.T) {
	casos := map[string]string{}
	b, err := os.ReadFile("testdata/privacidad_casos.json")
	if err != nil || json.Unmarshal(b, &casos) != nil || len(casos) < 10 {
		t.Fatalf("casos: %v", err)
	}
	for in, quiero := range casos {
		if g := anonimiza(in); g != quiero {
			t.Errorf("%q -> %q, quiero %q", in, g, quiero)
		}
	}
}

func TestAnonimizaJSONyRegistros(t *testing.T) {
	d := t.TempDir()
	*dirReg, *dirAPI = d, d
	os.MkdirAll(filepath.Join(d, "u1"), 0o755)
	os.WriteFile(filepath.Join(d, "u1", "no_entrenar"), nil, 0o644)
	registra("turnos.jsonl", map[string]any{"cliente": "u1", "mensaje": "ana@x.mx", "contexto": map[string]any{"mensajes": []map[string]string{{"texto": "tel 5512345678"}}}})
	registra("turnos.jsonl", map[string]any{"cliente": "u2", "mensaje": "hola"})
	b, _ := os.ReadFile(filepath.Join(d, "turnos.jsonl"))
	s := string(b)
	if strings.Contains(s, "ana@x.mx") || strings.Contains(s, "5512345678") || !strings.Contains(s, `"entrenar":false`) {
		t.Fatalf("registro con datos personales o sin la marca de no entrenar: %s", s)
	}
	quitaDeRegistros("u1")
	b, _ = os.ReadFile(filepath.Join(d, "turnos.jsonl"))
	if strings.Contains(string(b), `"u1"`) || !strings.Contains(string(b), `"u2"`) {
		t.Fatalf("borrar mis datos debe quitar solo las lineas de u1: %s", b)
	}
}

func TestPublicoYCabeceras(t *testing.T) {
	h := seguridad(http.HandlerFunc(soloLocal(func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(200) })))
	pide := func(remota, ruta string) *httptest.ResponseRecorder {
		r := httptest.NewRequest("GET", ruta, nil)
		r.RemoteAddr = remota
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w
	}
	if w := pide("192.0.2.1:1", "/v1/estado"); w.Code != 404 {
		t.Fatalf("internet no ve el estado: %d", w.Code)
	}
	w := pide("127.0.0.1:1", "/v1/estado")
	if w.Code != 200 || !strings.Contains(w.Header().Get("Content-Security-Policy"), "frame-ancestors 'none'") || w.Header().Get("X-Frame-Options") != "DENY" {
		t.Fatalf("local ve el estado y todo lleva cabeceras: %d %v", w.Code, w.Header())
	}
	if c := pide("127.0.0.1:1", "/v1/archivos/u1/x.svg").Header().Get("Content-Security-Policy"); !strings.HasPrefix(c, "sandbox") {
		t.Fatalf("los archivos servidos van en caja de arena: %q", c)
	}
}

func TestLlamadaDirectaSoloLocal(t *testing.T) {
	r := httptest.NewRequest("POST", "/v1/tareas", strings.NewReader("experto=genera_imagen&params=%7B%7D"))
	r.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	r.RemoteAddr = "192.0.2.1:1"
	w := httptest.NewRecorder()
	nuevaTarea(w, r)
	if w.Code != 403 {
		t.Fatalf("desde internet la llamada directa debe dar 403: %d", w.Code)
	}
}

func TestJSONSinIndexar(t *testing.T) {
	h := seguridad(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {}))
	for ruta, quiere := range map[string]string{"/usos/guias.json": "noindex", "/usos/crear-juegos.html": ""} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("GET", ruta, nil))
		if w.Header().Get("X-Robots-Tag") != quiere {
			t.Errorf("%s: %q", ruta, w.Header().Get("X-Robots-Tag"))
		}
	}
}

func TestSoloHostsLocales(t *testing.T) {
	for host, quiere := range map[string]int{"127.0.0.1:8090": 200, "localhost": 200, "[::1]:8090": 200, "example.com": 200, "evil.test": 421, "127.0.0.1.evil.test:8090": 421} {
		r := httptest.NewRequest("GET", "/manifest.json", nil)
		r.Host = host
		w := httptest.NewRecorder()
		rutas().ServeHTTP(w, r)
		if w.Code != quiere {
			t.Errorf("%s: %d, esperaba %d", host, w.Code, quiere)
		}
	}
}

func TestCSRFOtroOrigenBloqueado(t *testing.T) {
	h := rutas()
	lan := rutasPara(true)
	casos := []struct {
		handler       http.Handler
		method, path  string
		origin, fetch string
	}{
		{h, "POST", "/v1/programadas", "http://127.0.0.1:3000", "same-site"},
		{h, "GET", "/v1/programadas", "http://127.0.0.1:3000", "same-site"},
		{h, "GET", "/v1/lan", "http://127.0.0.1:3000", "same-site"},
		{h, "DELETE", "/v1/lan/abc", "http://127.0.0.1:3000", "same-site"},
		{h, "POST", "/v1/sesion/canjea", "https://evil.example", "cross-site"},
		{h, "DELETE", "/v1/mis-datos", "http://127.0.0.1:3000", "same-site"},
		{h, "POST", "/v1/llave", "http://127.0.0.1:3000", "same-site"},
		{h, "POST", "/v1/privacidad", "http://127.0.0.1:3000", "same-site"},
		{lan, "POST", "/v1/lan/empareja", "https://evil.example", "cross-site"},
	}
	for _, c := range casos {
		r := httptest.NewRequest(c.method, c.path, strings.NewReader(`{}`))
		r.Host = "127.0.0.1:8090"
		r.RemoteAddr = "127.0.0.1:12345"
		r.Header.Set("Origin", c.origin)
		r.Header.Set("Sec-Fetch-Site", c.fetch)
		r.Header.Set("X-Cliente", firma("u1"))
		w := httptest.NewRecorder()
		c.handler.ServeHTTP(w, r)
		if w.Code != 403 {
			t.Errorf("%s %s (%s / %s): got %d, want 403 (%s)", c.method, c.path, c.origin, c.fetch, w.Code, w.Body.String())
		}
	}
	// La API publica /api/v1/ sigue aceptando CORS desde otros origenes.
	r := httptest.NewRequest("GET", "/api/v1/models", nil)
	r.Host = "127.0.0.1:8090"
	r.Header.Set("Origin", "https://app.example")
	r.Header.Set("Sec-Fetch-Site", "cross-site")
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	if w.Code == 403 {
		t.Fatalf("/api/v1/models bloqueado por mismo origen: %d", w.Code)
	}
	// Mismo origen pasa el filtro CSRF en /v1/.
	r2 := httptest.NewRequest("POST", "/v1/privacidad", strings.NewReader(`{}`))
	r2.Host = "127.0.0.1:8090"
	r2.Header.Set("Origin", "http://127.0.0.1:8090")
	r2.Header.Set("Sec-Fetch-Site", "same-origin")
	r2.Header.Set("X-Cliente", firma("u1"))
	w2 := httptest.NewRecorder()
	h.ServeHTTP(w2, r2)
	if w2.Code != 200 {
		t.Fatalf("mismo origen POST /v1/privacidad: %d %s", w2.Code, w2.Body.String())
	}
}

func TestRegistraResultadoIgnoraEscape(t *testing.T) {
	c := &conversacion{ID: "c1", Cliente: "u1"}
	nuevos := c.registraResultado(map[string]any{
		"respuesta": map[string]any{"archivo": "/v1/archivos/u1/../../etc/passwd", "tipo": "documento"},
	})
	if len(nuevos) != 0 || len(c.Archivos) != 0 {
		t.Fatalf("debió ignorar ruta fuera del cliente: %+v", nuevos)
	}
}
