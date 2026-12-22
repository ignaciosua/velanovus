package main

import (
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func espacioPrueba(t *testing.T) (*Espacio, string) {
	t.Helper()
	base := t.TempDir()
	dir := filepath.Join(base, "mi proyecto")
	if err := os.MkdirAll(filepath.Join(dir, "src"), 0o755); err != nil {
		t.Fatal(err)
	}
	os.WriteFile(filepath.Join(dir, "src", "a.txt"), []byte("hola\nmundo\n"), 0o644)
	os.WriteFile(filepath.Join(base, "secreto.txt"), []byte("no"), 0o600)
	e, err := abreEspacio(Carpeta{Ruta: dir, Modo: ModoEditar}, filepath.Join(base, "estado"))
	if err != nil {
		t.Fatal(err)
	}
	return e, base
}

func TestAgenteModos(t *testing.T) {
	want := map[string][3]string{ // leer, cambiar, comando
		ModoPlanear: {Si, No, No}, ModoPreguntar: {Si, Pregunta, Pregunta}, ModoEditar: {Si, Si, Pregunta}, ModoAuto: {Si, Si, Si}, "otro": {Si, No, No},
	}
	for m, w := range want {
		for i, a := range []string{"leer", "cambiar", "comando"} {
			if got := decide(m, a); got != w[i] {
				t.Errorf("decide(%s, %s) = %s, quiero %s", m, a, got, w[i])
			}
		}
	}
}

func TestAgenteNoSaleDeLaCarpeta(t *testing.T) {
	e, base := espacioPrueba(t)
	os.Symlink(base, filepath.Join(e.Raiz, "atajo"))                               // enlace a la carpeta de arriba
	os.Symlink(filepath.Join(base, "secreto.txt"), filepath.Join(e.Raiz, "s.txt")) // enlace a un archivo de fuera
	for _, p := range []string{"../secreto.txt", filepath.Join(base, "secreto.txt"), filepath.VolumeName(base) + "/etc/passwd", "atajo/secreto.txt", "s.txt", "atajo/nuevo/x.txt", "src/../../secreto.txt"} {
		if _, err := e.ruta(p); !errors.Is(err, errFuera) {
			t.Errorf("ruta(%q): quiero errFuera, salió %v", p, err)
		}
		for _, h := range []string{"leer", "escribir", "borrar"} {
			if _, _, err := e.usa(h, map[string]any{"ruta": p, "contenido": "x"}); err == nil {
				t.Errorf("%s(%q) debió fallar", h, p)
			}
		}
	}
	if b, _ := os.ReadFile(filepath.Join(base, "secreto.txt")); string(b) != "no" {
		t.Fatal("se cambió un archivo de fuera")
	}
	for _, p := range []string{".", ".git/config", ".GIT/config", ".git./config", "src/.git/HEAD"} {
		if _, err := e.paraCambiar(p); err == nil {
			t.Errorf("paraCambiar(%q) debió fallar", p)
		}
	}
}

func TestAgenteHerramientasYDeshacer(t *testing.T) {
	if _, err := exec.LookPath("git"); err != nil {
		t.Skip("sin git")
	}
	e, _ := espacioPrueba(t)
	usa := func(h string, a map[string]any) (string, string) {
		t.Helper()
		r, p, err := e.usa(h, a)
		if err != nil {
			t.Fatalf("%s %v: %v", h, a, err)
		}
		return r, p
	}
	if r, _ := usa("listar", map[string]any{}); !strings.Contains(r, "src/") {
		t.Fatalf("listar: %q", r)
	}
	if r, _ := usa("buscar", map[string]any{"patron": "mun"}); r != "src/a.txt:2: mundo" {
		t.Fatalf("buscar: %q", r)
	}
	_, p1 := usa("editar", map[string]any{"ruta": "src/a.txt", "busca": "mundo", "reemplaza": "Velanovus"})
	usa("escribir", map[string]any{"ruta": "nuevo/b.txt", "contenido": "creado"})
	usa("borrar", map[string]any{"ruta": "src"})
	if _, _, err := e.usa("editar", map[string]any{"ruta": "nuevo/b.txt", "busca": "no está", "reemplaza": "x"}); err == nil {
		t.Fatal("editar con texto inexistente debió fallar")
	}
	if r, _ := usa("leer", map[string]any{"ruta": "nuevo/b.txt"}); r != "creado" {
		t.Fatalf("leer: %q", r)
	}
	// volver al punto de antes de editar: a.txt vuelve con su texto original y nuevo/b.txt desaparece
	antes, err := e.Vuelve(p1)
	if err != nil {
		t.Fatal(err)
	}
	if b, _ := os.ReadFile(filepath.Join(e.Raiz, "src", "a.txt")); string(b) != "hola\nmundo\n" {
		t.Fatalf("a.txt tras volver: %q", b)
	}
	if _, err := os.Stat(filepath.Join(e.Raiz, "nuevo", "b.txt")); err == nil {
		t.Fatal("b.txt debió desaparecer al volver")
	}
	if _, err := e.Vuelve(antes); err != nil { // rehacer
		t.Fatal(err)
	}
	if b, _ := os.ReadFile(filepath.Join(e.Raiz, "nuevo", "b.txt")); string(b) != "creado" {
		t.Fatalf("rehacer: %q", b)
	}
	if l, _ := e.Puntos(50); len(l) < 4 {
		t.Fatalf("puntos: %v", l)
	}
}

func TestAgenteNoTocaElGitDeLaCarpeta(t *testing.T) {
	if _, err := exec.LookPath("git"); err != nil {
		t.Skip("sin git")
	}
	e, _ := espacioPrueba(t)
	git := func(a ...string) string {
		out, err := exec.Command("git", append([]string{"-C", e.Raiz, "-c", "user.name=t", "-c", "user.email=t@t"}, a...)...).CombinedOutput()
		if err != nil {
			t.Fatalf("git %v: %v %s", a, err, out)
		}
		return string(out)
	}
	git("init", "-q")
	git("add", "-A")
	git("commit", "-q", "-m", "mío")
	os.WriteFile(filepath.Join(e.Raiz, ".gitignore"), []byte("ignorado.log\n"), 0o644)
	os.WriteFile(filepath.Join(e.Raiz, "ignorado.log"), []byte("log"), 0o644)
	antes := git("log", "--oneline") + git("status", "--porcelain")
	if _, _, err := e.usa("escribir", map[string]any{"ruta": "c.txt", "contenido": "c"}); err != nil {
		t.Fatal(err)
	}
	id, _ := e.Punto("después")
	if s, _ := e.g("ls-tree", "-r", "--name-only", id); !strings.Contains(s, "ignorado.log") || strings.Contains(s, ".git/") || !strings.Contains(s, "c.txt") {
		t.Fatalf("archivos del punto: %q", s)
	}
	if got := git("log", "--oneline") + git("status", "--porcelain"); got != antes+"?? c.txt\n" {
		t.Fatalf("el git de la carpeta cambió:\nantes %q\ndespués %q", antes, got)
	}
}

func TestAgenteConfiguracion(t *testing.T) {
	d := filepath.ToSlash(t.TempDir())
	p := filepath.Join(d, "agente.json")
	if c, err := cargaAgente(p); err != nil || len(c.Carpetas) != 0 {
		t.Fatalf("sin archivo: %v %v", c, err)
	}
	for json, bien := range map[string]bool{
		`{"carpetas":[{"ruta":"` + d + `"}]}`:                  true,
		`{"carpetas":[{"ruta":"rel/ativa"}]}`:                  false,
		`{"carpetas":[{"ruta":"/"}]}`:                          false,
		`{"carpetas":[{"ruta":"` + d + `","modo":"total"}]}`:   false,
		`{"carpetas":[{"ruta":"` + d + `"}],"otra":1}`:         false,
		`{"carpetas":[{"ruta":"` + d + `","modo":"planear"}]}`: true,
	} {
		os.WriteFile(p, []byte(json), 0o600)
		c, err := cargaAgente(p)
		if (err == nil) != bien {
			t.Errorf("%s: err=%v", json, err)
		}
		if bien && json[len(json)-4:] == `"}]}` && strings.Count(json, "modo") == 0 && c.Carpetas[0].Modo != ModoPreguntar {
			t.Errorf("modo por defecto: %q", c.Carpetas[0].Modo)
		}
	}
}
