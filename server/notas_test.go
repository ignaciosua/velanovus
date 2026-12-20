package main

import (
	"context"
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestNotaManualSinVencimientoConservaContenido(t *testing.T) {
	dir, reg := *dirAPI, *dirReg
	*dirAPI, *dirReg = t.TempDir(), t.TempDir()
	defer func() { *dirAPI, *dirReg = dir, reg }()
	ana, leo := "prueba_notas_ana", "prueba_notas_leo"
	h := rutas()
	pide := func(cli, metodo, ruta, jsonBody string) *httptest.ResponseRecorder {
		r := httptest.NewRequest(metodo, ruta, strings.NewReader(jsonBody))
		r.Header.Set("X-Cliente", cli)
		r.Header.Set("Content-Type", "application/json")
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w
	}
	// Formato previo. Ni el paso de los años ni dos limpiezas seguidas deben cambiarlo.
	antigua := notaU{ID: 1, Titulo: "leo@example.invalid", Texto: "Privado de Leo", Creada: "2016-01-01 00:00", Cambio: "2016-01-03 00:00"}
	if err := guardaNotas(leo, []notaU{antigua}); err != nil {
		t.Fatal(err)
	}
	datos, _ := os.ReadFile(archivoNotas(leo))
	titulo, texto := "  ana@example.invalid ", "  Enviar a ana@example.invalid\n\n  5551234567  "
	for _, op := range []struct{ metodo, ruta string }{{"POST", "/v1/notas"}, {"PUT", "/v1/notas/1"}} {
		texto += "\n"
		b, _ := json.Marshal(map[string]string{"titulo": titulo, "texto": texto})
		w := pide(ana, op.metodo, op.ruta, string(b))
		var n notaU
		if w.Code != 200 || json.Unmarshal(w.Body.Bytes(), &n) != nil || n.Titulo != titulo || n.Texto != texto {
			t.Errorf("se modificó el texto en %s", op.metodo)
		}
	}
	if w := pide(ana, "PUT", "/v1/notas/1", `{"fija":true}`); w.Code != 200 {
		t.Fatalf("fijar %d", w.Code)
	}
	for i := 0; i < 2; i++ {
		limpiaUnaVez(VidaTarea, VidaConv)
	}
	if !strings.Contains(notaNotas(leo, "Leo"), antigua.Titulo) || strings.Contains(notaNotas(ana, "Leo"), antigua.Texto) {
		t.Fatal("contexto de notas vencido o mezclado entre sesiones")
	}
	var exp struct {
		Aviso string
		Notas []notaU
	}
	w := pide(ana, "GET", "/v1/mis-datos", "")
	if w.Code != 200 || json.Unmarshal(w.Body.Bytes(), &exp) != nil || len(exp.Notas) != 1 ||
		exp.Notas[0].Texto != texto || exp.Notas[0].Titulo != titulo || !exp.Notas[0].Fija || !strings.Contains(exp.Aviso, "sin vencimiento") {
		t.Error("la exportación debe conservar la nota y aclarar el plazo")
	}
	if w := pide(ana, "DELETE", "/v1/mis-datos", ""); w.Code != http.StatusOK || len(leeNotas(ana)) != 0 {
		t.Error("no se borraron todas las notas de la primera sesión")
	}
	actual, err := os.ReadFile(archivoNotas(leo))
	if err != nil || string(actual) != string(datos) {
		t.Error("la nota previa de otra sesión cambió")
	}
}

func TestNotasNoRecortaUnaEdicionDemasiadoLarga(t *testing.T) {
	dir := *dirAPI
	*dirAPI = t.TempDir()
	defer func() { *dirAPI = dir }()
	pideNotasHTTP(t, "POST", "/v1/notas", "", `{"texto":"primera"}`)
	for _, cuerpo := range []string{`{"texto":"` + strings.Repeat("ñ", NotaTextoMax+1) + `"}`, `{"titulo":"` + strings.Repeat("á", 90) + `"}`} {
		x := pideNotasHTTP(t, "PUT", "/v1/notas/1", "1", cuerpo)
		if x["codigo"] != float64(400) || leeNotas("ana")[0].Texto != "primera" || leeNotas("ana")[0].Titulo != "primera" {
			t.Fatal("se aceptó una edición recortada")
		}
	}
}

func TestNotasNoSobrescribeArchivoDañado(t *testing.T) {
	anterior := *dirAPI
	defer func() { *dirAPI = anterior }()
	*dirAPI = t.TempDir()
	if err := os.MkdirAll(dirCliente("ana"), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(archivoNotas("ana"), []byte("[{"), 0o600); err != nil {
		t.Fatal(err)
	}
	for _, metodo := range []string{"GET", "POST", "PUT", "DELETE"} {
		if x := pideNotasHTTP(t, metodo, "/v1/notas", "1", `{"texto":"nueva"}`); x["codigo"] != float64(500) {
			t.Errorf("%s devolvió %v", metodo, x)
		}
	}
	if original, err := os.ReadFile(archivoNotas("ana")); err != nil || string(original) != "[{" {
		t.Errorf("se perdió el original, %v", err)
	}
}

func TestNotasLimpiaTemporalSiFallaRename(t *testing.T) {
	anterior := *dirAPI
	defer func() { *dirAPI = anterior }()
	*dirAPI = t.TempDir()
	if err := os.MkdirAll(archivoNotas("ana"), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := guardaNotas("ana", []notaU{{ID: 1, Texto: "ejemplo"}}); err == nil {
		t.Fatal("esperaba un error de renombrado")
	}
	fs, err := os.ReadDir(filepath.Dir(archivoNotas("ana")))
	if err != nil || len(fs) != 1 || fs[0].Name() != "notas.json" || !fs[0].IsDir() {
		t.Fatal("se dejó un temporal o cambió la carpeta original")
	}
}

func TestNotasErrorAlPublicarNoConfirmaCambios(t *testing.T) {
	anterior := *dirAPI
	defer func() { *dirAPI = anterior }()
	*dirAPI = t.TempDir()
	if err := guardaNotas("ana", []notaU{{ID: 1, Texto: "original"}}); err != nil {
		t.Fatal(err)
	}
	for _, metodo := range []string{"POST", "PUT", "DELETE"} {
		r := httptest.NewRequest(metodo, "/v1/notas", strings.NewReader(`{"texto":"nuevo"}`))
		r.SetPathValue("id", "1")
		r = r.WithContext(context.WithValue(r.Context(), claveCtx{}, "ana"))
		w := httptest.NewRecorder()
		gestionaNotas(w, r, func(cli string, ns []notaU) error {
			// El destino se vuelve una carpeta una vez leída la versión anterior.
			f := archivoNotas(cli)
			if err := os.Rename(f, f+".original"); err != nil {
				t.Fatal(err)
			}
			if err := os.Mkdir(f, 0o700); err != nil {
				t.Fatal(err)
			}
			err := guardaNotas(cli, ns)
			if os.Remove(f) != nil || os.Rename(f+".original", f) != nil {
				t.Fatal("no se pudo restituir la nota de la prueba")
			}
			return err
		})
		if w.Code != 500 || !strings.Contains(w.Body.String(), "No se pudieron guardar") || strings.Contains(w.Body.String(), *dirAPI) {
			t.Fatalf("%s devolvió %d %s", metodo, w.Code, w.Body)
		}
		if ns := leeNotas("ana"); len(ns) != 1 || ns[0].Texto != "original" {
			t.Fatalf("%s alteró el contenido previo", metodo)
		}
	}
}

func pideNotasHTTP(t *testing.T, metodo, ruta, id, cuerpo string) map[string]any {
	r := httptest.NewRequest(metodo, ruta, strings.NewReader(cuerpo))
	r = r.WithContext(context.WithValue(r.Context(), claveCtx{}, "ana"))
	if id != "" {
		r.SetPathValue("id", id)
	}
	w := httptest.NewRecorder()
	notasHTTP(w, r)
	var x map[string]any
	json.Unmarshal(w.Body.Bytes(), &x)
	if w.Code != 200 {
		x["codigo"] = float64(w.Code)
	}
	return x
}

// crear, editar, fijar, buscar y borrar; el titulo sale de la primera linea sin markdown; una nota vacia no se guarda
func TestNotasHTTP(t *testing.T) {
	*dirAPI = t.TempDir()
	viejo := pideVectores
	pideVectores = func([]string, string) ([][]float32, error) { return nil, errors.New("sin trabajador") }
	defer func() { pideVectores = viejo }()
	if v := pideNotasHTTP(t, "GET", "/v1/notas", "", "")["notas"]; v == nil { // sin notas: [] (con null la UI volvia a pedir sin fin)
		t.Fatal("notas null")
	}
	a := pideNotasHTTP(t, "POST", "/v1/notas", "", `{"texto":"## **Receta de mole**\n\nChiles mulato y pasilla, 2 tablillas de chocolate."}`)
	if a["titulo"] != "Receta de mole" || a["id"] != float64(1) {
		t.Fatalf("%v", a)
	}
	pideNotasHTTP(t, "POST", "/v1/notas", "", `{"titulo":"Wifi","texto":"clave del wifi de la oficina: girasol22"}`)
	if x := pideNotasHTTP(t, "POST", "/v1/notas", "", `{"texto":"   "}`); x["codigo"] != float64(400) {
		t.Fatalf("vacia: %v", x)
	}
	pideNotasHTTP(t, "PUT", "/v1/notas/1", "1", `{"fija":true}`)
	l := pideNotasHTTP(t, "GET", "/v1/notas", "", "")["notas"].([]any)
	if len(l) != 2 || l[0].(map[string]any)["titulo"] != "Receta de mole" { // fija primero aunque la otra es mas reciente
		t.Fatalf("%v", l)
	}
	if b := pideNotasHTTP(t, "GET", "/v1/notas?q=girasol", "", "")["notas"].([]any); len(b) != 1 {
		t.Fatalf("busqueda: %v", b)
	}
	pideNotasHTTP(t, "DELETE", "/v1/notas/2", "2", "")
	if l := leeNotas("ana"); len(l) != 1 || l[0].ID != 1 {
		t.Fatalf("%v", l)
	}
	if x := pideNotasHTTP(t, "DELETE", "/v1/notas/9", "9", ""); x["codigo"] != float64(404) {
		t.Fatalf("%v", x)
	}
	// pocas notas: van completas al chat, con su titulo
	if n := notaNotas("ana", "¿que chiles lleva?"); !strings.Contains(n, "Nota «Receta de mole»") || !strings.Contains(n, "pasilla") {
		t.Fatal(n)
	}
	if n := notaNotas("beto", "hola"); !strings.Contains(n, "todavía no tiene notas") {
		t.Fatal(n)
	}
}

// muchas notas: solo los pedazos que se parecen (aqui por palabras, sin trabajador) y la lista de titulos; ningun pedazo pasa de NotaTrozo
func TestNotasMuchas(t *testing.T) {
	*dirAPI = t.TempDir()
	viejo := pideVectores
	pideVectores = func([]string, string) ([][]float32, error) { return nil, errors.New("sin trabajador") }
	defer func() { pideVectores = viejo }()
	var ns []notaU
	for i := 0; i < 20; i++ {
		ns = append(ns, notaU{ID: i + 1, Titulo: "Relleno " + string(rune('A'+i)), Texto: strings.Repeat("texto de relleno sin nada. ", 30), Cambio: "2026-12-02 10:00"})
	}
	ns = append(ns, notaU{ID: 99, Titulo: "Vacuna del perro", Texto: "La vacuna antirrabica de Firulais toca el 15 de marzo.", Cambio: "2026-12-01 10:00"})
	guardaNotas("ana", ns)
	n := notaNotas("ana", "¿cuando toca la vacuna de Firulais?")
	if !strings.Contains(n, "De la nota «Vacuna del perro»") || strings.Contains(n, "De la nota «Relleno") || !strings.Contains(n, "Titulos de sus notas") {
		t.Fatal(n)
	}
	for _, z := range trozosNotas([]notaU{{Titulo: "x", Texto: strings.Repeat("a", 2500) + "\n\nfin"}}) {
		if len([]rune(z.texto)) > NotaTrozo {
			t.Fatalf("pedazo de %d", len([]rune(z.texto)))
		}
	}
}

func TestTituloNota(t *testing.T) {
	if g := tituloNota("", "\n\n> - *hola* mundo\notra"); g != "hola mundo" {
		t.Fatal(g)
	}
	if g := tituloNota("", strings.Repeat("ñ", 80)); len([]rune(g)) != 61 {
		t.Fatal(g)
	}
	if tituloNota("", "") != "Nota" {
		t.Fatal()
	}
}
