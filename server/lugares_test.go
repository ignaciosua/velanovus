package main

import (
	"errors"
	"fmt"
	"strings"
	"testing"
)

func TestGeneralLugar(t *testing.T) {
	antes := lugarLLM
	defer func() { lugarLLM = antes }()
	var visto []*mensaje
	lugarLLM = func(m []*mensaje) (string, error) { visto = m; return " Yecapixtla es famoso por su cecina. ", nil }
	geo := "GeoNames (CC BY 4.0), copia local"
	art := map[string]any{"titulo": "Yecapixtla", "texto": "Yecapixtla es un municipio de Morelos famoso por su cecina."}
	nuevo := func() map[string]any {
		return map[string]any{"respuesta": map[string]any{"lugar": map[string]any{"nombre": "Yecapixtla"}, "fuente": geo, "wiki": art}}
	}
	res := nuevo()
	generalLugar("Que sabes de Yecapixtla", "es", res)
	r := res["respuesta"].(map[string]any)
	if r["general"] != "Yecapixtla es famoso por su cecina." || !strings.Contains(visto[1].Content, "ARTICULO: Yecapixtla es un municipio") || !strings.Contains(visto[0].Content, "espanol") || r["wiki"] != nil {
		t.Fatal(r, visto)
	}
	generalLugar("What about Yecapixtla", "en", nuevo())
	if !strings.Contains(visto[0].Content, "English") {
		t.Fatal(visto)
	}
	for _, x := range []map[string]any{ // sin parrafo: sin articulo, distancia entre dos, el clima (tambien trae "lugar"), sin lugar encontrado
		{"respuesta": map[string]any{"lugar": map[string]any{}, "fuente": geo}},
		{"respuesta": map[string]any{"lugar": map[string]any{}, "otro": map[string]any{}, "fuente": geo, "wiki": art}},
		{"respuesta": map[string]any{"lugar": "Cuernavaca", "dias": []any{}, "fuente": "ECMWF", "wiki": art}},
		{"respuesta": map[string]any{"lugar": nil, "fuente": geo}},
	} {
		visto = nil
		generalLugar("x", "es", x)
		if visto != nil || x["respuesta"].(map[string]any)["general"] != nil || x["respuesta"].(map[string]any)["wiki"] != nil {
			t.Fatal("no debia pedir parrafo", x)
		}
	}
	lugarLLM = func([]*mensaje) (string, error) { return " - ", nil } // el articulo solo trae el censo: sin parrafo
	r3 := nuevo()
	if generalLugar("x", "es", r3); r3["respuesta"].(map[string]any)["general"] != nil {
		t.Fatal(r3)
	}
	lugarLLM = func([]*mensaje) (string, error) { return "", errors.New("caido") }
	res2 := nuevo()
	if generalLugar("x", "es", res2); res2["respuesta"].(map[string]any)["general"] != nil || res2["respuesta"].(map[string]any)["wiki"] != nil { // sin Bonsai: los datos solos
		t.Fatal(res2)
	}
}

func TestFuerzaLugar(t *testing.T) {
	antes := esLugarHTTP
	defer func() { esLugarHTTP = antes }()
	var vistos []string
	esLugarHTTP = func(x string, suelto bool) bool {
		vistos = append(vistos, fmt.Sprint(x, suelto))
		return x != "Frida Kahlo" && x != "ok gracias"
	}
	for m, quiere := range map[string]bool{"que sabes de Cuetzalan": true, "Háblame de Papantla": true, "¿Dónde queda Bacalar?": true, "tell me about Sedona": true,
		"what is Moab like?": true, "Tehuistla morelos": true, "háblame de Frida Kahlo": false, "ok gracias": false,
		"explícame cómo funciona la fotosíntesis en las plantas": false} {
		if g := fuerzaLugar(m); g != quiere {
			t.Errorf("%q -> %v", m, g)
		}
	}
	if !strings.Contains(strings.Join(vistos, ";"), "Moabfalse") || !strings.Contains(strings.Join(vistos, ";"), "Tehuistla moralestrue") && !strings.Contains(strings.Join(vistos, ";"), "Tehuistla morelostrue") {
		t.Error(vistos)
	}
	n := len(vistos)
	fuerzaLugar("que sabes de Cuetzalan") // cache: no vuelve a preguntar
	if len(vistos) != n {
		t.Error("sin cache")
	}
}
