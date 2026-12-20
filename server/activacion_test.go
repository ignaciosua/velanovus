package main

import "testing"

func TestActivacion(t *testing.T) {
	si := map[string]string{
		"Velanobus, qué hora es?":           "qué hora es?",
		"Pelanobus, qué hora es?":           "qué hora es?",
		"Blanobus.":                         "",
		"Oye Belan Nobus, pon música.":      "pon música.",
		"Belanobus dime el clima de hoy.":   "dime el clima de hoy.",
		"Veelanobus e J Wat's The Weater.":  "e J Wat's The Weater.",
		"Velanovus, ¿cuánto está el dólar?": "cuánto está el dólar?",
		"Hola Velanovus, qué onda?":         "qué onda?",
		"Hola, Bella Novus, pon música":     "pon música",
		"Oye Vela Novus dime la hora":       "dime la hora",
		"Velanovos, ¿qué hora es?":          "qué hora es?",
		"Oye, hola, Belanobos, el clima":    "el clima",
	}
	for tx, resto := range si {
		ok, r, _ := activacion(tx)
		if !ok || r != resto {
			t.Errorf("%q: activa=%v resto=%q, esperaba %q", tx, ok, r, resto)
		}
	}
	for _, tx := range []string{"Bueno pues ya.", "Ve la novela de hoy", "Los planos de la casa", "Bellas noches", "La nube está nublada", "Ve la nueva serie", "", "Hola, ¿cómo estás?", "Vamos a la playa nos vemos", "Velas nobles"} {
		if ok, _, _ := activacion(tx); ok {
			t.Errorf("%q no debe activar", tx)
		}
	}
}
