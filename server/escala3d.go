package main

import (
	"encoding/binary"
	"encoding/json"
	"math"
	"os"
	"path/filepath"
	"sync"
	"time"
)

type medidas3d[T any] struct {
	mu  sync.Mutex
	mod time.Time
	m   map[string]T
}

func (x *medidas3d[T]) de(archivo, id string) (T, bool) {
	x.mu.Lock()
	defer x.mu.Unlock()
	f := mios3d(archivo)
	if st, err := os.Stat(f); err == nil && !st.ModTime().Equal(x.mod) {
		if b, err := os.ReadFile(f); err == nil {
			var m map[string]T
			if json.Unmarshal(b, &m) == nil {
				x.m, x.mod = m, st.ModTime()
			}
		}
	}
	v, ok := x.m[id]
	return v, ok
}

var (
	tipicas3d medidas3d[[]float64] // tipicas.json: ancho x alto x fondo tipicos
	escalas3d medidas3d[float64]   // escalas.json: factor del catalogo (solo donde la regla y Bonsai como juez estuvieron de acuerdo)
)

func estiraGen(m, tip []float64) [3]float64 {
	s := [3]float64{1, 1, 1}
	if len(m) != 3 || len(tip) != 3 || m[1] < 0.01 || tip[1] < 0.01 || math.Max(tip[0], tip[2]) < 2*math.Min(tip[0], tip[2]) {
		return s
	}
	i := 2
	if m[0] > m[2] {
		i = 0 // el lado mas largo del modelo es su largo (rechoncho: 1.7 x 2.0)
	}
	if m[i] < 0.01 {
		return s
	}
	if k := (math.Max(tip[0], tip[2]) / tip[1]) / (m[i] / m[1]); k > 1.25 {
		s[i] = math.Min(2.5, k)
	}
	return s
}

func compactoGen(m, tip []float64) [3]float64 {
	if len(m) != 3 || len(tip) != 3 {
		return [3]float64{1, 1, 1}
	}
	lado, largo := math.Max(m[0], m[2]), math.Max(tip[0], tip[2])
	if lado < 0.01 || lado >= 0.35*largo || tip[1] > 0.2*largo { // solo lo bajo y largo (serpiente, tronco, pergamino): en 119 de Idol, lo demas (barco, esfinge, perro) crecia de alto // un coche de Idol algo corto (2 de 4.5 m) no: subiria su alto
		return [3]float64{1, 1, 1}
	}
	k := math.Min(4, 0.5*largo/lado)
	return [3]float64{k, k, k}
}

var idolDesde = time.Date(2026, 12, 8, 17, 40, 0, 0, time.Local)

func hechoConIdol(id string) bool {
	f, err := os.Stat(filepath.Join(dirGen3d(), id+".glb"))
	return err == nil && !f.ModTime().Before(idolDesde)
}

func escala3d(id string) [3]float64 {
	if esGen3d(id) {
		cargaGen3d()
		gen3dMu.Lock()
		g := gen3dCat[id]
		gen3dMu.Unlock()
		t := g.Tip
		if len(t) != 3 {
			t, _ = tipicas3d.de("tipicas.json", id)
		}
		if hechoConIdol(id) {
			return compactoGen(g.M, t)
		}
		return estiraGen(g.M, t)
	}
	if k, ok := escalas3d.de("escalas.json", id); ok && k >= 0.25 && k <= 4 {
		return [3]float64{k, k, k}
	}
	return [3]float64{1, 1, 1}
}

func corrigeMedidas(m []float64, s [3]float64) []float64 {
	if len(m) != 3 {
		return m
	}
	return []float64{m[0] * s[0], m[1] * s[1], m[2] * s[2]}
}

// escalaGLB: mete las raices de la escena bajo un nodo nuevo con esa escala (los indices de nodos no cambian: animaciones y esqueletos siguen);
// el GLB sin cambios si no hace falta o no se puede leer
func escalaGLB(b []byte, s [3]float64) []byte {
	if s == [3]float64{1, 1, 1} || len(b) < 20 || string(b[:4]) != "glTF" {
		return b
	}
	n := int(binary.LittleEndian.Uint32(b[12:16]))
	if 20+n > len(b) || string(b[16:20]) != "JSON" {
		return b
	}
	var g map[string]any
	if json.Unmarshal(b[20:20+n], &g) != nil {
		return b
	}
	nodos, _ := g["nodes"].([]any)
	escenas, _ := g["scenes"].([]any)
	k := 0
	if v, ok := g["scene"].(float64); ok {
		k = int(v)
	}
	if k >= len(escenas) {
		return b
	}
	e, _ := escenas[k].(map[string]any)
	if e == nil {
		return b
	}
	g["nodes"] = append(nodos, map[string]any{"name": "escala", "scale": s[:], "children": e["nodes"]})
	e["nodes"] = []any{len(nodos)}
	j, err := json.Marshal(g)
	if err != nil {
		return b
	}
	for len(j)%4 != 0 {
		j = append(j, ' ')
	}
	out := make([]byte, 20, 20+len(j)+len(b)-20-n)
	copy(out, b[:12])
	binary.LittleEndian.PutUint32(out[12:], uint32(len(j)))
	copy(out[16:], "JSON")
	out = append(append(out, j...), b[20+n:]...)
	binary.LittleEndian.PutUint32(out[8:], uint32(len(out)))
	return out
}
