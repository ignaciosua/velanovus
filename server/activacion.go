package main

import (
	"strings"
	"unicode"
)

var sinAcentos = strings.NewReplacer("á", "a", "é", "e", "í", "i", "ó", "o", "ú", "u", "ü", "u", "ñ", "n")

const palabraClave = "belanobus"

func normaActivacion(s string) string {
	var b []rune
	for _, r := range sinAcentos.Replace(strings.ToLower(s)) {
		if !unicode.IsLetter(r) {
			continue
		}
		if r == 'v' || r == 'p' {
			r = 'b'
		}
		if len(b) > 0 && b[len(b)-1] == r {
			continue
		}
		b = append(b, r)
	}
	return string(b)
}

func distancia(a, b string) int {
	x, y := []rune(a), []rune(b)
	prev := make([]int, len(y)+1)
	for j := range prev {
		prev[j] = j
	}
	for i := 1; i <= len(x); i++ {
		cur := make([]int, len(y)+1)
		cur[0] = i
		for j := 1; j <= len(y); j++ {
			c := prev[j-1]
			if x[i-1] != y[j-1] {
				c++
			}
			cur[j] = min(c, prev[j]+1, cur[j-1]+1)
		}
		prev = cur
	}
	return prev[len(y)]
}

func activacion(texto string) (bool, string, int) {
	pal, mejor := strings.Fields(texto), 99
	for i := 0; i < len(pal) && i < 6; i++ {
		junta := ""
		for j := i; j < len(pal) && j < i+3; j++ {
			junta += normaActivacion(pal[j])
			if len(junta) < 6 {
				continue
			}
			d := distancia(junta, palabraClave)
			mejor = min(mejor, d)
			if d <= 2 {
				return true, strings.TrimLeft(strings.Join(pal[j+1:], " "), ",.;:!¡?¿ "), d
			}
		}
	}
	return false, "", mejor
}
