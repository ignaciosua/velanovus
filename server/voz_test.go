package main

import (
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func TestPideAlgo(t *testing.T) {
	for s, quiero := range map[string]bool{
		"¿cómo va a estar el clima mañana en Monterrey?": true, "genera una imagen de un gato con sombrero": true, "dame las noticias de hoy": true,
		"traduce al inglés: buenos días a todos": true, "convierte cien dólares a pesos": true,
		"mi mamá dice que mañana va a llover": false, "pásame la sal porfa": false, "oye ya viste la foto que subió tu prima": false,
		"este video está buenísimo, míralo": false, "compre ahora y llévese dos por uno solo en tiendas participantes": false, "ya voy, ya voy, dame cinco minutos": true,
		"pues yo creo que va a ganar el América": false, "como te dije, mañana no hay clases": false, "que hora es": true, "cuanto cuesta el dolar": true, "y qué tal el clima": true,
		"a cuanto esta el dolar": true, "oye como va a estar el clima": true, "y cuanto es en pesos": true, "pues que bueno que viniste a verme": true, "a mi me gusta mas el azul": false,
		"Podría darme las noticias del día de hoy.": true, "Solo te estoy pidiendo las noticias del día de hoy.": true, "Podría darme las últimas noticias.": true,
		"quisiera saber el clima": true, "me gustaría ver una imagen de un gato": true, "nos vemos mañana en la escuela": false,
	} {
		if pideAlgo(s) != quiero {
			t.Errorf("%q: %v", s, !quiero)
		}
	}
}

func TestDichoVoz(t *testing.T) {
	antes := dichoLLM
	defer func() { dichoLLM = antes }()
	var visto []*mensaje
	dichoLLM = func(m []*mensaje) (string, error) {
		visto = m
		return " Hoy destacan la reforma electoral y el precio del dólar. ", nil
	}
	if g := dichoVoz("es", "noticias de hoy", `{"respuesta":["Reforma electoral","Dólar a 18.4"]}`); g != "Hoy destacan la reforma electoral y el precio del dólar." {
		t.Fatal(g)
	}
	if !strings.Contains(visto[0].Content, "EN VOZ ALTA") || !strings.Contains(visto[0].Content, "espanol") || !strings.Contains(visto[1].Content, "noticias de hoy") {
		t.Fatal(visto[0].Content, visto[1].Content)
	}
	dichoVoz("en", "news", "x")
	if !strings.Contains(visto[0].Content, "English") {
		t.Fatal("idioma")
	}
	dichoLLM = func([]*mensaje) (string, error) { return "", errors.New("caido") }
	if dichoVoz("es", "x", "y") != "" || dichoVoz("es", "x", " ") != "" {
		t.Fatal("sin Gemma: vacio (la UI dice lo de antes)")
	}
}

func TestVozIdiomaYNoticias(t *testing.T) {
	for tx, quiero := range map[string]string{"podrías darme las últimas noticias de México?": "es", "what's the weather today?": "en", "ok": "en", "Velanobus, qué onda? Cómo estás?": "es"} {
		if g := idiomaDe(tx, "en"); g != quiero {
			t.Errorf("%q: %s", tx, g)
		}
	}
	res := map[string]any{"respuesta": map[string]any{"resumen": "Hoy se aprobó la reforma [1]. El dólar bajó [2, 3].", "notas": []any{map[string]any{"titulo": "x", "enlace": "https://a"}}}}
	if g := resumenNoticias(res); g != "Hoy se aprobó la reforma. El dólar bajó." {
		t.Fatal(g)
	}
	if resumenNoticias(map[string]any{"respuesta": []any{"una imagen"}}) != "" || resumenNoticias(map[string]any{"respuesta": map[string]any{"resumen": "x"}}) != "" {
		t.Fatal("solo noticias")
	}
}

func TestHablaMP3(t *testing.T) { // la voz del chat va en MP3 (5x mas ligero en datos moviles); lo que no es un WAV de su carpeta queda igual
	if _, err := exec.LookPath("ffmpeg"); err != nil {
		t.Skip("sin ffmpeg")
	}
	*dirAPI = t.TempDir()
	d := filepath.Join(*dirAPI, "ana", "tareas", "1")
	os.MkdirAll(d, 0o755)
	if err := exec.Command("ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "-ar", "16000", filepath.Join(d, "a.wav")).Run(); err != nil {
		t.Fatal(err)
	}
	if u := aMP3("ana", "/v1/archivos/ana/tareas/1/a.wav"); u != "/v1/archivos/ana/tareas/1/a.mp3" {
		t.Fatal(u)
	}
	if st, err := os.Stat(filepath.Join(d, "a.mp3")); err != nil || st.Size() < 1000 {
		t.Fatal("sin mp3", err)
	}
	for _, u := range []string{"/v1/archivos/otro/tareas/1/a.wav", "/v1/archivos/ana/../x.wav", "/v1/archivos/ana/tareas/1/b.png"} {
		if aMP3("ana", u) != u {
			t.Fatal(u)
		}
	}
}

func TestVozSinExpertos(t *testing.T) {
	c := &conversacion{}
	if !c.vozSinExpertos(true, false, "El día de hoy.") || c.vozSinExpertos(false, false, "El día de hoy.") || c.vozSinExpertos(true, true, "El día de hoy.") {
		t.Fatal("platica de fondo / sin voz / dirigido")
	}
	c.Mensajes = []*mensaje{{Role: "user", Content: "dame noticias"}, {Role: "assistant", Content: "¿Sobre qué tema te gustaría saber? "}, {Role: "assistant", Content: "Listo.", oculto: true}}
	if c.vozSinExpertos(true, false, "El día de hoy.") {
		t.Fatal("contesta la pregunta de la IA")
	}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "assistant", Content: "Aquí están."})
	if !c.vozSinExpertos(true, false, "El día de hoy.") {
		t.Fatal("ya no hay pregunta pendiente")
	}
}

func TestVozSigueExpertos(t *testing.T) {
	c := &conversacion{Mensajes: []*mensaje{{Role: "user", Content: "Podías darme las acciones de Intel?"}, {Role: "assistant", Content: ""}, {Role: "tool", Content: "{}"},
		{Role: "assistant", Content: "Listo.", oculto: true}, {Role: "user", Content: "Las de AMB."}}}
	if c.vozSinExpertos(true, false, "Las de AMB.") {
		t.Fatal("sigue a una consulta con expertos")
	}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "assistant", Content: "Charla."}, &mensaje{Role: "user", Content: "nos vemos mañana en la escuela"})
	if !c.vozSinExpertos(true, false, "nos vemos mañana en la escuela") {
		t.Fatal("el turno anterior fue charla: platica de fondo")
	}
}

func TestVozAcciones(t *testing.T) {
	res := map[string]any{"respuesta": map[string]any{"acciones": []any{map[string]any{"nombre": "Advanced Micro Devices", "precio": 489.19, "cambio_pct": -7.7244, "precio_mxn": 9307.82},
		map[string]any{"nombre": "Intel", "precio": 55.72, "cambio_pct": 1.92}}}}
	if g := resumenAcciones(res); g != "Advanced Micro Devices está en 489.19 dólares; baja 7.7 por ciento hoy, unos 9,308 pesos. Intel está en 55.72 dólares; sube 1.9 por ciento hoy." {
		t.Fatal(g)
	}
	if resumenAcciones(map[string]any{"respuesta": []any{"x"}}) != "" {
		t.Fatal("solo acciones")
	}
}
