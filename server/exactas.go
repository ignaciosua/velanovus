package main

import (
	"flag"
	"regexp"
	"sort"
	"strings"
	"sync"
)

var (
	usaExactas = flag.Bool("exactas", true, "razonar solo en preguntas de ciencias exactas (referencias.json)")
	reCodigoX  = regexp.MustCompile(`(?i)\b(python|c[oó]digo|script)\b`)
	exactas    struct {
		cache sync.Map
	}
)

var reNoExacta = regexp.MustCompile(`(?i)\b(genera|crea|haz|hazme|dibuja|dise[ñn]a|edita|mejora|quita|make|generate|create|draw|design|edit|remove)\w*\s+(me\s+)?(una?\s+|an?\s+|the\s+|la\s+|el\s+)?(imagen|foto|ilustraci[oó]n|dibujo|video|audio|logo|image|photo|picture|drawing|illustration)|\b(noticias|clima|pron[oó]stico|tipo de cambio|news|weather|forecast|stocks?|exchange rate|pdf|excel)\b`)

func esExacta(m string) bool {
	if !*usaExactas || len(m) > 3000 || strings.TrimSpace(m) == "" || reJS.MatchString(m) || reCodigoX.MatchString(m) || reOrden.MatchString(m) || pideHTML(m) || reNoExacta.MatchString(m) {
		return false
	}
	if r, ok := exactas.cache.Load(m); ok {
		return r.(bool)
	}
	v := refsExactas.vectores()
	if len(refsExactas.y) < 5 || v == nil {
		return false
	}
	q, err := pideVectores([]string{m}, "consulta")
	if err != nil || len(q) != 1 || len(q[0]) != dimVec {
		return false // sin trabajador: no razona (lo de antes)
	}
	r := votoVecinos(v, refsExactas.y, q[0], 5) >= 4
	exactas.cache.Store(m, r) // ponytail: cache sin limite, como intencion.go; LRU si crece
	return r
}

// votoVecinos: cuantos de los k vecinos mas parecidos son positivos
func votoVecinos(v []float32, y []int, q []float32, k int) (n int) {
	idx := make([]int, len(y))
	s := make([]float32, len(y))
	for i := range y {
		idx[i], s[i] = i, punto(v[i*dimVec:(i+1)*dimVec], q)
	}
	sort.Slice(idx, func(a, b int) bool { return s[idx[a]] > s[idx[b]] })
	for _, i := range idx[:min(k, len(idx))] {
		n += y[i]
	}
	return n
}
