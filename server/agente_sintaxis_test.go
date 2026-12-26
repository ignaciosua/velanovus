package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func TestSintaxis(t *testing.T) {
	e, _ := espacioPrueba(t)
	pagina := "<html>\n<script src=\"x.js\"></script>\n<script type=\"module\">import x from 'y'</script>\n<script>\nlet a = 1;\n</script>\n<p>hola</p>\n<script>\nlet a = ;\n</script>"
	for _, c := range []struct{ nombre, usa, texto, dice string }{
		{"a.json", "", "{\"a\": 1,\n}", "renglón 2"},
		{"b.json", "", `{"a": 1}`, ""},
		{"c.json", "", "{\n// nota\n\"a\": 1}", ""},
		{"mal año.py", "python3", "def f():\n    return (1\n", "line 2"},
		{"bien.py", "python3", "raise SystemExit(3)  # no se ejecuta\n", ""},
		{"mal.js", "node", "function f() {\n  return 1;\n", "SyntaxError"},
		{"bien.js", "node", "process.exit(3)\n", ""},
		{"modulo.js", "node", "import x from 'y'\nexport default x\n", ""},
		{"jsx.js", "node", "const x = <b>hola</b>\n", ""},
		{"mal.html", "node", pagina, "mal.html:9"},
		{"bien.html", "node", strings.Replace(pagina, "= ;", "= 2;", 1), ""},
		{"mal.sh", "bash", "if true; then\n", "syntax error"},
		{"mal.go", "gofmt", "package x\nfunc f( {\n", "mal.go:2"},
		{"nota.txt", "", "def f(:", ""},
	} {
		if c.usa != "" {
			if _, err := exec.LookPath(c.usa); err != nil || !comandos() {
				continue
			}
		}
		os.WriteFile(filepath.Join(e.Raiz, c.nombre), []byte(c.texto), 0o644)
		if s := e.sintaxis(c.nombre); (c.dice == "") != (s == "") || !strings.Contains(s, c.dice) {
			t.Errorf("%s: %q", c.nombre, s)
		}
	}
	if r, _, err := e.usa("escribir", map[string]any{"ruta": "d.json", "contenido": "{"}); err != nil || !strings.Contains(r, "error de sintaxis") {
		t.Errorf("al escribir se avisa: %q %v", r, err)
	}
	if s := e.sintaxis("../fuera.py"); s != "" {
		t.Error("nada de fuera de la carpeta")
	}
}

func TestPorqueTardo(t *testing.T) {
	for c, si := range map[string]bool{"python3 s.py 80 > l 2>&1 &\nsleep 1\nwait\necho x": true, "node s.js & curl x; wait": true, "node s.js & P=$!; wait $P": false, "a && b\nwait": false, "sleep 200": false, "make 2>&1\nwait": false} {
		if (porqueTardo(c) != "") != si {
			t.Errorf("%q", c)
		}
	}
}

// Lo que un comando deja en /tmp sigue ahí para el siguiente, solo durante ese trabajo, y no es el /tmp de la computadora.
func TestTemporal(t *testing.T) {
	if !comandos() {
		t.Skip("sin bubblewrap")
	}
	e, _ := espacioPrueba(t)
	quita := e.ponTemporal()
	d := e.temporal
	e.ejecutar("echo hola > /tmp/a; mkdir -p ~/x", false)
	if r, _ := e.ejecutar("cat /tmp/a; pwd; ls -d ~/x", false); !strings.Contains(r, "hola") || !strings.Contains(r, e.Raiz) || !strings.Contains(r, "/tmp/home/x") {
		t.Errorf("se perdió: %s", r)
	}
	if _, err := os.Stat("/tmp/a"); err == nil {
		t.Error("escribió en el /tmp de verdad")
	}
	if navegador() != "" {
		os.WriteFile(filepath.Join(e.Raiz, "p.html"), []byte("<p>x"), 0o644)
		for i := 0; i < 2; i++ {
			if r, err := e.pagina("p.html", "const v = localStorage.v; localStorage.v = 1; if (v) throw new Error('quedó')", ""); err != nil || falloPaso(r) {
				t.Errorf("la página no empieza limpia: %v %s", err, r)
			}
		}
	}
	quita()
	if _, err := os.Stat(d); err == nil || e.temporal != "" {
		t.Error("no se borró al terminar")
	}
	if r, _ := e.ejecutar("cat /tmp/a", false); strings.Contains(r, "hola") {
		t.Error("siguió después del trabajo")
	}
}
