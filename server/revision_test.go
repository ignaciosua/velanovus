package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"
)

func TestCompactaResumenUnico(t *testing.T) {
	*dirAPI = t.TempDir()
	l := llmFalso(t)
	defer l.Close()
	*llmURL = l.URL
	viejo := *memChat
	*memChat = false
	defer func() { *memChat = viejo }()
	c := &conversacion{ID: "00000000000000cc", Cliente: "ana"}
	for i := 0; i < 10; i++ {
		c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: "hola"}, &mensaje{Role: "assistant", Content: "que tal"})
	}
	if err := c.compacta(); err != nil || c.Resumen != "Me llamo Ana, codigo 58213" || len(c.Mensajes) != Conserva || c.Compactaciones != 1 {
		t.Fatalf("%v %q %d %d", err, c.Resumen, len(c.Mensajes), c.Compactaciones)
	}
	if _, err := os.Stat(dirMemChat(c)); err == nil {
		t.Fatal("sin memoria del chat no se crea su carpeta")
	}
	c.Mensajes = c.Mensajes[:2]
	if c.compacta() != nil || c.Compactaciones != 1 { // pocos mensajes: no hay nada que compactar
		t.Fatal("compacto de mas")
	}
}

func TestClaveSesiones(t *testing.T) { // la clave se crea una vez (0600) y se reusa; si esta danada se crea otra
	*dirAPI = t.TempDir()
	viejo := clave
	defer func() { clave = viejo }()
	cargaClave()
	f := filepath.Join(*dirAPI, ".clave")
	st, err := os.Stat(f)
	if err != nil || (runtime.GOOS != "windows" && st.Mode().Perm() != 0o600) || len(clave) != 32 {
		t.Fatalf("%v %v", err, st)
	}
	a := string(clave)
	cargaClave()
	if string(clave) != a {
		t.Fatal("al reiniciar cambio la clave: todas las sesiones se perderian")
	}
	os.WriteFile(f, []byte("corta"), 0o600)
	if cargaClave(); len(clave) != 32 || string(clave) == a {
		t.Fatal("clave danada")
	}
}

func TestLimpiaRegistros(t *testing.T) {
	*dirReg, *dirAPI = t.TempDir(), t.TempDir()
	viejo, nuevo, err := filepath.Join(*dirReg, "turnos-2026-01-01.jsonl"), filepath.Join(*dirReg, "turnos-2026-11-16.jsonl"), filepath.Join(*dirReg, "errores.jsonl")
	for _, f := range []string{viejo, nuevo} {
		os.WriteFile(f, []byte("{}\n"), 0o644)
	}
	hoy := time.Now().Format("2006-01-02 15:04:05")
	os.WriteFile(err, []byte(`{"t":"2026-01-01 10:00:00","error":"viejo"}`+"\n"+`{"t":"`+hoy+`","error":"nuevo"}`+"\n"), 0o644)
	hace := time.Now().Add(-40 * 24 * time.Hour)
	os.Chtimes(viejo, hace, hace)
	m := cargaMemoria("ana")
	m.anota([]string{"nota vieja", "nota nueva"}, true)
	os.WriteFile(filepath.Join(m.dir, "LOG.txt"), []byte("2026-01-01\tnota vieja\n"+hoy[:10]+"\tnota nueva\n"), 0o644)
	limpiaRegistros(VidaTurnos)
	if _, e := os.Stat(viejo); e == nil {
		t.Fatal("no borro el viejo")
	}
	if _, e := os.Stat(nuevo); e != nil {
		t.Fatal("borro el nuevo")
	}
	if b, _ := os.ReadFile(err); strings.Contains(string(b), "viejo") || !strings.Contains(string(b), "nuevo") {
		t.Fatalf("errores: %s", b)
	}
	if n := cargaMemoria("ana").notas; len(n) != 2 || n[0].Texto != "" || n[1].Texto != "nota nueva" {
		t.Fatalf("memoria: %v", n)
	}
}

func TestOlvidarEnConversacionAbierta(t *testing.T) { // antes, lo olvidado seguia en el prompt de las conversaciones ya abiertas
	*dirAPI = t.TempDir()
	l := llmFalso(t)
	defer l.Close()
	*llmURL = l.URL
	m := cargaMemoria("ana")
	m.anota([]string{"El usuario se llama Ana", "El usuario tiene un gato"}, true)
	c := &conversacion{ID: "00000000000000dd", Cliente: "ana", Memoria: textoMemoria("ana")}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	defer func() { convsMu.Lock(); delete(convs, c.ID); convsMu.Unlock() }()
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	pide := func(metodo, ruta, cuerpo string) {
		req, _ := http.NewRequest(metodo, srv.URL+ruta, strings.NewReader(cuerpo))
		req.Header.Set("X-Cliente", "ana")
		r, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		r.Body.Close()
	}
	espera := func(ok func(string) bool, que string) {
		for i := 0; i < 200; i++ {
			c.mu.Lock()
			x := c.Memoria
			c.mu.Unlock()
			if ok(x) {
				return
			}
			time.Sleep(10 * time.Millisecond)
		}
		t.Fatal(que)
	}
	pide("DELETE", "/v1/memoria/1", "")
	espera(func(x string) bool { return strings.Contains(x, "Ana") && !strings.Contains(x, "gato") }, "olvidar una nota")
	pide("POST", "/v1/memoria", `{"activa": false}`)
	espera(func(x string) bool { return x == "" }, "apagar")
}

func TestCarpetaNoEsArchivo(t *testing.T) {
	*dirAPI = t.TempDir()
	c := &conversacion{Cliente: "ana"}
	n := c.registraResultado(map[string]any{"plan": "#1=comprime(rutas=#0)\nresponde(#1)\n", "respuesta": []any{
		map[string]any{"archivo": "/v1/archivos/ana/tareas", "tipo": "carpeta", "nombre": "tareas"},
		map[string]any{"archivo": "/v1/archivos/ana/tareas.tar.zst", "tipo": "archivo", "nombre": "tareas.tar.zst"}}})
	if len(n) != 1 || len(c.Archivos) != 1 || c.Archivos[0].Nombre != "tareas.tar.zst" {
		t.Fatalf("%d nuevos: %+v", len(n), c.Archivos)
	}
}

func TestNombreDeLaFuente(t *testing.T) {
	*dirAPI = t.TempDir()
	c := &conversacion{Cliente: "ana"}
	out := func(n int) map[string]any {
		return map[string]any{"archivo": fmt.Sprintf("/v1/archivos/ana/tareas/x/imagen_%d.png", n), "tipo": "imagen"}
	}
	c.registraResultado(map[string]any{"plan": "#1=objetos(imagenes=#0)\nresponde(#1)\n", "respuesta": []any{map[string]any{"imagen": out(1)}, map[string]any{"imagen": out(2)}}},
		"gatos.png", "una_mesa_para_comer_con_sillas_y_mantel.png")
	c.registraResultado(map[string]any{"plan": "#1=genera_imagen(descripciones=[\"x\"])\nresponde(#1)\n", "respuesta": []any{out(3)}})
	c.registraResultado(map[string]any{"plan": "#1=mejora_imagen(imagenes=#0,op=\"quita_fondo\")\nresponde(#1)\n", "respuesta": []any{out(4)}}, "objetos_gatos_1.png")
	var ns []string
	c.registraResultado(map[string]any{"plan": "#1=comprime(rutas=#0)\nresponde(#1)\n", "respuesta": []any{out(5)}}, "sin_fondo_objetos_gatos_4.png")
	for _, a := range c.Archivos {
		ns = append(ns, a.Nombre)
	}
	if j := strings.Join(ns, " "); j != "objetos_gatos_1.png objetos_una_mesa_para_comer_2.png genera_imagen_3.png sin_fondo_gatos_4.png comprime_gatos_5.png" {
		t.Fatal(j)
	}
}

func TestLaUltima(t *testing.T) {
	d := t.TempDir()
	c := &conversacion{Cliente: "ana"}
	for i, x := range []string{"a.png", "b.png", "c.txt", "d.png", "e.mp3"} {
		r := filepath.Join(d, x)
		os.WriteFile(r, []byte("x"), 0o644)
		c.agrega(r, x, map[bool]string{true: "subido", false: "genera_imagen"}[i == 0])
	}
	if r, _, _ := c.resuelve([]int{1, 2, 3, 4, 5}, "aumenta la resolución de la última imagen", ""); len(r) != 1 || !strings.HasSuffix(r[0], "d.png") {
		t.Fatalf("la ultima imagen: %v", r)
	}
	if r, _, _ := c.resuelve([]int{1, 2, 4}, "comprime las últimas imágenes", ""); len(r) != 3 {
		t.Fatalf("plural: %v", r)
	}
	if r, _, _ := c.resuelve([]int{1, 2, 3, 4, 5}, "transcribelo", "transcribe el ultimo audio"); len(r) != 1 || !strings.HasSuffix(r[0], "e.mp3") {
		t.Fatalf("el ultimo audio (mensaje): %v", r)
	}
}

func TestTodasYPorNombre(t *testing.T) {
	d := t.TempDir()
	c := &conversacion{Cliente: "ana"}
	for _, x := range [][2]string{{"una_mesa.png", "genera_imagen"}, {"gatos_1.png", "genera_imagen"}, {"objetos_gatos_3.png", "objetos"}, {"un_bosque.png", "genera_imagen"}, {"objetos_una_mesa_5.png", "objetos"}} {
		r := filepath.Join(d, x[0])
		os.WriteFile(r, []byte("x"), 0o644)
		c.agrega(r, x[0], x[1])
	}
	_, n, _ := c.resuelve([]int{1, 2, 3, 4, 5}, "detecta objetos en todas las imágenes", "corre el detector en todas")
	if strings.Join(n, " ") != "una_mesa.png gatos_1.png un_bosque.png" {
		t.Fatalf("todas: %v", n)
	}
	if _, n, _ = c.resuelve([]int{1, 2, 3, 4, 5}, "detecta objetos en todas las imágenes", "corre el detector en la de bosque"); strings.Join(n, " ") != "un_bosque.png" {
		t.Fatalf("por nombre: %v", n)
	}
	c.agrega(filepath.Join(d, "una_mesa.png"), "busca_objeto_largo_6.png", "busca_objeto") // cuadro de una busqueda en video
	if _, n, _ = c.resuelve([]int{1, 6}, "busca donde aparece un gato", "y ahora donde sale un gato?"); strings.Join(n, " ") != "una_mesa.png" {
		t.Fatalf("cuadros de busca_objeto: %v", n)
	}
	if _, n, _ = c.resuelve([]int{3}, "describe la imagen", "describe la imagen con las cajas"); strings.Join(n, " ") != "objetos_gatos_3.png" {
		t.Fatalf("pedida a proposito: %v", n)
	}
	// nombres por posicion: la 2a imagen sin objetos (sin archivo) no corre el nombre de la 3a
	*dirAPI = t.TempDir()
	c2 := &conversacion{Cliente: "ana"}
	img := func(i int) map[string]any {
		return map[string]any{"imagen": map[string]any{"archivo": fmt.Sprintf("/v1/archivos/ana/tareas/x/imagen_%d.png", i), "tipo": "imagen"}}
	}
	c2.registraResultado(map[string]any{"plan": "#1=objetos(imagenes=#0)\nresponde(#1)\n", "respuesta": []any{img(1), map[string]any{"objetos": []any{}}, img(2)}}, "mesa.png", "bosque.png", "pajaros.png")
	if c2.Archivos[0].Nombre != "objetos_mesa_1.png" || c2.Archivos[1].Nombre != "objetos_pajaros_2.png" {
		t.Fatalf("nombres: %s %s", c2.Archivos[0].Nombre, c2.Archivos[1].Nombre)
	}
}

func TestOrigenEnRegistro(t *testing.T) {
	*dirReg = t.TempDir()
	if origenValido("sugerencia") != "sugerencia" || origenValido("<script>") != "" || origenValido("") != "" {
		t.Fatal("origenValido")
	}
	c := &conversacion{}
	(&bitacora{cliente: "ana", mensaje: "hazlo más difícil", t0: time.Now(), origen: origenValido("sugerencia")}).escribe(c, false)
	(&bitacora{cliente: "ana", mensaje: "hola", t0: time.Now()}).escribe(c, false)
	b, _ := os.ReadFile(filepath.Join(*dirReg, "turnos-"+time.Now().Format("2006-01-02")+".jsonl"))
	l := strings.Split(strings.TrimSpace(string(b)), "\n")
	if len(l) != 2 || !strings.Contains(l[0], `"origen":"sugerencia"`) || strings.Contains(l[1], "origen") {
		t.Fatal(string(b))
	}
}

func TestEstadosEnRegistro(t *testing.T) {
	*dirReg = t.TempDir()
	b := &bitacora{cliente: "ana", mensaje: "haz un juego", t0: time.Now()}
	for _, e := range []string{"Pensando", "el código se cortó: lo vuelvo a escribir más corto", "el código se cortó: lo vuelvo a escribir más corto"} {
		b.evento("estado", map[string]string{"estado": e})
	}
	b.evento("estado", map[string]any{"estado": "usando expertos", "plan": "x"}) // con plan: no es texto de estado
	b.escribe(&conversacion{}, false)
	l, _ := os.ReadFile(filepath.Join(*dirReg, "turnos-"+time.Now().Format("2006-01-02")+".jsonl"))
	if !strings.Contains(string(l), `"estados":["Pensando","el código se cortó: lo vuelvo a escribir más corto"]`) {
		t.Fatal(string(l))
	}
}
