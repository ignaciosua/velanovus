package main

import (
	"strings"
	"testing"
)

func TestElegirRecetas(t *testing.T) {
	v := func(i int) []float32 { x := make([]float32, dimVec); x[i] = 1; return x }
	viejo, viejov := recetario.r, recetario.v
	defer func() { recetario.r, recetario.v = viejo, viejov }()
	recetario.r, recetario.v = nil, nil
	for i := 0; i < 20; i++ { // 20 recetas js en direcciones distintas + una de three igual a la consulta
		recetario.r = append(recetario.r, recetaCod{ID: string(rune('a' + i)), Tipo: "js"})
		recetario.v = append(recetario.v, v(i)...)
	}
	recetario.r = append(recetario.r, recetaCod{ID: "three", Tipo: "three"})
	recetario.v = append(recetario.v, v(0)...)
	q := v(0)
	r := elegirRecetas(q, "js", 3, 3)
	if len(r) != 1 || r[0].ID != "a" {
		t.Fatal(r) // solo a se destaca; three es de otro tipo
	}
	plano := make([]float32, dimVec) // la consulta se parece igual a todas: ninguna se destaca
	for i := 0; i < 20; i++ {
		plano[i] = 0.2
	}
	if len(elegirRecetas(plano, "js", 3, 3)) != 0 {
		t.Fatal("parecido plano")
	}
	if notaRecetas(nil) != "" || !strings.Contains(notaRecetas([]recetaCod{{Cuando: "fechas", Codigo: "const f=1"}}), "// fechas\nconst f=1") {
		t.Fatal("nota")
	}
}
