package main

import "testing"

func TestConCancion(t *testing.T) {
	c := &conversacion{Archivos: []*archivoConv{{N: 1, Nombre: "musica.mp3", Tipo: "audio", Origen: "cancion", ruta: "/x/musica.mp3"}, {N: 2, Nombre: "cancion_2.txt", Tipo: "documento", Origen: "cancion", ruta: "/x/cancion_2.txt"}}}
	if r, n := c.conCancion("haz un video de monitos con esta cancion", []string{"/x/cancion_2.txt"}, []string{"cancion_2.txt"}); len(r) != 1 || r[0] != "/x/musica.mp3" || n[0] != "musica.mp3" {
		t.Fatalf("debia ir la cancion: %v %v", r, n)
	}
	if r, _ := c.conCancion("traduce la letra al ingles", []string{"/x/cancion_2.txt"}, []string{"cancion_2.txt"}); r[0] != "/x/cancion_2.txt" {
		t.Fatal("sin aludir a la cancion no se cambia")
	}
	if r, _ := c.conCancion("separa la voz de esta canción", []string{"/x/musica.mp3"}, []string{"musica.mp3"}); r[0] != "/x/musica.mp3" {
		t.Fatal("ya iba un audio: se queda")
	}
}
