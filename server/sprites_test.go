package main

import (
	"encoding/binary"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
)

// una biblioteca de juguete: cada concepto es una dimension del vector (como e5 en lo que importa aqui)
func bibliotecaDePrueba(t *testing.T) string {
	d := t.TempDir()
	vec := func(dims ...int) []float32 {
		v := make([]float32, dimVec)
		for _, k := range dims {
			v[k] = 1
		}
		var n float32
		for _, x := range v {
			n += x * x
		}
		for i := range v {
			v[i] /= float32(math.Sqrt(float64(n)))
		}
		return v
	}
	escribe := func(n string, vs ...[]float32) {
		var b []byte
		for _, v := range vs {
			for _, x := range v {
				b = binary.LittleEndian.AppendUint32(b, math.Float32bits(x))
			}
		}
		os.WriteFile(filepath.Join(d, n), b, 0o644)
	}
	// 0 = casa, 1 = pantufla, 2 = dragon, 3 = rojo, 4 = verde
	sp := []sprite{{S: "dragon", C: "green dragon", P: []string{"#00ff00"}, X: "AQ=="}, {S: "dragon", C: "red dragon", P: []string{"#ff0000"}, X: "AQ=="},
		{S: "house slipper", C: "house slipper", P: []string{"#999999"}, X: "AQ=="}, {S: "haunted house", C: "haunted house", P: []string{"#333333"}, X: "AQ=="}}
	b, _ := json.Marshal(sp)
	os.WriteFile(filepath.Join(d, "sprites.json"), b, 0o644)
	escribe("vectores.f32", vec(2, 4), vec(2, 3), vec(0, 1), vec(0))
	temas, _ := json.Marshal([]string{"dragon", "haunted house", "house slipper"})
	os.WriteFile(filepath.Join(d, "temas.json"), temas, 0o644)
	escribe("temas.f32", vec(2), vec(0), vec(0, 1))
	return d
}

func TestSprites(t *testing.T) { // tema por coseno + sustantivo; variante por descripcion; cache; nota solo cuando se pide pixel art
	viejoP, viejoD := pideVectores, *dirSprites
	defer func() { pideVectores, *dirSprites, bibUna, bib, bibErr = viejoP, viejoD, sync.Once{}, nil, nil }()
	*dirSprites, bibUna = bibliotecaDePrueba(t), sync.Once{}
	pedidos := 0
	pideVectores = func(ts []string, tipo string) ([][]float32, error) {
		pedidos++
		if tipo != "consulta" {
			t.Error("los nombres se buscan como consulta")
		}
		out := [][]float32{}
		for _, x := range ts {
			v := make([]float32, dimVec)
			switch x {
			case "house": // por coseno gana la pantufla (0.95 contra 0.9), pero su sustantivo no es house
				v[0], v[1] = 0.9, 0.44
			case "red dragon":
				v[2], v[3] = 0.8, 0.6
			}
			out = append(out, v)
		}
		return out, nil
	}
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	pide := func(ns ...string) (int, map[string]sprite) {
		b, _ := json.Marshal(map[string]any{"nombres": ns})
		req, _ := http.NewRequest("POST", srv.URL+"/v1/sprites", strings.NewReader(string(b)))
		req.Header.Set("X-Cliente", "ana")
		r, err := http.DefaultClient.Do(req)
		if err != nil {
			t.Fatal(err)
		}
		defer r.Body.Close()
		var o map[string]sprite
		json.NewDecoder(r.Body).Decode(&o)
		return r.StatusCode, o
	}
	code, o := pide("red dragon", "house")
	if code != 200 || o["red dragon"].C != "red dragon" || o["house"].S != "haunted house" {
		t.Fatalf("%d %+v", code, o)
	}
	if pide("Red Dragon"); pedidos != 1 {
		t.Fatal("el mismo nombre (sin importar mayusculas) no vuelve a pedir su vector")
	}
	if code, _ := pide(make([]string, 41)...); code != 400 {
		t.Fatal("mas de 40 nombres")
	}
	c := &conversacion{Mensajes: []*mensaje{{Role: "user", Content: "hola"}}}
	if !quiereSprites(c, "haz un juego de plataformas en pixel art") || quiereSprites(c, "haz una grafica de ventas") {
		t.Fatal("nota de sprites")
	}
	c.Mensajes = []*mensaje{{Role: "assistant", Content: "```html\nsprite(\"knight\")\n```"}, {Role: "user", Content: "ahora agregale un dragon"}}
	if !quiereSprites(c, "ahora agregale un dragon") {
		t.Fatal("la continuacion de una simulacion con sprites tambien lleva la nota")
	}
}

func TestNotaDeSprites(t *testing.T) { // por defecto en simulaciones con personajes u objetos; no en graficas ni si se pide otro estilo
	c := &conversacion{Mensajes: []*mensaje{{Role: "user", Content: "hola"}}}
	for m, quiere := range map[string]string{
		"haz una simulacion de un globo aerostatico":     notaSpritesSi,
		"haz un juego de una vaca que esquiva tractores": notaSpritesSi + notaJuegoPixel,
		"haz un juego de plataformas en pixel art":       notaSpritesSi + notaJuegoPixel,
		"has un jeugo similar a mario bros":              notaSpritesSi + notaJuegoPixel, // errata real
		"crea unos minijuegos de memoria":                notaSpritesSi + notaJuegoPixel,
		"haz un videojuego 3d de carros":                 "",
		"make a game like mario bros":                    notaSpritesSi + notaJuegoPixel, // en ingles tambien (antes nada se reconocia)
		"build a space shooter minigame":                 notaSpritesSi + notaJuegoPixel,
		"make a gmae like pacman":                        notaSpritesSi + notaJuegoPixel, // errata en ingles
		"make a platform game without pixel art":         "",
		"make a simulation of a farm with vegetables":    notaSpritesSi,
		"make a bar chart of sales":                      "",
		"make a 3d car game":                             "",
		"haz una grafica de barras con ventas 3, 7 y 5":  "",
		"hazme una pagina para mi taqueria":              "",
		"haz una simulacion realista de un globo":        "",
		"haz un juego de naves sin pixel art":            "",
		"que onda":                                       "",
	} {
		if g := notaDeSprites(c, m); g != quiere {
			t.Errorf("%q: nota %.40q", m, g)
		}
	}
}

func TestLoraSoloEnCodigo(t *testing.T) {
	defer func(v int) { *loraCodigo = v }(*loraCodigo)
	pide := func(u string) bool {
		q := map[string]any{}
		conLora(q, []*mensaje{{Role: "system", Content: "x"}, {Role: "user", Content: u}})
		return q["lora"] != nil
	}
	if *loraCodigo = -1; pide("haz un juego de naves") {
		t.Fatal("apagado")
	}
	*loraCodigo = 0
	if !pide("haz un juego de naves") || !pide("Probé la página en el navegador y dio estos errores") || pide("hola, como estas") || pide("resume lo que hablamos") {
		t.Fatal("solo codigo")
	}
}

func TestLoraIdentidad(t *testing.T) {
	defer func(a, b int) { *loraCodigo, *loraIdentidad = a, b }(*loraCodigo, *loraIdentidad)
	*loraCodigo, *loraIdentidad = 0, 1
	id := func(u string) any {
		q := map[string]any{}
		conLora(q, []*mensaje{{Role: "user", Content: u}})
		if q["lora"] == nil {
			return nil
		}
		return q["lora"].([]map[string]any)[0]["id"]
	}
	if id("hola, quien eres?") != 1 || id("haz un juego de naves") != 0 {
		t.Fatal("identidad en el chat, herramientas en codigo")
	}
	if *loraCodigo = -1; id("haz un juego de naves") != 1 {
		t.Fatal("sin LoRA de codigo, el de identidad")
	}
}

func TestSinIdentidad(t *testing.T) { // -sin_identidad quita el parrafo y el ejemplo "quien eres?" (par completo)
	es := ejemplosSin(ejemplos)
	if len(es) != len(ejemplos)-2 || strings.Contains(sistemaBase, "Velanovus") || !strings.HasSuffix(sistema, sistemaBase) {
		t.Fatalf("%d de %d", len(es), len(ejemplos))
	}
	for _, e := range es {
		if strings.Contains(fmt.Sprint(e), "Velanovus") {
			t.Fatal("quedo el ejemplo de identidad")
		}
	}
}

func TestPlaneaSprites(t *testing.T) { // primero la lista de sprites (LLM), se confirman en la biblioteca y van en la nota con como se ven
	viejoP, viejoD, viejoL := pideVectores, *dirSprites, planeaLLM
	defer func() {
		pideVectores, *dirSprites, planeaLLM, bibUna, bib, bibErr = viejoP, viejoD, viejoL, sync.Once{}, nil, nil
	}()
	*dirSprites, bibUna = bibliotecaDePrueba(t), sync.Once{}
	pideVectores = func(ts []string, _ string) ([][]float32, error) {
		out := [][]float32{}
		for range ts {
			v := make([]float32, dimVec)
			v[2], v[3] = 0.8, 0.6 // todo parece dragon rojo
			out = append(out, v)
		}
		return out, nil
	}
	planeaLLM = func(string) (string, error) { return "Red Dragon, \"knight\", red dragon\n```html <basura>", nil }
	nota, ns := planeaSprites("haz un juego de un caballero contra un dragon")
	if strings.Join(ns, "|") != "red dragon|knight" || !strings.Contains(nota, `sprite("red dragon"): red dragon`) {
		t.Fatalf("%v %q", ns, nota)
	}
	if planeaLLM = func(string) (string, error) { return "Ninguno.", nil }; func() bool { n, _ := planeaSprites("un pendulo"); return n != "" }() {
		t.Fatal("pendulo: sin plan")
	}
	veces := 0
	planeaLLM = func(string) (string, error) {
		if veces++; veces == 1 {
			return "", nil
		}
		return "knight", nil
	}
	if _, ns := planeaSprites("un juego de caballeros"); veces != 2 || strings.Join(ns, "|") != "knight" {
		t.Fatalf("segundo intento del plan: %d %v", veces, ns)
	}
	planeaLLM = func(string) (string, error) { return "", errors.New("sin llm") }
	if nota, ns := planeaSprites("x"); nota != "" || ns != nil {
		t.Fatal("sin LLM no hay plan: sigue sin el")
	}
}

func TestNombresSprites(t *testing.T) {
	llamadas := 0
	w := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		llamadas++
		var q struct {
			Cliente, Experto string
			Params           struct{ Textos []string }
		}
		json.NewDecoder(r.Body).Decode(&q)
		if q.Experto != "traduce" || q.Cliente != clienteSprites {
			t.Errorf("llamada inesperada: %+v", q)
		}
		tr := map[string]string{"green dinosaur": "Dinosaurio verde", "gold coin": "moneda de oro"}
		out := []string{}
		for _, x := range q.Params.Textos {
			out = append(out, tr[x])
		}
		json.NewEncoder(w).Encode(map[string]any{"respuesta": out})
	}))
	defer w.Close()
	viejo := *trabajador
	*trabajador = w.URL
	defer func() { *trabajador = viejo }()
	pide := func(idioma string) map[string]string {
		rr := httptest.NewRecorder()
		nombresSpritesHTTP(rr, httptest.NewRequest("POST", "/v1/sprites/nombres", strings.NewReader(`{"nombres":["green dinosaur","gold coin"],"idioma":"`+idioma+`"}`)))
		var m map[string]string
		json.Unmarshal(rr.Body.Bytes(), &m)
		return m
	}
	if m := pide("en"); m["green dinosaur"] != "green dinosaur" || llamadas != 0 {
		t.Fatalf("en: %v (%d llamadas)", m, llamadas)
	}
	if m := pide("es"); m["green dinosaur"] != "dinosaurio verde" || m["gold coin"] != "moneda de oro" {
		t.Fatalf("es: %v", m)
	}
	pide("es")
	if llamadas != 1 {
		t.Fatalf("sin cache: %d llamadas", llamadas)
	}
}

func TestReArriba(t *testing.T) {
	for _, m := range []string{"Podrías hacer una granja de fresas en top down 2D", "make a top-down farm", "un juego visto desde arriba", "vista cenital de un parque", "vista aérea de una ciudad"} {
		if !reArriba.MatchString(m) {
			t.Errorf("no detecto: %q", m)
		}
	}
	for _, m := range []string{"haz un juego tipo mario bros", "una granja con vacas", "salta hacia arriba"} {
		if reArriba.MatchString(m) {
			t.Errorf("detecto de mas: %q", m)
		}
	}
}

func TestPlaneaJuego(t *testing.T) {
	viejo := planeaJuegoLLM
	defer func() { planeaJuegoLLM = viejo }()
	var recibio string
	planeaJuegoLLM = func(msg, sp, reglas string) (string, error) {
		recibio = sp + reglas
		return "```\nVISTA: desde arriba\nLIENZO: 640 x 480; BALDOSA: 40\nENTIDADES:\n- strawberry | 24 | 4 hileras con for | 36\nESTADO: x, y, score\n```", nil
	}
	p := planeaJuego("granja de fresas top down", []string{"farmer", "strawberry"}, "[reglas]")
	if !strings.Contains(p, "UN arreglo llenado con un for") || !strings.Contains(p, "strawberry | 24") || strings.Contains(p, "```") || recibio != "farmer, strawberry[reglas]" {
		t.Fatalf("%q %q", p, recibio)
	}
	planeaJuegoLLM = func(string, string, string) (string, error) { return "No se.", nil }
	if planeaJuego("x", nil, "") != "" {
		t.Fatal("respuesta sin formato: sin plan")
	}
	planeaJuegoLLM = func(string, string, string) (string, error) { return "", errors.New("sin llm") }
	if planeaJuego("x", nil, "") != "" {
		t.Fatal("sin LLM: sin plan")
	}
}
