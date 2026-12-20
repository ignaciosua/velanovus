package main

import (
	"os"
	"sync"
	"testing"
)

func TestIntencion(t *testing.T) {
	viejoP, viejoD := pideVectores, refsHTML
	defer func() {
		pideVectores, refsHTML = viejoP, viejoD
		intencion.cache = sync.Map{}
	}()
	ref := make([]float32, 6*dimVec)
	for i, k := range []int{0, 0, 0, 1, 1, 1} { // dim 0 = pide html, dim 1 = charla
		ref[i*dimVec+k] = 1
	}
	refsHTML = &refsE5{v: ref, y: []int{1, 1, 1, 0, 0, 0}}
	llamadas := 0
	pideVectores = func(ts []string, _ string) ([][]float32, error) {
		llamadas++
		v := make([]float32, dimVec)
		if ts[0] == "un buscaminas porfa" {
			v[0] = 1
		} else {
			v[1] = 1
		}
		return [][]float32{v}, nil
	}
	for m, quiere := range map[string]bool{
		"un buscaminas porfa":                     true,  // sin palabra clave: e5
		"que juegos hay en la play":               false, // la regex decia que si
		"has un jeugo similar a mario bros":       true,  // orden + regex (sin preguntar a e5)
		"haz un acuario en pixel art":             true,  // orden + pixel art
		"podrais crear una simlacion de un arbol": false, // e5 de juguete dice charla: sin orden reconocible por regex no hay atajo
	} {
		if g := pideHTML(m); g != quiere {
			t.Errorf("%q: %v", m, g)
		}
	}
	n := llamadas
	pideHTML("un buscaminas porfa")
	if llamadas != n {
		t.Error("el mismo mensaje no vuelve a pedir su vector")
	}
	pideVectores = func([]string, string) ([][]float32, error) { return nil, os.ErrNotExist }
	intencion.cache = sync.Map{}
	if !pideHTML("un juego de naves") || pideHTML("un buscaminas porfa") { // sin trabajador: regex
		t.Error("respaldo regex")
	}
}

func TestPide3dEsEscena(t *testing.T) {
	for m, quiere := range map[string]bool{"crea un templo maya en la selva en 3d": true, "haz una calle de un pueblo mexicano en 3D": true, "crea una pagoda tridimensional": true,
		"genera una imagen 3d de un templo": false, "dibuja un castillo en 3d": false, "haz una foto de un 3d": false} {
		if g := reOrden.MatchString(m) && regexHTML(m); g != quiere {
			t.Errorf("%q: %v", m, g)
		}
	}
}

func TestEscena3dEsPagina(t *testing.T) {
	for _, m := range []string{"Haz una escena 3D de un faro. Debe parecerse a esta imagen de referencia: la imagen muestra un faro", "make a 3D scene of a castle like this picture"} {
		if !pideHTML(m) {
			t.Fatalf("escena 3D es pagina: %q", m)
		}
	}
	if pideHTML("haz una imagen de un faro") {
		t.Fatal("una imagen sigue siendo imagen")
	}
}

func TestPideVideoMonitos(t *testing.T) {
	for m, quiere := range map[string]bool{
		"haz un short de monitos que explique porque no es democracia cuando los votos de un grupo anulan la voz de otro": true,
		"Haz un video de monitos de un jardinero":   true,
		"make a stick figure animation about taxes": true,
		"un reel con monitos sobre la inflacion":    true,
		"haz un juego de monitos que saltan":        false, // un juego es pagina
		"que son los monitos de nieve":              false,
		"haz un video de un gato":                   false,
		"con estos datos podrias crear un video short que explique la historia de eitan emir mancera": true,
		"hazme un reel sobre el ahorro":                         true,
		"crea un video que explique la fotosintesis":            true,
		"ponle subtitulos a este video short":                   false,
		"recorta el reel donde dice hola":                       false,
		"haz un video de la escena 3d":                          false,
		"que es un short de youtube":                            false,
		"Create a Word document with a short thank-you letter.": false, // «short» = corto
		"Make a PDF with a short list of 5 tips to save water.": false,
		"create a short poem about the sea":                     false,
		"make a short about saving water":                       true,
		"make a youtube short":                                  true,
		"create a short video of two friends at the beach":      true,
		"make a video about black holes":                        true,
	} {
		if g := pideVideoMonitos(m); g != quiere {
			t.Errorf("pideVideoMonitos(%q) = %v, quiero %v", m, g, quiere)
		}
	}
}

func TestPideCancion(t *testing.T) {
	si := []string{"hazme una canción de cumbia sobre mi perro", "hazme una cumbia corta de 30 segundos sobre un perro que se llama Firulais", "compón una canción de cuna para mi hija Sofía", "make an upbeat pop song about summer",
		"crea un jingle para mi tienda de tacos", "haz una pista instrumental de lofi para estudiar", "crea una canción con esta letra y cántala: el sol sale",
		"podrías componer un rap sobre la escuela?", "create a lullaby for my son", "compón una balada de dos minutos y medio para mi novia", "make a 3 minute lo-fi track", "make a short calm lo-fi instrumental track for studying",
		"hazme un video musical de una canción de black metal sobre la mayonesa", "make a music video for a pop song about summer", "crea un videoclip con karaoke de una cumbia", "haz una cancion de rock con la banda de monitos tocando",
		"hazme un perifoneo de circo con el modelo de musica", "crea una cuña radial para mi tienda"}
	no := []string{"escribe la letra de una canción de amor", "haz una salsa verde para tacos", "hazme la letra de un corrido", "separa la voz de esta canción", "transcribe la letra de mi canción",
		"haz un video de monitos con música original", "qué canción es esta?", "recomiéndame canciones de rock", "crea un short con una canción", "haz una imagen de un gato", "haz un juego de adivinar canciones", "crea una página web para mi banda con sus canciones", "haz un video musical de esta canción", "haz un juego de karaoke", "haz un video de monitos tocando la guitarra en el parque"}
	for _, m := range si {
		if !pideCancion(m) {
			t.Errorf("deberia pedir cancion: %q", m)
		}
	}
	if pideVideoMonitos("make a short calm lo-fi instrumental track for studying") || !pideVideoMonitos("haz un short que explique el ahorro") {
		t.Error("una cancion corta no es un short de monitos")
	}
	if pideVideoMonitos("hazme un video musical de una canción de rock") {
		t.Error("un video musical lo hace cancion(video=True), no video_monitos")
	}
	if pideHTML("haz una cancion de musica clasica") {
		t.Error("una cancion no es una pagina")
	}
	for _, m := range no {
		if pideCancion(m) {
			t.Errorf("no deberia pedir cancion: %q", m)
		}
	}
}
