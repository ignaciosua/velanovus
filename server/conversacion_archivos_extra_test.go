package main

import (
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"testing"
)

func TestSonidosDeLaCancionUsanLaMezcla(t *testing.T) {
	dir := t.TempDir()
	c := &conversacion{}
	for i, nombre := range []string{"cancion.wav", "separa_musica_cancion_2.wav"} {
		p := filepath.Join(dir, nombre)
		if err := os.WriteFile(p, []byte("audio"), 0600); err != nil {
			t.Fatal(err)
		}
		c.Archivos = append(c.Archivos, &archivoConv{N: i + 1, Nombre: nombre, Tipo: "audio",
			Origen: []string{"subido", "separa_musica"}[i], ruta: p})
	}
	for _, caso := range []struct {
		pregunta string
		quiere   int
	}{
		{"que sonidos se escuchan en la cancion?", 1},
		{"¿Qué instrumentos se oyen en la canción?", 1},
		{"Which sounds can you hear in this song?", 1},
		{"¿Qué sonidos se oyen en la pista separada de la canción?", 2},
		{"What instruments are in the isolated track of the song?", 2},
		{"qué sonidos tiene la canción #2", 2},
		{"qué sonidos tiene la canción separa_musica_cancion_2.wav", 2},
		{"transcribe la voz de la canción", 2},
	} {
		_, nombres, _ := c.resuelve([]int{2}, "describe los sonidos de la canción", caso.pregunta)
		if len(nombres) != 1 || nombres[0] != c.Archivos[caso.quiere-1].Nombre {
			t.Errorf("%q eligió %v, se esperaba #%d", caso.pregunta, nombres, caso.quiere)
		}
	}
}

func TestListaDiceQueEs(t *testing.T) {
	l := listaArchivos([]*archivoConv{{N: 1, Nombre: "cancion.wav", Tipo: "audio", Origen: "subido"}, {N: 2, Nombre: "separa_musica_cancion_2.wav", Tipo: "audio", Origen: "separa_musica"}})
	if !strings.Contains(l, "#2 separa_musica_cancion_2.wav (audio, separa_musica; solo una pista separada") || strings.Contains(l, "cancion.wav (audio, subido;") {
		t.Fatal(l)
	}
}

func TestErrorNoQuedaComoArchivo(t *testing.T) {
	c := &conversacion{Cliente: "prueba_error_" + strconv.Itoa(os.Getpid()), ID: "x"}
	defer os.RemoveAll(dirCliente(c.Cliente))
	res := map[string]any{"plan": "#1=genera_imagen(descripciones=[\"faro\"])", "respuesta": map[string]any{"error": strings.Repeat("Algo salió mal con esta tarea. ", 20)}}
	if n := c.registraResultado(res); len(n) != 0 || len(c.Archivos) != 0 {
		t.Fatal(n)
	}
}
