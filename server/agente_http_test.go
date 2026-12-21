package main

import (
	"bufio"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"sync"
	"testing"
)

// modeloFalso contesta, en orden, las respuestas dadas (llamadas a herramientas o texto) y guarda lo que recibió.
func modeloFalso(t *testing.T, respuestas ...string) (*[]string, func()) {
	var mu sync.Mutex
	vistos := []string{}
	n := 0
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		b, _ := io.ReadAll(r.Body)
		mu.Lock()
		defer mu.Unlock()
		vistos = append(vistos, string(b))
		if n >= len(respuestas) {
			t.Errorf("el modelo falso no tiene más respuestas")
			w.WriteHeader(500)
			return
		}
		io.WriteString(w, respuestas[n])
		n++
	}))
	antes := *llmURL
	*llmURL = s.URL
	return &vistos, func() { s.Close(); *llmURL = antes }
}

func llama(nombre string, args map[string]any) string {
	a, _ := json.Marshal(args)
	b, _ := json.Marshal(map[string]any{"choices": []any{map[string]any{"message": map[string]any{"content": "", "tool_calls": []any{
		map[string]any{"id": "c1", "type": "function", "function": map[string]any{"name": nombre, "arguments": string(a)}}}}}}})
	return string(b)
}

func dice(t string) string {
	b, _ := json.Marshal(map[string]any{"choices": []any{map[string]any{"message": map[string]any{"content": t}}}})
	return string(b)
}

func preparaAgente(t *testing.T, modo string) string {
	if _, err := exec.LookPath("git"); err != nil {
		t.Skip("sin git")
	}
	d := t.TempDir()
	carpeta := filepath.Join(d, "proyecto")
	os.MkdirAll(carpeta, 0o755)
	os.WriteFile(filepath.Join(carpeta, "a.txt"), []byte("uno\ndos\n"), 0o644)
	t.Setenv("XDG_STATE_HOME", filepath.Join(d, "estado"))
	rutaAgente = filepath.Join(d, "agente.json")
	os.WriteFile(rutaAgente, []byte(`{"carpetas":[{"ruta":"`+carpeta+`","modo":"`+modo+`"}]}`), 0o600)
	return carpeta
}

func peticionAgente(metodo, ruta, cuerpo string) *http.Request {
	r := httptest.NewRequest(metodo, ruta, strings.NewReader(cuerpo))
	r.RemoteAddr = "127.0.0.1:5555"
	return r.WithContext(context.WithValue(r.Context(), claveCtx{}, "ana"))
}

// eventos corre un turno y devuelve los eventos SSE; alPaso puede contestar a los pasos que preguntan.
func eventos(t *testing.T, h http.HandlerFunc, cuerpo string, alPaso func(map[string]any)) []map[string]any {
	pr, pw := io.Pipe()
	w := &sseGrabador{ResponseRecorder: httptest.NewRecorder(), pw: pw}
	go func() { h(w, peticionAgente("POST", "/v1/agente", cuerpo)); pw.Close() }()
	var evs []map[string]any
	sc, nombre := bufio.NewScanner(pr), ""
	for sc.Scan() {
		l := sc.Text()
		if strings.HasPrefix(l, "event: ") {
			nombre = l[7:]
		} else if strings.HasPrefix(l, "data: ") {
			var d map[string]any
			json.Unmarshal([]byte(l[6:]), &d)
			d["_evento"] = nombre
			evs = append(evs, d)
			if nombre == "paso" && alPaso != nil {
				alPaso(d)
			}
		}
	}
	return evs
}

type sseGrabador struct {
	*httptest.ResponseRecorder
	pw *io.PipeWriter
}

func (s *sseGrabador) Write(b []byte) (int, error) { return s.pw.Write(b) }
func (s *sseGrabador) Flush()                      {}

func TestAgenteTurnoEditaSolo(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	vistos, fin := modeloFalso(t, llama("escribir", map[string]any{"ruta": "nuevo/hola.txt", "contenido": "hola"}), dice("Creé nuevo/hola.txt."))
	defer fin()
	evs := eventos(t, rutaDelAgente(agenteHTTP), `{"carpeta":"`+carpeta+`","mensajes":[{"role":"user","content":"crea hola"}]}`, nil)
	if b, _ := os.ReadFile(filepath.Join(carpeta, "nuevo", "hola.txt")); string(b) != "hola" {
		t.Fatalf("no creó el archivo: %q; eventos %v", b, evs)
	}
	if st, _ := os.Stat(filepath.Join(carpeta, "nuevo")); st.Mode().Perm() != 0o755 {
		t.Errorf("la carpeta nueva quedó con %v, no 0755", st.Mode().Perm())
	}
	var punto string
	for _, e := range evs {
		if e["_evento"] == "paso" && e["estado"] == "hecho" {
			punto, _ = e["punto"].(string)
		}
	}
	if punto == "" || evs[len(evs)-2]["texto"] != "Creé nuevo/hola.txt." || evs[len(evs)-1]["_evento"] != "fin" {
		t.Fatalf("eventos: %v", evs)
	}
	if !strings.Contains((*vistos)[1], `"role":"tool"`) || !strings.Contains((*vistos)[0], `"escribir"`) {
		t.Fatalf("el modelo no recibió las herramientas o el resultado: %v", *vistos)
	}
	w := httptest.NewRecorder() // deshacer: el archivo creado desaparece
	rutaDelAgente(deshacerAgenteHTTP)(w, peticionAgente("POST", "/v1/agente/deshacer", `{"carpeta":"`+carpeta+`","punto":"`+punto+`"}`))
	if _, err := os.Stat(filepath.Join(carpeta, "nuevo", "hola.txt")); w.Code != 200 || err == nil {
		t.Fatalf("deshacer: %d %s", w.Code, w.Body)
	}
}

func TestAgenteTurnoPregunta(t *testing.T) {
	carpeta := preparaAgente(t, ModoPreguntar)
	editar := llama("editar", map[string]any{"ruta": "a.txt", "busca": "dos", "reemplaza": "DOS"})
	_, fin := modeloFalso(t, editar, dice("Listo."), editar, dice("No lo cambié."))
	defer fin()
	cuerpo := `{"carpeta":"` + carpeta + `","mensajes":[{"role":"user","content":"cambia dos"}]}`
	contesta := func(si bool) func(map[string]any) {
		return func(p map[string]any) {
			if p["estado"] != "pregunta" {
				return
			}
			if d, _ := p["diff"].(string); !strings.Contains(d, "-dos") || !strings.Contains(d, "+DOS") {
				t.Errorf("diff: %q", d)
			}
			if b, _ := os.ReadFile(filepath.Join(carpeta, "a.txt")); string(b) != "uno\ndos\n" {
				t.Errorf("cambió antes de aprobar: %q", b)
			}
			w := httptest.NewRecorder()
			b, _ := json.Marshal(map[string]any{"id": p["id"], "aprobado": si})
			rutaDelAgente(respondeAgenteHTTP)(w, peticionAgente("POST", "/v1/agente/responde", string(b)))
			if w.Code != 200 {
				t.Errorf("responde: %d %s", w.Code, w.Body)
			}
		}
	}
	eventos(t, rutaDelAgente(agenteHTTP), cuerpo, contesta(false))
	if b, _ := os.ReadFile(filepath.Join(carpeta, "a.txt")); string(b) != "uno\ndos\n" {
		t.Fatalf("cambió sin aprobar: %q", b)
	}
	eventos(t, rutaDelAgente(agenteHTTP), cuerpo, contesta(true))
	if b, _ := os.ReadFile(filepath.Join(carpeta, "a.txt")); string(b) != "uno\nDOS\n" {
		t.Fatalf("no aplicó lo aprobado: %q", b)
	}
}

func TestAgenteSoloDesdeLaPagina(t *testing.T) {
	preparaAgente(t, ModoAuto)
	for nombre, r := range map[string]*http.Request{
		"otra página": func() *http.Request {
			r := peticionAgente("GET", "/v1/agente", "")
			r.Header.Set("Origin", "http://127.0.0.1:3000")
			return r
		}(),
		"otro sitio": func() *http.Request {
			r := peticionAgente("GET", "/v1/agente", "")
			r.Header.Set("Sec-Fetch-Site", "same-site")
			return r
		}(),
		"internet (proxy)": func() *http.Request {
			r := peticionAgente("GET", "/v1/agente", "")
			r.RemoteAddr = *proxyConfiable + ":1"
			return r
		}(),
	} {
		w := httptest.NewRecorder()
		rutaDelAgente(agenteHTTP)(w, r)
		if w.Code != 403 && w.Code != 404 {
			t.Errorf("%s: %d", nombre, w.Code)
		}
	}
	r := peticionAgente("GET", "/v1/agente", "")
	r.Header.Set("Origin", "http://"+r.Host)
	r.Header.Set("Sec-Fetch-Site", "same-origin")
	w := httptest.NewRecorder()
	rutaDelAgente(agenteHTTP)(w, r)
	if w.Code != 200 || !strings.Contains(w.Body.String(), `"modos"`) {
		t.Fatalf("la página misma: %d %s", w.Code, w.Body)
	}
}

func TestAgenteCarpetas(t *testing.T) {
	home := t.TempDir()
	t.Setenv("HOME", home)
	conf := filepath.Join(t.TempDir(), "agente.json")
	p := filepath.Join(home, "proyecto")
	os.MkdirAll(filepath.Join(p, ".oculta"), 0o755)
	os.MkdirAll(filepath.Join(p, "src"), 0o755)
	os.Symlink(p, filepath.Join(home, "enlace"))
	os.WriteFile(filepath.Join(home, "archivo"), nil, 0o644)

	for _, mala := range []string{"/", home, home + "/", "relativa", filepath.Join(home, "archivo"), filepath.Join(home, "no-existe")} {
		if _, err := permiteCarpeta(conf, mala, false); err == nil {
			t.Errorf("%q no debía permitirse", mala)
		}
	}
	c, err := permiteCarpeta(conf, p, false)
	if err != nil || len(c.Carpetas) != 1 || c.Carpetas[0].Modo != ModoPreguntar {
		t.Fatalf("agregar: %v %+v", err, c)
	}
	if c, _ = permiteCarpeta(conf, filepath.Join(home, "enlace"), false); len(c.Carpetas) != 1 {
		t.Fatalf("el enlace a la misma carpeta la duplicó: %+v", c)
	}
	if c, _ = cargaAgente(conf); len(c.Carpetas) != 1 || c.Carpetas[0].Ruta != p {
		t.Fatalf("agente.json: %+v", c)
	}
	if c, _ = permiteCarpeta(conf, p, true); len(c.Carpetas) != 0 {
		t.Fatalf("quitar: %+v", c)
	}
	if _, err := os.Stat(filepath.Join(p, "src")); err != nil {
		t.Fatal("quitar el permiso tocó los archivos")
	}

	w := httptest.NewRecorder()
	exploraAgenteHTTP(w, httptest.NewRequest("GET", "/v1/agente/explora?ruta="+url.QueryEscape(p), nil))
	if b := w.Body.String(); w.Code != 200 || !strings.Contains(b, `"src"`) || strings.Contains(b, "oculta") {
		t.Fatalf("explora: %d %s", w.Code, b)
	}
}
