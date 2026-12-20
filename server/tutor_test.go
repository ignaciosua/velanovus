package main

import (
	"strings"
	"testing"
)

func TestNotaTutor(t *testing.T) { // con el boton apagado no cambia nada; encendido, las reglas de guiar sin dar la respuesta
	if notaTutorPara(false) != "" {
		t.Fatal("sin modo tutor no se agrega nada")
	}
	n := notaTutorPara(true)
	for _, k := range []string{"MODO TUTOR", "NO des la respuesta final", "UNA pregunta", "pista", "2 veces", "no es de estudio"} {
		if !strings.Contains(n, k) {
			t.Errorf("falta %q en la nota", k)
		}
	}
}

func TestNotaTutorAntiBucle(t *testing.T) {
	if notaTutorConContexto(false, "traduce esto", nil) != "" {
		t.Fatal("apagado no agrega nada")
	}
	// Turno normal de estudio mantiene modo tutor
	if got := notaTutorConContexto(true, "ayudame con fracciones", nil); got != notaTutor {
		t.Fatal("esperaba notaTutor normal")
	}
	// Solicitud de traduccion o explicacion a fondo sale del bucle socratico
	for _, m := range []string{"traduce todo a ingles", "la ultima respuesta damela en ingles", "explicame a fondo", "ya te dije que 50"} {
		if got := notaTutorConContexto(true, m, nil); got != notaTutorSalida {
			t.Errorf("esperaba notaTutorSalida para %q", m)
		}
	}
	msgs := []*mensaje{
		{Role: "user", Content: "50"},
		{Role: "assistant", Content: "¡Bueno! Ya tienes 50 años.\nPregunta: **¿Cuántos años te faltan por sumar después del primero?**"},
		{Role: "user", Content: "50"},
		{Role: "assistant", Content: "¡Tranquilo! Ya tienes 50 años.\nPregunta: **¿Cuántos años te faltan por sumar después del primero?**"},
	}
	if got := notaTutorConContexto(true, "50", msgs); got != notaTutorSalida {
		t.Fatal("esperaba notaTutorSalida tras 2 repeticiones del asistente")
	}
}
