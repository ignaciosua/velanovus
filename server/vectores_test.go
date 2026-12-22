package main

import (
	"encoding/json"
	"errors"
	"io"
	"math"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"testing"
	"time"
)

// vectoresFalsos: un "concepto" por dimension; sinonimos al mismo (mascota = perro): lo que hace e5 y la busqueda por palabras no
func vectoresFalsos(llamadas *int) func([]string, string) ([][]float32, error) {
	conc := [][]string{{"perro", "mascota"}, {"pedido", "compra", "folio"}, {"alergic", "medicina", "penicilina"}, {"calle", "direccion", "entrega"}, {"pan", "harina"}, {"hola"}}
	return func(ts []string, _ string) ([][]float32, error) {
		*llamadas += len(ts)
		out := make([][]float32, len(ts))
		for i, t := range ts {
			v := make([]float32, len(conc)+1)
			v[len(conc)] = 0.3 // fondo comun: todo se parece un poco
			for k, ws := range conc {
				for _, w := range ws {
					if strings.Contains(strings.ToLower(t), w) {
						v[k] = 1
					}
				}
			}
			n := 0.0
			for _, x := range v {
				n += float64(x * x)
			}
			for k := range v {
				v[k] /= float32(math.Sqrt(n))
			}
			out[i] = v
		}
		return out, nil
	}
}

func TestPorSignificado(t *testing.T) {
	n := 0
	viejo := pideVectores
	pideVectores = vectoresFalsos(&n)
	defer func() { pideVectores = viejo }()
	dir := t.TempDir()
	ts := []string{"El usuario tiene un perro que se llama Max.", "El usuario hizo la compra 58213-ZX.", "El usuario es alergico a la penicilina.",
		"El usuario vive en la calle Encino.", "El usuario hace pan de muerto.", "El usuario prefiere la voz de hombre.", "El usuario estudia ingles."}
	idx, ok := porSignificado(dir, "¿como se llama mi mascota?", ts, make([]bool, len(ts)), 3)
	if !ok || len(idx) == 0 || idx[0] != 0 {
		t.Fatalf("mascota -> perro: %v %v", idx, ok)
	}
	if len(idx) != 1 {
		t.Fatalf("solo lo que sobresale: %v", idx)
	}
	idx, _ = porSignificado(dir, "¿que medicina no puedo tomar?", ts, make([]bool, len(ts)), 3)
	if len(idx) != 1 || idx[0] != 2 {
		t.Fatalf("medicina -> penicilina: %v", idx)
	}
	if n != len(ts)+2 { // las notas una sola vez (cache en vectores.json) + una por pregunta
		t.Fatalf("llamadas %d, esperaba %d", n, len(ts)+2)
	}
	pal := make([]bool, len(ts))
	pal[6] = true // comparte palabras: entra aunque no sobresalga
	idx, _ = porSignificado(dir, "hola", ts, pal, 3)
	if len(idx) != 1 || idx[0] != 6 {
		t.Fatalf("lo que comparte palabras sigue entrando: %v", idx)
	}
	pideVectores = func([]string, string) ([][]float32, error) { return nil, errors.New("caido") }
	if _, ok := porSignificado(t.TempDir(), "x", ts, pal, 3); ok {
		t.Fatal("sin trabajador: ok = false (sigue por palabras)")
	}
}

func TestMemoriaUsuarioPorSignificado(t *testing.T) { // la nota del perro sale con "mascota" (por palabras no salia)
	n := 0
	viejo := pideVectores
	defer func() { pideVectores = viejo }()
	m := &memoria{dir: t.TempDir()}
	for _, x := range []string{"El usuario tiene un perro que se llama Max.", "El usuario vive en la calle Encino.", "El usuario hace pan de muerto.", "El usuario estudia ingles."} {
		m.notas = append(m.notas, nota{"t", x})
	}
	if r := m.recuerda("¿que mascota tengo?", ""); len(r) != 0 {
		t.Fatalf("sin vectores, por palabras no hay nada: %v", r)
	}
	pideVectores = vectoresFalsos(&n)
	if r := m.recuerda("¿que mascota tengo?", ""); len(r) != 1 || !strings.Contains(r[0], "Max") {
		t.Fatalf("con vectores: %v", r)
	}
}

func TestPlanAntes(t *testing.T) { // la UI ve los pasos ANTES de que terminen los expertos (/plan); un solo "usando expertos"
	pidePlan = true
	defer func() { pidePlan = false }()
	l := llmFalso(t)
	defer l.Close()
	*llmURL = l.URL
	tw := trabajadorFalso()
	defer tw.Close()
	rutasVistas := []string{}
	w := httptest.NewServer(http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		rutasVistas = append(rutasVistas, r.URL.Path)
		if r.URL.Path == "/plan" {
			rw.Write([]byte(`{"plan":"#1=genera_imagen(descripciones=[\"faro\"])\nresponde(#1)\n","charla":false}`))
			return
		}
		pr, _ := http.NewRequest(r.Method, tw.URL+r.URL.Path, r.Body)
		resp, err := http.DefaultClient.Do(pr)
		if err != nil {
			t.Fatal(err)
		}
		defer resp.Body.Close()
		io.Copy(rw, resp.Body)
	}))
	defer w.Close()
	*trabajador = w.URL
	*dirAPI = t.TempDir()
	tokSistema = tokens(sistema)
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	_, ev := pideChat(t, srv, "ana", "", "genera una imagen de un faro")
	if nombresEv(ev) != "conversacion,razona,barra,entendido,estado,resultado,fin" || !strings.Contains(string(ev[4].dato), "genera_imagen") || strings.Join(rutasVistas, ",") != "/plan,/tarea" {
		t.Fatalf("eventos %s, estado %s, rutas %v", nombresEv(ev), ev[3].dato, rutasVistas)
	}
}

func TestBuscaConversaciones(t *testing.T) {
	n := 0
	viejo := pideVectores
	defer func() { pideVectores = viejo }()
	*dirAPI = t.TempDir()
	mk := func(id, tit string, ms ...string) *conversacion {
		c := &conversacion{ID: id, Cliente: "ana", Titulo: tit}
		for _, m := range ms {
			c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: m})
		}
		return c
	}
	cs := []*conversacion{mk("a", "receta", "como hago pan de muerto"), mk("b", "mi perro", "mi perro no come croquetas"),
		mk("c", "viaje", "hola"), mk("d", "trabajo", "hola"), mk("e", "musica", "hola")}
	ids := func(x []*conversacion) (s []string) {
		for _, c := range x {
			s = append(s, c.ID)
		}
		return
	}
	if r := ids(buscaConversaciones("ana", "mi mascota", cs)); len(r) != 0 {
		t.Fatalf("sin vectores no hay palabras en comun: %v", r)
	}
	if r := ids(buscaConversaciones("ana", "croquetas", cs)); strings.Join(r, ",") != "b" {
		t.Fatalf("por palabras: %v", r)
	}
	pideVectores = vectoresFalsos(&n)
	if r := ids(buscaConversaciones("ana", "mi mascota", cs)); strings.Join(r, ",") != "b" {
		t.Fatalf("por significado: %v", r)
	}
}

func TestDescripcionDeSubidas(t *testing.T) {
	describeSubidas = true
	defer func() { describeSubidas = false }()
	d := t.TempDir()
	ruta := filepath.Join(d, "IMG_2031.jpg")
	os.WriteFile(ruta, []byte("x"), 0o644)
	w := httptest.NewServer(http.HandlerFunc(func(rw http.ResponseWriter, r *http.Request) {
		var q map[string]any
		json.NewDecoder(r.Body).Decode(&q)
		if q["experto"] != "describe" || q["adjunto"] != ruta {
			t.Errorf("peticion %v", q)
		}
		rw.Write([]byte(`{"respuesta":["un perro cafe en un parque"]}`))
	}))
	defer w.Close()
	*trabajador = w.URL
	a := &archivoConv{N: 3, Nombre: "IMG_2031.jpg", Tipo: "imagen", Origen: "subido", ruta: ruta}
	describeSubida("ana", a)
	for i := 0; i < 100 && descDe(ruta) == ""; i++ {
		descs.Delete(ruta) // vuelve a leer el .desc del disco
		time.Sleep(20 * time.Millisecond)
	}
	if l := listaArchivos([]*archivoConv{a}); !strings.Contains(l, "#3 IMG_2031.jpg (imagen, subido: un perro cafe en un parque)") {
		t.Fatalf("lista: %s", l)
	}
}

func TestCorrigeSimulacion(t *testing.T) {
	viejo := corrigeHTML
	defer func() { corrigeHTML = viejo }()
	roto, bien := "```html\n<script>let a=1; let a=2</script>\n```\nUn pajaro.", "```html\n<canvas></canvas>\n```\nUn pajaro."
	var vio string
	corrigeHTML = func(ms []*mensaje, _ int) (string, error) {
		vio = ms[len(ms)-1].Content
		if !strings.HasPrefix(ms[len(ms)-2].Content, "```html") {
			t.Error("Gemma debe ver su respuesta anterior")
		}
		return bien, nil
	}
	c := &conversacion{ID: "simul1", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "haz un pajaro"}, {Role: "assistant", Content: roto, uid: "m1"}}}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	pide := func(cli, conv, e string) (int, map[string]any) {
		b, _ := json.Marshal(map[string]string{"conversacion": conv, "error": e})
		req, _ := http.NewRequest("POST", srv.URL+"/v1/simulacion", strings.NewReader(string(b)))
		req.Header.Set("X-Cliente", cli)
		r, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		defer r.Body.Close()
		var o map[string]any
		json.NewDecoder(r.Body).Decode(&o)
		return r.StatusCode, o
	}
	if code, _ := pide("beto", c.ID, "x"); code != 404 {
		t.Fatalf("otro cliente: %d", code)
	}
	code, o := pide("ana", c.ID, "Identifier 'a' has already been declared (línea 1)")
	if code != 200 || vio != "" || !strings.Contains(c.Mensajes[1].Content, "<script>let a=1; a=2</script>") {
		t.Fatalf("declaracion repetida: %d %q %q", code, vio, c.Mensajes[1].Content)
	}
	if c.Mensajes[1].uid != "m1" {
		t.Fatal("la declaracion arreglada perdio su id")
	}
	c.Mensajes[1].Content = roto
	code, o = pide("ana", c.ID, "Identifier 'b' has already been declared (línea 1)") // no esta repetida en el script: corrige Bonsai
	if code != 200 || o["texto"] != bien || len(c.Mensajes) != 2 || c.Mensajes[1].Content != bien || !strings.Contains(vio, "already been declared") {
		t.Fatalf("%d %v %d", code, o, len(c.Mensajes))
	}
	if c.Mensajes[1].uid != "m1" {
		t.Fatal("la respuesta corregida perdio su id: ya no se puede compartir")
	}
	if pide("ana", c.ID, ""); !strings.Contains(vio, "estado inicial está vacío") { // no dibuja: con las causas comunes
		t.Fatal(vio)
	}
	if strings.Contains(vio, notaConservaSprites) {
		t.Fatal("sin sprites no hace falta conservarlos")
	}
	c.Mensajes[1].Content = "```html\n<script>const vaca = sprite(\"cow\"); let a=1; let a=2</script>\n```"
	if pide("ana", c.ID, "x"); !strings.Contains(vio, notaConservaSprites) {
		t.Fatal(vio)
	}
	c.Mensajes[1].Content = "```html\n<script>let juego = {" // cortada por max_tokens: tambien se corrige, pidiendola mas corta
	if code, _ := pide("ana", c.ID, ""); code != 200 || !strings.Contains(vio, "CORTADA") {
		t.Fatalf("cortada: %d %s", code, vio)
	}
	if !reCodigoLargo.MatchString("haz un juego de naves") || reCodigoLargo.MatchString("hola, como estas") {
		t.Fatal("max_tokens de codigo")
	}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: "hola"}, &mensaje{Role: "assistant", Content: "hola"})
	if code, _ := pide("ana", c.ID, "x"); code != 409 {
		t.Fatalf("la ultima respuesta no es simulacion: %d", code)
	}
}

func TestVectoresBinarioMigraYAgrega(t *testing.T) {
	dir := t.TempDir()
	viejo := map[string][]float32{hashTexto("a"): {1, 2, 3}}
	b, _ := json.Marshal(viejo)
	os.WriteFile(filepath.Join(dir, "vectores.json"), b, 0o644)
	n := 0
	vp := pideVectores
	pideVectores = func(ts []string, _ string) ([][]float32, error) {
		n += len(ts)
		out := make([][]float32, len(ts))
		for i := range ts {
			out[i] = []float32{4, 5}
		}
		return out, nil
	}
	defer func() { pideVectores = vp }()
	vs, err := vectoresDe(dir, []string{"a", "b"})
	if err != nil || n != 1 || len(vs[0]) != 3 || vs[0][2] != 3 || vs[1][1] != 5 {
		t.Fatal(vs, err, n)
	}
	st, _ := os.Stat(filepath.Join(dir, "vectores.bin"))
	f, _ := os.OpenFile(filepath.Join(dir, "vectores.bin"), os.O_APPEND|os.O_WRONLY, 0o644)
	f.Write([]byte{1, 2, 3}) // corte a medias
	f.Close()
	vs, _ = vectoresDe(dir, []string{"a", "b"})
	if n != 1 || len(vs[1]) != 2 || st.Size() != int64(2*12+4*5) {
		t.Fatal("se volvio a pedir o se perdio algo", n, st.Size())
	}
}

func TestZetasIgualQueAntes(t *testing.T) { // la version O(n log n) da lo mismo que la de antes (ordenar los demas por cada uno)
	antes := func(s []float64) []float64 {
		z := make([]float64, len(s))
		if len(s) < 3 {
			return z
		}
		for i, x := range s {
			o := append(append([]float64{}, s[:i]...), s[i+1:]...)
			m, v := 0.0, 0.0
			for _, y := range o {
				m += y
			}
			m /= float64(len(o))
			for _, y := range o {
				v += (y - m) * (y - m)
			}
			d := math.Max(math.Sqrt(v/float64(len(o))), 0.01)
			sort.Float64s(o)
			z[i] = (x - o[len(o)/2]) / d
		}
		return z
	}
	for _, s := range [][]float64{{0.8, 0.81, 0.86, 0.79}, {0.5, 0.5, 0.5, 0.9, 0.1}, {1, 2}, {0.3, 0.7, 0.7, 0.2, 0.9, 0.85}} {
		a, b := antes(s), zetas(s)
		for i := range a {
			if math.Abs(a[i]-b[i]) > 1e-9 {
				t.Fatalf("%v: antes %v ahora %v", s, a, b)
			}
		}
	}
}

func TestSinTHREENoSeReescribe(t *testing.T) {
	for _, e := range []string{"Uncaught ReferenceError: THREE is not defined (línea 42 del código: const scene = new THREE.Scene();)", "ReferenceError: Can't find variable: THREE"} {
		if !reSinTHREE.MatchString(e) {
			t.Error(e)
		}
	}
	if reSinTHREE.MatchString("THREE.OrbitControls is not a constructor") || reSinTHREE.MatchString("scene is not defined") {
		t.Error("otros errores si se corrigen")
	}
	viejo := corrigeHTML
	defer func() { corrigeHTML = viejo }()
	corrigeHTML = func([]*mensaje, int) (string, error) { t.Error("se mando a Bonsai"); return "", nil }
	c := &conversacion{ID: "sin3", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "haz una anaconda 3d"}, {Role: "assistant", Content: "```html\n<script>const s = new THREE.Scene()</script>\n```", uid: "m"}}}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	req, _ := http.NewRequest("POST", srv.URL+"/v1/simulacion", strings.NewReader(`{"conversacion":"sin3","error":"Uncaught ReferenceError: THREE is not defined (línea 1)"}`))
	req.Header.Set("X-Cliente", "ana")
	r, err := http.DefaultClient.Do(req)
	if err != nil || r.StatusCode != 409 || !strings.Contains(c.Mensajes[1].Content, "THREE.Scene") {
		t.Fatal(err, r.StatusCode)
	}
}
