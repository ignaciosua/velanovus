package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"math"
	"os"
	"sort"
	"strings"
	"sync"
)

var (
	recetasAprendidas = flag.String("recetas_aprendidas", datos("aprendido", "recetas.json"), "recetas que aprendió esta instalación")
	usaRecetario      = flag.Bool("recetario", true, "pasar a Bonsai las recetas de JavaScript probadas que se destacan para el pedido")
	zReceta           = flag.Float64("z_receta", 3, "desviaciones sobre el parecido medio para pasar una receta (umbral fijo 0.88 metia distractores: medido en t_codigo_real --js --reserva)")
)

type recetaCod struct{ ID, Tipo, Cuando, Codigo, Prueba string }

var recetario = struct {
	una sync.Once
	r   []recetaCod
	refsE5
}{refsE5: refsE5{tipo: "pasaje"}}

func cargaRecetario() bool {
	recetario.una.Do(func() {
		if err := json.Unmarshal(recetasJSON, &recetario.r); err != nil {
			log.Fatal("recetas.json: ", err)
		}
		var ap []recetaCod // las que aprendió esta instalación , ya probadas
		if b, err := os.ReadFile(*recetasAprendidas); err == nil && json.Unmarshal(b, &ap) == nil {
			recetario.r = append(recetario.r, ap...)
		}
		for _, r := range recetario.r {
			recetario.textos = append(recetario.textos, r.Cuando)
		}
	})
	return recetario.vectores() != nil
}

func recetasPara(pedido, tipo string, n int) string {
	if !*usaRecetario || !cargaRecetario() || strings.TrimSpace(pedido) == "" {
		return ""
	}
	q, err := pideVectores([]string{pedido}, "consulta")
	if err != nil || len(q) != 1 || len(q[0]) != dimVec {
		return ""
	}
	rs := elegirRecetas(q[0], tipo, n, *zReceta)
	ids := []string{}
	for _, r := range rs {
		ids = append(ids, r.ID)
	}
	log.Printf("recetario %s: %v", tipo, ids)
	return notaRecetas(rs)
}

func elegirRecetas(q []float32, tipo string, n int, zmin float64) []recetaCod {
	type par struct {
		s float64
		i int
	}
	var ps []par
	var suma, suma2 float64
	for i, r := range recetario.r {
		if r.Tipo == tipo {
			s := float64(punto(recetario.v[i*dimVec:(i+1)*dimVec], q))
			ps = append(ps, par{s, i})
			suma, suma2 = suma+s, suma2+s*s
		}
	}
	if len(ps) < 2 {
		return nil
	}
	m := suma / float64(len(ps))
	de := math.Sqrt(max(suma2/float64(len(ps))-m*m, 1e-12))
	sort.Slice(ps, func(a, b int) bool { return ps[a].s > ps[b].s })
	var out []recetaCod
	for _, p := range ps[:min(n, len(ps))] {
		if (p.s-m)/de >= zmin {
			out = append(out, recetario.r[p.i])
		}
	}
	return out
}

func notaRecetas(rs []recetaCod) string {
	if len(rs) == 0 {
		return ""
	}
	var b strings.Builder
	b.WriteString("\n\n[Referencias de codigo ya probadas que pueden servir para este pedido (usalas si aplican, adaptalas a lo que se pide; no las menciones):\n```js\n")
	for _, r := range rs {
		fmt.Fprintf(&b, "// %s\n%s\n\n", r.Cuando, r.Codigo)
	}
	b.WriteString("```]")
	return b.String()
}
