package main

import (
	"strings"
	"testing"
)

func TestCieloEspacio(t *testing.T) {
	casos := map[string]string{
		`const s = modelo("comm-satellite-fdc2cd"); new THREE.OrbitControls(c, r)`:  "espacio",
		`// Sistema solar` + "\n" + `scene.add(sol)`:                                "espacio",
		`new THREE.OrbitControls(c, r); t.colorSpace = THREE.SRGBColorSpace`:        "",
		`scene.add(cuarto({ancho: 6})); // nave espacial con planeta en la ventana`: "",
		`scene.add(terreno({base: "pasto"})); // planeta`:                           "templado",
	}
	for c, quiere := range casos {
		if g := cieloDe(c); g != quiere {
			t.Errorf("%q: %q, quiero %q", c, g, quiere)
		}
	}
}

func TestArchivoCielo(t *testing.T) {
	vistos := map[string]bool{}
	for _, code := range []string{"a", "a\nb", "a\nb\nc", "a\nb\nc\nd", "a\nb\nc\nd\ne"} {
		f := archivoCielo("templado", code)
		vistos[f] = true
		if f != archivoCielo("templado", code) {
			t.Fatal("no es estable")
		}
	}
	if len(vistos) != nCielos {
		t.Fatal(vistos)
	}
	for _, c := range []string{"templado", "seco", "frio", "tropical", "espacio"} {
		for k := 0; k < nCielos; k++ {
			if _, err := uiFS.ReadFile("ui/cielos/" + archivoCielo(c, strings.Repeat("\n", k)) + ".jpg"); err != nil {
				t.Error(err)
			}
		}
	}
}
