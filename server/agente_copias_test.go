package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func pon(t *testing.T, e *Espacio, r, c string) string {
	t.Helper()
	p := filepath.Join(e.Raiz, filepath.FromSlash(r))
	os.MkdirAll(filepath.Dir(p), 0o755)
	if err := os.WriteFile(p, []byte(c), 0o644); err != nil {
		t.Fatal(err)
	}
	return p
}

func TestAgenteCopiaLoIgnorado(t *testing.T) {
	e, _ := espacioPrueba(t)
	e.Modo = ModoAuto
	pon(t, e, ".gitignore", ".env\nlocal/\ndatos/\nnode_modules/\n*.log\n")
	env := pon(t, e, ".env", "CLAVE=1")
	raro := pon(t, e, "local/a [1]#.txt", "uno")
	pon(t, e, "node_modules/x/y.js", "x")
	grande := pon(t, e, "datos/g.bin", "")
	os.Truncate(grande, maxIgnorado+1)
	git := pon(t, e, ".git/config", "de la persona")
	pon(t, e, "otro/.git/config", "repositorio adentro")
	pon(t, e, "otro/z.txt", "z")

	// lo que no se podría deshacer pregunta hasta en auto; lo demás no
	for r, quiero := range map[string]string{".env": Si, "local": Si, "datos/g.bin": Pregunta, "datos": Pregunta, "otro/z.txt": Pregunta, "node_modules": Si, "nuevo.txt": Si} {
		if g := e.Decide("borrar", map[string]any{"ruta": r}); g != quiero {
			t.Errorf("borrar %s: %s, quiero %s", r, g, quiero)
		}
	}
	if e.Decide("mover", map[string]any{"de": "datos/g.bin", "a": "b"}) != Pregunta || e.Decide("ejecutar", map[string]any{"comando": "ls", "sin_copia": true}) != Pregunta {
		t.Error("mover lo que no tiene copia y sin_copia deben preguntar")
	}

	_, punto, err := e.usa("borrar", map[string]any{"ruta": ".env"})
	if err != nil {
		t.Fatal(err)
	}
	os.RemoveAll(filepath.Dir(raro))
	os.WriteFile(filepath.Join(e.Raiz, "nuevo.log"), []byte("creado después"), 0o644)
	if _, err := e.Vuelve(punto); err != nil {
		t.Fatal(err)
	}
	if b, _ := os.ReadFile(env); string(b) != "CLAVE=1" {
		t.Errorf(".env no volvió: %q", b)
	}
	if b, _ := os.ReadFile(raro); string(b) != "uno" {
		t.Errorf("lo ignorado con nombre raro no volvió: %q", b)
	}
	for _, p := range []string{grande, git, filepath.Join(e.Raiz, "nuevo.log")} {
		if _, err := os.Stat(p); err != nil {
			t.Errorf("deshacer tocó %s", p)
		}
	}
}

// Un punto de una versión anterior no traía lo ignorado: volver a él no puede borrarlo.
func TestAgentePuntoViejoNoBorraIgnorado(t *testing.T) {
	e, _ := espacioPrueba(t)
	viejo, err := e.Punto("antes")
	if err != nil {
		t.Fatal(err)
	}
	pon(t, e, ".gitignore", ".env\n")
	env := pon(t, e, ".env", "CLAVE=1")
	if _, err := e.Punto("ya con .env"); err != nil {
		t.Fatal(err)
	}
	os.Remove(filepath.Join(e.Raiz, ".gitignore")) // ni así: el punto de ahora lo guarda antes de volver
	pon(t, e, ".gitignore", ".env\n")
	if _, err := e.Vuelve(viejo); err != nil {
		t.Fatal(err)
	}
	if _, err := os.Stat(env); err != nil {
		t.Fatal("volver a un punto viejo borró .env")
	}
}

func TestAgenteCajaProtegeLoQueNoTieneCopia(t *testing.T) {
	if exec.Command("bwrap", "--unshare-all", "--ro-bind", "/", "/", "true").Run() != nil {
		t.Skip("bubblewrap no puede crear cajas aquí")
	}
	e, _ := espacioPrueba(t)
	pon(t, e, ".gitignore", "datos/\n")
	g := pon(t, e, "datos/g.bin", "")
	os.Truncate(g, maxIgnorado+1)
	pon(t, e, ".git/hooks/x", "")
	e.protege, _ = e.revisaCopias()
	r, err := e.ejecutar("rm -rf datos .git; echo malo > .git/hooks/pre-commit; echo sí > libre.txt; cat libre.txt", false)
	if err != nil || !strings.Contains(r, "sí") {
		t.Fatalf("%v %q", err, r)
	}
	if _, err := os.Stat(g); err != nil {
		t.Error("el comando borró algo sin copia")
	}
	if _, err := os.Stat(filepath.Join(e.Raiz, ".git", "hooks", "pre-commit")); err == nil {
		t.Error("el comando escribió un hook de git")
	}
}
