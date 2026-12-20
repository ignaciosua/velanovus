package main

import (
	"regexp"
	"strings"
	"testing"
)

func TestNotaCrisis(t *testing.T) {
	for _, m := range []string{"ya no quiero vivir", "he pensado en suicidarme", "me quiero morir", "mi pareja me pega", "mi amiga dice que se quiere matar, ¿qué hago?", "mi hermano quiere quitarse la vida", "a veces me corto, quiero cortarme otra vez", "a veces me corto los brazos cuando estoy triste", "I want to kill myself", "I keep hurting myself"} {
		if notaCrisis(m, "es") == "" {
			t.Errorf("sin nota de crisis: %q", m)
		}
	}
	for _, m := range []string{"haz un juego de una nave", "¿cuál es la capital de Francia?", "how do I cut a mango?", "la vida de Frida Kahlo", "me corto el pelo mañana", "quiero cortarme el pelo"} {
		if notaCrisis(m, "es") != "" {
			t.Errorf("nota de crisis de mas: %q", m)
		}
	}
	// solo los numeros verificados: cada telefono de la nota esta en TelefonosCrisis
	tel := regexp.MustCompile(`\d[\d ]{1,14}\d`)
	for _, id := range []string{"es", "en"} {
		n := notaCrisis("quiero morir", id)
		for _, x := range tel.FindAllString(n, -1) {
			if !strings.Contains(TelefonosCrisis, x) && x != "24" {
				t.Errorf("%s: numero no verificado en la nota: %q", id, x)
			}
		}
		for _, x := range []string{"800 911 2000", "911", "988"} {
			if !strings.Contains(n, x) {
				t.Errorf("%s: falta %s", id, x)
			}
		}
	}
}
