package main

import (
	"regexp"
	"slices"
	"strings"
)

var reYaDeclarada = regexp.MustCompile(`Identifier '([A-Za-z_$][\w$]*)' has already been declared`)

var globalesFijas = map[string]bool{"top": true, "location": true, "window": true, "document": true}

// tokensJS: recorre el codigo saltando cadenas, plantillas y comentarios; llama f con cada identificador, su posicion y la profundidad de llaves
func tokensJS(c string, f func(nombre string, ini, fin, prof int)) {
	prof := 0
	for i := 0; i < len(c); {
		ch := c[i]
		switch {
		case ch == '/' && i+1 < len(c) && c[i+1] == '/':
			for i < len(c) && c[i] != '\n' {
				i++
			}
		case ch == '/' && i+1 < len(c) && c[i+1] == '*':
			if j := strings.Index(c[i+2:], "*/"); j >= 0 {
				i += j + 4
			} else {
				i = len(c)
			}
		case ch == '\'' || ch == '"' || ch == '`':
			for i++; i < len(c) && c[i] != ch; i++ {
				if c[i] == '\\' {
					i++
				}
			}
			i++
		case ch == '{':
			prof++
			i++
		case ch == '}':
			prof--
			i++
		case ch == '_' || ch == '$' || ch >= 'a' && ch <= 'z' || ch >= 'A' && ch <= 'Z':
			j := i
			for j < len(c) && (c[j] == '_' || c[j] == '$' || c[j] >= 'a' && c[j] <= 'z' || c[j] >= 'A' && c[j] <= 'Z' || c[j] >= '0' && c[j] <= '9') {
				j++
			}
			f(c[i:j], i, j, prof)
			i = j
		default:
			i++
		}
	}
}

func antesNoBlanco(c string, i int) byte {
	for i--; i >= 0; i-- {
		if c[i] != ' ' && c[i] != '\t' && c[i] != '\n' && c[i] != '\r' {
			return c[i]
		}
	}
	return 0
}

func despuesNoBlanco(c string, i int) byte {
	for ; i < len(c); i++ {
		if c[i] != ' ' && c[i] != '\t' && c[i] != '\n' && c[i] != '\r' {
			return c[i]
		}
	}
	return 0
}

// tipoValor: que clase de valor sigue a la declaracion en j: "[", "{", "0" (numero), "\"" (texto), la palabra (sprite, new...) o "" sin valor
func tipoValor(c string, j int) string {
	for j < len(c) && (c[j] == ' ' || c[j] == '\t') {
		j++
	}
	if j >= len(c) || c[j] != '=' || j+1 < len(c) && c[j+1] == '=' {
		return ""
	}
	v := strings.TrimLeft(c[j+1:], " \t\n")
	switch {
	case v == "":
		return ""
	case v[0] == '[' || v[0] == '{':
		return v[:1]
	case v[0] == '-' || v[0] == '.' || v[0] >= '0' && v[0] <= '9':
		return "0"
	case v[0] == '\'' || v[0] == '"' || v[0] == '`':
		return "\""
	}
	k := strings.IndexFunc(v, func(r rune) bool {
		return !(r == '_' || r == '$' || r == '.' || r >= 'a' && r <= 'z' || r >= 'A' && r <= 'Z' || r >= '0' && r <= '9')
	})
	if k < 0 {
		k = len(v)
	}
	return v[:k]
}

func conComa(c string, j int) bool {
	prof := 0
	for ; j < len(c); j++ {
		switch c[j] {
		case '(', '[', '{':
			prof++
		case ')', ']', '}':
			if prof--; prof < 0 {
				return false
			}
		case '\'', '"', '`':
			q := c[j]
			for j++; j < len(c) && c[j] != q; j++ {
				if c[j] == '\\' {
					j++
				}
			}
		case ';':
			if prof == 0 {
				return false
			}
		case '\n':
			if prof == 0 && !strings.ContainsRune(",=+-*/?:([{.", rune(antesNoBlanco(c, j))) {
				return false
			}
		case ',':
			if prof == 0 {
				return true
			}
		}
	}
	return false
}

// arreglaScript: el script con la declaracion repetida (o la global fija) arreglada; ok=false si no aplica o no es seguro
func arreglaScript(c, x string) (string, bool) {
	type tok struct {
		n       string
		i, j, p int
	}
	var ts []tok
	tokensJS(c, func(n string, i, j, p int) { ts = append(ts, tok{n, i, j, p}) })
	if globalesFijas[x] {
		nuevo, cambia := x+"Juego", false
		var b strings.Builder
		ult := 0
		for _, t := range ts {
			a, d := antesNoBlanco(c, t.i), despuesNoBlanco(c, t.j)
			if t.n != x || a == '.' || d == ':' && (a == '{' || a == ',') {
				continue
			}
			b.WriteString(c[ult:t.i])
			b.WriteString(nuevo)
			ult, cambia = t.j, true
		}
		b.WriteString(c[ult:])
		return b.String(), cambia
	}
	var decl []int // indices en ts de la palabra let/const/var que declara x en el nivel superior
	for k := 0; k+1 < len(ts); k++ {
		if ts[k+1].n == x && (ts[k].n == "let" || ts[k].n == "const" || ts[k].n == "var") && strings.TrimSpace(c[ts[k].j:ts[k+1].i]) == "" {
			if antesNoBlanco(c, ts[k].i) == '(' { // for (let x...) es otro bloque
				return "", false
			}
			decl = append(decl, k)
		}
	}
	if len(decl) < 2 {
		return "", false
	}
	mismo := func(a, b int) bool { // las declaraciones a y b (indices en ts) estan en el mismo bloque
		for k := a; k <= b; k++ {
			if ts[k].p < ts[a].p {
				return false
			}
		}
		return ts[a].p == ts[b].p
	}
	var grupo []int // el primer bloque con la declaracion repetida (el navegador avisa de esa)
	for i := 0; i < len(decl) && len(grupo) < 2; i++ {
		grupo = []int{decl[i]}
		for _, k := range decl[i+1:] {
			if mismo(decl[i], k) {
				grupo = append(grupo, k)
			}
		}
	}
	if len(grupo) < 2 {
		return "", false // en bloques distintos: no es seguro, que lo vea Bonsai
	}
	for _, k := range decl {
		if !slices.Contains(grupo, k) && ts[k].p >= ts[grupo[0]].p && ts[k].i > ts[grupo[0]].i && ts[k].i < ts[grupo[len(grupo)-1]].i {
			return "", false // otra declaracion en un bloque de adentro entre las repetidas: no es seguro
		}
	}
	decl = grupo
	p0 := ts[decl[0]].p
	tipos := map[string]bool{}
	for _, k := range decl[1:] {
		if conComa(c, ts[k+1].j) {
			return "", false
		}
	}
	for _, k := range decl {
		if t := tipoValor(c, ts[k+1].j); t != "" {
			tipos[t] = true
		}
	}
	if len(decl) == 2 && len(tipos) > 1 {
		// el THREE.Clock pasa a llamarse reloj3d con sus usos de reloj (getDelta, getElapsedTime...); lo demas sigue siendo el modelo
		r := -1
		for n, k := range decl {
			if v := strings.TrimLeft(c[ts[k+1].j:], " \t="); strings.HasPrefix(v, "new THREE.Clock(") {
				r = n
			}
		}
		if r >= 0 {
			var b strings.Builder
			ult := 0
			for k, t := range ts {
				usoReloj := t.n == x && k+2 < len(ts) && antesNoBlanco(c, ts[k+1].i) == '.' && strings.TrimSpace(c[t.j:ts[k+1].i]) == "." &&
					(ts[k+1].n == "getDelta" || ts[k+1].n == "getElapsedTime" || ts[k+1].n == "elapsedTime" || ts[k+1].n == "start" || ts[k+1].n == "stop" || ts[k+1].n == "running" || ts[k+1].n == "oldTime")
				if k == decl[r]+1 || usoReloj && antesNoBlanco(c, t.i) != '.' {
					b.WriteString(c[ult:t.i])
					b.WriteString("reloj3d")
					ult = t.j
				}
			}
			b.WriteString(c[ult:])
			return b.String(), true
		}
	}
	if len(tipos) > 1 && p0 > 0 && len(decl) == 2 {
		var b strings.Builder
		ult := 0
		for k := decl[1] + 1; k < len(ts); k++ {
			t := ts[k]
			if t.p < p0 {
				break // se cerro el bloque
			}
			if a, d := antesNoBlanco(c, t.i), despuesNoBlanco(c, t.j); t.n != x || a == '.' || d == ':' && (a == '{' || a == ',') {
				continue
			}
			b.WriteString(c[ult:t.i])
			b.WriteString(x + "2")
			ult = t.j
		}
		b.WriteString(c[ult:])
		return b.String(), true
	}
	if len(tipos) > 1 {
		return "", false
	}
	var b strings.Builder
	ult := 0
	for n, k := range decl {
		t := ts[k]
		b.WriteString(c[ult:t.i])
		switch {
		case n == 0 && t.n == "const":
			b.WriteString("let")
			ult = t.j
		case n == 0:
			ult = t.i
		default:
			fin := ts[k+1].j
			if despuesNoBlanco(c, fin) == ';' {
				ult = strings.IndexByte(c[fin:], ';') + fin + 1
			} else {
				ult = ts[k+1].i
			}
		}
	}
	b.WriteString(c[ult:])
	return b.String(), true
}

// repetidas: los nombres declarados con let/const/var mas de una vez en el nivel superior
func repetidas(c string) []string {
	var ant string
	cuenta := map[string]int{}
	var orden []string
	tokensJS(c, func(n string, i, j, p int) {
		if p == 0 && (ant == "let" || ant == "const" || ant == "var") {
			if cuenta[n]++; cuenta[n] == 2 {
				orden = append(orden, n)
			}
		}
		ant = n
	})
	return orden
}

var reScriptHTML = regexp.MustCompile(`(?is)(<script[^>]*>)(.*?)(</script>)`)

// arreglaDeclaracionJS: lo mismo para el codigo suelto de una funcion de JS (arnes)
func arreglaDeclaracionJS(codigo, error string) (string, bool) {
	if m := reYaDeclarada.FindStringSubmatch(error); m != nil {
		return arreglaScript(codigo, m[1])
	}
	return "", false
}

// arreglaDeclaracion: la respuesta (con su bloque html) con el error del navegador arreglado sin Bonsai; ok=false si no aplica
func arreglaDeclaracion(resp, error string) (string, bool) {
	m := reYaDeclarada.FindStringSubmatch(error)
	if m == nil {
		return "", false
	}
	cambio := false
	nuevo := reScriptHTML.ReplaceAllStringFunc(resp, func(s string) string {
		p := reScriptHTML.FindStringSubmatch(s)
		c, ok := arreglaScript(p[2], m[1])
		if !ok {
			return s
		}
		for _, x := range repetidas(c) { // el navegador solo dice la primera: las demas repetidas del script tambien, o vuelve con otro error
			if c2, si := arreglaScript(c, x); si {
				c = c2
			}
		}
		cambio = true
		return p[1] + c + p[3]
	})
	return nuevo, cambio
}
