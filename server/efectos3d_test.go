package main

import (
	"strings"
	"testing"
)

func TestNotaEfectos3d(t *testing.T) { // la nota dice como se llaman las funciones de modelos3d.js; con -efectos3d=false no va
	if n := notaEfectos(); !strings.Contains(n, `efecto(\"humo\"`) && !strings.Contains(n, `efecto("humo"`) || !strings.Contains(n, "textura(") {
		t.Fatal(n)
	}
	*efectos3d = false
	defer func() { *efectos3d = true }()
	if notaEfectos() != "" {
		t.Fatal("apagada")
	}
	for _, m := range []string{"ponle humo a la chimenea", "que llueva", "agrega una fogata", "pon el piso de pasto", "add snow"} {
		if !reEfecto3d.MatchString(m) {
			t.Error(m)
		}
	}
	if reEfecto3d.MatchString("mueve el auto a la derecha") {
		t.Error("un cambio sin efectos no lleva la nota")
	}
}
