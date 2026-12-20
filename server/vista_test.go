package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
)

func TestVistaJuego(t *testing.T) {
	llamadas := 0
	viejo := vistaLLMfn
	vistaLLMfn = func(string) string { llamadas++; return "Arriba." }
	defer func() { vistaLLMfn = viejo }()
	casos := map[string]string{"haz un tetris": "arcade", "Crea un clásico wak a mole": "arcade", "haz un juego de la viborita": "arcade", "make a space invaders game": "arcade",
		"haz un flappy bird": "lateral", "dinosaurio que salta cactus": "lateral", "una rana que cruza la calle": "arriba", "granja de fresas top down": "arriba", "haz un juego de un granjero que siembra y cosecha": "arriba", "crea una animacion de una granja con vacas": "",
		"haz un juego tipo mario bros": "lateral", "juego de plataformas con un gato": "lateral", "un juego de cartas": "arcade",
		"haz un juego isometrico de construir una ciudad": "isometrica", "simulacion de un pendulo doble": "diagrama", "simula el sistema solar con sus orbitas": "diagrama",
		"simulacion de un ecosistema de lobos y conejos": "arriba", "haz un juego de naves con gravedad": "arcade",
		"haz una simulacion 3d del sistema solar": "orbital", "crea un juego 3d donde un caballero junta monedas": "tercera", "un recorrido virtual 3d por un museo": "primera",
		"juego 3d de estrategia de defensa de torres": "cenital", "haz un juego de plataformas en 3d": "lateral3d", "haz una escena 3d de un bosque": "orbital"}
	for m, want := range casos {
		if want == "" { // sin pistas en el texto: no cuenta aqui
			continue
		}
		if v := vistaJuego(m); v != want {
			t.Errorf("%q -> %q, queria %q", m, v, want)
		}
	}
	if vistaSinLLM("crea una animacion de una granja con vacas") != "" {
		t.Fatal("la escena de una granja no es un juego de sembrar")
	}
	if llamadas != 0 {
		t.Fatal("con el texto o la receta no se pregunta a Bonsai")
	}
	if v := vistaJuego("haz un juego de un vaquero en el rancho"); v != "arriba" || llamadas != 1 {
		t.Fatal("sin pistas decide Bonsai", v)
	}
	if vistaDe("haz un juego de un vaquero en el rancho") != "arriba" || vistaDe("algo nunca visto") != "lateral" {
		t.Fatal("vistaDe: la guardada; sin registro, lateral")
	}
	vistaLLMfn = func(string) string { return "" }
	if vistaJuego("una escena de un bosque") != "lateral" {
		t.Fatal("sin respuesta: lateral, como antes")
	}
	if !strings.Contains(notaVista("isometrica"), "rombo") || !strings.Contains(notaVista("diagrama"), "Ejes") || !strings.Contains(notaVista("orbital"), "OrbitControls") || !es3D("cenital") || es3D("arriba") {
		t.Fatal("notas nuevas")
	}
	viejo3 := vista3LLMfn
	vista3LLMfn = func(string) string { return "Primera." }
	defer func() { vista3LLMfn = viejo3 }()
	if v := vistaJuego("haz algo en 3d con un gato"); v != "primera" {
		t.Fatal("3D sin pistas decide Bonsai con sus opciones", v)
	}
	if !strings.Contains(notaVista("arcade"), "SIN piso") || notaVista("arriba") != notaAcomodoArriba || notaVista("lateral") != notaAcomodo {
		t.Fatal("notas")
	}
}

func TestVistaReal(t *testing.T) {
	f := os.Getenv("VISTA_CASOS")
	if f == "" {
		t.Skip("sin VISTA_CASOS")
	}
	var casos [][2]string
	b, _ := os.ReadFile(f)
	if json.Unmarshal(b, &casos) != nil {
		t.Fatal("casos")
	}
	bien := 0
	for _, c := range casos {
		v := vistaJuego(c[0])
		if v == c[1] {
			bien++
		} else {
			fmt.Printf("MAL %s %s %s\n", c[1], v, c[0])
		}
	}
	fmt.Printf("VISTA_COMPLETA %d/%d\n", bien, len(casos))
}

func TestA3DYConTema3D(t *testing.T) {
	if !a3D("Hazlo en simulación 3d", "<canvas></canvas><script>c.getContext('2d')</script>") || a3D("Hazlo en simulación 3d", "new THREE.Scene()") || a3D("ponle un arbol", "<canvas>") {
		t.Fatal("a3D")
	}
	ms := []*mensaje{{Role: "user", Content: "Haz una simulación de una anaconda en el rio"}, {Role: "assistant", Content: "```html```"}}
	if g := conTema3D("Hazlo en simulación 3d", ms); !strings.HasPrefix(g, "Haz una simulación de una anaconda") || !strings.HasSuffix(g, "3d") {
		t.Fatal(g)
	}
	if g := conTema3D("crea una simulacion 3D en espacio sideral donde hay satelites", ms); g != "crea una simulacion 3D en espacio sideral donde hay satelites" {
		t.Fatal("con tema propio no se toca:", g)
	}
}

func TestCorreccionNoPierdeEl3D(t *testing.T) {
	viejo := corrigeHTML
	defer func() { corrigeHTML = viejo }()
	var vio string
	corrigeHTML = func(ms []*mensaje, maxTok int) (string, error) {
		vio = ms[len(ms)-1].Content
		return "El error se debe al canvas.\n```html\n<html><body><canvas></canvas><script>const ctx=document.querySelector('canvas').getContext('2d')</script></body></html>\n```", nil
	}
	tres := "```html\n<html><body><script>const scene = new THREE.Scene(); modelo(\"anaconda\")</script></body></html>\n```"
	c := &conversacion{ID: "sim3d", Cliente: "ana", Mensajes: []*mensaje{{Role: "user", Content: "Haz una simulación 3D de una anaconda en el rio"}, {Role: "assistant", Content: tres, uid: "m1"}}}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	req, _ := http.NewRequest("POST", srv.URL+"/v1/simulacion", strings.NewReader(`{"conversacion":"sim3d","error":"TypeError: x is undefined"}`))
	req.Header.Set("X-Cliente", "ana")
	r, err := http.DefaultClient.Do(req)
	if err != nil || r.StatusCode != 502 || c.Mensajes[1].Content != tres || !strings.Contains(vio, "nunca la cambies a canvas 2D") {
		t.Fatal(err, r.StatusCode, c.Mensajes[1].Content[:40], vio)
	}
}

func TestSinModelos3D(t *testing.T) {
	ids := []string{"comm-satellite-fdc2cd", "gen-space-station"}
	if !sinModelos3D("<canvas>getContext('2d')", ids) || !sinModelos3D("new THREE.Scene(); new THREE.SphereGeometry(1)", ids) ||
		sinModelos3D(`new THREE.Scene(); const ids=["gen-space-station"]; modelo(ids[0])`, ids) || sinModelos3D("new THREE.Scene()", nil) {
		t.Fatal("sinModelos3D")
	}
}
