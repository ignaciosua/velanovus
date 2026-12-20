package main

import (
	"encoding/binary"
	"encoding/json"
	"errors"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"
)

func TestFaltaEnCatalogoEIds(t *testing.T) {
	for _, c := range []struct {
		n, t  string
		falta bool
	}{{"fox", "Fox", false}, {"pine trees", "Pine Tree", false}, {"rocket", "Rocket Launcher", true}, {"castle", "Castle Gatehouse", true},
		{"cartoon dragon", "Purple flame dragon", false}, {"glass", "Glass", false}, {"bus", "Bus", false}, {"hot air balloon", "Hot Air Balloon (red)", false}} {
		if faltaEnCatalogo(c.n, c.t) != c.falta {
			t.Error(c)
		}
	}
	if idGen3d("Red Sports-Car!") != "gen-red-sports-car" || !reID3d.MatchString(idGen3d(strings.Repeat("a b ", 40))) {
		t.Fatal(idGen3d("Red Sports-Car!"))
	}
}

func TestAltos(t *testing.T) {
	viejo := altosLLM
	t.Cleanup(func() { altosLLM = viejo })
	altosLLM = func([]string) (string, error) {
		return "- car: 1.4 m\nx: basura\ny: 9999\nzz: 5\n**lamp**: 0.3\nred bus: 2.5 x 3.2 x 12 m\nboat: 2 x 900 x 8", nil
	}
	a, tp := altos([]string{"car", "x", "y", "lamp", "red bus", "boat"}, []float64{1, 2, 3, 4, 5, 6})
	if a[0] != 1.4 || a[1] != 2 || a[2] != 3 || a[3] != 0.3 || a[4] != 3.2 || a[5] != 6 || tp[0] != nil || len(tp[4]) != 3 || tp[4][2] != 12 || tp[5] != nil {
		t.Fatal(a, tp)
	}
	altosLLM = func([]string) (string, error) { return "", errors.New("sin Bonsai") }
	if a, _ := altos([]string{"car"}, []float64{1.2}); a[0] != 1.2 {
		t.Fatal(a)
	}
}

func TestHay3d(t *testing.T) {
	d := t.TempDir()
	t.Setenv("VELANOVUS_MODELS", filepath.Join(d, "models"))
	for _, f := range []string{"tresd/bin/python", "models/idol/pesos/denoiser.safetensors", "models/dinov3/model.safetensors"} {
		if hay3d() {
			t.Fatal("falta", f)
		}
		os.MkdirAll(filepath.Dir(filepath.Join(d, f)), 0o755)
		os.WriteFile(filepath.Join(d, f), nil, 0o755)
	}
	viejo := *genera3d
	t.Cleanup(func() { *genera3d = viejo })
	if *genera3d = true; !generaEscena3d() {
		t.Fatal("instalado")
	}
	if *genera3d = false; generaEscena3d() {
		t.Fatal("apagado")
	}
}

func TestGenera3dDeFaltantes(t *testing.T) {
	pruebaGenera3dDeFaltantes(t)
}

func pruebaGenera3dDeFaltantes(t *testing.T) {
	d := catPrueba(t)
	viejoP, viejoA, viejoE := pideGen3d, altosLLM, gen3dEspera
	gen3dMod, gen3dCat, gen3dVa = time.Time{}, map[string]gen3dModelo{}, map[string]chan struct{}{}
	t.Cleanup(func() {
		pideGen3d, altosLLM, gen3dEspera, gen3dMod, gen3dCat, gen3dVa = viejoP, viejoA, viejoE, time.Time{}, map[string]gen3dModelo{}, map[string]chan struct{}{}
	})
	planea3LLM = func(string) (string, error) { return "fox, rocket", nil }
	pideVectores = func(ns []string, _ string) ([][]float32, error) { return [][]float32{vec(0), vec(1)}, nil } // rocket cae en Pine Tree: falta
	altosLLM = func([]string) (string, error) { return "rocket: 6", nil }
	libera, pedidos := make(chan struct{}), 0
	termina := sync.OnceFunc(func() { close(libera) })
	defer func() {
		termina()
		time.Sleep(50 * time.Millisecond)
	}()
	pideGen3d = func(cli string, ns []string, hs []float64) ([]string, error) {
		pedidos++
		<-libera
		if cli != "c" || len(ns) != 1 || ns[0] != "rocket" || hs[0] != 6 {
			return nil, errors.New("parametros")
		}
		p := filepath.Join(t.TempDir(), "r.glb")
		os.WriteFile(p, []byte("glTF\x02\x00\x00\x00rocket"), 0o644)
		return []string{p}, nil
	}
	nota, ids := planeaModelos("juego 3d de un zorro y un cohete", "c", true)
	if strings.Join(ids, ",") != "fox-base,gen-rocket" || !strings.Contains(nota, `modelo("gen-rocket"): rocket, 6.0 m de alto`) {
		t.Fatal(ids, nota)
	}
	planeaModelos("otro juego 3d con cohete", "c", true) // ya va en camino: no se pide otra vez
	if sin, _ := planeaModelos("juego 3d de un zorro y un cohete", "c", false); strings.Contains(sin, "gen-") {
		t.Fatal("sin permiso no se genera:", sin)
	}
	w := httptest.NewRecorder() // /v1/modelos espera a que termine
	listo := make(chan struct{})
	go func() {
		defer close(listo)
		modelosHTTP(w, httptest.NewRequest("POST", "/v1/modelos", strings.NewReader(`{"ids":["gen-rocket","gen-otro","fox-base"]}`)))
	}()
	time.Sleep(50 * time.Millisecond)
	select {
	case <-listo:
		t.Fatal("la API respondió antes de recibir el modelo")
	default:
	}
	termina()
	<-listo
	var r map[string]map[string]string
	json.Unmarshal(w.Body.Bytes(), &r)
	if r["gen-rocket"]["glb"] == "" || !strings.Contains(r["gen-rocket"]["credito"], "generado por Velanovus") || r["gen-otro"] != nil || pedidos != 1 {
		t.Fatal(w.Body.String(), pedidos)
	}
	if b, _ := os.ReadFile(filepath.Join(d, "generados", "generados.json")); !strings.Contains(string(b), `"gen-rocket"`) {
		t.Fatal("sin indice:", string(b))
	}
	gen3dMod, gen3dCat = time.Time{}, map[string]gen3dModelo{} // tras reiniciar la API sigue sirviendo el guardado
	if !esGen3d("gen-rocket") || esGen3d("gen-../x") {
		t.Fatal("indice")
	}
	if b, err := glb3d("gen-rocket"); err != nil || !strings.HasSuffix(string(b), "rocket") {
		t.Fatal(err)
	}
	// si falla, se libera la espera y no queda registrado
	pideGen3d = func(string, []string, []float64) ([]string, error) { return nil, errors.New("OOM") }
	lanzaGen3d("c", []gen3dPedido{{"gen-mal", "mal", 1, nil}})
	gen3dEspera = 2 * time.Second
	if _, err := gen3dGLB("gen-mal"); err == nil || esGen3d("gen-mal") {
		t.Fatal("un fallo no deja modelo")
	}
}

func TestSinPalabras(t *testing.T) {
	for _, c := range []struct {
		n, t string
		k    int
	}{{"wooden house", "Hare Paenga Boat House", 1}, {"red sports car", "GT3 Gymkhana Car", 2}, {"pine trees", "Pine Tree", 0}, {"low poly fox", "Fox (red)", 0}, {"low py rock", "Medium Rock", 0}} {
		if l := sinPalabras(c.n, c.t); len(l) != c.k {
			t.Errorf("%q vs %q: %v", c.n, c.t, l)
		}
	}
}

func TestGenera3dTopeYPregenerados(t *testing.T) {
	d := catPrueba(t)
	viejoE := gen3dEspera
	gen3dMod, gen3dCat, gen3dVa = time.Time{}, map[string]gen3dModelo{}, map[string]chan struct{}{}
	t.Cleanup(func() {
		gen3dEspera, gen3dMod, gen3dCat, gen3dVa = viejoE, time.Time{}, map[string]gen3dModelo{}, map[string]chan struct{}{}
	})
	os.MkdirAll(filepath.Join(d, "generados"), 0o755)
	j, _ := json.Marshal([]gen3dModelo{{"gen-japanese-pagoda", "japanese pagoda", 20, []float64{11, 20, 11}, nil}})
	os.WriteFile(filepath.Join(d, "generados", "generados.json"), j, 0o644)
	planea3LLM = func(string) (string, error) {
		return "japanese pagoda, red fox, mossy pine tree, armored knight, stone fox, giant fox", nil
	}
	pideVectores = func(ns []string, _ string) ([][]float32, error) {
		return [][]float32{vec(1), vec(0), vec(1), vec(2), vec(0), vec(0)}, nil
	}
	altosLLM = func([]string) (string, error) { return "japanese pagoda: 20", nil }
	var mu sync.Mutex
	pedidos := []string{}
	pideGen3d = func(cli string, ns []string, _ []float64) ([]string, error) {
		mu.Lock()
		pedidos = append(pedidos, strings.Join(ns, "|"))
		mu.Unlock()
		return nil, errors.New("prueba")
	}
	viejoTope := maxGen3d
	maxGen3d = 3
	defer func() { maxGen3d = viejoTope }()
	nota, ids := planeaYEspera3d(t, "haz una pagoda 3d")
	if !strings.Contains(nota, "japanese pagoda, 11.0 x 20.0 x 11.0 m") {
		t.Fatal(nota) // el ya hecho dice cuanto ocupa (si no, Bonsai mete la linterna dentro de la pagoda)
	}
	gen := 0
	for _, id := range ids {
		if strings.HasPrefix(id, "gen-") {
			gen++
		}
	}
	if ids[0] != "gen-japanese-pagoda" || gen != 1+maxGen3d || !strings.Contains(strings.Join(ids, ","), "fox-base") {
		t.Fatal(ids) // la pagoda ya hecha no cuenta; 3 nuevos (red fox, mossy pine tree, armored knight); los demas zorros del catalogo
	}
	if len(pedidos) != 1 || len(strings.Split(pedidos[0], "|")) != maxGen3d {
		t.Fatal(pedidos) // los nuevos de la escena van en UNA tarea al trabajador
	}
}

func TestGlbMedidas(t *testing.T) {
	j := []byte(`{"meshes":[{"primitives":[{"attributes":{"POSITION":0}}]},{"primitives":[{"attributes":{"POSITION":1}}]}],"accessors":[{"min":[-1,0,-2],"max":[1,3,2]},{"min":[-4,0,0],"max":[0,1,1]}]}`)
	for len(j)%4 != 0 {
		j = append(j, ' ')
	}
	b := append([]byte("glTF\x02\x00\x00\x00\x00\x00\x00\x00"), 0, 0, 0, 0)
	binary.LittleEndian.PutUint32(b[12:], uint32(len(j)))
	b = append(append(b, "JSON"...), j...)
	if m := glbMedidas(b); len(m) != 3 || m[0] != 5 || m[1] != 3 || m[2] != 4 {
		t.Fatal(m) // la union de todas las mallas
	}
	if glbMedidas([]byte("no es glb")) != nil {
		t.Fatal("basura")
	}
}

func TestSinCupoNoPoneModelosAjenos(t *testing.T) {
	catPrueba(t)
	viejoM, viejoP := maxGen3d, pideGen3d
	gen3dMod, gen3dCat, gen3dVa = time.Time{}, map[string]gen3dModelo{}, map[string]chan struct{}{}
	t.Cleanup(func() {
		maxGen3d, pideGen3d, gen3dMod, gen3dCat, gen3dVa = viejoM, viejoP, time.Time{}, map[string]gen3dModelo{}, map[string]chan struct{}{}
	})
	maxGen3d, pideGen3d = 0, func(string, []string, []float64) ([]string, error) { return nil, errors.New("no") }
	planea3LLM = func(string) (string, error) { return "fox, rocket", nil }
	pideVectores = func(ns []string, _ string) ([][]float32, error) { return [][]float32{vec(0), vec(1)}, nil } // rocket cae en Pine Tree
	if nota, ids := planeaYEspera3d(t, "juego 3d de un zorro y un cohete"); strings.Join(ids, ",") != "fox-base" || strings.Contains(nota, "Pine") {
		t.Fatal(ids, nota)
	}
}

// la tanda conserva el orden: cada id recibe su GLB; el que no salio ("" o no es GLB) no queda registrado y su espera se libera
func TestGenera3dTanda(t *testing.T) {
	viejoP, viejoD := pideGen3d, *dirModelos3d
	*dirModelos3d = t.TempDir()
	defer func() { *dirModelos3d = viejoD }()
	gen3dMod, gen3dCat, gen3dVa = time.Time{}, map[string]gen3dModelo{}, map[string]chan struct{}{}
	t.Cleanup(func() {
		pideGen3d, gen3dMod, gen3dCat, gen3dVa = viejoP, time.Time{}, map[string]gen3dModelo{}, map[string]chan struct{}{}
	})
	d, n := t.TempDir(), 0
	pideGen3d = func(_ string, ns []string, _ []float64) ([]string, error) {
		n++
		a, c := filepath.Join(d, "a.glb"), filepath.Join(d, "c.glb")
		os.WriteFile(a, []byte("glTF\x02\x00\x00\x00modelo-"+ns[0]), 0o644)
		os.WriteFile(c, []byte("basura"), 0o644)
		return []string{a, "", c}, nil
	}
	lanzaGen3d("c", []gen3dPedido{{"gen-a", "a", 1, nil}, {"gen-b", "b", 1, nil}, {"gen-c", "c", 1, nil}, {"gen-a", "a", 1, nil}})
	if b, err := gen3dGLB("gen-a"); err != nil || !strings.HasSuffix(string(b), "a") || n != 1 {
		t.Fatal(err, n)
	}
	if esGen3d("gen-b") || esGen3d("gen-c") {
		t.Fatal("un fallo de la tanda quedo registrado")
	}
}
