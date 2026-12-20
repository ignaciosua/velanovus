package main

import (
	"strings"
	"testing"
)

// Invariante: el cielo sigue al terreno (mismo criterio que cieloDe de ui/index.html) y el preludio lo mete antes de modelos3d.js.
func TestCieloDe(t *testing.T) {
	for code, quiere := range map[string]string{
		`terreno({base:"arena",bioma:"sahara"})`: "seco",
		`terreno({mar:true,base:"arena"})`:       "tropical",
		`terreno({base:"nieve"})`:                "frio",
		`terreno({base:"pasto"})`:                "templado",
		`const x = 1; // sin terreno`:            "",
	} {
		if g := cieloDe(code); g != quiere {
			t.Errorf("%s: %q, quiero %q", code, g, quiere)
		}
		if quiere == "" {
			continue
		}
		if _, err := uiFS.ReadFile("ui/cielos/" + quiere + ".jpg"); err != nil {
			t.Errorf("falta ui/cielos/%s.jpg en el embed", quiere)
		}
	}
	p := preludio3dServidor(`terreno({base:"pasto"})`)
	i, j := strings.Index(p, "window.CIELO3D="), strings.Index(p, "function modelo")
	if i < 0 || j >= 0 && i > j {
		t.Fatalf("CIELO3D no va antes de modelos3d.js (%d, %d)", i, j)
	}
	if strings.Contains(preludio3dServidor(`const x = 1`), "CIELO3D=") {
		t.Fatal("sin terreno no debe ir cielo")
	}
}

// Invariante: cada capa que puede pedir modelos3d.js (CAPAS por base) viene en el juego de suelos de su cielo, con color y normales.
func TestSuelos3d(t *testing.T) {
	for cielo, capas := range map[string][]string{"templado": {"pasto", "tierra", "roca", "nieve"}, "seco": {"arena", "playa", "arenisca"},
		"frio": {"nieve", "tierra", "roca"}, "tropical": {"pasto", "tierra", "roca", "playa", "arena", "arenisca"}} {
		j := suelos3d(cielo)
		for _, c := range capas {
			if !strings.Contains(j, `"`+c+`":{"c":"data:image/jpeg;base64,`) {
				t.Errorf("%s: falta %s", cielo, c)
			}
		}
	}
	if p := preludio3dServidor(`terreno({base:"pasto"})`); !strings.Contains(p, "window.SUELOS3D=") || strings.Index(p, "window.SUELOS3D=") > strings.Index(p, "window.terreno") {
		t.Fatal("SUELOS3D no va antes de modelos3d.js")
	}
}
