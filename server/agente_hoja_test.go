package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestOrdenaHoja(t *testing.T) {
	hs := []habilidad{{Nombre: "pruebas"}}
	h := hojaRuta{Pasos: []pasoHoja{
		{ID: 10, Haz: "  uno\n dos ", Con: "inventada", Necesita: []int{20, 10, 99}, Hecho: true, Nota: "dice que ya"},
		{ID: 20, Haz: "tres", Con: "pruebas", Necesita: []int{10}},
		{ID: 30, Haz: "  "},
	}}
	h.ordena(hs, nil)
	if len(h.Pasos) != 2 || h.Pasos[0].Haz != "uno dos" || h.Pasos[0].Con != "" || h.Pasos[0].Hecho || h.Pasos[0].Nota != "" || len(h.Pasos[0].Necesita) != 0 {
		t.Fatalf("primer paso: %+v", h.Pasos)
	}
	if p := h.Pasos[1]; p.ID != 2 || p.Con != "pruebas" || len(p.Necesita) != 1 || p.Necesita[0] != 1 {
		t.Fatalf("segundo: %+v", p)
	}
	if h.toca().ID != 1 {
		t.Error("toca el que no necesita a nadie")
	}
	h.Pasos[0].Hecho = true
	n := hojaRuta{Pasos: []pasoHoja{{ID: 2, Haz: "otro", Necesita: []int{1}}, {ID: 3, Haz: "más", Necesita: []int{2}}}}
	n.ordena(hs, h.Pasos[:1])
	if len(n.Pasos) != 3 || !n.Pasos[0].Hecho || n.Pasos[1].ID != 2 || n.Pasos[2].Necesita[0] != 2 || n.toca().ID != 2 {
		t.Fatalf("lo hecho se conserva y lo nuevo sigue: %+v", n.Pasos)
	}
	muchos := hojaRuta{}
	for i := 1; i < 30; i++ {
		muchos.Pasos = append(muchos.Pasos, pasoHoja{ID: i, Haz: "x"})
	}
	if muchos.ordena(nil, nil); len(muchos.Pasos) != maxPasosHoja {
		t.Error("tope de pasos")
	}
}

func avanzaCon(paso any, visto, descubierto string) string {
	return llama("avanza", map[string]any{"paso": paso, "visto": visto, "descubierto": descubierto})
}

// Toda la vuelta: se prevé, la guía llega con su paso, un hallazgo rehace lo que falta y no se termina con pasos abiertos.
func TestHojaDeRuta(t *testing.T) {
	antes := ContextoMax // que el resumen automático no gaste una de las respuestas
	ContextoMax = 32768
	defer func() { ContextoMax = antes }()
	carpeta := preparaAgente(t, ModoEditar)
	datosPrueba(t)
	os.WriteFile(rutaAgente, []byte(`{"hoja_de_ruta":"si","carpetas":[{"ruta":"`+carpeta+`","modo":"editar"}]}`), 0o600)
	vistos, fin := modeloFalso(t,
		dice(`{"meta":"dos archivos","supuestos":["a.txt trae ventas"],"pasos":[{"id":1,"haz":"crear uno.txt","con":"codigo-minimo","listo":"existe"},{"id":2,"haz":"probarlo","con":"pruebas","necesita":[1]}]}`),
		avanzaCon(2, "", ""), // fuera de orden
		escribe("uno.txt", "1"),
		avanzaCon("1", "uno.txt existe", "a.txt no trae ventas"),
		dice(`{"pasos":[{"id":2,"haz":"crear dos.txt"},{"id":3,"haz":"probar los dos","con":"pruebas","necesita":[2]}]}`),
		dice("Listo."), // con pasos abiertos
		escribe("dos.txt", "2"),
		avanzaCon(2, "existe", ""),
		avanzaCon(3, "pasan", ""),
		dice("Listo de verdad."), dice(`{"completo": true}`))
	defer fin()
	evs := eventos(t, agenteHTTP, turnoPrueba(carpeta, "aaaaaaaaaaaa"), nil)
	var hojas []map[string]any
	for _, e := range evs {
		if e["_evento"] == "hoja" {
			hojas = append(hojas, e)
		}
	}
	if len(hojas) != 4 {
		t.Fatalf("hojas avisadas: %d", len(hojas))
	}
	if ps := hojas[1]["pasos"].([]any); len(ps) != 3 || ps[0].(map[string]any)["hecho"] != true || hojas[1]["cambio"] != "a.txt no trae ventas" {
		t.Errorf("la hoja rehecha: %v", hojas[1])
	}
	v := *vistos
	if !strings.Contains(v[1], "Ahora el paso 1") || !strings.Contains(v[1], `"avanza"`) || strings.Contains(v[1], `"name":"plan"`) {
		t.Error("el agente no recibió la hoja y su herramienta")
	}
	if !strings.Contains(v[2], "necesita antes el 1") {
		t.Error("dejó cerrar un paso antes que el que necesita")
	}
	if strings.Contains(v[7], "Una prueba sirve si falla") || !strings.Contains(v[8], "Una prueba sirve si falla") {
		t.Error("la guía llega con su paso, ni antes ni después")
	}
	if !strings.Contains(v[6], "quedan pasos sin terminar") {
		t.Error("dejó terminar con pasos abiertos")
	}
	if _, err := os.Stat(filepath.Join(carpeta, "dos.txt")); err != nil {
		t.Error("no hizo el paso nuevo")
	}
}

// Si todos los pasos usan la misma habilidad, se entrega esa y se trabaja de corrido, sin hoja.
func TestUnaSolaHabilidad(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	datosPrueba(t)
	os.WriteFile(rutaAgente, []byte(`{"hoja_de_ruta":"si","carpetas":[{"ruta":"`+carpeta+`","modo":"editar"}]}`), 0o600)
	vistos, fin := modeloFalso(t, dice(`{"pasos":[{"id":1,"haz":"mirar"},{"id":2,"haz":"probar","con":"pruebas"},{"id":3,"haz":"otra","con":"pruebas"}]}`), dice("Listo."))
	defer fin()
	evs := eventos(t, agenteHTTP, turnoPrueba(carpeta, "aaaaaaaaaaaa"), nil)
	if v := (*vistos)[1]; hay(evs, "hoja", "", nil) || !hay(evs, "guia", "nombre", "pruebas") || !strings.Contains(v, "Una prueba sirve si falla") || strings.Contains(v, `"avanza"`) {
		t.Errorf("la habilidad sola, sin hoja: %v", evs)
	}
}

// Un pedido sencillo, o una respuesta que no se entiende, se trabajan como siempre.
func TestSinHojaDeRuta(t *testing.T) {
	for _, r := range []string{`{"pasos": []}`, "no sé", `{"pasos":[{"id":1,"haz":"contestar"}]}`} {
		carpeta := preparaAgente(t, ModoEditar)
		datosPrueba(t)
		os.WriteFile(rutaAgente, []byte(`{"hoja_de_ruta":"si","carpetas":[{"ruta":"`+carpeta+`","modo":"editar"}]}`), 0o600)
		vistos, fin := modeloFalso(t, dice(r), dice("Hola."))
		evs := eventos(t, agenteHTTP, turnoPrueba(carpeta, "aaaaaaaaaaaa"), nil)
		fin()
		if hay(evs, "hoja", "", nil) || strings.Contains((*vistos)[1], `"avanza"`) || !strings.Contains((*vistos)[1], `"name":"plan"`) {
			t.Errorf("%s: no debía haber hoja", r)
		}
	}
}
