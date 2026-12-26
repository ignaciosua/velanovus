package main

import (
	"os"
	"path/filepath"
	"testing"
)

func TestContextoAuto(t *testing.T) {
	antes := memoriaLibre
	defer func() { memoriaLibre = antes }()
	d := t.TempDir()
	archivo := func(n string, mib int64) string {
		f := filepath.Join(d, n)
		if os.WriteFile(f, nil, 0o600) != nil || os.Truncate(f, mib<<20) != nil {
			t.Fatal(n)
		}
		return f
	}
	grande, chico, otro := archivo("Ternary-Bonsai-2.5-27B-Q2_0.gguf", 5700), archivo("Ternary-Bonsai-2-4B-Q2_0.gguf", 1100), archivo("otro-8b.gguf", 5000)
	for _, c := range []struct {
		modelo   string
		libre    int
		expertos string
		quiero   int
		llena    bool
	}{
		{grande, 7000, "", contextoMin, true}, // no alcanza: lo de siempre, nunca menos
		{grande, 15800, "", contextoTop27, false}, {grande, 9500, "", 28672, false},
		{grande, 13000, "", contextoTop27, false},                                                        // con otros programas usando la tarjeta
		{grande, 11000, "/usr/bin/x", contextoBien27, false}, {grande, 9500, "/usr/bin/x", 28672, false}, // y con lugar para los expertos
		{chico, 7000, "", 65536, false},
		{chico, 3900, "", 28672, false}, {chico, 1300, "", contextoMin, true},
		{otro, 12000, "", contextoMin, false}, {otro, 15000, "", 20480, false},
		{grande, 0, "", contextoMin, true}, // no se pudo saber
	} {
		memoriaLibre = func(string) (int, bool) { return c.libre, true }
		if n := contextoAuto(Config{ManageModelServer: true, ModelPath: c.modelo, WorkerPython: c.expertos, Parallel: 2}); n != c.quiero {
			t.Errorf("%s con %d MiB: %d, se espera %d", filepath.Base(c.modelo), c.libre, n, c.quiero)
		}
		if tarjetaLlena != c.llena {
			t.Errorf("%s con %d MiB: llena %v", filepath.Base(c.modelo), c.libre, tarjetaLlena)
		}
	}
	for smi, quiero := range map[string]int{"1307\n": 1307, "3700\n": 3554, "": 3554, "900\n8000\n": 3554, "[N/A]\n": 3554} {
		if n := menosLibre(3554, smi); n != quiero {
			t.Errorf("nvidia-smi %q: %d", smi, n)
		}
	}
	if m := reLibre.FindStringSubmatch("Available devices:\n  Vulkan0: NVIDIA GeForce RTX 4060 Ti (16380 MiB, 6683 MiB free)\n"); m == nil || m[1] != "6683" {
		t.Error("no entiende --list-devices", m)
	}
}
