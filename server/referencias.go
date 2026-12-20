package main

import (
	_ "embed"
	"encoding/json"
	"fmt"
	"log"
	"sync"
)

// Textos fijos que el servidor compara por significado: frases de ejemplo escritas a mano (ninguna viene de una conversación real) y recetas de JavaScript
// probadas. Sus vectores se calculan la primera vez que el trabajador responde; sin vectores, cada función usa su respaldo.

//go:embed referencias.json
var referenciasJSON []byte

//go:embed recetas.json
var recetasJSON []byte

type refsE5 struct {
	mu     sync.Mutex
	textos []string
	y      []int
	tipo   string
	v      []float32
}

func (r *refsE5) vectores() []float32 {
	r.mu.Lock()
	defer r.mu.Unlock()
	for len(r.v) < len(r.textos)*dimVec { // por partes: un equipo lento no llega al límite de vecHTTP y lo ya hecho se queda
		i := len(r.v) / dimVec
		vs, err := pideVectores(r.textos[i:min(i+32, len(r.textos))], r.tipo)
		if err != nil || len(vs) == 0 {
			return nil
		}
		for _, v := range vs {
			if len(v) != dimVec {
				return nil
			}
		}
		for _, v := range vs {
			r.v = append(r.v, v...)
		}
	}
	return r.v
}

var refsHTML, refsExactas = leeReferencias()

func leeReferencias() (html, exactas *refsE5) {
	var d map[string][]string
	if err := json.Unmarshal(referenciasJSON, &d); err != nil {
		log.Fatal("referencias.json: ", err)
	}
	arma := func(n string) *refsE5 {
		r := &refsE5{tipo: "consulta"}
		for y, k := range []string{"no", "si"} {
			for _, t := range d[fmt.Sprintf("%s_%s", n, k)] {
				r.textos, r.y = append(r.textos, t), append(r.y, y)
			}
		}
		return r
	}
	return arma("html"), arma("exactas")
}
