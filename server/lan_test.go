package main

import (
	"bytes"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestLAN(t *testing.T) {
	t.Setenv("VELANOVUS_DATA", t.TempDir())
	orig := *dirAPI
	*dirAPI = t.TempDir()
	defer func() { *dirAPI = orig }()
	lanH, localH := rutasPara(true), rutasPara(false)
	pide := func(lan bool, metodo, ruta, cuerpo string, cab ...string) *httptest.ResponseRecorder {
		r := httptest.NewRequest(metodo, ruta, strings.NewReader(cuerpo))
		h := lanH
		r.RemoteAddr, r.Host = "172.16.0.50:4444", "172.16.0.5:8091"
		if !lan {
			h, r.RemoteAddr, r.Host = localH, "127.0.0.1:4444", "127.0.0.1:8090"
		}
		for i := 0; i+1 < len(cab); i += 2 {
			r.Header.Set(cab[i], cab[i+1])
		}
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w
	}
	// sin emparejar: nada, ni crear una sesión nueva ni canjear códigos ni hacerse pasar por otra con X-Cliente
	if w := pide(true, "GET", "/", ""); w.Code != 303 || w.Header().Get("Location") != "/emparejar" {
		t.Fatalf("GET /: %d %v", w.Code, w.Header())
	}
	for _, c := range [][2]string{{"POST", "/v1/sesion"}, {"POST", "/v1/sesion/canjea"}, {"GET", "/v1/agente"}, {"GET", "/v1/memoria"}} {
		if w := pide(true, c[0], c[1], "{}", "X-Cliente", firma("ana")); w.Code != 401 {
			t.Errorf("%v sin emparejar: %d", c, w.Code)
		}
	}
	if w := pide(true, "GET", "/emparejar", ""); w.Code != 200 || !strings.Contains(w.Body.String(), "/v1/lan/empareja") {
		t.Fatalf("página de emparejar: %d", w.Code)
	}
	codigosMu.Lock()
	codigos["ABCD2345"] = codigoSesion{firma("ana"), time.Now().Add(time.Minute)}
	codigosMu.Unlock()
	w := pide(true, "POST", "/v1/lan/empareja", `{"codigo":"abcd-2345"}`, "User-Agent", "Mozilla/5.0 (Linux; Android 14)")
	ck := w.Result().Cookies()
	if w.Code != 200 || len(ck) != 1 || ck[0].Name != "aparato" || !ck[0].Secure || !ck[0].HttpOnly {
		t.Fatalf("emparejar: %d %v", w.Code, ck)
	}
	if w := pide(true, "POST", "/v1/lan/empareja", `{"codigo":"ABCD2345"}`); w.Code != 404 {
		t.Fatalf("el código sirvió dos veces: %d", w.Code)
	}
	galleta := "aparato=" + ck[0].Value
	// emparejado: es la sesión de ana (aunque mande otra en X-Cliente), y cuenta como público: sin agente
	w = pide(true, "POST", "/v1/sesion", "", "Cookie", galleta, "X-Cliente", firma("beto"))
	if w.Code != 200 || !strings.Contains(w.Body.String(), `"id":"ana"`) || !strings.Contains(w.Body.String(), `"publico":true`) || strings.Contains(w.Body.String(), firma("ana")) || len(w.Result().Cookies()) > 0 {
		t.Fatalf("sesión: %d %s", w.Code, w.Body)
	}
	for _, ruta := range []string{"/v1/agente", "/v1/lan", "/v1/programadas", "/v1/estado"} {
		if w := pide(true, "GET", ruta, "", "Cookie", galleta); w.Code != 404 {
			t.Errorf("%s desde el celular: %d", ruta, w.Code)
		}
	}
	if w := pide(true, "GET", "/v1/memoria", "", "Cookie", galleta); w.Code != 200 {
		t.Fatalf("memoria desde el celular: %d", w.Code)
	}
	if w := pide(true, "GET", "/v1/memoria", "", "Cookie", "aparato=otra"); w.Code != 401 {
		t.Fatalf("llave falsa: %d", w.Code)
	}
	// la computadora lo ve y lo quita; entonces el celular ya no entra
	w = pide(false, "GET", "/v1/lan", "", "X-Cliente", firma("ana"))
	if !strings.Contains(w.Body.String(), `"Nombre":"Android"`) || strings.Contains(w.Body.String(), ck[0].Value) {
		t.Fatalf("lista: %s", w.Body)
	}
	if b := pide(false, "GET", "/v1/lan", "", "X-Cliente", firma("beto")).Body.String(); strings.Contains(b, "Android") {
		t.Fatalf("beto ve el aparato de ana: %s", b)
	}
	id := strings.Split(strings.Split(w.Body.String(), `"ID":"`)[1], `"`)[0]
	if w := pide(false, "DELETE", "/v1/lan/"+id, "", "X-Cliente", firma("ana")); w.Code != 200 {
		t.Fatalf("quitar: %d", w.Code)
	}
	if w := pide(true, "GET", "/v1/memoria", "", "Cookie", galleta); w.Code != 401 {
		t.Fatalf("aparato quitado sigue entrando: %d", w.Code)
	}
	// el certificado se guarda y se reusa
	a, err := certLAN()
	b, _ := certLAN()
	if err != nil || !bytes.Equal(a.Certificate[0], b.Certificate[0]) {
		t.Fatalf("certificado: %v", err)
	}
}

func TestConfigLAN(t *testing.T) {
	c := defaultConfig()
	c.DataDir, c.ManageModelServer = abs("/tmp/x"), false
	for v, ok := range map[string]bool{"": true, "0.0.0.0:8091": true, "172.16.0.5:8091": true, "127.0.0.1:8091": false, "0.0.0.0:8090": false, "8.8.8.8:8091": false, "0.0.0.0": false} {
		c.LanListen = v
		if err := c.validate(); (err == nil) != ok {
			t.Errorf("lan_listen %q: %v", v, err)
		}
	}
}

func TestLANSinFuerzaBruta(t *testing.T) {
	t.Setenv("VELANOVUS_DATA", t.TempDir())
	h, ultimo := rutasPara(true), 0
	for i := 0; i < 8; i++ {
		r := httptest.NewRequest("POST", "/v1/lan/empareja", strings.NewReader(`{"codigo":"ZZZZ2222"}`))
		r.RemoteAddr = "172.16.0.77:1"
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		ultimo = w.Code
	}
	if ultimo != 429 {
		t.Fatalf("8 intentos seguidos: %d", ultimo)
	}
}
