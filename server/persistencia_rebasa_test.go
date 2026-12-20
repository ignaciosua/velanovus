package main

import (
	"path/filepath"
	"testing"
)

func TestRebasaRutaRestaurada(t *testing.T) {
	base := filepath.FromSlash("/nuevo/api/u1")
	for _, c := range [][2]string{
		{"/viejo/salidas/api/u1/archivos/a.png", "/nuevo/api/u1/archivos/a.png"},
		{"/nuevo/api/u1/x.txt", "/nuevo/api/u1/x.txt"},
		{"/viejo/api/u2/archivos/a.png", "/viejo/api/u2/archivos/a.png"},
		{"/viejo/api/u1/../../etc/passwd", "/nuevo/etc/passwd"},
	} {
		if r := rebasa(filepath.FromSlash(c[0]), "u1", base); r != filepath.FromSlash(c[1]) {
			t.Errorf("%s -> %s, se esperaba %s", c[0], r, c[1])
		}
	}
}
