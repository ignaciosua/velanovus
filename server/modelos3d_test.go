package main

import (
	"encoding/base64"
	"encoding/binary"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
)

func vec(i int) []float32 { v := make([]float32, dimVec); v[i] = 1; return v }

func catPrueba(t *testing.T) string {
	t.Helper()
	d := t.TempDir()
	cat := []modelo3d{{ID: "fox-base", T: "Fox", C: "animal", M: []float64{0.4, 1, 1.5}, Tri: 2000, Rig: true},
		{ID: "pine-tree-1", T: "Pine Tree", C: "prop", M: []float64{2, 8, 2}, Tri: 300},
		{ID: "knight-v3", T: "Knight", C: "character", M: []float64{0.6, 1.8, 0.4}, Tri: 5000, Rig: true}}
	b, _ := json.Marshal(cat)
	os.WriteFile(filepath.Join(d, "catalogo.json"), b, 0o644)
	f, _ := os.Create(filepath.Join(d, "vectores.f32"))
	for i := range cat {
		binary.Write(f, binary.LittleEndian, vec(i))
	}
	f.Close()
	viejo, viejoB, viejoP, viejoV, viejoG, viejoA := *dirModelos3d, bajaGLB, planea3LLM, pideVectores, pideGen3d, altosLLM
	bajaGLB = func(id string) ([]byte, error) { return []byte("glTF\x02\x00\x00\x00" + id), nil }
	pideGen3d = func(string, []string, []float64) ([]string, error) {
		t.Error("una prueba pidio generar al trabajador real")
		return nil, errors.New("prueba")
	}
	altosLLM = func([]string) (string, error) { return "", errors.New("prueba") }
	*dirModelos3d, cat3dUna, cat3dErr = d, sync.Once{}, nil
	// Cada carpeta tiene sus propias escalas. El catálogo en memoria sobrevive al cambio de ruta.
	limpiaMedidas := func() {
		escalas3d = medidas3d[float64]{}
		tipicas3d = medidas3d[[]float64]{}
	}
	limpiaMedidas()
	t.Cleanup(func() {
		fondo3d.Wait()
		limpiaMedidas()
		*dirModelos3d, bajaGLB, planea3LLM, pideVectores, cat3dUna, cat3dErr = viejo, viejoB, viejoP, viejoV, sync.Once{}, nil
		pideGen3d, altosLLM = viejoG, viejoA
	})
	return d
}

// La precarga de modelos y su generación deben terminar antes de restaurar el catálogo.
func planeaYEspera3d(t *testing.T, mensaje string) (nota string, ids []string) {
	t.Helper()
	nota, ids = planeaModelos(mensaje, "c", true)
	fondo3d.Wait()
	return
}

func TestModelos3d(t *testing.T) {
	d := catPrueba(t)
	var descargas atomic.Int32
	bajaGLB = func(id string) ([]byte, error) {
		descargas.Add(1)
		if id == "pine-tree-1" {
			return nil, errors.New("429")
		}
		return []byte("glTF\x02\x00\x00\x00" + id), nil
	}
	planea3LLM = func(string) (string, error) { return "Fox, \"knight\", fox\n```basura", nil }
	pideVectores = func(ns []string, _ string) ([][]float32, error) {
		out := [][]float32{}
		for _, n := range ns {
			out = append(out, vec(map[string]int{"fox": 0, "knight": 2}[n]))
		}
		return out, nil
	}
	nota, ids := planeaYEspera3d(t, "haz un juego 3d de un caballero y un zorro")
	if n := descargas.Load(); n != 2 {
		t.Fatalf("se esperaban dos precargas distintas, hubo %d", n)
	}
	if strings.Join(ids, ",") != "fox-base,knight-v3" || !strings.Contains(nota, `modelo("knight-v3"): Knight, 0.6 x 1.8 x 0.4 m; personaje animado`) || strings.Contains(nota, "Fox, 0.4 x 1.0 x 1.5 m; personaje") {
		t.Fatal(ids, nota) // sin repetidos; solo los personajes con esqueleto dicen anima()
	}
	if !strings.Contains(nota, `Lo principal es modelo("fox-base"): al crearlo ponle .userData.principal = true`) || !strings.Contains(nota, "Lo principal (fox) mide solo 1.5 m: la camara empieza a unos 6 m") || strings.Contains(nota, "Lo principal (knight") {
		t.Fatal("lo principal chico pide la camara cerca:", nota)
	}
	srv := httptest.NewServer(http.HandlerFunc(modelosHTTP))
	defer srv.Close()
	pide := func(ids ...string) map[string]map[string]string {
		b, _ := json.Marshal(map[string]any{"ids": ids})
		r, err := http.Post(srv.URL, "application/json", strings.NewReader(string(b)))
		if err != nil {
			t.Fatal(err)
		}
		defer r.Body.Close()
		if r.StatusCode != 200 {
			t.Fatal(r.StatusCode)
		}
		var o map[string]map[string]string
		json.NewDecoder(r.Body).Decode(&o)
		return o
	}
	o := pide("fox-base", "pine-tree-1", "../../etc/passwd", "no-existe")
	if g, _ := base64.StdEncoding.DecodeString(o["fox-base"]["glb"]); !strings.HasPrefix(string(g), "glTF") || !strings.Contains(o["fox-base"]["credito"], "CC BY 4.0") {
		t.Fatal(o)
	}
	if o["pine-tree-1"]["glb"] != "" || o["pine-tree-1"]["credito"] == "" || o["../../etc/passwd"] != nil || o["no-existe"] != nil {
		t.Fatal("fallo de descarga: sin glb pero con credito; fuera del catalogo: nada", o)
	}
	antes := descargas.Load()
	pide("fox-base")
	if descargas.Load() != antes {
		t.Fatal("la segunda vez sale de la copia local")
	}
	if _, err := os.Stat(filepath.Join(d, "glb", "fox-base.glb")); err != nil {
		t.Fatal(err)
	}
	if p := preludio3dServidor(`const z = modelo("fox-base"); new THREE.Scene()`); !strings.Contains(p, "MODELOS[\"fox-base\"]=\"") || !strings.Contains(p, "Fox by Polyfork") {
		t.Fatal("pagina compartida")
	}
	if p := preludio3dServidor(`const ids = ["fox-base", "sans-serif"]; ids.forEach(i => scene.add(modelo(i))); THREE`); !strings.Contains(p, "MODELOS[\"fox-base\"]=\"") || strings.Contains(p, "sans-serif\":") {
		t.Fatal("ids en listas: solo los del catalogo")
	}
	if p := paginaSim(`<html><head></head><body><script>function modelo(id) { return 1 } const s = new THREE.Scene()</script></body></html>`, "html"); !strings.Contains(p, "function modeloDeGemma(") {
		t.Fatal("la modelo() propia del juego se renombra")
	}
	for m, si := range map[string]bool{"agregale un arbol": true, "pon mas vacas": true, "add a red car": true, "cambia el caballero por un mago": true, "haz que salte mas alto": false, "que la camara este mas cerca": false} {
		if reAgrega3.MatchString(m) != si {
			t.Fatal("reAgrega3", m)
		}
	}
	if !reTres.MatchString("haz una simulacion 3D de un bosque") || !reTres.MatchString("juego en 3 d") || reTres.MatchString("haz 3 dibujos") {
		t.Fatal("reTres")
	}
}

func TestLugar3dNoEsModelo(t *testing.T) {
	for _, n := range []string{"house interior", "living room", "cave", "dungeon", "throne room", "stone cellar"} {
		if !reLugar3d.MatchString(n) {
			t.Errorf("%q deberia quedar fuera", n)
		}
	}
	for _, n := range []string{"cave mushroom", "cave stalactite", "room divider screen", "dungeon door", "town hall", "sofa", "treasure chest"} {
		if reLugar3d.MatchString(n) {
			t.Errorf("%q es un objeto y deberia quedar", n)
		}
	}
	for _, n := range []string{"oil painting", "portrait", "landscape painting"} {
		if !reCuadro3d.MatchString(n) {
			t.Errorf("%q deberia usar el cuadro del catalogo", n)
		}
	}
	if reCuadro3d.MatchString("painting easel") {
		t.Error("un caballete no es un cuadro")
	}
	if !strings.Contains(nota3D, "cuarto({") {
		t.Error("la nota 3D debe decirle a Bonsai que use cuarto() en interiores")
	}
}

func TestModelosNombreInventado(t *testing.T) {
	catPrueba(t)
	pideVectores = func(ns []string, _ string) ([][]float32, error) {
		out := [][]float32{}
		for _, n := range ns {
			out = append(out, vec(map[string]int{"red fox": 0, "caballero": 2}[n]))
		}
		return out, nil
	}
	rec := httptest.NewRecorder()
	modelosHTTP(rec, httptest.NewRequest("POST", "/v1/modelos", strings.NewReader(`{"ids":["fox-base"],"nombres":["red_fox","caballero","fox-base"]}`)))
	var out map[string]map[string]string
	if json.Unmarshal(rec.Body.Bytes(), &out) != nil || out["red_fox"]["como"] != "fox-base" || out["caballero"]["como"] != "knight-v3" || out["red_fox"]["glb"] == "" || out["fox-base"]["como"] != "" {
		t.Fatalf("%d %s", rec.Code, rec.Body.String())
	}
}
