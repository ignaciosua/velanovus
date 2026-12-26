package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestPagina(t *testing.T) {
	if navegador() == "" {
		t.Skip("sin navegador")
	}
	e, _ := espacioPrueba(t)
	pon := func(f, s string) { os.WriteFile(filepath.Join(e.Raiz, f), []byte(s), 0o644) }
	pon("lista año.html", `<title>Lista</title><button id=b>Más</button><ul id=l></ul><script src="datos.js"></script><script>
const xs = JSON.parse(localStorage.xs || "[]"), pinta = () => l.innerHTML = xs.map(x => "<li>" + x).join("");
b.onclick = () => { xs.push(BASE + xs.length); localStorage.xs = JSON.stringify(xs); pinta(); console.log("van", xs.length, {a: 1}); alert("hola"); }; pinta();</script>`)
	pon("datos.js", `const BASE = "cosa ";`)
	r, err := e.pagina("lista año.html", `b.click(); b.click(); await new Promise(r => setTimeout(r, 10)); if (l.children.length != 2) throw new Error("no"); return l.children.length`, `if (l.children.length != 2) throw new Error("se perdió"); return "sigue"`)
	for _, x := range []string{"código de salida 0\n", "devolvió: 2", `devolvió: "sigue"`, "consola (log): van 2", "Lista\n", "cosa 1"} {
		if err != nil || !strings.Contains(r, x) {
			t.Fatalf("falta %q: %v\n%s", x, err, r)
		}
	}
	pon("prueba.js", "b.click(); return l.children.length + 40")
	if r, err := e.pagina("lista año.html", "prueba.js", ""); err != nil || !strings.Contains(r, "devolvió: 41") {
		t.Errorf("la prueba en un archivo: %v\n%s", err, r)
	}
	if _, err := e.pagina("lista año.html", "../fuera.js", ""); err == nil {
		t.Error("leyó una prueba de fuera")
	}
	pon("mal.html", "<p>hola</p>\n<script>\nlet a = nada.x;\n</script><img src='https://ejemplo.invalid/a.png'>")
	if r, err := e.pagina("mal.html", `throw new Error("no hay botón")`, ""); err != nil || !falloPaso(r) || !strings.Contains(r, "ERROR (renglón 3): ReferenceError: nada") || !strings.Contains(r, "FALLÓ: Error: no hay botón") || !strings.Contains(r, "hola") {
		t.Errorf("una página rota: %v\n%s", err, r)
	}
	os.WriteFile(filepath.Join(filepath.Dir(e.Raiz), "fuera.html"), []byte("x"), 0o644)
	for _, f := range []string{"../fuera.html", "datos.js", "no-hay.html"} {
		if _, err := e.pagina(f, "", ""); err == nil {
			t.Errorf("abrió %s", f)
		}
	}
	var v revisor
	v.vio(llamada2("pagina", `{"ruta":"a.html","prueba":"b.click()"}`), "código de salida 0\nx")
	if !v.comprobado || !strings.Contains(v.salida, "b.click()") || v.cambios != 0 {
		t.Error("probar la página cuenta como comprobar")
	}
}
