package main

import (
	"os/exec"
	"path/filepath"
	"testing"
)

// Una unión de carpetas (mklink /J, no pide permisos) también cuenta como enlace; CON, NUL y los flujos no son archivos.
func TestAgenteNoSaleEnWindows(t *testing.T) {
	e, base := espacioPrueba(t)
	if out, err := exec.Command("cmd", "/c", "mklink", "/J", filepath.Join(e.Raiz, "union"), base).CombinedOutput(); err != nil {
		t.Fatal(err, string(out))
	}
	for _, p := range []string{`union\secreto.txt`, `union\nuevo.txt`, "CON", `src\NUL`, "src/a.txt:oculto", `C:\Windows\win.ini`} {
		if r, err := e.ruta(p); err == nil {
			t.Errorf("ruta(%q) = %q, %v", p, r, err)
		}
	}
	if _, ok := dentro(e.Raiz, "union/secreto.txt"); ok {
		t.Error("dentro: la unión sale de la carpeta")
	}
}
