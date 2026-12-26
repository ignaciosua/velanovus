package main

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// Lo que el proceso le ocultaba al modelo: una falla con salida 0, un cambio que no cambió nada, la primera falla de muchas.
func TestAgenteVeLasFallas(t *testing.T) {
	for res, falla := range map[string]bool{
		"código de salida 0\nOK a\nFAIL roundtrip n=32\n":                                      true,
		"código de salida 0\nb64.c:108:19: runtime error: index 224 out of bounds":             true,
		"código de salida 0\n  FALLA: t12 rc=1":                                                true,
		"código de salida 0\nTraceback (most recent call last):\n  File":                       true,
		"código de salida 0\nnot ok 3 - suma":                                                  true,
		"código de salida 0\nOK: 84  FAIL: 0":                                                  false,
		"código de salida 0\nFAIL: 0\nFAILED = 0":                                              false,
		"código de salida 0\nOK   falla si falta el archivo\nejemplo: FAIL no va al principio": false,
		"código de salida 0\n":                                                                 false,
		"código de salida 1\n":                                                                 true,
		"error: no existe":                                                                     true,
		"FAIL es el texto de un archivo leído":                                                 false,
	} {
		if falloPaso(res) != falla {
			t.Errorf("falloPaso(%q) = %v", res, !falla)
		}
	}
	s := puntas("PRIMERA"+strings.Repeat("ñ", maxComando)+"ULTIMA", maxComando)
	if !strings.HasPrefix(s, "PRIMERA") || !strings.HasSuffix(s, "ULTIMA") || len(s) > maxComando+200 || strings.ContainsRune(s, '\uFFFD') || puntas("corto", 9) != "corto" {
		t.Error("puntas", len(s))
	}
	e, err := abreEspacio(Carpeta{Ruta: t.TempDir(), Modo: ModoAuto}, t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	os.WriteFile(filepath.Join(e.Raiz, "a.c"), []byte("int x;\n"), 0o600)
	if _, err := e.editar("a.c", "int x;", "int x;"); err == nil {
		t.Error("un cambio que no cambia nada debe avisar")
	}
	if s := e.comoVa("a.c"); !strings.Contains(s, "int x;") || e.comoVa("") != "" || e.comoVa("nada.c") != "" {
		t.Error("comoVa", s)
	}
}

// Al resumir, la guía no pasa por el resumen: se vuelve a entregar tal cual.
func TestAgenteResumenSinGuia(t *testing.T) {
	ms := []*mensaje{{Role: "system", Content: "s"}, {Role: "user", Content: "PEDIDO"}, {Role: "user", Content: marcaVelanovus + inicioGuia + " TEXTO DE LA GUIA"}}
	for i := 0; i < 60; i++ {
		ms = append(ms, &mensaje{Role: "assistant", Content: strings.Repeat("trabajo ", 400)}, &mensaje{Role: "tool", Content: "bien"})
	}
	visto := ""
	r, ok := compactaAgente(context.Background(), ms, func(t string) (string, error) { visto = t; return "RESUMEN", nil })
	if !ok || strings.Contains(visto, "TEXTO DE LA GUIA") || !strings.Contains(visto, "no lo repitas") || !strings.HasPrefix(r[1].Content, "PEDIDO") {
		t.Error("resumen", ok, visto[:min(len(visto), 200)])
	}
}
