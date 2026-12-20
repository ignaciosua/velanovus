package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func pideComo(cli, metodo, ruta, cuerpo string, h http.HandlerFunc, ruta2 map[string]string) *httptest.ResponseRecorder {
	r := httptest.NewRequest(metodo, ruta, strings.NewReader(cuerpo))
	for k, v := range ruta2 {
		r.SetPathValue(k, v)
	}
	r = r.WithContext(context.WithValue(r.Context(), claveCtx{}, cli))
	w := httptest.NewRecorder()
	h(w, r)
	return w
}

func TestCompartir(t *testing.T) {
	d := t.TempDir()
	*dirAPI, *dirReg = d, d
	os.MkdirAll(filepath.Join(d, "u1", "tareas"), 0o755)
	gen, sub := filepath.Join(d, "u1", "tareas", "gato.png"), filepath.Join(d, "u1", "entrada", "mia.png")
	os.MkdirAll(filepath.Dir(sub), 0o755)
	os.WriteFile(gen, []byte("PNG generado"), 0o644)
	os.WriteFile(sub, []byte("PNG del usuario"), 0o644)
	vista, _ := json.Marshal(map[string]any{"respuesta": []any{map[string]any{"archivo": "/v1/archivos/u1/tareas/gato.png", "n": 2}, map[string]any{"archivo": "/v1/archivos/u1/entrada/mia.png", "n": 1}, "Un gato astronauta flotando cerca de la Luna"}})
	c := &conversacion{ID: "c1", Cliente: "u1", Idioma: "es", Archivos: []*archivoConv{{N: 1, Nombre: "mia.png", Tipo: "imagen", Origen: "subido", ruta: sub}, {N: 2, Nombre: "gato.png", Tipo: "imagen", Origen: "genera_imagen", ruta: gen}},
		Mensajes: []*mensaje{{Role: "user", Content: "genera un gato <script>alert(1)</script> escribeme a ana@x.mx\n[archivos: #1 mia.png]"}, {Role: "tool", vista: vista, uid: "m1"}, {Role: "assistant", Content: "Listo.", oculto: true},
			{Role: "user", Content: "hola"}, {Role: "assistant", Content: "¡Hola! ¿En qué te ayudo?", uid: "m2"}}}
	convsMu.Lock()
	convs["c1"] = c
	convsMu.Unlock()
	defer func() { convsMu.Lock(); delete(convs, "c1"); convsMu.Unlock() }()

	if w := pideComo("u2", "POST", "/v1/compartir", `{"conversacion":"c1","mid":"m1"}`, compartirHTTP, nil); w.Code != 404 {
		t.Fatalf("otro cliente no comparte lo ajeno: %d", w.Code)
	}
	if w := pideComo("u1", "POST", "/v1/compartir", `{"conversacion":"c1","mid":"nada"}`, compartirHTTP, nil); w.Code != 404 {
		t.Fatalf("mensaje inexistente: %d", w.Code)
	}
	w := pideComo("u1", "POST", "/v1/compartir", `{"conversacion":"c1","mid":"m1"}`, compartirHTTP, nil)
	var r map[string]string
	json.Unmarshal(w.Body.Bytes(), &r)
	if w.Code != 200 || !strings.HasPrefix(r["url"], "/c/") || !reCompartido.MatchString(r["id"]) {
		t.Fatalf("compartir: %d %s", w.Code, w.Body)
	}
	f, err := leeFicha(r["id"])
	if err != nil || len(f.Archivos) != 1 || f.Archivos[0].Nombre != "gato.png" || strings.Contains(f.Pregunta, "[archivos:") || !strings.Contains(f.Pregunta, "ana@x.mx") || !strings.Contains(f.Texto, "gato astronauta") {
		t.Fatalf("ficha: solo lo generado, sin la lista de archivos; el texto tal cual (responsabilidad de quien comparte): %+v %v", f, err)
	}
	// la pagina publica: sin sesion, escapada, sin scripts, noindex
	pg := pideComo("", "GET", "/c/"+r["id"], "", compartidoHTTP, map[string]string{"id": r["id"]})
	s := pg.Body.String()
	if pg.Code != 200 || strings.Contains(s, "<script>alert") || !strings.Contains(s, "&lt;script&gt;") || !strings.Contains(s, "Hecho con Velanovus") || pg.Header().Get("X-Robots-Tag") != "noindex" || !strings.Contains(s, `/c/`+r["id"]+`/f/f1.png`) {
		t.Fatalf("pagina: %d %s", pg.Code, s)
	}
	if !strings.Contains(s, "/?p=genera%20un%20gato%20%3cscript%3e") || !strings.Contains(s, "Haz uno igual") {
		t.Fatalf("haz uno igual: %s", s)
	}
	if (&ficha{Pregunta: "hazlo más difícil"}).Pedido() != "" {
		t.Fatal("un seguimiento corto no se ofrece solo")
	}
	if a := pideComo("", "GET", "/", "", compartidoHTTP, map[string]string{"id": r["id"], "nombre": "f1.png"}); a.Code != 200 || a.Body.String() != "PNG generado" {
		t.Fatalf("archivo compartido: %d", a.Code)
	}
	if a := pideComo("", "GET", "/", "", compartidoHTTP, map[string]string{"id": r["id"], "nombre": "ficha.json"}); a.Code != 404 {
		t.Fatalf("solo los archivos de la ficha: %d", a.Code)
	}
	if a := pideComo("", "GET", "/", "", compartidoHTTP, map[string]string{"id": "../u1"}); a.Code != 404 {
		t.Fatalf("id raro: %d", a.Code)
	}
	w2 := pideComo("u1", "POST", "/v1/compartir", `{"conversacion":"c1","mid":"m2"}`, compartirHTTP, nil)
	json.Unmarshal(w2.Body.Bytes(), &r)
	if f2, _ := leeFicha(r["id"]); f2 == nil || f2.Texto != "¡Hola! ¿En qué te ayudo?" || f2.Pregunta != "hola" {
		t.Fatalf("texto: %+v", f2)
	}
	// dejar de compartir: solo el dueno
	if x := pideComo("u2", "DELETE", "/", "", compartirHTTP, map[string]string{"id": r["id"]}); x.Code != 404 {
		t.Fatalf("otro no lo quita: %d", x.Code)
	}
	if x := pideComo("u1", "DELETE", "/", "", compartirHTTP, map[string]string{"id": r["id"]}); x.Code != 200 {
		t.Fatalf("quitar: %d", x.Code)
	}
	if _, err := leeFicha(r["id"]); err == nil {
		t.Fatal("sigue publicado")
	}
	// caducidad y borrar mis datos
	f.Creado = time.Now().Add(-CompartidoVida - time.Hour)
	b, _ := json.Marshal(f)
	os.WriteFile(filepath.Join(dirCompartidos(), f.ID, "ficha.json"), b, 0o600)
	if _, err := leeFicha(f.ID); err == nil {
		t.Fatal("caducado se sigue viendo")
	}
	limpiaCompartidos("")
	if _, err := os.Stat(filepath.Join(dirCompartidos(), f.ID)); err == nil {
		t.Fatal("caducado no se borro")
	}
	pideComo("u1", "POST", "/v1/compartir", `{"conversacion":"c1","mid":"m2"}`, compartirHTTP, nil)
	limpiaCompartidos("u1")
	if ds, _ := os.ReadDir(dirCompartidos()); len(ds) != 0 {
		t.Fatalf("borrar mis datos deja %d enlaces", len(ds))
	}
}

func TestCompartidoCabeceras(t *testing.T) {
	h := seguridad(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {}))
	for ruta, quiero := range map[string]string{"/c/abc": cspCompartido, "/c/abc/f/f1.png": cspArchivo, "/c/abc/sim": cspSim} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("GET", ruta, nil))
		if w.Header().Get("Content-Security-Policy") != quiero {
			t.Errorf("%s: %s", ruta, w.Header().Get("Content-Security-Policy"))
		}
	}
}

func TestCompartidoSimulacionYMarkdown(t *testing.T) {
	d := t.TempDir()
	*dirAPI = d
	sim := "<!DOCTYPE html><html><head><title>Granja</title></head><body><canvas id=\"c\"></canvas><script>const v=sprite(\"cow\");function sprite(n){return 1}</script></body></html>"
	f := ficha{ID: strings.Repeat("ab", 16), Creado: time.Now(), Idioma: "es", Pregunta: "granja",
		Texto: "Aquí está:\n\n| animal | n |\n|---|---|\n| vaca | 2 |\n\n```html\n" + sim + "\n```\n\n**Listo** <script>alert(1)</script>"}
	os.MkdirAll(filepath.Join(dirCompartidos(), f.ID), 0o700)
	b, _ := json.Marshal(f)
	os.WriteFile(filepath.Join(dirCompartidos(), f.ID, "ficha.json"), b, 0o600)
	pg := pideComo("", "GET", "/c/"+f.ID, "", compartidoHTTP, map[string]string{"id": f.ID}).Body.String()
	for _, q := range []string{"<table>", "<strong>Listo</strong>", `<iframe sandbox="allow-scripts" src="/c/` + f.ID + `/sim"`, "<details>", "&lt;canvas"} {
		if !strings.Contains(pg, q) {
			t.Errorf("la pagina no trae %q:\n%s", q, pg)
		}
	}
	if strings.Count(pg, "<script") != 1 || !strings.Contains(pg, `<script src="/ajusta.js" data-solo></script>`) || strings.Contains(pg, "```") {
		t.Errorf("solo el script propio que la ajusta (nada del texto) y sin markdown crudo:\n%s", pg)
	}
	if !strings.Contains(pg, `og:description" content="Aquí está:`) {
		t.Errorf("la descripcion del enlace sin el codigo")
	}
	s := pideComo("", "GET", "/c/"+f.ID+"/sim", "", simCompartidaHTTP, map[string]string{"id": f.ID})
	h := s.Body.String()
	if s.Code != 200 || !strings.Contains(h, "<head><script>(()=>{") || !strings.Contains(h, "<script>window.SPRITES=") || !strings.Contains(h, "window.sprite=") || !strings.Contains(h, "function spriteDeGemma(") || !strings.Contains(h, "_caja") {
		t.Errorf("la simulacion con el preludio de sprites dentro de <head> y la sprite() propia renombrada: %d\n%.600s", s.Code, h)
	}
	c := &conversacion{Mensajes: []*mensaje{{Role: "user", Content: "haz una granja"}, {Role: "assistant", Content: f.Texto, uid: "m9"}}}
	if g, _, _ := c.armaFicha("m9"); g == nil || g.Texto != f.Texto {
		t.Errorf("la ficha guarda el texto con sus saltos de linea (antes salia en un solo renglon): %q", g.Texto)
	}
	ce := &conversacion{Idioma: "en", Mensajes: []*mensaje{{Role: "user", Content: "que es jepa explicamelo como si fuera un niño de 10 años en una infografia"}, {Role: "assistant", Content: "x", uid: "m1"}}}
	if g, _, _ := ce.armaFicha("m1"); g == nil || g.Idioma != "es" {
		t.Errorf("pagina en ingles + pregunta en espanol: la pagina compartida va en espanol, salio %+v", g)
	}
	if nombres := nombresSprites(`sprite("cow"); sprite('red barn'); x = "left"; y = "hay bale"`); strings.Join(nombres, ",") != "cow,red barn,hay bale" {
		t.Errorf("nombres: %v", nombres)
	}
	f.ID = strings.Repeat("cd", 16)
	f.Texto = "solo texto"
	os.MkdirAll(filepath.Join(dirCompartidos(), f.ID), 0o700)
	b, _ = json.Marshal(f)
	os.WriteFile(filepath.Join(dirCompartidos(), f.ID, "ficha.json"), b, 0o600)
	if s := pideComo("", "GET", "/c/"+f.ID+"/sim", "", simCompartidaHTTP, map[string]string{"id": f.ID}); s.Code != 404 {
		t.Errorf("sin simulacion: 404, no %d", s.Code)
	}
}

func TestCompartirConversacion(t *testing.T) {
	d := t.TempDir()
	*dirAPI, *dirReg = d, d
	gen := filepath.Join(d, "u1", "tareas", "gato.png")
	os.MkdirAll(filepath.Dir(gen), 0o755)
	os.WriteFile(gen, []byte("PNG generado"), 0o644)
	vista, _ := json.Marshal(map[string]any{"respuesta": []any{map[string]any{"archivo": "/v1/archivos/u1/tareas/gato.png", "n": 1}, "Un gato astronauta flotando"}})
	juego := func(v string) string {
		return "Aquí está:\n\n```html\n<!DOCTYPE html><html><body><canvas id=\"c\"></canvas><script>let v=" + v + "</script></body></html>\n```"
	}
	c := &conversacion{ID: "c2", Cliente: "u1", Idioma: "es", Archivos: []*archivoConv{{N: 1, Nombre: "gato.png", Tipo: "imagen", Origen: "genera_imagen", ruta: gen}},
		Mensajes: []*mensaje{{Role: "user", Content: "genera un gato astronauta"}, {Role: "tool", vista: vista, uid: "m1"}, {Role: "assistant", Content: "Listo, aquí está.", uid: "m2"},
			{Role: "assistant", Content: "interno", oculto: true}, {Role: "user", Content: "haz un juego de gatos"}, {Role: "assistant", Content: juego("1"), uid: "m3"},
			{Role: "user", Content: "hazlo más difícil"}, {Role: "assistant", Content: juego("2"), uid: "m4"}}}
	convsMu.Lock()
	convs["c2"] = c
	convsMu.Unlock()
	defer func() { convsMu.Lock(); delete(convs, "c2"); convsMu.Unlock() }()
	if w := pideComo("u2", "POST", "/v1/compartir", `{"conversacion":"c2","todo":true}`, compartirHTTP, nil); w.Code != 404 {
		t.Fatalf("otro cliente no comparte lo ajeno: %d", w.Code)
	}
	w := pideComo("u1", "POST", "/v1/compartir", `{"conversacion":"c2","todo":true}`, compartirHTTP, nil)
	var r map[string]string
	json.Unmarshal(w.Body.Bytes(), &r)
	f, err := leeFicha(r["id"])
	if w.Code != 200 || err != nil || len(f.Turnos) != 4 || f.Pregunta != "genera un gato astronauta" || f.Turnos[1].Pregunta != "" || len(f.Turnos[0].Archivos) != 1 {
		t.Fatalf("turnos: el pedido una vez por respuesta, sin lo oculto: %d %+v", w.Code, f)
	}
	pg := pideComo("", "GET", "/c/"+r["id"], "", compartidoHTTP, map[string]string{"id": r["id"]}).Body.String()
	if strings.Count(pg, "<iframe") != 1 || strings.Count(pg, `class="p"`) != 3 || !strings.Contains(pg, "hazlo más difícil") || strings.Contains(pg, "interno") || !strings.Contains(pg, "/f/f1.png") {
		t.Fatalf("pagina de la conversacion:\n%s", pg)
	}
	if strings.Count(pg, "<details>") != 2 { // la version vieja plegada y el codigo bajo la simulacion
		t.Errorf("el codigo de la version anterior va plegado:\n%s", pg)
	}
	if s := pideComo("", "GET", "/", "", simCompartidaHTTP, map[string]string{"id": r["id"]}).Body.String(); !strings.Contains(s, "let v=2") {
		t.Errorf("corre la ultima version: %.300s", s)
	}
	if a := pideComo("", "GET", "/", "", compartidoHTTP, map[string]string{"id": r["id"], "nombre": "f1.png"}); a.Code != 200 {
		t.Errorf("archivo de un turno: %d", a.Code)
	}
}

func TestCompartirTopePorCliente(t *testing.T) {
	d := t.TempDir()
	*dirAPI, *dirReg = d, d
	c := &conversacion{ID: "c3", Cliente: "u3", Idioma: "es", Mensajes: []*mensaje{{Role: "user", Content: "hola"}, {Role: "assistant", Content: "¡Hola!", uid: "m1"}}}
	convsMu.Lock()
	convs["c3"] = c
	convsMu.Unlock()
	defer func() { convsMu.Lock(); delete(convs, "c3"); convsMu.Unlock() }()
	for i := 0; i < CompartidoPorCliente; i++ {
		if w := pideComo("u3", "POST", "/v1/compartir", `{"conversacion":"c3","mid":"m1"}`, compartirHTTP, nil); w.Code != 200 {
			t.Fatalf("enlace %d: %d", i, w.Code)
		}
	}
	if w := pideComo("u3", "POST", "/v1/compartir", `{"conversacion":"c3","mid":"m1"}`, compartirHTTP, nil); w.Code != 429 {
		t.Fatalf("pasado el tope: %d", w.Code)
	}
}

func TestCalificacion(t *testing.T) {
	d := t.TempDir()
	*dirAPI, *dirReg = d, d
	c := &conversacion{ID: "c4", Cliente: "u4", Idioma: "es", Mensajes: []*mensaje{{Role: "user", Content: "¿capital de Francia?"}, {Role: "assistant", Content: "Madrid", uid: "m1"}}}
	convsMu.Lock()
	convs["c4"] = c
	convsMu.Unlock()
	defer func() { convsMu.Lock(); delete(convs, "c4"); convsMu.Unlock() }()
	if w := pideComo("otro", "POST", "/v1/calificacion", `{"conversacion":"c4","mid":"m1","valor":-1}`, calificacion, nil); w.Code != 404 {
		t.Fatalf("otro cliente califico: %d", w.Code)
	}
	for _, b := range []string{`{"conversacion":"c4","mid":"m1","valor":5}`, `{"conversacion":"c4","mid":"","valor":1}`} {
		if w := pideComo("u4", "POST", "/v1/calificacion", b, calificacion, nil); w.Code != 400 {
			t.Fatalf("%s: %d", b, w.Code)
		}
	}
	if w := pideComo("u4", "POST", "/v1/calificacion", `{"conversacion":"c4","mid":"m1","valor":-1,"comentario":"es Paris"}`, calificacion, nil); w.Code != 200 {
		t.Fatalf("calificar: %d", w.Code)
	}
	b, _ := os.ReadFile(filepath.Join(d, "calificaciones.jsonl"))
	if s := string(b); !strings.Contains(s, `"respuesta":"Madrid"`) || !strings.Contains(s, "capital de Francia") || !strings.Contains(s, "es Paris") {
		t.Fatalf("registro: %s", s)
	}
	quitaDeRegistros("u4")
	if b, _ := os.ReadFile(filepath.Join(d, "calificaciones.jsonl")); strings.Contains(string(b), "Madrid") {
		t.Fatal("no se borro con «Borrar mis datos»")
	}
}

func TestDescargarMisDatos(t *testing.T) {
	d := t.TempDir()
	*dirAPI, *dirReg = d, d
	mio := &conversacion{ID: "c5", Cliente: "u5", Titulo: "hola", Mensajes: []*mensaje{{Role: "system", Content: "SISTEMA"}, {Role: "user", Content: "hola"}, {Role: "assistant", Content: "¡Hola!"}, {Role: "assistant", Content: "Listo.", oculto: true}},
		Archivos: []*archivoConv{{N: 1, Nombre: "gato.png", Tipo: "imagen", Origen: "genera_imagen", URL: "/salidas/x/gato.png"}}}
	otro := &conversacion{ID: "c6", Cliente: "u6", Mensajes: []*mensaje{{Role: "user", Content: "secreto de otro"}}}
	convsMu.Lock()
	convs["c5"], convs["c6"] = mio, otro
	convsMu.Unlock()
	defer func() { convsMu.Lock(); delete(convs, "c5"); delete(convs, "c6"); convsMu.Unlock() }()
	w := pideComo("u5", "GET", "/v1/mis-datos", "", exportaMisDatos, nil)
	s := w.Body.String()
	if w.Code != 200 || !strings.Contains(w.Header().Get("Content-Disposition"), "attachment") {
		t.Fatalf("%d %v", w.Code, w.Header())
	}
	if !strings.Contains(s, "¡Hola!") || !strings.Contains(s, "gato.png") || strings.Contains(s, "secreto de otro") || strings.Contains(s, "SISTEMA") || strings.Contains(s, "Listo.") {
		t.Fatalf("exportado: %s", s)
	}
}

func TestAchicaVideoCabe(t *testing.T) {
	if _, err := exec.LookPath("ffmpeg"); err != nil {
		t.Skip("sin ffmpeg")
	}
	d := t.TempDir()
	v := filepath.Join(d, "v.mp4")
	if err := exec.Command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=25:duration=8", "-f", "lavfi", "-i", "sine=duration=8",
		"-c:v", "libx264", "-preset", "ultrafast", "-qp", "0", "-c:a", "aac", "-shortest", v).Run(); err != nil {
		t.Fatal(err)
	}
	st, _ := os.Stat(v)
	max := st.Size() / 4
	l := achicaVideo(v, max)
	if l == "" {
		t.Fatal("no lo achico")
	}
	if sl, _ := os.Stat(l); sl.Size() > max || sl.Size() == 0 {
		t.Fatalf("pesa %d > %d", sl.Size(), max)
	}
	if achicaVideo(v, 1000) != "" {
		t.Fatal("con un limite imposible no debe compartir un video ilegible")
	}
}
