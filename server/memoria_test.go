package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"sync/atomic"
	"testing"
	"time"
	"unicode/utf8"
)

func memoriaDe(t *testing.T, n int) *memoria {
	*dirAPI = t.TempDir()
	m := cargaMemoria("ana")
	var xs []string
	for i := 0; i < n; i++ {
		xs = append(xs, fmt.Sprintf("nota numero %d", i))
	}
	if k := m.anota(xs, true); k != n {
		t.Fatalf("anota %d de %d", k, n)
	}
	return m
}

func junta(a, b string) (string, error) { return "El usuario (" + a + " + " + b + ")", nil }

// arbol de OptMem: bloques alineados de 2^k; al despertar, lo reciente tal cual y lo viejo resumido, sin pasar del limite de lineas
func TestMemoriaArbol(t *testing.T) {
	m := memoriaDe(t, 10)
	var llamadas atomic.Int32 // los de un nivel van en paralelo
	m.resume(func(a, b string) (string, error) { llamadas.Add(1); return junta(a, b) })
	if llamadas.Load() != 8 || m.arbol["0-7"] == "" || m.arbol["8-9"] == "" || m.arbol["0-9"] != "" {
		t.Fatalf("%d resumenes: %v", llamadas.Load(), m.arbol)
	}
	m = cargaMemoria("ana") // del disco igual
	if len(m.notas) != 10 || m.arbol["0-3"] != "El usuario (El usuario (nota numero 0 + nota numero 1) + El usuario (nota numero 2 + nota numero 3))" {
		t.Fatalf("recarga: %d %q", len(m.notas), m.arbol["0-3"])
	}
	d := m.despierta(4)
	if len(d) != 4 || d[0] != m.arbol["0-3"] || d[1] != m.arbol["4-7"] || d[2] != "nota numero 8" || d[3] != "nota numero 9" {
		t.Fatalf("despierta(4) = %q", d)
	}
	if d := m.despierta(100); len(d) != 10 || d[0] != "nota numero 0" { // cabe todo: todas tal cual
		t.Fatalf("despierta(100) = %q", d)
	}
	if d := m.despierta(1); len(d) != 1 { // menos lineas que bloques: los mas recientes
		t.Fatalf("despierta(1) = %q", d)
	}
	if !m.borra(9) || m.borra(9) || m.borra(99) {
		t.Fatal("borra")
	}
	if _, ok := m.arbol["8-9"]; ok {
		t.Fatal("8-9 no se invalido")
	}
	llamadas.Store(0)
	m.resume(func(a, b string) (string, error) { llamadas.Add(1); return junta(a, b) })
	if llamadas.Load() != 0 || m.arbol["8-9"] != "nota numero 8" || strings.Contains(strings.Join(m.despierta(100), "|"), "numero 9") {
		t.Fatalf("tras borrar: %d %q", llamadas.Load(), m.arbol["8-9"])
	}
	m = cargaMemoria("ana")
	if len(m.notas) != 10 || m.notas[9].Texto != "" || m.notas[8].Texto != "nota numero 8" {
		t.Fatalf("la posicion es la identidad: %v", m.notas)
	}
}

func TestResumenDelUsuario(t *testing.T) {
	l := llmFalso(t) // contesta "Me llamo Ana, codigo 58213"
	defer l.Close()
	*llmURL = l.URL
	if r, err := juntaUsuario("a", "b"); err != nil || r != "El usuario: Me llamo Ana, codigo 58213" {
		t.Fatalf("%q %v", r, err)
	}
	if r, _ := juntaChat("a", "b"); r != "Me llamo Ana, codigo 58213" {
		t.Fatalf("chat: %q", r)
	}
}

func TestMemoriaSinResumenes(t *testing.T) {
	m := memoriaDe(t, 30)
	if d := m.despierta(5); len(d) != 5 || d[4] != "nota numero 29" {
		t.Fatalf("%q", d)
	}
}

func TestNotas(t *testing.T) {
	r := parseaNotas("- El usuario se llama Ana.\n2. Prefiere la voz de hombre\n\n* ok\nNADA\n" + strings.Repeat("x", 400))
	if len(r) != 3 || r[0] != "El usuario se llama Ana." || r[1] != "El usuario: Prefiere la voz de hombre" {
		t.Fatalf("%q", r)
	}
	if r := parseaNotas("El usuario pregunto su nombre.\nEl usuario solicitó opciones de estilo.\nEl usuario no proporcionó información identificable.\nEl usuario mostró interés en el estilo\nEl usuario no ha especificado preferencias de respuesta.\nNo se ha proporcionado ninguna información personal.\nEl usuario es panadero"); len(r) != 1 {
		t.Fatalf("basura de la prueba real: %q", r)
	}
	if !esPregunta("¿como me llamo") || !esPregunta("como se llama mi perro?") || esPregunta("me llamo Ana") {
		t.Error("esPregunta")
	}
	if len(parseaNotas("NADA")) != 0 || len(parseaNotas(strings.Repeat("dato largo\n", 9))) != NotasPorVez {
		t.Fatal("nada / maximo")
	}
	m := memoriaDe(t, 0)
	if m.anota([]string{"El usuario se llama Ana", "el usuario se llama ana", strings.Repeat("ñ", 300)}, true) != 2 || len(m.notas[1].Texto) > NotaMax {
		t.Fatalf("repetidas y largo: %v", m.notas)
	}
}

func TestRecuerda(t *testing.T) {
	m := memoriaDe(t, 0)
	m.anota([]string{"El usuario tiene un perro llamado Firulais", "Trabaja en una panaderia en Puebla", "Prefiere respuestas cortas"}, true)
	if r := m.recuerda("como se llama mi perro?", ""); len(r) != 0 { // "perro": 5 letras, "llama" no esta en la nota de la panaderia
		if r[0] != "El usuario tiene un perro llamado Firulais" {
			t.Fatalf("%q", r)
		}
	} else {
		t.Fatal("no recordo al perro")
	}
	if r := m.recuerda("que tal la panaderia de Puebla?", "Trabaja en una panaderia en Puebla"); len(r) != 0 { // ya esta en la memoria de la conversacion
		t.Fatalf("repite: %q", r)
	}
	if r := m.recuerda("hola", ""); len(r) != 0 {
		t.Fatalf("hola: %q", r)
	}
}

func TestMemoriaConversaciones(t *testing.T) {
	*dirAPI = t.TempDir()
	l := llmFalso(t)
	defer l.Close()
	*llmURL = l.URL
	w := trabajadorFalso()
	defer w.Close()
	*trabajador = w.URL
	convsMu.Lock() // sin las conversaciones de otras pruebas: el modelo falso le pone a todos la misma nota
	clear(convs)
	convsMu.Unlock()
	tokSistema = tokens(sistema)
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	pideChat(t, srv, "ana", "", "hola, me llamo Ana")
	viejo := *memInactiva
	*memInactiva = 0
	defer func() { *memInactiva = viejo }()
	time.Sleep(10 * time.Millisecond)
	anotaPendientes()
	pide := func(cli, metodo, ruta, cuerpo string) map[string]any {
		req, _ := http.NewRequest(metodo, srv.URL+ruta, strings.NewReader(cuerpo))
		req.Header.Set("X-Cliente", cli)
		r, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		var o map[string]any
		json.NewDecoder(r.Body).Decode(&o)
		r.Body.Close()
		return o
	}
	o := pide("ana", "GET", "/v1/memoria", "")
	if ns, _ := o["notas"].([]any); len(ns) != 1 || !strings.Contains(fmt.Sprint(ns[0]), "Me llamo Ana") || o["activa"] != true {
		t.Fatalf("memoria de ana: %v", o)
	}
	if ns, _ := pide("beto", "GET", "/v1/memoria", "")["notas"].([]any); len(ns) != 0 {
		t.Fatal("beto ve la memoria de ana")
	}
	_, ev := pideChat(t, srv, "ana", "", "otra conversacion")
	var id struct{ ID string }
	json.Unmarshal(ev[0].dato, &id)
	convsMu.Lock()
	c := convs[id.ID]
	convsMu.Unlock()
	if ms := c.todos(); ms[0].Content != sistema || len(ms) < 3 || ms[1].Role != "user" || !strings.Contains(ms[1].Content, "Me llamo Ana") {
		t.Fatalf("la conversacion nueva no recuerda: %q", ms[1].Content)
	}
	if c.Notado != 0 || c.Turnos != 1 {
		t.Fatalf("turnos %d notado %d", c.Turnos, c.Notado)
	}
	b, _ := os.ReadFile(rutaConv("ana", id.ID)) // la memoria de la conversacion se guarda con ella
	if !strings.Contains(string(b), "Me llamo Ana") {
		t.Fatal("no se guardo la memoria de la conversacion")
	}
	pide("ana", "POST", "/v1/memoria", `{"activa": false}`)
	if textoMemoria("ana") != "" || recuerdos("ana", "Ana codigo", "") != "" {
		t.Fatal("apagada y se usa")
	}
	if o := pide("ana", "POST", "/v1/memoria", `{"activa": true}`); o["activa"] != true || recuerdos("ana", "cual es mi codigo", "") == "" {
		t.Fatalf("encendida: %v", o)
	}
	if o := pide("ana", "DELETE", "/v1/memoria/0", ""); len(o["notas"].([]any)) != 0 {
		t.Fatalf("borrar una: %v", o)
	}
	pide("ana", "POST", "/v1/memoria", `{"activa": false}`)
	if o := pide("ana", "DELETE", "/v1/memoria", ""); len(o["notas"].([]any)) != 0 || o["activa"] != false {
		t.Fatalf("borrar todo: %v", o)
	}
	if _, err := os.Stat(filepath.Join(dirCliente("ana"), "memoria", "LOG.txt")); err == nil {
		t.Fatal("borrar todo")
	}
}

func TestMemoriaNoAnotaHaciaAtras(t *testing.T) { // al arrancar: las conversaciones viejas del disco no llenan la memoria (152 en la primera prueba real)
	*dirAPI = t.TempDir()
	for i, hace := range []time.Duration{2 * time.Hour, time.Minute} {
		c := &conversacion{ID: fmt.Sprintf("%016x", i+1), Cliente: "ana", Turnos: 3, usado: time.Now().Add(-hace)}
		c.guarda()
	}
	cargaConversaciones()
	convsMu.Lock()
	vieja, reciente := convs[fmt.Sprintf("%016x", 1)], convs[fmt.Sprintf("%016x", 2)]
	delete(convs, vieja.ID)
	delete(convs, reciente.ID)
	convsMu.Unlock()
	if vieja.Notado != 3 || reciente.Notado != 0 {
		t.Fatalf("vieja %d, reciente %d", vieja.Notado, reciente.Notado)
	}
}

// memoria del chat: compactar varias veces guarda TODO lo que sale del contexto; el contexto lleva <= ChatLineas lineas (lo viejo resumido);
// un dato del principio se encuentra en el crudo aunque ningun resumen lo tenga; borrar la conversacion borra su memoria
func TestMemoriaChat(t *testing.T) {
	*dirAPI = t.TempDir()
	l := llmFalso(t)
	defer l.Close()
	*llmURL = l.URL
	c := &conversacion{ID: "00000000000000aa", Cliente: "ana"}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: "mi numero de pedido es 77123-QX y va a la calle Encino"}, &mensaje{Role: "assistant", Content: "Anotado."})
	for i := 0; i < 40; i++ {
		c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: fmt.Sprintf("pregunta de relleno %d", i)}, &mensaje{Role: "assistant", Content: "respuesta larga", ToolCalls: nil},
			&mensaje{Role: "assistant", Content: "Listo.", oculto: true})
		if len(c.Mensajes) > 12 {
			if err := c.compacta(); err != nil {
				t.Fatal(err)
			}
		}
	}
	m := cargaDir(dirMemChat(c))
	if len(m.notas) < 70 || !strings.HasPrefix(m.notas[0].Texto, "Usuario: mi numero de pedido es 77123-QX") {
		t.Fatalf("%d hojas, la primera %q", len(m.notas), m.notas[0].Texto)
	}
	for _, n := range m.notas {
		if strings.Contains(n.Texto, "Listo.") {
			t.Fatal("el Listo oculto no va a la memoria")
		}
	}
	if ls := strings.Split(c.Resumen, "\n"); len(ls) > ChatLineas || !strings.Contains(c.Resumen, "58213") || strings.Contains(c.Resumen, "77123") {
		t.Fatalf("%d lineas: %q", len(ls), c.Resumen)
	}
	if r := recuerdosChat(c, "cual era mi numero de pedido?"); !strings.Contains(r, "77123-QX") { // ...pero se encuentra en el crudo
		t.Fatalf("recuerdo: %q", r)
	}
	if r := recuerdosChat(c, "en que fecha hice el pedido?"); !strings.Contains(r, "77123-QX") { // "hice", 4 letras, cuenta
		t.Fatalf("hice: %q", r)
	}
	if recuerdosChat(c, "hola") != "" || recuerdosChat(&conversacion{ID: "00000000000000bb", Cliente: "ana"}, "pedido") != "" {
		t.Fatal("recuerdos de mas")
	}
	borraMemChat(c)
	if _, err := os.Stat(dirMemChat(c)); err == nil {
		t.Fatal("no se borro")
	}
	if x := trozo(strings.Repeat("á", 400)+" pedido "+strings.Repeat("é", 400), map[string]bool{"pedido": true}); !utf8.ValidString(x) || !strings.Contains(x, "pedido") || len(x) > ChatTrozo+12 {
		t.Fatal("trozo")
	}
}

func TestTextoMensajeChat(t *testing.T) { // la hoja lleva la peticion y el resultado, no el JSON de la llamada ni el plan
	args, _ := json.Marshal(map[string]any{"peticion": "escribe un manual de higiene", "archivos": []int{1}})
	ll := []any{map[string]any{"id": "t1", "type": "function", "function": map[string]any{"name": "usar_expertos", "arguments": string(args)}}}
	if r, x := textoMensaje(&mensaje{Role: "assistant", ToolCalls: ll}); r != "Asistente" || x != "pidio a los expertos: escribe un manual de higiene" {
		t.Fatalf("%q %q", r, x)
	}
	if _, x := textoMensaje(&mensaje{Role: "tool", Content: "[Use expertos: #1=responde(preguntas=#P); responde(#1)] Resultado: [\"lavarse las manos\"]"}); x != "[\"lavarse las manos\"]" {
		t.Fatalf("%q", x)
	}
	if r, _ := textoMensaje(&mensaje{Role: "assistant", Content: "Listo.", oculto: true}); r != "" {
		t.Fatal("oculto")
	}
}

func TestCompletaAuxNoRazona(t *testing.T) {
	antesB, antesP, antesURL, antesAux := chatBonsai, chatPiensa, *llmURL, *llmAuxURL
	defer func() {
		chatBonsai, chatPiensa, *llmURL, *llmAuxURL = antesB, antesP, antesURL, antesAux
		modeloVisto.Lock()
		modeloVisto.nombre = ""
		modeloVisto.Unlock()
	}()
	chatBonsai, chatPiensa, *llmAuxURL = true, true, ""
	var pienso atomic.Bool
	var llamadas atomic.Int32
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/v1/models" {
			fmt.Fprint(w, `{"data":[{"id":"Ternary-Bonsai-2.5-27B-Q2_0.gguf"}]}`)
			return
		}
		llamadas.Add(1)
		var q struct {
			ChatTemplateKwargs map[string]bool `json:"chat_template_kwargs"`
		}
		json.NewDecoder(r.Body).Decode(&q)
		if q.ChatTemplateKwargs["enable_thinking"] {
			pienso.Store(true)
		}
		fmt.Fprint(w, `{"choices":[{"message":{"content":"El usuario: trabaja en Go"}}]}`)
	}))
	defer srv.Close()
	*llmURL = srv.URL
	modeloVisto.Lock()
	modeloVisto.nombre = ""
	modeloVisto.Unlock()
	out, err := completaAux([]*mensaje{{Role: "user", Content: "hola"}}, 120)
	if err != nil || out != "El usuario: trabaja en Go" {
		t.Fatalf("completaAux: %q %v", out, err)
	}
	if pienso.Load() || llamadas.Load() != 1 {
		t.Fatalf("completaAux activó razonamiento o reintentó de más: pienso=%v llamadas=%d", pienso.Load(), llamadas.Load())
	}
}

func TestAnotaPendientesRespetaEncargoActivo(t *testing.T) {
	*dirAPI = t.TempDir()
	var llamadas atomic.Int32
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		llamadas.Add(1)
		fmt.Fprint(w, `{"choices":[{"message":{"content":"El usuario se llama Ana"}}]}`)
	}))
	defer srv.Close()
	antesURL, antesInact := *llmURL, *memInactiva
	*llmURL, *memInactiva = srv.URL, 0
	defer func() { *llmURL, *memInactiva = antesURL, antesInact }()
	convsMu.Lock()
	clear(convs)
	c := &conversacion{ID: "00000000000000ee", Cliente: "ana", Turnos: 1, usado: time.Now().Add(-time.Minute),
		Mensajes: []*mensaje{{Role: "user", Content: "me llamo Ana"}}}
	convs[c.ID] = c
	convsMu.Unlock()
	defer func() { convsMu.Lock(); delete(convs, c.ID); convsMu.Unlock() }()
	enc := &encargo{cambio: make(chan struct{})}
	encargos.Store("ana:test-mem", enc)
	defer encargos.Delete("ana:test-mem")
	anotaPendientes()
	if llamadas.Load() != 0 || c.Notado != 0 {
		t.Fatalf("anotaPendientes corrió durante un encargo activo: llamadas=%d notado=%d", llamadas.Load(), c.Notado)
	}
	enc.mu.Lock()
	enc.fin = true
	enc.mu.Unlock()
	anotaPendientes()
	if llamadas.Load() == 0 || c.Notado != 1 {
		t.Fatalf("anotaPendientes no corrió al terminar el encargo: llamadas=%d notado=%d", llamadas.Load(), c.Notado)
	}
}

func TestMemoriaResumeRespetaParalelo(t *testing.T) {
	antes := paralelo
	paralelo = 2
	defer func() { paralelo = antes }()
	m := memoriaDe(t, 16)
	var enCurso, pico atomic.Int32
	err := m.resume(func(a, b string) (string, error) {
		cur := enCurso.Add(1)
		for {
			prev := pico.Load()
			if cur <= prev || pico.CompareAndSwap(prev, cur) {
				break
			}
		}
		time.Sleep(10 * time.Millisecond)
		enCurso.Add(-1)
		return junta(a, b)
	})
	if err != nil {
		t.Fatal(err)
	}
	if pico.Load() > 2 {
		t.Fatalf("resume lanzó %d llamadas simultáneas con paralelo=2", pico.Load())
	}
}

func TestPermisosPrivados(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("permisos POSIX")
	}
	t.Setenv("VELANOVUS_DATA", t.TempDir())
	antesAPI := *dirAPI
	*dirAPI = t.TempDir()
	defer func() { *dirAPI = antesAPI }()
	m := cargaMemoria("ana")
	m.anota([]string{"nota 1", "nota 2"}, true)
	m.resume(junta)
	c := &conversacion{ID: "00000000000000ff", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "hola"}}}
	c.guarda()
	if err := guardaProgramadas("ana", []programada{{ID: "p1", Pedido: "clima", Hora: "08:00"}}); err != nil {
		t.Fatal(err)
	}
	if err := guardaAparatos([]aparato{{ID: "a1", Huella: "h", Cliente: "ana", Nombre: "Tel"}}); err != nil {
		t.Fatal(err)
	}
	for _, f := range []string{
		filepath.Join(m.dir, "LOG.txt"),
		filepath.Join(m.dir, "arbol.json"),
		rutaConv("ana", c.ID),
		rutaProgramadas("ana"),
		rutaAparatos(),
	} {
		st, err := os.Stat(f)
		if err != nil {
			t.Fatalf("stat %s: %v", f, err)
		}
		if perm := st.Mode().Perm(); perm&0o077 != 0 {
			t.Errorf("%s tiene permisos demasiado abiertos: %04o (debe ser 0600)", f, perm)
		}
	}
}
