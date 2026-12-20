package main

import "testing"

func TestBotonLeerFuerzaLaVoz(t *testing.T) {
	for x, quiere := range map[string]bool{"léelo en voz alta: La diferencia principal...": true, "read it aloud: Hello": true,
		"¿qué significa leer en voz alta?": false, "explica la hipoacusia": false} {
		if reBotonLeer.MatchString(x) != quiere {
			t.Errorf("%q: quiere %v", x, quiere)
		}
	}
}
