package main

import (
	"errors"
	"html/template"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestPideObjeto3D(t *testing.T) {
	si := []string{"hazme un modelo 3D de un dragón rojo", "quiero un objeto en 3D de una tetera", "make a 3D model of a red dragon", "dame el glb de un casco"}
	no := []string{"haz una escena 3D de un faro", "haz un juego 3D de carreras", "simulación 3D del sistema solar", "dibuja un gato", "haz una página con un modelo 3D"}
	for _, m := range si {
		if !pideObjeto3D(m, false) {
			t.Error("debia ser objeto 3D:", m)
		}
	}
	for _, m := range no {
		if pideObjeto3D(m, false) {
			t.Error("no es objeto 3D:", m)
		}
	}
	if !pideObjeto3D("conviértela en 3D", true) || !pideObjeto3D("turn this photo into 3D", true) || pideObjeto3D("conviértela en 3D", false) {
		t.Error("«conviertela en 3D» solo con imagen")
	}
}

func TestObjeto3dParams(t *testing.T) {
	var got map[string]any
	n0, p0 := nombreObj3d, pideObj3d
	defer func() { nombreObj3d, pideObj3d = n0, p0 }()
	nombreObj3d = func(string) (string, error) { return " «red dragon».\notra linea", nil }
	pideObj3d = func(cli string, p map[string]any) (decision, error) {
		got = p
		return decision{res: map[string]any{}}, nil
	}
	s := nuevoSSE(httptest.NewRecorder())
	if _, err := objeto3d(s, "c", "hazme un modelo 3D de un dragón rojo", ""); err != nil || got["descripcion"] != "red dragon" || got["imagen"] != nil {
		t.Fatal(got, err)
	}
	if _, err := objeto3d(s, "c", "conviértela en 3D", "/x/8e06a53cf447c65a_0_gato.png"); err != nil || got["descripcion"] != "gato" || got["imagen"] != "/x/8e06a53cf447c65a_0_gato.png" {
		t.Fatal(got, err)
	}
	nombreObj3d = func(string) (string, error) { return "", nil }
	if _, err := objeto3d(s, "c", "modelo 3D", ""); err == nil {
		t.Fatal("sin objeto debe fallar")
	}
	if imagenDe([]*archivoConv{{Nombre: "a.pdf", ruta: "/a.pdf"}, {Nombre: "b.JPG", ruta: "/b.JPG"}}) != "/b.JPG" {
		t.Fatal("imagenDe")
	}
}

func TestErrTrabajador(t *testing.T) {
	for in, out := range map[string]string{`422 Unprocessable Content: {"id": "x", "respuesta": {"error": "RuntimeError: no hay memoria: cierra otros"}}`: "no hay memoria: cierra otros", "EOF": "EOF", "500 x: {mal": "500 x: {mal"} {
		if e := errTrabajador(errors.New(in)).Error(); e != out {
			t.Error(e)
		}
	}
}

func TestCompartidoModelo3d(t *testing.T) { // la pagina compartida muestra el GLB en el visor (con su barra) y el boton de descarga
	var b strings.Builder
	f := &ficha{ID: "abc", Pregunta: "modelo 3D de una tetera", Archivos: []fArch{{"tetera.glb", tipoArchivo("tetera.glb"), "1_tetera.glb"}}}
	if err := plantillaCompartido.Execute(&b, map[string]any{"F": f, "T": textosCompartido["es"], "Lang": "es", "Titulo": "x", "Desc": "", "Imagen": "", "Turnos": []map[string]any{{"Pregunta": f.Pregunta, "Archivos": f.Archivos, "Cuerpo": template.HTML("")}}}); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(b.String(), `<iframe src="/visor3d.html#u=/c/abc/f/1_tetera.glb&amp;l=es"`) || !strings.Contains(b.String(), "Descargar el modelo 3D") {
		t.Fatal(b.String())
	}
	w := httptest.NewRecorder()
	seguridad(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {})).ServeHTTP(w, httptest.NewRequest("GET", "/visor3d.html", nil))
	if w.Header().Get("Content-Security-Policy") != cspVisor || w.Header().Get("X-Frame-Options") != "SAMEORIGIN" {
		t.Fatal(w.Header())
	}
}
