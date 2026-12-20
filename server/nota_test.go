package main

import (
	"strings"
	"testing"
)

func TestResumenConNota(t *testing.T) {
	r := resumenResultado(map[string]any{"plan": "#1=genera_imagen()\n", "respuesta": []any{
		map[string]any{"archivo": "/v1/archivos/c/faro.png", "tipo": "archivo", "nota": "1024x1024 px, colores: naranja 40%"},
		map[string]any{"archivo": "/v1/archivos/c/a.wav", "tipo": "audio"}}})
	if !strings.Contains(r, "[archivo: faro.png, 1024x1024 px, colores: naranja 40%]") || !strings.Contains(r, "[audio: a.wav]") {
		t.Fatal(r)
	}
}

func TestListaConNota(t *testing.T) {
	l := listaArchivos([]*archivoConv{{N: 1, Nombre: "faro.png", Tipo: "imagen", Origen: "genera_imagen", Nota: "1024x1024 px, colores: naranja 40%"}, {N: 2, Nombre: "a.wav", Tipo: "audio", Origen: "habla"}})
	if !strings.Contains(l, "#1 faro.png (imagen, genera_imagen; 1024x1024 px, colores: naranja 40%)") || !strings.Contains(l, "#2 a.wav (audio, habla)") {
		t.Fatal(l)
	}
}
