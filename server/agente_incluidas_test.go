package main

import (
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestHabilidadesIncluidas(t *testing.T) {
	if len(incluidas) == 0 {
		t.Fatal("no hay")
	}
	for _, h := range incluidas {
		tope := 1800
		if strings.Contains(h.cuerpo, "\n    def ") || strings.Contains(h.cuerpo, "\n    const ") || strings.Contains(h.cuerpo, "\n    for ") { // el código ya hecho cuesta menos que hacer que el modelo lo piense
			tope = 3500
		}
		if !reNombreHab.MatchString(h.nombre) || h.desc == "" || len(h.cuerpo) < 200 || len(h.cuerpo) > tope {
			t.Errorf("%s: nombre, descripción o largo (%d)", h.nombre, len(h.cuerpo))
		}
		if h.momento != "" && porMomento[h.momento] == "" {
			t.Errorf("%s: momento desconocido %q", h.nombre, h.momento)
		}
	}
	antes := rutaAgente
	defer func() { rutaAgente = antes }()
	rutaAgente = filepath.Join(t.TempDir(), "agente.json")
	e, _ := espacioPrueba(t)
	if !tieneHab(habilidades(e), "depurar") {
		t.Error("no aparece entre las que ve el modelo")
	}
	e.Apagadas = []string{"depurar"}
	if hs := habilidades(e); tieneHab(hs, "depurar") || !tieneHab(hs, "pruebas") {
		t.Error("apagar una sola")
	}
	if e.Incluidas = "no"; len(habilidades(e)) != 0 {
		t.Error("apagarlas todas")
	}
	e.Incluidas, e.Apagadas = "momento", nil
	d := filepath.Join(filepath.Dir(rutaAgente), "skills", "depurar")
	os.MkdirAll(d, 0o755)
	os.WriteFile(filepath.Join(d, "SKILL.md"), []byte("---\nname: depurar\ndescription: la mía\n---\nMI GUÍA"), 0o600)
	e.ponHabilidades("x")
	var m momentos
	m.vio(llamada2("ejecutar", `{"comando":"x"}`), "código de salida 1\nError: x")
	if _, nota := m.guia(e, "falla"); !strings.Contains(nota, "MI GUÍA") {
		t.Errorf("la tuya gana: %q", nota)
	}
}

func llamada2(h, a string) (l llamadaLLM) {
	l.Function.Name, l.Function.Arguments = h, a
	return
}

func TestMomentos(t *testing.T) {
	e := &Espacio{Incluidas: "momento"}
	falla := "código de salida 1\nTraceback\n  File \"a.py\", line 3\nAssertionError: 3 != 4"
	corre, edita := llamada2("ejecutar", `{"comando":"python3 -m unittest"}`), llamada2("editar", `{"ruta":"a.py"}`)
	var m momentos
	for i, c := range []struct {
		l        llamadaLLM
		res, que string
	}{
		{llamada2("ejecutar", `{"comando":"grep error x"}`), "código de salida 1\nerror", ""}, // buscar no es fallar
		{corre, "código de salida 0\nerror: 0", ""},
		{corre, falla, "falla"},
		{corre, falla, "falla"}, // sin haber cambiado nada, no es un arreglo que falló
		{edita, "cambié a.py", ""},
		{corre, strings.Replace(falla, "line 3", "line 9", 1), "dos-fallas"},
		{edita, "error: no aparece", ""},
		{llamada2("editar", `{"ruta":"b.py"}`), "ok", ""},
		{llamada2("escribir", `{"ruta":"nuevo.py"}`), "ok", ""},
		{llamada2("editar", `{"ruta":"c.py"}`), "ok", "cambio-delicado"},
		{corre, "código de salida 1\nKeyError: 'x'", "falla"}, // otra falla: el arreglo avanzó
	} {
		if g := m.vio(c.l, c.res); g != c.que {
			t.Errorf("%d: %q, se espera %q", i, g, c.que)
		}
	}
	m = momentos{}
	m.vio(corre, falla)
	if n, nota := m.guia(e, "falla"); n != "depurar" || !strings.Contains(nota, "Reproduce") {
		t.Error("guía", n, nota)
	}
	if n, _ := m.guia(e, "falla"); n != "" {
		t.Error("cada una, una vez")
	}
	if n, _ := m.guia(e, "dos-fallas"); n != "otra-suposicion" {
		t.Error("la segunda", n)
	}
	if n, _ := m.guia(e, "cambio-delicado"); n != "" {
		t.Error("dos como máximo", n)
	}
	if n, _ := (&momentos{}).guia(&Espacio{}, "falla"); n != "" {
		t.Error("de fábrica no se dan solas", n)
	}
	m = momentos{}
	m.vio(llamada2("habilidad", `{"nombre":"depurar"}`), "Habilidad depurar")
	if n, _ := m.guia(e, "falla"); n != "" {
		t.Error("ya la había cargado", n)
	}
}

// El agente falla, recibe la guía con el resultado y termina.
func TestGuiaEnElTurno(t *testing.T) {
	carpeta := preparaAgente(t, ModoAuto)
	datosPrueba(t)
	if !comandos() {
		t.Skip("sin bubblewrap")
	}
	c, _ := cargaAgente(rutaAgente)
	c.Incluidas = "momento"
	b, _ := json.Marshal(c)
	os.WriteFile(rutaAgente, b, 0o600)
	vistos, fin := modeloFalso(t, llama("ejecutar", map[string]any{"comando": "echo 'Error: truena' >&2; exit 3"}), dice("Listo."))
	defer fin()
	evs := eventos(t, rutaDelAgente(agenteHTTP), turnoPrueba(carpeta, "eeeeeeeeeeee"), nil)
	if !hay(evs, "guia", "nombre", "depurar") {
		t.Errorf("sin evento: %v", evs)
	}
	if n := len(*vistos); n < 2 || !strings.Contains((*vistos)[1], "Guía «depurar»") {
		t.Errorf("el modelo no la recibió: %v", *vistos)
	}
}
