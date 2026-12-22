package main

import (
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
)

func TestAgenteDecideComandos(t *testing.T) {
	e := &Espacio{Siempre: []string{"npm test", "go"}, Nunca: []string{"git push"}}
	casos := []struct {
		modo, cmd string
		red       bool
		quiero    string
	}{
		{ModoPlanear, "npm test", false, No},
		{ModoPreguntar, "ls", false, Pregunta},
		{ModoPreguntar, "npm test", false, Si},
		{ModoPreguntar, "npm test -- --watch", false, Si},
		{ModoPreguntar, "npm testing", false, Pregunta},          // otra palabra, no el mismo comando
		{ModoPreguntar, "npm test && rm -rf .", false, Pregunta}, // encadenado: "siempre" no aplica
		{ModoPreguntar, "npm test", true, Pregunta},              // con internet siempre se pregunta
		{ModoEditar, "make", false, Pregunta},
		{ModoAuto, "make", false, Si},
		{ModoAuto, "make", true, Pregunta},
		{ModoAuto, "git push origin main", false, No}, // "nunca" gana en cualquier modo
		{ModoAuto, "ls; git push", false, No},
		{ModoAuto, "git pushy", false, Si},
	}
	for _, c := range casos {
		e.Modo = c.modo
		if got := e.Decide("ejecutar", map[string]any{"comando": c.cmd, "red": c.red}); got != c.quiero {
			t.Errorf("%s %q red=%v: %s, quiero %s", c.modo, c.cmd, c.red, got, c.quiero)
		}
	}
	if e.Modo = ModoPreguntar; e.Decide("editar", nil) != Pregunta || e.Decide("leer", nil) != Si {
		t.Error("las herramientas de archivos deben seguir el modo")
	}
}

func TestAgenteCaja(t *testing.T) {
	if _, err := exec.LookPath("bwrap"); err != nil {
		t.Skip("sin bubblewrap")
	}
	if exec.Command("bwrap", "--unshare-all", "--ro-bind", "/", "/", "true").Run() != nil {
		t.Skip("bubblewrap no puede crear cajas aquí")
	}
	e, base := espacioPrueba(t)
	corre := func(c string) string {
		t.Helper()
		r, err := e.ejecutar(c, false)
		if err != nil {
			t.Fatalf("%q: %v", c, err)
		}
		return r
	}
	if r := corre("echo hola > hecho.txt && pwd"); !strings.HasPrefix(r, "código de salida 0\n"+e.Raiz) {
		t.Fatalf("pwd: %q", r)
	}
	if b, _ := os.ReadFile(filepath.Join(e.Raiz, "hecho.txt")); string(b) != "hola\n" {
		t.Fatalf("no escribió en la carpeta: %q", b)
	}
	real, _ := os.UserHomeDir()
	home := filepath.Join(base, "casa") // carpeta personal falsa: un secreto que no debe verse y herramientas que sí
	os.MkdirAll(filepath.Join(home, ".ssh"), 0o700)
	os.MkdirAll(filepath.Join(home, ".cargo", "bin"), 0o755)
	os.WriteFile(filepath.Join(home, ".ssh", "id_ed25519"), []byte("secreto"), 0o600)
	t.Setenv("HOME", home)
	if r := corre("ls " + home + "/.cargo"); !strings.HasPrefix(r, "código de salida 0") {
		t.Errorf("las herramientas de la carpeta personal deben verse: %q", r)
	}
	for c, por := range map[string]string{
		"cat " + filepath.Join(base, "secreto.txt"): "leer un archivo de fuera",
		"touch /usr/velanovus-x":                    "escribir en el sistema",
		"test -d " + real:                           "ver la carpeta personal real",
		"cat " + home + "/.ssh/id_ed25519":          "leer la carpeta personal",
		"exec 3<>/dev/tcp/1.1.1.1/53":               "salir a internet",
	} {
		if r := corre(c); strings.HasPrefix(r, "código de salida 0") {
			t.Errorf("pudo %s: %q", por, r)
		}
	}
	segComando = 1
	defer func() { segComando = 120 }()
	if _, err := e.ejecutar("sleep 30", false); err == nil || !strings.Contains(err.Error(), "tiempo agotado") {
		t.Fatalf("tiempo límite: %v", err)
	}
	segComando = 120
	if _, err := exec.LookPath("git"); err == nil { // lo que borra un comando se puede deshacer
		_, p, err := e.usa("ejecutar", map[string]any{"comando": "rm -r src"})
		if err != nil {
			t.Fatal(err)
		}
		if _, err := e.Vuelve(p); err != nil {
			t.Fatal(err)
		}
		if b, _ := os.ReadFile(filepath.Join(e.Raiz, "src", "a.txt")); string(b) != "hola\nmundo\n" {
			t.Fatalf("no se restauró: %q", b)
		}
	}
}

func TestAgenteGuardaRegla(t *testing.T) {
	d := filepath.ToSlash(t.TempDir())
	p := filepath.Join(d, "agente.json")
	os.WriteFile(p, []byte(`{"carpetas":[{"ruta":"`+d+`","modo":"editar"}]}`), 0o600)
	for _, x := range [][2]string{{"siempre", "npm test"}, {"siempre", "npm test"}, {"nunca", "git push"}} {
		if err := guardaRegla(p, d, x[0], x[1]); err != nil {
			t.Fatal(err)
		}
	}
	if guardaRegla(p, d, "siempre", "a && b") == nil || guardaRegla(p, "/otra", "siempre", "ls") == nil || guardaRegla(p, d, "quizas", "ls") == nil {
		t.Fatal("debió rechazar: encadenado, carpeta ajena o lista desconocida")
	}
	c, err := cargaAgente(p)
	if err != nil || len(c.Carpetas[0].Siempre) != 1 || c.Carpetas[0].Nunca[0] != "git push" || c.Carpetas[0].Modo != ModoEditar {
		t.Fatalf("%+v %v", c, err)
	}
}
