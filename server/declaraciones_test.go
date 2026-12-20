package main

import (
	"strings"
	"testing"
)

const errDecl = "SyntaxError: Identifier 'water' has already been declared"

func TestDeclaracionRepetida(t *testing.T) {
	c := "const water = 1;\nlet b = 2;\nconst water = 3;\nlet water;\nfunction f(){ return water; }"
	got, ok := arreglaScript(c, "water")
	if !ok {
		t.Fatal("no arreglo")
	}
	want := "let water = 1;\nlet b = 2;\nwater = 3;\n\nfunction f(){ return water; }"
	if got != want {
		t.Fatalf("got %q", got)
	}
}

func TestDeclaracionNoTocaCadenasNiBloques(t *testing.T) {
	c := "let a = 'let a = 2';\n// let a\nfunction g(){ let a = 3; }\nlet a = 4;"
	if _, ok := arreglaScript(c, "a"); ok { // la de la funcion la hace insegura
		t.Fatal("toco una declaracion dentro de una funcion")
	}
	c = "let i = 0;\nfor (let i = 0; i < 3; i++) {}\nlet i = 5;"
	if _, ok := arreglaScript(c, "i"); ok {
		t.Fatal("toco el let de un for")
	}
	c = "let s = `let s = 1`; /* let s */ let t = 2;"
	if _, ok := arreglaScript(c, "s"); ok {
		t.Fatal("conto declaraciones dentro de cadenas o comentarios")
	}
}

func TestDeclaracionChoqueNoSeToca(t *testing.T) {
	for _, c := range []string{
		"const coins = [];\nlet coins = 0;",                         // dos cosas con el mismo nombre
		"const slimes = sprite('s');\nlet slimes = [], coins = [];", // lista con comas
		"let a = 1;\nlet a = 2,\n  b = 3;",                          // lista partida en lineas
	} {
		if got, ok := arreglaScript(c, strings.Fields(c)[1]); ok {
			t.Fatalf("toco un choque: %q -> %q", c, got)
		}
	}
	if _, ok := arreglaScript("let p = [1, 2];\nlet p = [\n  3, 4];", "p"); !ok {
		t.Fatal("las comas dentro del arreglo no son una lista de declaraciones")
	}
}

func TestGlobalFijaSeRenombra(t *testing.T) {
	c := "const top = 10;\nconst o = {top: 1};\nctx.fillRect(0, top, o.top, 5);"
	got, ok := arreglaScript(c, "top")
	if !ok || got != "const topJuego = 10;\nconst o = {top: 1};\nctx.fillRect(0, topJuego, o.top, 5);" {
		t.Fatalf("got %q %v", got, ok)
	}
}

func TestArreglaDeclaracionRespuesta(t *testing.T) {
	r := "Listo:\n\n```html\n<script src=\"/modelos3d.js\"></script><script>\nlet water = [];\nlet water = [];\n</script>\n```"
	got, ok := arreglaDeclaracion(r, errDecl)
	if !ok || strings.Count(got, "let water") != 1 || !strings.Contains(got, "water = [];\n</script>") || !strings.HasPrefix(got, "Listo:") {
		t.Fatalf("got %q %v", got, ok)
	}
	r = "```html\n<script>\nlet water = 1;\nconst fences = [];\nlet water = 2;\nconst fences = [1];\n</script>\n```"
	if got, ok = arreglaDeclaracion(r, errDecl); !ok || len(repetidas(got)) != 0 || !strings.Contains(got, "\nfences = [1];") {
		t.Fatalf("no arreglo todas las repetidas: %q", got)
	}
	if _, ok := arreglaDeclaracion(r, "ReferenceError: x is not defined"); ok {
		t.Fatal("arreglo otro error")
	}
}

func TestDeclaracionRepetidaEnFuncion(t *testing.T) {
	c := "function init() {\n  const clock = modelo('wall-clock');\n  scene.add(clock);\n  const clock = new THREE.Clock();\n  function anima() { const d = clock.getDelta(); obj.clock = 1; }\n}\nconst clock = 5;"
	got, ok := arreglaScript(c, "clock")
	if !ok || !strings.Contains(got, "const clock = modelo(") || !strings.Contains(got, "scene.add(clock)") || !strings.Contains(got, "const reloj3d = new THREE.Clock()") ||
		!strings.Contains(got, "reloj3d.getDelta()") || !strings.Contains(got, "obj.clock = 1") || !strings.HasSuffix(got, "const clock = 5;") {
		t.Fatalf("%v %q", ok, got)
	}
	c = "function f() {\n  let n = [];\n  n.push(1);\n  let n = 0;\n  n++;\n}" // otro choque de tipos dentro de una funcion: lo que sigue es la segunda (n2)
	if got, ok := arreglaScript(c, "n"); !ok || !strings.Contains(got, "n.push(1)") || !strings.Contains(got, "let n2 = 0") || !strings.Contains(got, "n2++") {
		t.Fatalf("%v %q", ok, got)
	}
	c = "function a() { let n = 1; }\nfunction b() { let n = 2; }" // dos funciones: no es el mismo bloque
	if _, ok := arreglaScript(c, "n"); ok {
		t.Fatal("junto declaraciones de dos funciones distintas")
	}
	c = "function a() { let n = 1;\n  let n = 2;\n  n++; }" // mismo tipo en una funcion: la segunda se vuelve asignacion
	if got, ok := arreglaScript(c, "n"); !ok || !strings.Contains(got, "  n = 2;") {
		t.Fatalf("%v %q", ok, got)
	}
}

func TestDeclaracionRelojYModelo(t *testing.T) {
	c := "const clock = modelo('wall-clock');\nclock.position.set(0, 2, 0);\nscene.add(clock);\nconst clock = new THREE.Clock();\nfunction anima() { const d = clock.getDelta(); const t = clock.getElapsedTime(); clock.rotation.y = t; }"
	got, ok := arreglaScript(c, "clock")
	if !ok || !strings.Contains(got, "const reloj3d = new THREE.Clock()") || !strings.Contains(got, "reloj3d.getDelta()") || !strings.Contains(got, "reloj3d.getElapsedTime()") ||
		!strings.Contains(got, "clock.rotation.y = t") || !strings.Contains(got, "scene.add(clock)") || !strings.Contains(got, "const clock = modelo(") {
		t.Fatalf("%v %q", ok, got)
	}
}
