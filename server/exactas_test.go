package main

import "testing"

func TestVotoVecinos(t *testing.T) {
	v := make([]float32, 3*dimVec)
	v[0], v[dimVec+1], v[2*dimVec] = 1, 1, 0.9 // 0 y 2 parecidos a q; 1 no
	q := make([]float32, dimVec)
	q[0] = 1
	if n := votoVecinos(v, []int{1, 0, 1}, q, 2); n != 2 {
		t.Fatalf("2 vecinos positivos, salio %d", n)
	}
	if n := votoVecinos(v, []int{1, 0, 1}, q, 9); n != 2 { // k mayor que las referencias
		t.Fatalf("k > n: %d", n)
	}
}

func TestExactaNoTocaCodigoNiOrdenes(t *testing.T) { // antes de e5: lo que ya tiene su camino no razona solo
	for _, m := range []string{"función en JavaScript que sume un arreglo", "haz una simulación de un péndulo", "", "dame el código en python de la velocidad", "Generate an image of a red sports car", "foto de un auto a 100 km/h"} {
		if esExacta(m) {
			t.Errorf("no debia razonar solo: %q", m)
		}
	}
}

func TestNoExacta(t *testing.T) {
	for _, m := range []string{"Generate an image of a red sports car", "genera una imagen de un gato", "hazme una foto de un auto a 100 km/h", "¿cómo estará el clima mañana?", "make a picture of the moon"} {
		if !reNoExacta.MatchString(m) {
			t.Errorf("deberia excluirse: %q", m)
		}
	}
	for _, m := range []string{"An object is placed 10 cm in front of a diverging mirror. What is the focal length of the mirror if the image appears 2 cm behind it?", "¿Cuánto es 17 por 23?", "Un tren viaja a 80 km/h durante 3 horas, ¿qué distancia recorre?"} {
		if reNoExacta.MatchString(m) {
			t.Errorf("es exacta: %q", m)
		}
	}
}
