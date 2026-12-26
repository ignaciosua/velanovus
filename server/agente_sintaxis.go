package main

// Sintaxis: al escribir o editar un programa, se revisa en el momento con lo que haya en la máquina, y si quedó roto el
// agente se entera en ese mismo paso. Solo se lee: el programa no se ejecuta, y la revisión corre en la caja, sin red.

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

// Cada uno recibe el archivo en $1. No escriben nada en la carpeta.
var revisaPor = map[string]string{
	".py":   `python3 -I -c 'import ast,sys; ast.parse(open(sys.argv[1],"rb").read(), sys.argv[1])' "$1" 2>&1 | tail -n 4; exit ${PIPESTATUS[0]}`,
	".js":   `node --check "$1"`,
	".mjs":  `node --check "$1"`,
	".cjs":  `node --check "$1"`,
	".html": `node --check -`,
	".htm":  `node --check -`,
	".sh":   `bash -n "$1"`,
	".go":   `gofmt -e "$1" >/dev/null`,
	".rb":   `ruby -c "$1"`,
	".php":  `php -l "$1"`,
}

var (
	reScript    = regexp.MustCompile(`(?is)<script\b([^>]*)>(.*?)</script>`)
	reOtroGuion = regexp.MustCompile(`(?i)\bsrc\s*=|\btype\s*=\s*["']?(module|importmap|text/(template|html|babel|x-)|application/(ld\+)?json)`)
	// no es un error: node no sabe si el archivo es un módulo, o el proyecto usa JSX o tipos
	reNoEsError = regexp.MustCompile(`outside a module|Unexpected token '(export|<)'|await is only valid`)
)

// sintaxis devuelve el error, o "" si está bien o no hay con qué revisarlo.
func (e *Espacio) sintaxis(p string) string {
	r, err := e.ruta(p)
	if err != nil {
		return ""
	}
	ext := strings.ToLower(filepath.Ext(r))
	b, err := os.ReadFile(r)
	if err != nil || len(b) == 0 || len(b) > 2<<20 {
		return ""
	}
	if ext == ".json" {
		var x any
		err := json.Unmarshal(b, &x)
		if err == nil || bytes.Contains(b, []byte("//")) || bytes.Contains(b, []byte("/*")) { // con comentarios lo aceptan muchas herramientas
			return ""
		}
		if s, ok := err.(*json.SyntaxError); ok {
			return fmt.Sprintf("renglón %d: %v", 1+bytes.Count(b[:min(int(s.Offset), len(b))], []byte("\n")), err)
		}
		return err.Error()
	}
	c := revisaPor[ext]
	if c == "" || !comandos() {
		return ""
	}
	var entra []byte
	if strings.HasPrefix(ext, ".htm") {
		if entra = guionesHTML(b); entra == nil {
			return ""
		}
	}
	base := e.ctx
	if base == nil {
		base = context.Background()
	}
	ctx, fin := context.WithTimeout(base, 10*time.Second)
	defer fin()
	cmd := exec.CommandContext(ctx, "bwrap", append(e.caja(false), "bash", "-c", c, "revisa", r)...)
	cmd.Env = []string{"LANG=C.UTF-8", "TERM=dumb"}
	enGrupo(cmd)
	cmd.Stdin = bytes.NewReader(entra)
	out, err := cmd.CombinedOutput()
	x, ok := err.(*exec.ExitError)
	s := strings.TrimSpace(string(out))
	// 126 y 127: no está instalado. Solo cuenta si de verdad habla de sintaxis, no si falló la herramienta.
	if !ok || ctx.Err() != nil || x.ExitCode() >= 126 || s == "" || strings.Contains(s, "bwrap:") || reNoEsError.MatchString(s) {
		return ""
	}
	if i := strings.Index(s, "\n    at "); i > 0 { // el recorrido interno de node no dice nada del archivo
		s = strings.TrimSpace(s[:i])
	}
	return corta(strings.ReplaceAll(strings.ReplaceAll(s, e.Raiz+string(filepath.Separator), ""), "[stdin]", filepath.Base(r)), 800)
}

// guionesHTML: el JavaScript escrito en la página, en sus mismos renglones para que el error diga dónde. nil si no hay.
// Cada <script> va en su bloque: dos pueden declarar lo mismo con let en funciones distintas y eso no es de sintaxis.
func guionesHTML(b []byte) []byte {
	r, desde, hay, puestos := []byte{}, 0, false, 0 // puestos: renglones de más, que se descuentan del siguiente hueco
	for _, m := range reScript.FindAllSubmatchIndex(b, -1) {
		if reOtroGuion.Match(b[m[2]:m[3]]) || len(bytes.TrimSpace(b[m[4]:m[5]])) == 0 {
			continue
		}
		hay = true
		n := bytes.Count(b[desde:m[4]], []byte("\n"))
		r = append(r, bytes.Repeat([]byte("\n"), max(0, n-puestos))...)
		r = append(append(append(r, '{'), b[m[4]:m[5]]...), "\n}"...) // el salto, por si termina en un comentario
		desde, puestos = m[5], max(0, puestos-n)+1
	}
	if !hay {
		return nil
	}
	return r
}
