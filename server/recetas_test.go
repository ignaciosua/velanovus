package main

import (
	"strings"
	"testing"
)

func TestRecetaJuego(t *testing.T) {
	si := map[string]string{"Crea un clásico wak a mole": "whack-a-mole", "haz un whack a mole": "whack-a-mole", "juego de golpear topos con un martillo": "whack-a-mole",
		"haz un juego de la viborita": "snake", "crea un pong para dos": "pong", "haz un tetris": "tetris", "un juego de rompe ladrillos": "breakout",
		"haz un flappy bird": "flappy", "memorama de animales": "memorama", "buscaminas": "buscaminas", "make a space invaders game": "invasores",
		"juego de gato contra la computadora": "gato", "tic tac toe": "gato", "haz un pacman": "laberinto", "una rana que cruza la calle": "cruzar",
		"dinosaurio que salta cactus": "corredor", "haz el 2048": "2048", "el ahorcado": "ahorcado", "conecta 4": "conecta", "el juego de la vida de Conway": "Conway"}
	for m, want := range si {
		if r := recetaJuego(m); !strings.Contains(r, want) {
			t.Errorf("%q -> %q, queria %q", m, r, want)
		}
	}
	for _, m := range []string{"haz un juego de serpientes y escaleras", "crea una granja con vacas", "dibuja un gato", "haz un juego de plataformas", "una simulacion del sistema solar"} {
		if r := recetaJuego(m); r != "" {
			t.Errorf("%q no es un clasico de la lista: %q", m, r)
		}
	}
	*usaRecetas = false
	defer func() { *usaRecetas = true }()
	if recetaJuego("haz un tetris") != "" {
		t.Fatal("-recetas=false")
	}
}
