package main

import (
	"encoding/binary"
	"encoding/json"
	"math"
	"os"
	"path/filepath"
	"testing"
	"time"
)

func TestEscala3dArchivos(t *testing.T) {
	d := catPrueba(t)
	os.WriteFile(filepath.Join(d, "escalas.json"), []byte(`{"fox-base": 2.4, "malo": 90}`), 0o644)
	if s := escala3d("fox-base"); s != [3]float64{2.4, 2.4, 2.4} {
		t.Fatal(s)
	}
	if s := escala3d("malo"); s != [3]float64{1, 1, 1} {
		t.Fatal(s) // fuera de 0.25..4 no se aplica
	}
	os.MkdirAll(filepath.Join(d, "generados"), 0o755)
	os.WriteFile(filepath.Join(d, "generados", "generados.json"), []byte(`[{"id":"gen-car","t":"car","alto":1.4,"m":[1.69,1.4,2]}]`), 0o644)
	os.WriteFile(filepath.Join(d, "tipicas.json"), []byte(`{"gen-car":[1.8,1.3,4.5]}`), 0o644)
	gen3dMod, gen3dCat = time.Time{}, map[string]gen3dModelo{}
	t.Cleanup(func() { gen3dMod, gen3dCat = time.Time{}, map[string]gen3dModelo{} })
	if s := escala3d("gen-car"); s[2] < 2.4 || s[0] != 1 {
		t.Fatal(s)
	}
	os.WriteFile(filepath.Join(d, "generados", "gen-car.glb"), []byte("glTF"), 0o644) // hecho ahora: ya trae sus proporciones
	if s := escala3d("gen-car"); s != [3]float64{1, 1, 1} {
		t.Fatal(s)
	}
}

func TestEstiraGen(t *testing.T) {
	if s := estiraGen([]float64{1.69, 1.4, 2}, []float64{1.8, 1.3, 4.5}); s[0] != 1 || s[1] != 1 || math.Abs(s[2]-2.42) > 0.01 {
		t.Fatal(s) // coche rechoncho: se alarga, el ancho ya estaba bien
	}
	if s := estiraGen([]float64{2, 1.4, 1.69}, []float64{1.8, 1.3, 4.5}); math.Abs(s[0]-2.42) > 0.01 || s[2] != 1 {
		t.Fatal(s) // de lado (largo en x): se alarga x, no z
	}
	if s := estiraGen([]float64{1, 1, 0.71}, []float64{2, 0.5, 10}); s[0] != 2.5 || s[2] != 1 {
		t.Fatal(s) // muelle: con tope
	}
	for _, c := range [][2][]float64{{{1.29, 1.8, 0.64}, {0.5, 1.7, 0.4}}, {{24.9, 25, 20.1}, {3, 15, 3}}, {{6, 1, 20}, {2, 1, 4.5}}, {{1, 1, 1}, nil}} {
		if s := estiraGen(c[0], c[1]); s != [3]float64{1, 1, 1} {
			t.Fatal(c, s) // samurai y arbol (no alargados) no se tocan; lo ya largo no se encoge
		}
	}
}

func TestEscalaGLB(t *testing.T) {
	j := []byte(`{"scene":0,"scenes":[{"nodes":[0,1]}],"nodes":[{"mesh":0},{"mesh":1,"children":[]}],"animations":[{"channels":[{"target":{"node":1}}]}]}`)
	for len(j)%4 != 0 {
		j = append(j, ' ')
	}
	bin := []byte{8, 0, 0, 0, 'B', 'I', 'N', 0, 1, 2, 3, 4, 5, 6, 7, 8}
	b := append([]byte("glTF\x02\x00\x00\x00\x00\x00\x00\x00"), 0, 0, 0, 0)
	binary.LittleEndian.PutUint32(b[12:], uint32(len(j)))
	b = append(append(append(b, "JSON"...), j...), bin...)
	binary.LittleEndian.PutUint32(b[8:], uint32(len(b)))
	if string(escalaGLB(b, [3]float64{1, 1, 1})) != string(b) || string(escalaGLB([]byte("basura"), [3]float64{2, 2, 2})) != "basura" {
		t.Fatal("sin cambio")
	}
	o := escalaGLB(b, [3]float64{1, 1, 2.5})
	n := int(binary.LittleEndian.Uint32(o[12:16]))
	if int(binary.LittleEndian.Uint32(o[8:12])) != len(o) || n%4 != 0 || string(o[20+n:]) != string(bin) {
		t.Fatal("cabecera o BIN mal")
	}
	var g struct {
		Scenes []struct{ Nodes []int }
		Nodes  []struct {
			Scale    []float64
			Children []int
		}
		Animations []any
	}
	if err := json.Unmarshal(o[20:20+n], &g); err != nil || len(g.Nodes) != 3 || g.Scenes[0].Nodes[0] != 2 || g.Nodes[2].Scale[2] != 2.5 || len(g.Nodes[2].Children) != 2 || len(g.Animations) != 1 {
		t.Fatal(err, g) // raices bajo el nodo nuevo, indices viejos intactos
	}
}

func TestCompactoGen(t *testing.T) {
	if s := compactoGen([]float64{0.68, 0.3, 0.67}, []float64{0.5, 0.3, 3}); math.Abs(s[0]-1.5/0.68) > 1e-9 || s[0] != s[1] || s[1] != s[2] {
		t.Fatal(s)
	}
	if s := compactoGen([]float64{1.8, 1.4, 4.4}, []float64{1.8, 1.4, 4.5}); s != [3]float64{1, 1, 1} {
		t.Fatal("un coche bien medido", s)
	}
	if s := compactoGen([]float64{0.1, 0.3, 0.1}, []float64{1, 0.3, 30}); s[0] != 4 {
		t.Fatal("tope 4x", s)
	}
	if s := compactoGen(nil, []float64{1, 1, 1}); s != [3]float64{1, 1, 1} {
		t.Fatal(s)
	}
}
