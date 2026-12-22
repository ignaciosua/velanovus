package main

import (
	"context"
	"io/fs"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func copiaDir(t *testing.T, de, a string) { // conserva la hora (como restic al restaurar)
	t.Helper()
	if err := filepath.WalkDir(de, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		r, _ := filepath.Rel(de, p)
		if d.IsDir() {
			return os.MkdirAll(filepath.Join(a, r), 0o755)
		}
		b, err := os.ReadFile(p)
		if err != nil {
			return err
		}
		if err := os.WriteFile(filepath.Join(a, r), b, 0o600); err != nil {
			return err
		}
		i, _ := d.Info()
		return os.Chtimes(filepath.Join(a, r), i.ModTime(), i.ModTime())
	}); err != nil {
		t.Fatal(err)
	}
}

func TestBorradoDuranteTurnoYRestauracion(t *testing.T) {
	l := llmFalso(t)
	defer l.Close()
	*llmURL = l.URL
	w := trabajadorFalso()
	defer w.Close()
	viejos := [3]string{*dirAPI, *dirReg, *dirBorrados}
	defer func() { *dirAPI, *dirReg, *dirBorrados = viejos[0], viejos[1], viejos[2] }()
	*trabajador, *dirAPI, *dirReg, *dirBorrados = w.URL, t.TempDir(), t.TempDir(), t.TempDir()
	tokSistema = tokens(sistema)
	srv := httptest.NewServer(rutas())
	defer srv.Close()

	pideChat(t, srv, "beto", "", "hola soy beto")
	pideChat(t, srv, "ana", "", "hola soy ana")
	respaldo := t.TempDir() // copia de antes del borrado (lo que restauraria restic)
	copiaDir(t, *dirAPI, filepath.Join(respaldo, "api"))
	copiaDir(t, *dirReg, filepath.Join(respaldo, "reg"))
	time.Sleep(1100 * time.Millisecond) // los registros guardan la hora al segundo

	id, fin := chatEnCola(t, srv, context.Background())             // un turno nuevo de ana espera en la cola del chat...
	q, _ := http.NewRequest("DELETE", srv.URL+"/v1/mis-datos", nil) // ...y ana borra sus datos
	q.Header.Set("X-Cliente", "ana")
	if r, err := http.DefaultClient.Do(q); err != nil || r.StatusCode != 200 {
		t.Fatalf("borrar: %v %v", r, err)
	}
	liberaChats()
	<-fin
	for i := 0; i < 300; i++ {
		if _, ok := detenciones.Load(id); !ok {
			break
		}
		time.Sleep(10 * time.Millisecond)
	}
	if hayDe(t, "ana") {
		t.Fatal("el turno tardio volvio a escribir datos de ana")
	}

	// reinicio + restauracion de la copia vieja encima
	copiaDir(t, filepath.Join(respaldo, "api"), *dirAPI)
	copiaDir(t, filepath.Join(respaldo, "reg"), *dirReg)
	os.Remove(filepath.Join(*dirReg, "borrados.txt")) // la copia es de antes del borrado: la marca solo sigue fuera del respaldo
	convsMu.Lock()
	convs = map[string]*conversacion{}
	convsMu.Unlock()
	aplicaBorrados()
	cargaConversaciones()
	if hayDe(t, "ana") || len(convsDe("ana")) != 0 {
		t.Fatal("la restauracion devolvio los datos borrados de ana")
	}
	if len(convsDe("beto")) != 1 || !strings.Contains(leeTodo(t, *dirReg), `"cliente":"beto"`) {
		t.Fatal("beto perdio sus datos")
	}

	pideChat(t, srv, "ana", "", "hola de nuevo") // la sesion sigue: lo nuevo se guarda
	if len(convsDe("ana")) != 1 || !hayDe(t, "ana") {
		t.Fatal("despues del borrado ana ya no puede usar la app")
	}
}

func convsDe(cli string) (r []*conversacion) {
	convsMu.Lock()
	defer convsMu.Unlock()
	for _, c := range convs {
		if c.Cliente == cli {
			r = append(r, c)
		}
	}
	return
}

func leeTodo(t *testing.T, dir string) string {
	var b strings.Builder
	fs, _ := filepath.Glob(filepath.Join(dir, "*.jsonl"))
	for _, f := range fs {
		x, _ := os.ReadFile(f)
		b.Write(x)
	}
	return b.String()
}

// hayDe: conversaciones o archivos de cli en disco, o lineas suyas en los registros
func hayDe(t *testing.T, cli string) bool {
	fs, _ := filepath.Glob(filepath.Join(dirCliente(cli), "conversaciones", "*.json"))
	return len(fs) > 0 || strings.Contains(leeTodo(t, *dirReg), `"cliente":"`+cli+`"`)
}
