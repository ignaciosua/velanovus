package main

import (
	"encoding/json"
	"testing"
)

func TestLeerSinTexto(t *testing.T) {
	for pet, quiere := range map[string]bool{
		"lee en voz alta:": true, "léelo en voz alta": true, "lee en voz alta: sin_fondo_faro.png": true, "lee en voz alta con voz de hombre": true,
		"lee en voz alta: hola a todos los presentes": false, "describe la imagen": false, "transcribe el audio": false,
	} {
		if g := leerSinTexto(pet, []string{"sin_fondo_faro.png"}); g != quiere {
			t.Errorf("%q: %v, quiere %v", pet, g, quiere)
		}
	}
}

func TestConReferente(t *testing.T) {
	v, _ := json.Marshal(map[string]any{"respuesta": []any{"Un faro blanco en una isla al atardecer.", map[string]any{"archivo": "/x.png"}}})
	c := &conversacion{Mensajes: []*mensaje{{Role: "tool", vista: v}, {Role: "assistant", Content: "Listo.", oculto: true}}}
	pet, rutas, nombres := c.conReferente("lee en voz alta:", []string{"/r/faro.png"}, []string{"faro.png"})
	if pet != "lee en voz alta: Un faro blanco en una isla al atardecer." || rutas != nil || nombres != nil {
		t.Fatalf("%q %v %v", pet, rutas, nombres)
	}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "assistant", Content: "Había una vez un gato."})
	if pet, _, _ = c.conReferente("léelo en voz alta", nil, nil); pet != "léelo en voz alta: Había una vez un gato." {
		t.Fatal(pet)
	}
	if pet, rutas, _ = c.conReferente("lee en voz alta: hola a todos los presentes", []string{"a"}, nil); pet != "lee en voz alta: hola a todos los presentes" || len(rutas) != 1 {
		t.Fatal(pet)
	}
}
