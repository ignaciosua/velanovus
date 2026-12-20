package main

import (
	"errors"
	"os"
	"os/exec"
	"path/filepath"
	"testing"
)

func TestReferencias(t *testing.T) {
	for n, r := range map[string]*refsE5{"html": refsHTML, "exactas": refsExactas} {
		si, vistos := 0, map[string]bool{}
		for i, x := range r.textos {
			si += r.y[i]
			if vistos[x] {
				t.Errorf("%s: repetida %q", n, x)
			}
			vistos[x] = true
		}
		if si < 30 || len(r.y)-si < 30 {
			t.Errorf("%s: %d si, %d no", n, si, len(r.y)-si)
		}
	}
	viejo := pideVectores
	defer func() { pideVectores = viejo }()
	r, vez := &refsE5{textos: make([]string, 70)}, 0
	pideVectores = func(ts []string, _ string) ([][]float32, error) {
		if vez++; vez == 2 {
			return nil, errors.New("el trabajador aún arranca")
		}
		o := make([][]float32, len(ts))
		for i := range o {
			o[i] = make([]float32, dimVec)
		}
		return o, nil
	}
	if r.vectores() != nil || len(r.vectores()) != 70*dimVec || vez != 4 { // falla a medias: se reintenta sin repetir lo hecho
		t.Fatal(vez, len(r.v))
	}
}

func TestRecetasPasanSuPrueba(t *testing.T) { // solo entra lo que pasa su prueba en node
	if _, err := exec.LookPath("node"); err != nil {
		t.Skip("sin node")
	}
	cargaRecetario()
	if len(recetario.r) < 50 {
		t.Fatal(len(recetario.r))
	}
	for _, r := range recetario.r {
		f := filepath.Join(t.TempDir(), "r.js")
		os.WriteFile(f, []byte("const ok=(c,m)=>{if(!c){console.error('FALLA',m);process.exit(1)}};\n"+r.Codigo+"\n"+r.Prueba+"\n"), 0o644)
		if b, err := exec.Command("node", f).CombinedOutput(); err != nil {
			t.Errorf("%s: %s", r.ID, b)
		}
	}
}
