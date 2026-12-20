package main

import (
	"encoding/json"
	"fmt"
	"strings"
	"testing"
)

func TestNumerosArchivos(t *testing.T) {
	as := []*archivoConv{{N: 1, Nombre: "faro.png"}, {N: 2, Nombre: "habla_2.wav"}}
	var xs []any
	if err := json.Unmarshal([]byte(`[1, "#2", "2", "FARO.png", "nada", null, true]`), &xs); err != nil {
		t.Fatal(err)
	}
	if got := numeros(xs, as); fmt.Sprint(got) != "[1 2 2 1]" {
		t.Fatalf("numeros = %v", got)
	}
	var ll llamada
	json.Unmarshal([]byte(`{"archivos":["#1"],"peticion":"describe"}`), &ll)
	if ll.Peticion != "describe" || fmt.Sprint(numeros(ll.Archivos, as)) != "[1]" {
		t.Fatalf("llamada = %+v", ll)
	}
}

func TestCodigoSoloLocal(t *testing.T) {
	if reForzar.MatchString("ejecuta este codigo: print(1)") || !strings.Contains(sistema, "```html") || strings.Contains(herramienta, "python") {
		t.Fatal("produccion: el codigo no se ejecuta")
	}
}

func TestForzarHerramienta(t *testing.T) { // se inventaba el resultado: "print(5050)"
	for x, quiere := range map[string]bool{
		"ejecuta este codigo: print(sum(range(100)))": true, "corre esto en python: print(1)": true, "derivada de x^3 + 2x": true,
		"calcula la integral de x^2": true, "que opinas del cafe?": false, "explicame que es una derivada en general": true,
		"me gusta correr en el parque": false, "ejecuta el plan de marketing": false,
	} {
		if (reForzar.MatchString(x) || reForzarCodigo.MatchString(x)) != quiere { // el de codigo solo aplica con -ejecuta_codigo (local)
			t.Errorf("%q: %v", x, !quiere)
		}
	}
}
