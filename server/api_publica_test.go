package main

import (
	"bufio"
	"bytes"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"testing"
	"time"
)

func pideLlave(t *testing.T, srv *httptest.Server, metodo, cli string) string {
	req, _ := http.NewRequest(metodo, srv.URL+"/v1/llave", nil)
	req.Header.Set("X-Cliente", cli)
	r, err := http.DefaultClient.Do(req)
	if err != nil || r.StatusCode != 200 {
		t.Fatalf("%s /v1/llave: %v %v", metodo, err, r)
	}
	defer r.Body.Close()
	var j struct{ Llave string }
	json.NewDecoder(r.Body).Decode(&j)
	return j.Llave
}

func TestLlaveAPI(t *testing.T) { // la llave se calcula (no se guarda); cambiarla o revocarla invalida la anterior
	*dirAPI, llaves = t.TempDir(), nil
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	if k := pideLlave(t, srv, "GET", "ana"); k != "" {
		t.Fatal("sin crear ya hay llave:", k)
	}
	k1 := pideLlave(t, srv, "POST", "ana")
	if !strings.HasPrefix(k1, "vn-") || sesionDeLlave("Bearer "+k1) != "ana" || pideLlave(t, srv, "GET", "ana") != k1 {
		t.Fatal("llave nueva:", k1)
	}
	k2 := pideLlave(t, srv, "POST", "ana")
	if k2 == k1 || sesionDeLlave("Bearer "+k1) != "" || sesionDeLlave("Bearer "+k2) != "ana" {
		t.Fatal("cambiar la llave debe invalidar la anterior")
	}
	llaves = nil // se relee de llaves.json (un reinicio)
	if sesionDeLlave("Bearer "+k2) != "ana" {
		t.Fatal("la llave no sobrevive un reinicio")
	}
	pideLlave(t, srv, "DELETE", "ana")
	if sesionDeLlave("Bearer "+k2) != "" || pideLlave(t, srv, "GET", "ana") != "" {
		t.Fatal("revocada y sigue valiendo")
	}
	k3 := pideLlave(t, srv, "POST", "ana")
	if k3 == k1 || k3 == k2 || sesionDeLlave("Bearer "+k3) != "ana" {
		t.Fatal("tras revocar, la nueva no debe repetir una vieja:", k3)
	}
	for _, f := range []string{"vn-api_ana_3", "Bearer vn-api_ana_3", "Bearer vn-api_ana_3.00000000000000000000000000000000", "Bearer " + strings.Replace(k3, "vn-", "", 1), k3} {
		if sesionDeLlave(f) != "" { // sin firma (las pruebas aceptan nombres sin firma), firma falsa, sin prefijo o sin Bearer
			t.Fatal("llave falsa aceptada:", f)
		}
	}
}

func TestCuotaAPI(t *testing.T) {
	pedidosHoy, enCursoAPI, diaCuota, porMinutoAPI = map[string]int{}, map[string]bool{}, "", &ventana{n: map[string]int{}}
	t0 := time.Date(2026, 11, 28, 10, 0, 0, 0, time.Local)
	if tomaCuota("a", t0) != "" || tomaCuota("a", t0) == "" {
		t.Fatal("una llave: uno a la vez")
	}
	if tomaCuota("b", t0) != "" {
		t.Fatal("otra llave no espera a la primera")
	}
	sueltaCuota("b")
	for i := 1; i < CuotaMinuto; i++ {
		sueltaCuota("a")
		if m := tomaCuota("a", t0); m != "" {
			t.Fatal(i, m)
		}
	}
	sueltaCuota("a")
	if m := tomaCuota("a", t0); !strings.Contains(m, "por minuto") {
		t.Fatal("pasa del limite por minuto:", m)
	}
	pedidosHoy["a"] = CuotaDia
	if m := tomaCuota("a", t0.Add(2*time.Minute)); !strings.Contains(m, "cuota de hoy") {
		t.Fatal("pasa de la cuota del dia:", m)
	}
	if m := tomaCuota("a", t0.Add(24*time.Hour)); m != "" {
		t.Fatal("la cuota no se renueva al dia siguiente:", m)
	}
}

func TestPartesAPI(t *testing.T) {
	png := base64.StdEncoding.EncodeToString([]byte("PNG"))
	m := func(rol, content string) mensajeOAI { return mensajeOAI{rol, json.RawMessage(content)} }
	h, u, a, err := conversacionAPI([]mensajeOAI{
		m("system", `"responde corto"`), m("user", `"hola"`), m("assistant", `"hola, que tal"`),
		m("user", `[{"type":"text","text":"que es"},{"type":"image_url","image_url":{"url":"data:image/png;base64,`+png+`"}},
			{"type":"input_audio","input_audio":{"data":"`+png+`","format":"wav"}},{"type":"file","file":{"filename":"r.pdf","file_data":"data:application/pdf;base64,`+png+`"}}]`)})
	if err != nil || u != "que es" || len(h) != 4 || h[0].Role != "user" || !strings.Contains(h[0].Content, "responde corto") || h[3].Content != "hola, que tal" {
		t.Fatalf("historial: %v %q %v", err, u, h)
	}
	if len(a) != 3 || a[0].nombre != "imagen2.png" || a[1].nombre != "audio3.wav" || a[2].nombre != "r.pdf" || string(a[0].datos) != "PNG" {
		t.Fatalf("adjuntos: %+v", a)
	}
	if _, u, _, _ := conversacionAPI([]mensajeOAI{m("user", `[{"type":"image_url","image_url":{"url":"data:image/jpeg;base64,`+png+`"}}]`)}); u == "" {
		t.Fatal("solo imagen: falta un texto por defecto")
	}
	for _, mal := range []string{
		`[{"type":"image_url","image_url":{"url":"http://169.254.169.254/x.png"}}]`, // nada de bajar URLs
		`[{"type":"image_url","image_url":{"url":"data:image/png;base64,%%%"}}]`,
		`[{"type":"image_url","image_url":{"url":"data:image/png,abc"}}]`,
		`[{"type":"video_url"}]`, `{"x":1}`,
	} {
		if _, _, _, err := conversacionAPI([]mensajeOAI{m("user", mal)}); err == nil {
			t.Fatal("aceptado:", mal)
		}
	}
	if _, _, _, err := conversacionAPI([]mensajeOAI{m("user", `"hola"`), m("assistant", `"hola"`)}); err == nil {
		t.Fatal("debe terminar con el usuario")
	}
}

func pideAPI(t *testing.T, srv *httptest.Server, llave string, cuerpo map[string]any) (*http.Response, []byte) {
	b, _ := json.Marshal(cuerpo)
	req, _ := http.NewRequest("POST", srv.URL+"/api/v1/chat/completions", bytes.NewReader(b))
	req.Header.Set("Authorization", "Bearer "+llave)
	r, err := http.DefaultClient.Do(req)
	if err != nil {
		t.Fatal(err)
	}
	defer r.Body.Close()
	out, _ := io.ReadAll(r.Body)
	return r, out
}

func TestCompletionsAPI(t *testing.T) { // de punta a punta con llama-server y trabajador de imitacion
	l := llmFalso(t)
	defer l.Close()
	*llmURL = l.URL
	w := trabajadorFalso()
	defer w.Close()
	*trabajador, *dirAPI, *dirReg, llaves = w.URL, t.TempDir(), t.TempDir(), nil
	pedidosHoy, enCursoAPI, porMinutoAPI = map[string]int{}, map[string]bool{}, &ventana{n: map[string]int{}}
	tokSistema = tokens(sistema)
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	k := pideLlave(t, srv, "POST", "ana")
	us := func(content any) map[string]any {
		return map[string]any{"model": "velanovus", "messages": []any{map[string]any{"role": "user", "content": content}}}
	}

	if r, _ := pideAPI(t, srv, "vn-nada", us("hola")); r.StatusCode != 401 {
		t.Fatal("sin llave valida:", r.StatusCode)
	}
	r, b := pideAPI(t, srv, k, us("hola"))
	var j struct {
		Object  string
		Choices []struct {
			Message struct{ Role, Content string }
		}
		Usage     map[string]int
		Velanovus struct{ Archivos []map[string]string }
	}
	if json.Unmarshal(b, &j); r.StatusCode != 200 || j.Object != "chat.completion" || j.Choices[0].Message.Content != "Hola!" || j.Usage["completion_tokens"] == 0 {
		t.Fatalf("sin stream: %d %s", r.StatusCode, b)
	}

	q := us("hola")
	q["stream"] = true
	r, b = pideAPI(t, srv, k, q)
	var texto strings.Builder
	fin := false
	sc := bufio.NewScanner(bytes.NewReader(b))
	for sc.Scan() {
		d, ok := strings.CutPrefix(sc.Text(), "data: ")
		if !ok {
			continue
		}
		if d == "[DONE]" {
			fin = true
			continue
		}
		var ch struct {
			Object  string
			Choices []struct{ Delta struct{ Content string } }
		}
		if json.Unmarshal([]byte(d), &ch); ch.Object != "chat.completion.chunk" {
			t.Fatal("chunk:", d)
		}
		texto.WriteString(ch.Choices[0].Delta.Content)
	}
	if r.Header.Get("Content-Type") != "text/event-stream" || texto.String() != "Hola!" || !fin {
		t.Fatalf("stream: %q %v %s", texto.String(), fin, b)
	}

	r, b = pideAPI(t, srv, k, us("genera una imagen de un faro")) // los expertos: el archivo vuelve con enlace firmado
	j.Velanovus.Archivos = nil
	if json.Unmarshal(b, &j); r.StatusCode != 200 || len(j.Velanovus.Archivos) != 1 || !strings.Contains(j.Choices[0].Message.Content, j.Velanovus.Archivos[0]["url"]) {
		t.Fatalf("imagen: %d %s", r.StatusCode, b)
	}
	u, _ := url.Parse(j.Velanovus.Archivos[0]["url"])
	if a, _ := http.Get(srv.URL + u.RequestURI()); a.StatusCode != 200 || !strings.Contains(a.Header.Get("Content-Security-Policy"), "sandbox") {
		t.Fatal("el enlace firmado no abre o sin CSP de archivo:", a.StatusCode, a.Header.Get("Content-Security-Policy"))
	}
	if a, _ := http.Get(srv.URL + u.Path + "?f=00" + u.Query().Get("f")[2:]); a.StatusCode != 404 {
		t.Fatal("firma falsa:", a.StatusCode)
	}
	if a, _ := http.Get(srv.URL + strings.Replace(u.RequestURI(), "/faro.png", "/../../.clave", 1)); a.StatusCode == 200 {
		t.Fatal("sale de la carpeta")
	}

	png := base64.StdEncoding.EncodeToString([]byte("PNG"))
	r, b = pideAPI(t, srv, k, us([]any{map[string]any{"type": "text", "text": "describe esa foto"}, map[string]any{"type": "image_url", "image_url": map[string]string{"url": "data:image/png;base64," + png}}}))
	sub, _ := filepath.Glob(filepath.Join(*dirAPI, prefijoAPI+"ana", "entrada", "*imagen2.png"))
	if r.StatusCode != 200 || len(sub) != 1 {
		t.Fatalf("imagen subida: %d %v %s", r.StatusCode, sub, b)
	}

	juego := "haz un juego de naves en html" // la web le dice al modelo que la pagina trae sprite(); por la API no existe
	pideChat(t, srv, "ana", "", juego)
	if !strings.Contains(ultimoAlLLM, "sprite(") {
		t.Fatal("la web ya no manda la nota de sprites: la prueba no prueba nada")
	}
	if r, _ := pideAPI(t, srv, k, us(juego)); r.StatusCode != 200 || strings.Contains(ultimoAlLLM, "sprite(") {
		t.Fatal("la API mando la nota de sprite(), que fuera de la web no existe:", r.StatusCode)
	}

	enChat.Store(int32(*lugaresChat)) // la web llena: la API espera
	r, _ = pideAPI(t, srv, k, us("hola"))
	enChat.Store(0)
	if r.StatusCode != 429 || r.Header.Get("Retry-After") == "" {
		t.Fatal("con la web llena:", r.StatusCode)
	}

	turnos := func() (r []map[string]any) {
		fs, _ := filepath.Glob(filepath.Join(*dirReg, "turnos-*.jsonl"))
		for _, f := range fs {
			b, _ := os.ReadFile(f)
			for _, l := range strings.Split(strings.TrimSpace(string(b)), "\n") {
				var m map[string]any
				if json.Unmarshal([]byte(l), &m) == nil && m["cliente"] == prefijoAPI+"ana" {
					r = append(r, m)
				}
			}
		}
		return
	}
	if ts := turnos(); len(ts) < 5 || ts[0]["respuesta"] != "Hola!" || ts[0]["entrenar"] != nil {
		t.Fatalf("turnos de la API sin registrar: %v", ts)
	}
	q2, _ := http.NewRequest("POST", srv.URL+"/v1/privacidad", strings.NewReader(`{"entrenar": false}`))
	q2.Header.Set("X-Cliente", "ana")
	http.DefaultClient.Do(q2)
	porMinutoAPI = &ventana{n: map[string]int{}}
	if r, _ := pideAPI(t, srv, k, us("hola")); r.StatusCode != 200 {
		t.Fatal(r.StatusCode)
	}
	if ts := turnos(); ts[len(ts)-1]["entrenar"] != false {
		t.Fatal("la API no siguio la preferencia «no entrenar» de la sesion duena:", ts[len(ts)-1])
	}
	q3, _ := http.NewRequest("GET", srv.URL+"/v1/mis-datos", nil)
	q3.Header.Set("X-Cliente", "ana")
	rd, _ := http.DefaultClient.Do(q3)
	var md struct {
		Conversaciones []struct {
			Via      string
			Archivos []struct{ URL string }
		}
	}
	json.NewDecoder(rd.Body).Decode(&md)
	via, enlace := 0, ""
	for _, c := range md.Conversaciones {
		if c.Via == "api" {
			via++
			for _, a := range c.Archivos {
				if strings.HasPrefix(a.URL, "/api/v1/archivos/") {
					enlace = a.URL
				}
			}
		}
	}
	if via < 5 || enlace == "" {
		t.Fatalf("«Descargar mis datos» sin lo de la API: %d %q", via, enlace)
	}
	if a, _ := http.Get(srv.URL + enlace); a.StatusCode != 200 {
		t.Fatal("el enlace de la descarga no abre:", a.StatusCode)
	}

	viejas := func(edad time.Duration) (n int) { // las conversaciones de la API viven 30 dias, como las de la web
		convsMu.Lock()
		for _, c := range convs {
			if c.Cliente == prefijoAPI+"ana" {
				c.usado, n = time.Now().Add(-edad), n+1
			}
		}
		convsMu.Unlock()
		limpiaUnaVez(VidaTarea, VidaConv)
		return
	}
	if n := viejas(25 * time.Hour); n != 6 || viejas(25*time.Hour) != 6 {
		t.Fatal("una conversacion por pedido, y siguen al dia siguiente:", n)
	}
	if viejas(VidaConv + time.Minute); viejas(0) != 0 {
		t.Fatal("conversaciones de la API sin borrar a los 30 dias")
	}

	q4, _ := http.NewRequest("DELETE", srv.URL+"/v1/mis-datos", nil)
	q4.Header.Set("X-Cliente", "ana")
	if r, _ := http.DefaultClient.Do(q4); r.StatusCode != 200 {
		t.Fatal(r.StatusCode)
	}
	if _, err := os.Stat(dirCliente(prefijoAPI + "ana")); err == nil || len(turnos()) != 0 || sesionDeLlave("Bearer "+k) != "" {
		t.Fatal("«Borrar mis datos» dejo la carpeta, los registros o la llave de la API")
	}
}

func TestTextoResultado(t *testing.T) { // lo de los expertos como texto, sin JSON cuando son puros textos
	for crudo, quiere := range map[string]string{
		`{"respuesta": "hola"}`: "hola", `{"respuesta": [" un circulo rojo "]}`: "un circulo rojo", `{"respuesta": ["a", "b"]}`: "a\n\nb",
		`{"respuesta": [{"archivo": "/v1/archivos/x/f.png", "tipo": "imagen"}], "plan": "p"}`: "[imagen: f.png]",
		`{"respuesta": [126]}`: "126", `{"respuesta": [1, 2]}`: "1, 2",
		`{"respuesta": {"min": 3, "max": 9}}`: `{"max":9,"min":3}`,
		`no es json`:                          "respaldo",
	} {
		if got := textoResultado(json.RawMessage(crudo), "respaldo"); got != quiere {
			t.Errorf("%s -> %q, quiero %q", crudo, got, quiere)
		}
	}
}

func TestModelosAPI(t *testing.T) {
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	r, _ := http.Get(srv.URL + "/api/v1/models")
	var j struct{ Data []struct{ ID string } }
	json.NewDecoder(r.Body).Decode(&j)
	if len(j.Data) != 2 || j.Data[0].ID != "velanovus" || r.Header.Get("Access-Control-Allow-Origin") != "*" {
		t.Fatal(j)
	}
	req, _ := http.NewRequest("OPTIONS", srv.URL+"/api/v1/chat/completions", nil)
	if r, _ := http.DefaultClient.Do(req); r.StatusCode != 204 {
		t.Fatal("preflight CORS:", r.StatusCode)
	}
}

func TestMensajeAPI(t *testing.T) { // cada mensaje real de la API tiene su version en ingles (la tabla no se queda atras del codigo)
	pedidosHoy, enCursoAPI, diaCuota, porMinutoAPI = map[string]int{}, map[string]bool{}, "", &ventana{n: map[string]int{}}
	t0 := time.Date(2026, 11, 28, 10, 0, 0, 0, time.Local)
	tomaCuota("m", t0)
	msgs := []string{tomaCuota("m", t0), "llave invalida o revocada: creala en la pagina, menu, Tus datos",
		"JSON invalido o de mas de 48 MB: unexpected EOF", "Velanovus esta ocupado atendiendo la web: intenta en unos segundos",
		"no hubo respuesta", "falta mensaje", fmt.Sprintf("mensaje de mas de %d caracteres: adjuntalo como documento", MensajeMax)}
	for i := 1; i < CuotaMinuto; i++ {
		sueltaCuota("m")
		tomaCuota("m", t0)
	}
	sueltaCuota("m")
	msgs = append(msgs, tomaCuota("m", t0))
	pedidosHoy["m"] = CuotaDia
	sueltaCuota("m")
	msgs = append(msgs, tomaCuota("m", t0.Add(2*time.Minute)))
	for _, c := range []string{`[{"role":"system","content":"x"}]`, `[{"role":"user","content":5}]`,
		`[{"role":"user","content":[{"type":"video","x":1}]}]`, `[{"role":"user","content":[{"type":"image_url","image_url":{"url":"https://a/b.png"}}]}]`,
		`[{"role":"user","content":[{"type":"image_url","image_url":{"url":"data:image/png,xx"}}]}]`,
		`[{"role":"user","content":[{"type":"image_url","image_url":{"url":"data:image/png;base64,@@"}}]}]`} {
		var m []mensajeOAI
		if err := json.Unmarshal([]byte(c), &m); err != nil {
			t.Fatal(c, err)
		}
		_, _, _, err := conversacionAPI(m)
		if err == nil {
			t.Fatal("sin error:", c)
		}
		msgs = append(msgs, err.Error())
	}
	es, en := httptest.NewRequest("POST", "/", nil), httptest.NewRequest("POST", "/", nil)
	es.Header.Set("Accept-Language", "es-MX,es;q=0.9")
	en.Header.Set("Accept-Language", "en-US,en;q=0.9")
	espanol := regexp.MustCompile(`(?i)\b(llave|invalid[oa]|ocupado|pedidos?|cuota|maximo|manda|archivo|sin|debe|parte|tipo|mensaje|falta|hubo|respuesta)\b`)
	for _, m := range msgs {
		if m == "" {
			t.Fatal("mensaje vacio")
		}
		if mensajeAPI(es, m) != m {
			t.Fatal("en espanol cambio:", m)
		}
		if e := mensajeAPI(en, m); espanol.MatchString(e) {
			t.Fatalf("sin ingles: %q -> %q", m, e)
		}
	}
	if avisoSoloWeb[idiomaDe("What is the news today?", "es")] != avisoSoloWeb["en"] || avisoSoloWeb[idiomaDe("¿Qué noticias hay?", "es")] != avisoSoloWeb["es"] {
		t.Fatal("el aviso de noticias no sigue el idioma del mensaje")
	}
}
