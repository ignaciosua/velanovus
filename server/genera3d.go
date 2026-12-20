package main

import (
	"encoding/binary"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

var (
	genera3d    = flag.Bool("genera3d", true, "create the 3D models that the catalog does not have (needs the 3D recipe)")
	gen3dEspera = 15 * time.Minute
	gen3dMu     sync.Mutex
	gen3dVa     = map[string]chan struct{}{}
	gen3dCat    = map[string]gen3dModelo{}
	gen3dMod    time.Time
	maxGen3d    = 5
	reNoSlug    = regexp.MustCompile(`[^a-z0-9]+`)
	reParen     = regexp.MustCompile(`\([^)]*\)`)
	pideGen3d   = func(cli string, nombres []string, altos []float64) ([]string, error) {
		var r struct{ Respuesta any }
		q := map[string]any{"id": "g3d_" + nuevoID(), "cliente": cli, "experto": "genera_3d", "params": map[string]any{"descripciones": nombres, "alto": altos}}
		if err := postJSON(*trabajador+"/tarea", q, &r); err != nil {
			return nil, err
		}
		l, _ := r.Respuesta.([]any)
		if len(l) != len(nombres) {
			if m, ok := r.Respuesta.(map[string]any); ok && m["error"] != nil {
				return nil, fmt.Errorf("%v", m["error"])
			}
			return nil, fmt.Errorf("%d modelos de %d", len(l), len(nombres))
		}
		out := make([]string, len(l))
		for i, x := range l {
			a, _ := x.(map[string]any)
			u, _ := a["archivo"].(string)
			rel := strings.TrimPrefix(u, "/v1/archivos/"+cli+"/")
			if p := filepath.Join(dirCliente(cli), filepath.FromSlash(rel)); u != "" && rel != u && strings.HasPrefix(p, dirCliente(cli)+string(filepath.Separator)) {
				out[i] = p
			}
		}
		return out, nil
	}
	altosLLM = func(nombres []string) (string, error) {
		return completaT([]*mensaje{{Role: "user", Content: "Medidas tipicas en metros de cada objeto real, como modelo 3D de un juego a escala real: ancho (de lado a lado visto de frente) x alto (del suelo a lo mas alto) x fondo (de frente hacia atras). Objetos: " + strings.Join(nombres, ", ") +
			"\nResponde una linea por objeto con el formato nombre: ancho x alto x fondo (por ejemplo: red sports car: 1.8 x 1.3 x 4.5)."}}, 40+30*len(nombres), 0.1)
	}
)

type gen3dModelo struct {
	ID   string    `json:"id"`
	T    string    `json:"t"`
	Alto float64   `json:"alto"`
	M    []float64 `json:"m,omitempty"`
	Tip  []float64 `json:"tip,omitempty"`
}

func glbMedidas(b []byte) []float64 {
	if len(b) < 20 || string(b[:4]) != "glTF" {
		return nil
	}
	n := int(binary.LittleEndian.Uint32(b[12:16]))
	if 20+n > len(b) || string(b[16:20]) != "JSON" {
		return nil
	}
	var g struct {
		Meshes []struct {
			Primitives []struct {
				Attributes map[string]int `json:"attributes"`
			} `json:"primitives"`
		} `json:"meshes"`
		Accessors []struct {
			Min []float64 `json:"min"`
			Max []float64 `json:"max"`
		} `json:"accessors"`
	}
	if json.Unmarshal(b[20:20+n], &g) != nil {
		return nil
	}
	lo, hi := []float64{1e18, 1e18, 1e18}, []float64{-1e18, -1e18, -1e18}
	for _, m := range g.Meshes {
		for _, p := range m.Primitives {
			i, ok := p.Attributes["POSITION"]
			if !ok || i >= len(g.Accessors) || len(g.Accessors[i].Min) != 3 || len(g.Accessors[i].Max) != 3 {
				return nil
			}
			for k := 0; k < 3; k++ {
				lo[k], hi[k] = min(lo[k], g.Accessors[i].Min[k]), max(hi[k], g.Accessors[i].Max[k])
			}
		}
	}
	if hi[0] < lo[0] {
		return nil
	}
	return []float64{hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]}
}

func medidasGen3d(id string) []float64 {
	cargaGen3d()
	gen3dMu.Lock()
	defer gen3dMu.Unlock()
	return gen3dCat[id].M
}

func dirGen3d() string { return mios3d("generados") }

func cargaGen3d() {
	gen3dMu.Lock()
	defer gen3dMu.Unlock()
	leeGen3d()
}

// leeGen3d: suma lo que haya en generados.json si cambio (con gen3dMu tomado)
func leeGen3d() {
	f := filepath.Join(dirGen3d(), "generados.json")
	st, err := os.Stat(f)
	if err != nil || st.ModTime().Equal(gen3dMod) {
		return
	}
	b, err := os.ReadFile(f)
	var l []gen3dModelo
	if err == nil && json.Unmarshal(b, &l) == nil {
		gen3dMod = st.ModTime()
		for _, m := range l {
			gen3dCat[m.ID] = m
		}
	}
}

// yaGen3d: el modelo ya esta generado o en camino (no cuenta para maxGen3d)
func yaGen3d(id string) bool {
	cargaGen3d()
	gen3dMu.Lock()
	defer gen3dMu.Unlock()
	_, ok := gen3dCat[id]
	return ok || gen3dVa[id] != nil
}

func idGen3d(nombre string) string {
	s := strings.Trim(reNoSlug.ReplaceAllString(strings.ToLower(nombre), "-"), "-")
	if len(s) > 60 {
		s = strings.TrimRight(s[:60], "-")
	}
	return "gen-" + s
}

func singular(w string) string {
	if len(w) > 3 && strings.HasSuffix(w, "s") && !strings.HasSuffix(w, "ss") {
		return strings.TrimSuffix(w, "s")
	}
	return w
}

// faltaEnCatalogo: lo mas parecido del catalogo no es la misma cosa (el sustantivo final difiere: rocket / Rocket Launcher, castle / Castle Gatehouse)
func faltaEnCatalogo(nombre, titulo string) bool {
	t := reNoSlug.ReplaceAllString(reParen.ReplaceAllString(strings.ToLower(titulo), " "), " ")
	return singular(ultima(strings.ToLower(nombre))) != singular(ultima(t))
}

var reNum3d = regexp.MustCompile(`\d+(?:\.\d+)?`)

func altos(nombres []string, def []float64) ([]float64, [][]float64) {
	out, tips := append([]float64(nil), def...), make([][]float64, len(nombres))
	t, err := altosLLM(nombres)
	if err != nil {
		return out, tips
	}
	por := map[string][]float64{}
	for _, l := range strings.Split(t, "\n") {
		i := strings.LastIndex(l, ":")
		if i < 0 {
			continue
		}
		var v []float64
		for _, x := range reNum3d.FindAllString(l[i+1:], -1) {
			f, _ := strconv.ParseFloat(x, 64)
			v = append(v, f)
		}
		if len(v) == 3 && v[1] >= 0.05 && v[1] <= 120 && v[0] >= 0.02 && v[2] >= 0.02 && v[0] <= 300 && v[2] <= 300 || len(v) == 1 && v[0] >= 0.05 && v[0] <= 120 {
			por[strings.ToLower(strings.Trim(strings.TrimSpace(l[:i]), "-*\"'` "))] = v
		}
	}
	for i, n := range nombres {
		switch v := por[strings.ToLower(n)]; len(v) {
		case 1:
			out[i] = v[0]
		case 3:
			out[i], tips[i] = v[1], v
		}
	}
	return out, tips
}

// gen3dGLB: el GLB generado (espera si se esta generando); nil si no existe ni se esta generando
func gen3dGLB(id string) ([]byte, error) {
	gen3dMu.Lock()
	ch := gen3dVa[id]
	gen3dMu.Unlock()
	if ch != nil {
		select {
		case <-ch:
		case <-time.After(gen3dEspera):
			return nil, errors.New("el modelo 3D sigue generandose")
		}
	}
	return os.ReadFile(filepath.Join(dirGen3d(), id+".glb"))
}

type gen3dPedido struct {
	id, nombre string
	alto       float64
	tip        []float64
}

// lanzaGen3d: genera en segundo plano, en una sola tarea, los modelos de la escena que no existen ni van en camino (cada id una vez)
func lanzaGen3d(cli string, ps []gen3dPedido) {
	cargaGen3d()
	gen3dMu.Lock()
	var va []gen3dPedido
	var chs []chan struct{}
	for _, p := range ps {
		if _, ok := gen3dCat[p.id]; ok || gen3dVa[p.id] != nil {
			continue
		}
		ch := make(chan struct{})
		gen3dVa[p.id] = ch
		va, chs = append(va, p), append(chs, ch)
	}
	gen3dMu.Unlock()
	if len(va) == 0 {
		return
	}
	fondo3d.Add(1)
	go func() {
		defer fondo3d.Done()
		defer func() {
			gen3dMu.Lock()
			for i, p := range va {
				delete(gen3dVa, p.id)
				close(chs[i])
			}
			gen3dMu.Unlock()
		}()
		t := time.Now()
		ns, hs := make([]string, len(va)), make([]float64, len(va))
		for i, p := range va {
			ns[i], hs[i] = p.nombre, p.alto
		}
		rs, err := pideGen3d(cli, ns, hs)
		if err != nil {
			log.Printf("genera3d %d modelos: %v", len(va), err)
			return
		}
		for i, p := range va {
			guardaGen3d(p, rs[i], t)
		}
	}()
}

// guardaGen3d: valida el GLB generado y lo registra en generados.json
func guardaGen3d(p gen3dPedido, ruta string, t time.Time) {
	id := p.id
	b, err := os.ReadFile(ruta)
	if err == nil && (len(b) < 12 || string(b[:4]) != "glTF") {
		err = errors.New("no es un GLB")
	}
	if ruta == "" || err != nil {
		log.Printf("genera3d %s: %v", id, err)
		return
	}
	os.MkdirAll(dirGen3d(), 0o755)
	f := filepath.Join(dirGen3d(), id+".glb")
	if os.WriteFile(f+".tmp", b, 0o644) != nil || os.Rename(f+".tmp", f) != nil {
		return
	}
	gen3dMu.Lock()
	leeGen3d()
	gen3dCat[id] = gen3dModelo{id, p.nombre, p.alto, glbMedidas(b), p.tip}
	l := make([]gen3dModelo, 0, len(gen3dCat))
	for _, m := range gen3dCat {
		l = append(l, m)
	}
	sort.Slice(l, func(i, j int) bool { return l[i].ID < l[j].ID })
	j, _ := json.MarshalIndent(l, "", " ")
	if f, err := os.CreateTemp(dirGen3d(), "generados-*.tmp"); err == nil {
		f.Write(j)
		f.Close()
		os.Rename(f.Name(), filepath.Join(dirGen3d(), "generados.json"))
	}
	gen3dMu.Unlock()
	log.Printf("genera3d %s: listo en %.1f s (%d KB)", id, time.Since(t).Seconds(), len(b)/1024)
}

// esGen3d: el id es de un modelo generado (ya hecho o en camino)
func esGen3d(id string) bool {
	if !strings.HasPrefix(id, "gen-") || !reID3d.MatchString(id) {
		return false
	}
	return yaGen3d(id)
}

func credito3dGen(id string) string {
	gen3dMu.Lock()
	t := gen3dCat[id].T
	gen3dMu.Unlock()
	if t == "" {
		t = strings.ReplaceAll(strings.TrimPrefix(id, "gen-"), "-", " ")
	}
	return t + ": modelo generado por Velanovus"
}

// hay3d: el motor 3D está instalado (scripts/setup-3d y scripts/models get idol dinov3)
func hay3d() bool {
	for _, f := range []string{filepath.Join(filepath.Dir(catalogo("")), "tresd", "bin", "python"), catalogo("idol/pesos/denoiser.safetensors"), catalogo("dinov3/model.safetensors")} {
		if _, err := os.Stat(f); err != nil {
			return false
		}
	}
	return true
}

// generaEscena3d: las escenas pueden pedir modelos que el catálogo no tiene (también hace falta el motor de imágenes: se dibujan por su nombre)
func generaEscena3d() bool { return *genera3d && hay3d() }

var vacias = map[string]bool{"a": true, "an": true, "the": true, "of": true, "with": true, "and": true, "in": true, "on": true, "low": true, "poly": true, "py": true, "lowpoly": true, "3d": true, "model": true}

func sinPalabras(nombre, titulo string) []string {
	t := map[string]bool{}
	for _, w := range strings.Fields(reNoSlug.ReplaceAllString(reParen.ReplaceAllString(strings.ToLower(titulo), " "), " ")) {
		t[singular(w)] = true
	}
	var out []string
	for _, w := range strings.Fields(reNoSlug.ReplaceAllString(strings.ToLower(nombre), " ")) {
		if !vacias[w] && len(w) > 1 && !t[singular(w)] {
			out = append(out, w)
		}
	}
	return out
}
