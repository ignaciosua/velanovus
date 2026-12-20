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

func TestAplicaBloques(t *testing.T) {
	cod := "let a = 1;\nfunction r() { x = 240; y = 260; dx = 0; }\nlet b = 2;\n"
	nuevo, ok := aplicaBloques(cod, "Causa: aparece en el agua.\n<<<<<<< BUSCA\nfunction r() { x = 240; y = 260;   \n=======\nfunction r() { x = 240; y = 310;\n>>>>>>> REEMPLAZA\n"+
		"<<<<<<< BUSCA\nlet b = 2;\n=======\nlet b = 5;\n>>>>>>> REEMPLAZA")
	if !ok || nuevo != "let a = 1;\nfunction r() { x = 240; y = 310; dx = 0; }\nlet b = 5;\n" {
		t.Fatalf("%v %q", ok, nuevo)
	}
	if nuevo, ok := aplicaBloques("a\nfin.\n", "Agrego la posdata.\n<<<<<<< REEMPLAZA\nfin.\n=======\nfin.\n\nP.D. hola\n>>>>>>>\n"); !ok || nuevo != "a\nfin.\n\nP.D. hola\n" {
		t.Fatalf("marcas mal nombradas (real): %v %q", ok, nuevo)
	}
	for _, malo := range []string{
		"sin bloques",
		"<<<<<<< BUSCA\nno existe\n=======\nx\n>>>>>>> REEMPLAZA",
		"<<<<<<< BUSCA\nlet a = 1;\n=======\nlet a = 1;\n>>>>>>> REEMPLAZA", // no cambia nada (la rana: BUSCA = REEMPLAZA)
		"<<<<<<< BUSCA\nlet\n=======\nconst\n>>>>>>> REEMPLAZA",             // no es unico
	} {
		if _, ok := aplicaBloques(cod, malo); ok {
			t.Errorf("debia fallar: %q", malo)
		}
	}
	contrato := "## Clausulas\n\n4. **Servicios.** Luz y agua por cuenta del arrendatario.\n5. **Mascotas.** No se permiten mascotas en el inmueble.\n6. **Mantenimiento.** Menores por el arrendatario.\n"
	if nuevo, ok := aplicaBloques(contrato, "<<<<<<< BUSCA\n6. **Mascotas.** No se permiten mascotas en el inmueble.\n=======\n6. **Mascotas.** Se permiten mascotas pequeñas.\n>>>>>>> REEMPLAZA"); !ok ||
		!strings.Contains(nuevo, "5. **Mascotas.** Se permiten mascotas pequeñas.\n6. **Mantenimiento.**") {
		t.Fatalf("numero de lista equivocado: %v %q", ok, nuevo)
	}
	if _, ok := aplicaBloques("aaaa bbbb cccc 1\naaaa bbbb cccc 2\n", "<<<<<<< BUSCA\naaaa bbbb cccc 3\n=======\nx\n>>>>>>> REEMPLAZA"); ok {
		t.Fatal("dos renglones igual de parecidos: no se adivina")
	}
	c := &conversacion{Mensajes: []*mensaje{{Role: "assistant", Content: "Aqui:\n```html\n<p>hola</p>\n```\nListo"}, {Role: "assistant", Content: "Listo.", oculto: true}}}
	if c.ultimoHTML() != "<p>hola</p>\n" {
		t.Fatalf("%q", c.ultimoHTML())
	}
}

func TestCorrigeSimulacionPorBloques(t *testing.T) { // la correccion automatica pide solo los cambios; si encajan, no se reescribe todo
	viejo := corrigeHTML
	defer func() { corrigeHTML = viejo }()
	llamadas := 0
	corrigeHTML = func(ms []*mensaje, maxTok int) (string, error) {
		llamadas++
		if !strings.Contains(ms[len(ms)-1].Content, "BUSCA") || maxTok != 2048 {
			t.Errorf("primero se piden solo los cambios: %d %q", maxTok, ms[len(ms)-1].Content)
		}
		return "Se repetia let a.\n<<<<<<< BUSCA\nlet a=2\n=======\na=2\n>>>>>>> REEMPLAZA", nil
	}
	c := &conversacion{ID: "simbloq", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "haz un pajaro"}, {Role: "assistant", Content: "```html\n<html><script>let a=1; let a=2</script></html>\n```\nUn pajaro."}}}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	req, _ := http.NewRequest("POST", srv.URL+"/v1/simulacion", strings.NewReader(`{"conversacion":"simbloq","error":"a is not a function"}`))
	req.Header.Set("X-Cliente", "ana")
	r, err := http.DefaultClient.Do(req)
	if err != nil || r.StatusCode != 200 {
		t.Fatal(err, r.StatusCode)
	}
	if want := "Se repetia let a.\n\n```html\n<html><script>let a=1; a=2</script></html>\n```"; llamadas != 1 || c.Mensajes[1].Content != want {
		t.Fatalf("%d %q", llamadas, c.Mensajes[1].Content)
	}
}

func TestCorrigeConObservacion(t *testing.T) {
	viejo, viejoP := corrigeHTML, corrigePiensa
	defer func() { corrigeHTML, corrigePiensa = viejo, viejoP }()
	var vio string
	corrigeHTML = func([]*mensaje, int) (string, error) { t.Error("termina solo va con razonamiento"); return "", nil }
	corrigePiensa = func(ms []*mensaje, _ int) (string, error) {
		vio = ms[len(ms)-1].Content
		return "La rana nacia en el agua.\n<<<<<<< BUSCA\ny = 260\n=======\ny = 310\n>>>>>>> REEMPLAZA", nil
	}
	c := &conversacion{ID: "simobs", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "haz una rana"}, {Role: "assistant", Content: "```html\n<html><script>let y = 260</script></html>\n```"}}}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	req, _ := http.NewRequest("POST", srv.URL+"/v1/simulacion", strings.NewReader(`{"conversacion":"simobs","error":"","termina":true,"observacion":"A los 0.3 s: state=\"gameover\", lives=0, y=260"}`))
	req.Header.Set("X-Cliente", "ana")
	if r, err := http.DefaultClient.Do(req); err != nil || r.StatusCode != 200 {
		t.Fatal(err)
	}
	if !strings.Contains(vio, "se termina solo") || !strings.Contains(vio, `state="gameover", lives=0`) || !strings.Contains(c.Mensajes[1].Content, "y = 310") {
		t.Fatalf("%q\n%q", vio, c.Mensajes[1].Content)
	}
}

func TestDemo(t *testing.T) { // guion de demostracion: solo juegos, se extrae const DEMO, cache por codigo
	viejo := pideDemoLLM
	defer func() { pideDemoLLM = viejo }()
	llamadas := 0
	pideDemoLLM = func(string) (string, error) {
		llamadas++
		return "```js\nconst DEMO = [{tecla: \"ArrowUp\", ms: 400, espera: \"la rana sube\"}];\n```", nil
	}
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	pide := func(id string) string {
		req, _ := http.NewRequest("POST", srv.URL+"/v1/demo", strings.NewReader(`{"conversacion":"`+id+`"}`))
		req.Header.Set("X-Cliente", "ana")
		r, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		defer r.Body.Close()
		var o map[string]string
		json.NewDecoder(r.Body).Decode(&o)
		return o["demo"]
	}
	juego := &conversacion{ID: "demo1", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "haz un juego de la rana"}, {Role: "assistant", Content: "```html\n<html><script>let y=1</script></html>\n```"}}}
	grafica := &conversacion{ID: "demo2", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "haz una grafica de barras"}, {Role: "assistant", Content: "```html\n<html><svg></svg></html>\n```"}}}
	convsMu.Lock()
	convs[juego.ID], convs[grafica.ID] = juego, grafica
	convsMu.Unlock()
	if d := pide("demo1"); d != `const DEMO = [{tecla: "ArrowUp", ms: 400, espera: "la rana sube"}];` || pide("demo1") != d || llamadas != 1 {
		t.Fatalf("%q %d", d, llamadas)
	}
	if pide("demo2") != "" || llamadas != 1 {
		t.Fatal("una grafica no lleva demostracion")
	}
}

func TestArtefactos(t *testing.T) { // que se edita por bloques: codigo de cualquier lenguaje, documento largo, archivo de texto #n (version nueva)
	doc := strings.Repeat("Estimado Sr. Ramirez, le informamos del nuevo horario. ", 8)
	for _, c := range []struct {
		ms   []*mensaje
		base string
		lang string
		ok   bool
	}{
		{[]*mensaje{{Role: "user", Content: "x"}, {Role: "assistant", Content: "Va:\n```python\ndef f():\n    return 1\n```\nListo"}}, "def f():\n    return 1\n", "python", true},
		{[]*mensaje{{Role: "user", Content: "escribe una carta del horario"}, {Role: "assistant", Content: doc}}, doc, "", true},
		{[]*mensaje{{Role: "user", Content: "escribe una carta del horario"}, {Role: "assistant", Content: doc}, {Role: "user", Content: "cambia el horario"}}, doc, "", true},
		{[]*mensaje{{Role: "user", Content: "x"}, {Role: "assistant", Content: "Hola, ¿qué tal?"}}, "", "", false},
		{[]*mensaje{{Role: "user", Content: "x"}, {Role: "assistant", Content: "```html\n<p>pendulo</p>\n```"}, {Role: "user", Content: "agrega gravedad"}, {Role: "assistant", Content: "Ya estaba incluido."}, {Role: "user", Content: "pon el fondo negro"}}, "<p>pendulo</p>\n", "html", true}, // real: una respuesta corta en medio                                 // respuesta corta: nada que editar
		{[]*mensaje{{Role: "assistant", Content: doc}, {Role: "user", Content: "x"}, {Role: "tool", Content: "[Use expertos...]"}}, "", "", false},                                                                                                                                                 // tras un experto, no
	} {
		a, ok := (&conversacion{Mensajes: c.ms}).ultimoArtefacto()
		if ok != c.ok || a.base != c.base || a.lang != c.lang || a.prosa {
			t.Errorf("%v %q %q", ok, a.base, a.lang)
		}
	}
	expl := &conversacion{Mensajes: []*mensaje{{Role: "user", Content: "¿qué artículo me protege?"}, {Role: "assistant", Content: doc}, {Role: "user", Content: "la tienda no me lo quiere cambiar"}}}
	if a, ok := expl.ultimoArtefacto(); !ok || !a.prosa {
		t.Fatal("explicación")
	}
	if a, _ := (&conversacion{Mensajes: []*mensaje{{Role: "user", Content: "redacta un contrato de arrendamiento"}, {Role: "assistant", Content: doc}}}).ultimoArtefacto(); a.prosa {
		t.Fatal("un documento pedido se edita con cualquier mensaje («ahora sí se permiten mascotas»)")
	}
	for _, m := range []string{"cambia el horario", "hazlo más corto", "quítale el último párrafo", "ponle un título", "más formal por favor", "rewrite it shorter", "Cámbiale la fecha al lunes", "¿puedes cambiarlo a usted?", "¿podrías hacerlo más corto?"} {
		if !pideEditarProsa(m) {
			t.Error("orden de cambio:", m)
		}
	}
	for _, m := range []string{"la tienda no me lo quiere cambiar", "¿qué artículo de la ley me protege?", "¿y el aguinaldo proporcional?", "me despidieron ayer", "investiga y dime tu", "¿qué cambió en la ley?", "¿puedes explicarme el artículo 47?"} {
		if pideEditarProsa(m) {
			t.Error("no es editar el texto anterior:", m)
		}
	}
	viejo := *dirAPI
	defer func() { *dirAPI = viejo }()
	*dirAPI = t.TempDir()
	c := &conversacion{ID: "arch1", Cliente: "ana"}
	os.MkdirAll(filepath.Join(dirCliente("ana"), "textos"), 0o755)
	ruta := filepath.Join(dirCliente("ana"), "textos", "subs.srt")
	os.WriteFile(ruta, []byte("1\n00:00:01,000 --> 00:00:03,000\nLas ventas subieron doce por ciento.\n"), 0o644)
	c.agrega(ruta, "subs.srt", "subtitula")
	if _, ok := c.archivoAEditar("que dice el #1?"); ok {
		t.Error("sin pedido de cambio no se edita")
	}
	a, ok := c.archivoAEditar("en el #1 cambia doce por quince")
	if !ok || a.archivo == nil || a.lang != "srt" || !strings.Contains(a.base, "doce") {
		t.Fatalf("%v %+v", ok, a)
	}
	nuevo, _ := aplicaBloques(a.base, "<<<<<<< BUSCA\nLas ventas subieron doce por ciento.\n=======\nLas ventas subieron quince por ciento.\n>>>>>>> REEMPLAZA")
	v, err := c.guardaVersion(a.archivo, nuevo)
	if err != nil || v.N != 2 || v.Nombre != "subs_editado.srt" {
		t.Fatalf("%v %+v", err, v)
	}
	if b, _ := os.ReadFile(v.ruta); !strings.Contains(string(b), "quince") {
		t.Fatal("la version nueva lleva el cambio")
	}
	if b, _ := os.ReadFile(ruta); !strings.Contains(string(b), "doce") {
		t.Fatal("el original no se toca")
	}
}

func TestExplicaBreve(t *testing.T) {
	if explicaBreve("Cambié la velocidad.\n<<<<<<< BUSCA\na\n=======\nb\n>>>>>>> REEMPLAZA") != "Cambié la velocidad." {
		t.Fatal("corta")
	}
	largo := strings.Repeat("El error se debe a que la función no existe. ", 20) + "\n\n```javascript\nconst x = 1;\n```\n\nLos haré únicos copiando el bloque.\n<<<<<<< BUSCA\nx"
	if g := explicaBreve(largo); g != "Los haré únicos copiando el bloque." {
		t.Fatal(g)
	}
	if explicaBreve(strings.Repeat("palabra ", 100)+"\n<<<<<<< BUSCA") != "" {
		t.Fatal("un solo parrafo largo: nada")
	}
}

func TestIntentaBloques(t *testing.T) {
	for _, s := range []string{"<<<<<<<\nBUSCA", "<<<<<<", "Listo:\n  <<<< BUSCA\nx"} {
		if !intentaBloques(s) {
			t.Errorf("no visto: %q", s)
		}
	}
	for _, s := range []string{"```html\n<div>hola</div>\n```", "en C++: cout << x;", "x = a << 2", ""} {
		if intentaBloques(s) {
			t.Errorf("no es edicion: %q", s)
		}
	}
	if _, ok := aplicaBloques("base", "<<<<<<"); ok {
		t.Error("una marca rota no se aplica (asi se reescribe completo)")
	}
}

func TestPeticionCompleta(t *testing.T) {
	msg := "genera una imagen de un gato en un sillon y dime que objetos detectas"
	if peticionCompleta("Genera una imagen de un gato en un sillón", msg) != msg {
		t.Error("la segunda parte se pierde")
	}
	for _, c := range [][2]string{{"genera una imagen de un gato en un sillon", "genera una imagen de un gato en un sillon"}, // igual
		{"lee en voz alta: un faro", "léelo en voz alta"},       // reescrita con el referente: se queda
		{"genera una imagen de un gato en un sillon azul", msg}, // otra cosa: se queda
		{"genera una imagen de un gato", "genera una imagen de un gato muy bonito y grande"}} {
		if peticionCompleta(c[0], c[1]) != c[0] {
			t.Errorf("%q con %q cambio", c[0], c[1])
		}
	}
}

func TestSoloMarcaRota(t *testing.T) {
	for _, c := range []struct {
		t  string
		ok bool
	}{{"<<<<<<", true}, {" <<<<<<<\n=======\n>>>>>>> ", true}, {"", false}, {"<<<<<<\n```html<b>x</b>```", false}, {"Hola", false}} {
		if soloMarcaRota(c.t) != c.ok {
			t.Error(c.t)
		}
	}
}
