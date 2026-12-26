package main

import (
	"bufio"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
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
		if r.URL.Path == "/v1/models" { // nombreModelo()
			io.WriteString(w, `{"data":[{"id":"Ternary-Bonsai-2.5-27B-Q2_0.gguf"}]}`)
			return
		}
		b, _ := io.ReadAll(r.Body)
		mu.Lock()
		defer mu.Unlock()
		vistos = append(vistos, string(b))
		if n >= len(respuestas) {
			t.Errorf("el modelo falso no tiene más respuestas: %s", cola(string(b), 700))
			w.WriteHeader(500)
			return
		}
		if strings.HasPrefix(respuestas[n], `{"error"`) {
			w.WriteHeader(400)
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
	eligeAlEmpezar = false
	d := t.TempDir()
	carpeta := filepath.ToSlash(filepath.Join(d, "proyecto")) // va dentro de JSON: en Windows, C:/…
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
	vistos, fin := modeloFalso(t, llama("escribir", map[string]any{"ruta": "nuevo/hola.txt", "contenido": "hola"}), dice("Creé nuevo/hola.txt."), dice(`{"completo": true}`))
	defer fin()
	evs := eventos(t, rutaDelAgente(agenteHTTP), `{"carpeta":"`+carpeta+`","mensajes":[{"role":"user","content":"crea hola"}]}`, nil)
	if b, _ := os.ReadFile(filepath.Join(carpeta, "nuevo", "hola.txt")); string(b) != "hola" {
		t.Fatalf("no creó el archivo: %q; eventos %v", b, evs)
	}
	if st, _ := os.Stat(filepath.Join(carpeta, "nuevo")); runtime.GOOS != "windows" && st.Mode().Perm() != 0o755 {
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
	_, fin := modeloFalso(t, editar, dice("No lo cambié."), editar, dice("Listo."), dice(`{"completo": true}`))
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
	t.Setenv("USERPROFILE", home)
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

func TestAgenteGuardaElModo(t *testing.T) {
	carpeta := preparaAgente(t, ModoPreguntar)
	pide := func(modo string) int {
		w := httptest.NewRecorder()
		rutaDelAgente(carpetaAgenteHTTP)(w, peticionAgente("POST", "/v1/agente/carpeta", `{"ruta":"`+carpeta+`","modo":"`+modo+`"}`))
		return w.Code
	}
	if pide("total") != 400 || pide(ModoAuto) != 200 {
		t.Fatal("solo los modos que existen")
	}
	if e, err := espacioDe(carpeta); err != nil || e.Modo != ModoAuto {
		t.Fatalf("no quedó guardado: %+v %v", e, err)
	}
}

func TestAgenteLeeAGENTSmd(t *testing.T) {
	carpeta := preparaAgente(t, ModoPlanear)
	os.WriteFile(filepath.Join(carpeta, "AGENTS.md"), []byte("Usa tabuladores y escribe las pruebas en espanol."), 0o644)
	vistos, fin := modeloFalso(t, dice("Entendido."))
	defer fin()
	evs := eventos(t, rutaDelAgente(agenteHTTP), `{"carpeta":"`+carpeta+`","mensajes":[{"role":"user","content":"hola"}]}`, nil)
	if !strings.Contains((*vistos)[0], "Usa tabuladores") || evs[0]["_evento"] != "contexto" || evs[0]["archivo"] != "AGENTS.md" {
		t.Fatalf("AGENTS.md no llegó al modelo o no se avisó: %v", evs)
	}
}

func TestAgenteSesiones(t *testing.T) {
	carpeta := preparaAgente(t, ModoPlanear)
	os.Setenv("VELANOVUS_DATA", t.TempDir())
	defer os.Unsetenv("VELANOVUS_DATA")
	_, fin := modeloFalso(t, dice("Hola."), dice("Sigo."))
	defer fin()
	evs := eventos(t, rutaDelAgente(agenteHTTP), `{"carpeta":"`+carpeta+`","mensajes":[{"role":"user","content":"primer pedido"}]}`, nil)
	id, _ := evs[len(evs)-1]["sesion"].(string)
	if !reSesion.MatchString(id) {
		t.Fatalf("sin sesión: %v", evs)
	}
	lista := func() string {
		w := httptest.NewRecorder()
		rutaDelAgente(sesionesAgenteHTTP)(w, peticionAgente("GET", "/v1/agente/sesiones?carpeta="+url.QueryEscape(carpeta), ""))
		return w.Body.String()
	}
	if l := lista(); !strings.Contains(l, id) || !strings.Contains(l, "primer pedido") {
		t.Fatalf("la lista no la tiene: %s", l)
	}
	// seguirla: mismo id, la conversación crece y se guarda entera
	eventos(t, rutaDelAgente(agenteHTTP), `{"carpeta":"`+carpeta+`","sesion":"`+id+`","mensajes":[{"role":"user","content":"primer pedido"},{"role":"assistant","content":"Hola."},{"role":"user","content":"otro"}]}`, nil)
	w := httptest.NewRecorder()
	rutaDelAgente(sesionesAgenteHTTP)(w, peticionAgente("GET", "/v1/agente/sesiones?carpeta="+url.QueryEscape(carpeta)+"&id="+id, ""))
	if !strings.Contains(w.Body.String(), "Sigo.") || strings.Count(lista(), `"id"`) != 1 {
		t.Fatalf("no se retomó: %s / %s", w.Body, lista())
	}
	// un id que no es de los nuestros no toca el disco
	w = httptest.NewRecorder()
	rutaDelAgente(sesionesAgenteHTTP)(w, peticionAgente("GET", "/v1/agente/sesiones?carpeta="+url.QueryEscape(carpeta)+"&id=../../x", ""))
	if w.Code != 404 {
		t.Fatalf("id raro: %d", w.Code)
	}
}

func TestAgenteHabilidades(t *testing.T) {
	carpeta := preparaAgente(t, ModoPlanear)
	mia := filepath.Join(filepath.Dir(rutaAgente), "skills", "pdf")
	os.MkdirAll(mia, 0o755)
	os.WriteFile(filepath.Join(mia, "SKILL.md"), []byte("---\nname: pdf\ndescription: Lee y llena PDFs.\n---\nUsa pdftotext."), 0o644)
	os.MkdirAll(filepath.Join(carpeta, ".agents/skills/rara"), 0o755) // sin description: no cuenta
	os.WriteFile(filepath.Join(carpeta, ".agents/skills/rara/SKILL.md"), []byte("hola"), 0o644)
	os.MkdirAll(filepath.Join(carpeta, ".agents/skills/pruebas"), 0o755)
	os.WriteFile(filepath.Join(carpeta, ".agents/skills/pruebas/SKILL.md"), []byte("---\r\nname: pruebas\r\ndescription: \"Cómo correr las pruebas.\"\r\n---\r\nCorre make test."), 0o644)
	vistos, fin := modeloFalso(t, llama("habilidad", map[string]any{"nombre": "pruebas"}), dice("Listo."))
	defer fin()
	eventos(t, rutaDelAgente(agenteHTTP), `{"carpeta":"`+carpeta+`","mensajes":[{"role":"user","content":"corre las pruebas"}]}`, nil)
	v := *vistos
	if !strings.Contains(v[0], "- pdf: Lee y llena PDFs.") || !strings.Contains(v[0], "- pruebas: Cómo correr") || strings.Contains(v[0], "rara") ||
		strings.Contains(v[0], "pdftotext") || !strings.Contains(v[1], "Corre make test.") {
		t.Fatalf("habilidades: %s\n---\n%s", v[0], v[1])
	}
}

func TestAgenteMuchasHabilidades(t *testing.T) { // más de maxHabilidades: elige el trabajador; lo que diga fuera de las carpetas no cuenta
	carpeta := preparaAgente(t, ModoPlanear)
	mias := filepath.Join(filepath.Dir(rutaAgente), "skills")
	pon := func(dir, n string) string {
		f := filepath.Join(dir, n, "SKILL.md")
		os.MkdirAll(filepath.Dir(f), 0o755)
		os.WriteFile(f, []byte("---\nname: "+n+"\ndescription: Guía "+n+".\n---\nTexto de "+n+"."), 0o644)
		return f
	}
	for i := 0; i < 40; i++ {
		pon(mias, fmt.Sprintf("h%02d", i))
	}
	f1, f2, fuera := pon(mias, "zeta"), pon(filepath.Join(carpeta, ".agents/skills"), "proy"), pon(t.TempDir(), "ajena")
	evs := make(chan map[string]any, 4)
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var q map[string]any
		json.NewDecoder(r.Body).Decode(&q)
		if r.URL.Path == "/habilidades/evento" {
			evs <- q
			jsonResp(w, 200, map[string]bool{"ok": true})
			return
		}
		h := func(n, ruta string) map[string]string {
			return map[string]string{"nombre": n, "descripcion": "Guía " + n + ".", "ruta": ruta}
		}
		hs := []any{h("zeta", f1), h("ajena", fuera), h("trampa", "/etc/passwd")}
		if q["consulta"] == "algo del proyecto" {
			hs = []any{h("proy", f2)}
		}
		jsonResp(w, 200, map[string]any{"total": 42, "habilidades": hs})
	}))
	defer s.Close()
	defer func(v string) { *trabajador = v }(*trabajador)
	*trabajador = s.URL
	vistos, fin := modeloFalso(t, llama("habilidad", map[string]any{"nombre": "zeta"}), llama("buscar_habilidad", map[string]any{"consulta": "algo del proyecto"}),
		llama("habilidad", map[string]any{"nombre": "proy"}), dice("Listo."))
	cuerpo := `{"carpeta":"` + carpeta + `","mensajes":[{"role":"user","content":"haz lo de zeta"}]}`
	eventos(t, rutaDelAgente(agenteHTTP), cuerpo, nil)
	fin()
	v := *vistos
	if !strings.Contains(v[0], "Hay 42 habilidades") || !strings.Contains(v[0], "- zeta: Guía zeta.") || !strings.Contains(v[0], `"buscar_habilidad"`) ||
		strings.Contains(v[0], "ajena") || strings.Contains(v[0], "trampa") || strings.Contains(v[0], "h00") {
		t.Fatalf("elegidas: %s", v[0])
	}
	if !strings.Contains(v[1], "Texto de zeta.") || !strings.Contains(v[2], "- proy: Guía proy.") || !strings.Contains(v[3], "Texto de proy.") {
		t.Fatalf("carga y busca: %s", v[3])
	}
	porRuta := map[any]map[string]any{}
	for i := 0; i < 2; i++ {
		ev := <-evs
		porRuta[ev["ruta"]] = ev
	}
	if z := porRuta[f1]; z == nil || z["consulta"] != "haz lo de zeta" || z["bueno"] != true || porRuta[f2] == nil {
		t.Fatalf("eventos: %v", porRuta)
	}
	real, _ := filepath.EvalSymlinks(carpeta)
	deshizoHabilidad(real)
	if ev := <-evs; ev["ruta"] != f2 || ev["bueno"] != false {
		t.Fatalf("deshacer: %v", ev)
	}
	sinHistorial = true // sin historial no se guarda ningún pedido
	avisaHab(eventoHab{Ruta: f1})
	sinHistorial = false
	select {
	case ev := <-evs:
		t.Fatalf("guardó sin historial: %v", ev)
	default:
	}
	*trabajador = "http://127.0.0.1:1" // sin trabajador: las primeras 30, como siempre
	t.Setenv("XDG_DATA_HOME", t.TempDir())
	idx := filepath.Join(os.Getenv("XDG_DATA_HOME"), "velanovus", "habilidades")
	os.MkdirAll(idx, 0o700)
	if _, err := os.Stat(idx); err != nil || olvidaHabilidades() != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(idx); err == nil {
		t.Fatal("borrar todos mis datos dejó los pedidos")
	}
	vistos, fin = modeloFalso(t, dice("Hola."))
	defer fin()
	eventos(t, rutaDelAgente(agenteHTTP), cuerpo, nil)
	if v := (*vistos)[0]; !strings.Contains(v, "- h00:") || strings.Contains(v, "buscar_habilidad") {
		t.Fatalf("respaldo: %s", v)
	}
}

func TestAgenteRecuerda(t *testing.T) {
	carpeta := preparaAgente(t, ModoAuto)
	orig := *dirAPI
	*dirAPI = t.TempDir()
	defer func() { *dirAPI = orig }()
	os.MkdirAll(dirMemoria("ana"), 0o755)
	os.WriteFile(filepath.Join(dirMemoria("ana"), "encendida"), nil, 0o644)
	recordarAgente("ana", "El usuario programa en Go.")
	contesta := func(si bool) func(map[string]any) {
		return func(p map[string]any) {
			if p["estado"] == "pregunta" { // aun en auto, guardar en tu memoria se pregunta
				b, _ := json.Marshal(map[string]any{"id": p["id"], "aprobado": si})
				rutaDelAgente(respondeAgenteHTTP)(httptest.NewRecorder(), peticionAgente("POST", "/v1/agente/responde", string(b)))
			}
		}
	}
	nota := llama("recordar", map[string]any{"nota": "El usuario prefiere pruebas cortas."})
	vistos, fin := modeloFalso(t, nota, dice("No."), nota, dice("Sí."))
	defer fin()
	cuerpo := `{"carpeta":"` + carpeta + `","mensajes":[{"role":"user","content":"recuerda que prefiero pruebas cortas"}]}`
	eventos(t, rutaDelAgente(agenteHTTP), cuerpo, contesta(false))
	if strings.Contains(textoMemoria("ana"), "cortas") || !strings.Contains((*vistos)[0], "programa en Go") || !strings.Contains((*vistos)[0], `"recordar"`) {
		t.Fatalf("sin aprobar, o sin memoria en el prompt: %s", (*vistos)[0])
	}
	eventos(t, rutaDelAgente(agenteHTTP), cuerpo, contesta(true))
	if !strings.Contains(textoMemoria("ana"), "prefiere pruebas cortas") {
		t.Fatalf("no se guardó: %q", textoMemoria("ana"))
	}
	os.Rename(filepath.Join(dirMemoria("ana"), "encendida"), filepath.Join(dirMemoria("ana"), "apagada"))
	if strings.Contains(strings.Join(herramientasNombres(herramientasAgente(&Espacio{Modo: ModoAuto}, memActiva("ana"))), " "), "recordar") {
		t.Fatal("con la memoria apagada no se ofrece recordar")
	}
}

func herramientasNombres(ts []any) []string {
	var r []string
	for _, x := range ts {
		r = append(r, x.(map[string]any)["function"].(map[string]any)["name"].(string))
	}
	return r
}
