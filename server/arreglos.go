package main

import (
	"bufio"
	"encoding/json"
	"flag"
	"os"
	"regexp"
	"sort"
	"strings"
	"sync"
)

var archivoArreglos = flag.String("memoria_arreglos", datos("aprendido", "arreglos.jsonl"), "arreglos que funcionaron en esta instalación (expertos/catalogos/arreglos.py); vacio: sin ejemplos al corregir")

type arreglo struct{ Error, Arreglo string }

var (
	arreglosMu     sync.Mutex
	arreglosLeidos bool
	arreglos       []arreglo
	reComillas     = regexp.MustCompile(`'[^']*'|"[^"]*"|\d+`)
	reCodigoErr    = regexp.MustCompile(`\(l[ií]nea .*$`)
	reSinComilla   = regexp.MustCompile(`^\S+ is not `)
	rePalabraJS    = regexp.MustCompile(`[\p{L}_$][\p{L}\p{N}_$]*`)
)

// olvidaArreglos: al borrar los datos de una persona; el trabajador los rehace en su próximo arranque con los registros que queden
func olvidaArreglos() {
	arreglosMu.Lock()
	defer arreglosMu.Unlock()
	arreglos, arreglosLeidos = nil, true
	if *archivoArreglos != "" {
		os.Remove(*archivoArreglos)
	}
}

func claseError(e string) string {
	e, _, _ = strings.Cut(e, " | ")
	e = reSinComilla.ReplaceAllString(reCodigoErr.ReplaceAllString(strings.ToLower(strings.TrimSpace(e)), ""), "* is not ")
	return strings.TrimSpace(reComillas.ReplaceAllString(e, "*"))
}

func palabras(s string) map[string]bool {
	m := map[string]bool{}
	for _, w := range rePalabraJS.FindAllString(strings.ToLower(s), -1) {
		m[w] = true
	}
	return m
}

// ejemplosArreglo: hasta n arreglos que funcionaron con la MISMA clase de error, los de mas palabras en comun (nombres, linea de codigo) primero
func ejemplosArreglo(e string, n int) []arreglo {
	arreglosMu.Lock()
	if !arreglosLeidos {
		arreglos, arreglosLeidos = cargaArreglos(*archivoArreglos), true
	}
	arreglos := arreglos
	arreglosMu.Unlock()
	c, p := claseError(e), palabras(e)
	type par struct {
		a arreglo
		s int
	}
	var ps []par
	for _, a := range arreglos {
		if claseError(a.Error) != c {
			continue
		}
		s := 0
		for w := range palabras(a.Error) {
			if p[w] {
				s++
			}
		}
		ps = append(ps, par{a, s})
	}
	sort.SliceStable(ps, func(i, j int) bool { return ps[i].s > ps[j].s })
	var out []arreglo
	for _, x := range ps[:min(n, len(ps))] {
		out = append(out, x.a)
	}
	return out
}

func cargaArreglos(f string) []arreglo {
	var out []arreglo
	if f == "" {
		return out
	}
	fh, err := os.Open(f)
	if err != nil {
		return out
	}
	defer fh.Close()
	sc := bufio.NewScanner(fh)
	sc.Buffer(nil, 1<<20)
	for sc.Scan() {
		var a arreglo
		if json.Unmarshal(sc.Bytes(), &a) == nil && a.Error != "" && a.Arreglo != "" {
			out = append(out, a)
		}
	}
	return out
}

func notaEjemplos(e string) string {
	xs := ejemplosArreglo(e, 2)
	if len(xs) == 0 {
		return ""
	}
	var b strings.Builder
	b.WriteString("\n\nAsí se arregló antes este mismo tipo de error en otras páginas (son de OTRAS páginas: copia la idea, no los renglones; tus BUSCA salen de la página actual):")
	for _, x := range xs {
		b.WriteString("\nError: «" + recorta(x.Error, 300) + "»\n" + corta(x.Arreglo, 1200))
	}
	return b.String()
}

// tipoFallo: para contar en los registros que falla mas (reglas preventivas): termina, acomodo, vacio, cortada o la clase del error de JS
func tipoFallo(e, acomodo, que string) string {
	switch {
	case strings.HasPrefix(que, "quedó CORTADA"):
		return "cortada"
	case e == "termina":
		return "termina"
	case e == "" && acomodo != "":
		return "acomodo"
	case strings.HasPrefix(que, "al jugar no responde"):
		return "no_responde"
	case e == "":
		return "vacio"
	}
	return recorta(claseError(e), 120)
}
