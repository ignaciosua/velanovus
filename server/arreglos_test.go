package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestClaseError(t *testing.T) {
	a := claseError("Cannot read properties of undefined (reading 'x') (línea 12 del código: p.x += 1) | otro")
	if a != "cannot read properties of undefined (reading *)" {
		t.Fatal(a)
	}
	if claseError("Identifier 'gato' has already been declared") != claseError(`Identifier "perro" has already been declared (línea 3)`) {
		t.Fatal("misma clase con otros nombres")
	}
	if tipoFallo("termina", "", "x") != "termina" || tipoFallo("", "encimados", "x") != "acomodo" || tipoFallo("", "", "x") != "vacio" ||
		tipoFallo("x is not defined", "", "quedó CORTADA a la mitad") != "cortada" {
		t.Fatal("tipos")
	}
}

func TestEjemplosArreglo(t *testing.T) {
	f := filepath.Join(t.TempDir(), "m.jsonl")
	os.WriteFile(f, []byte(`{"error":"gato is not defined (línea 3 del código: gato.x=1)","arreglo":"<<<<<<< BUSCA\nA\n=======\nB\n>>>>>>> REEMPLAZA"}
{"error":"perro is not defined (línea 9 del código: dibuja(perro))","arreglo":"P"}
{"error":"Unexpected token '}'","arreglo":"U"}
basura
`), 0o644)
	viejo := *archivoArreglos
	*archivoArreglos, arreglosLeidos, arreglos = f, false, nil
	defer func() { *archivoArreglos, arreglosLeidos, arreglos = viejo, false, nil }()
	xs := ejemplosArreglo("perro is not defined (línea 40 del código: dibuja(perro))", 2)
	if len(xs) != 2 || xs[0].Arreglo != "P" { // misma clase; el de mas palabras en comun primero; nunca el de otra clase
		t.Fatal(xs)
	}
	if notaEjemplos("Unexpected end of input") != "" || !strings.Contains(notaEjemplos("x is not defined"), "OTRAS páginas") {
		t.Fatal("nota")
	}
	olvidaArreglos()
	if _, err := os.Stat(f); err == nil || len(ejemplosArreglo("x is not defined", 9)) != 0 {
		t.Error("borrar los datos tambien olvida los arreglos")
	}
	*archivoArreglos, arreglosLeidos = "", false
	if notaEjemplos("x is not defined") != "" {
		t.Fatal("sin memoria no hay ejemplos")
	}
}
