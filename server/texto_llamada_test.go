package main

import (
	"strings"
	"testing"
)

func TestLlamadaEnTexto(t *testing.T) {
	for in, want := range map[string]string{
		`usar_expertos(peticion="clima en Madrid")`:              "clima en Madrid",
		`usar_expertos(peticion='clima de Cancún hoy')`:          "clima de Cancún hoy",
		`usar_expertos(peticion:<|"|>traduce hola<|"|>}`:         "traduce hola",
		`usar_expertos(peticion="lee: it's late", archivos=[1])`: "lee: it's late",
	} {
		if m := reTexto.FindStringSubmatch(in); m == nil || m[1] != want {
			t.Errorf("%s -> %v, quiero %q", in, m, want)
		}
	}
}

func TestDatosActualesFuerzanHerramienta(t *testing.T) {
	for _, s := range []string{"¿a cómo está el dólar?", "tipo de cambio del euro", "dame las noticias", "¿cuáles son las últimas noticias?", "¿qué pasó hoy?", "cuántos pesos son 200 euros", "¿a cómo está la acción de Apple?", "¿cuánto vale Nvidia en la bolsa?", "precio de las acciones de Cemex", "Podría darme las noticias del día de hoy.", "Solo te estoy pidiendo las noticias del día de hoy.", "noticias de hoy", "Y las acciones de Nvidia."} {
		if !reActual.MatchString(s) {
			t.Errorf("deberia forzar: %q", s)
		}
	}
	for _, s := range []string{"escribe una noticia para mi clase", "explicame que es el dolar", "¿qué es la inflación?", "cuentame un chiste", "explícame qué son las acciones de una empresa"} {
		if reActual.MatchString(s) {
			t.Errorf("no deberia forzar: %q", s)
		}
	}
	if !(reNegativa.MatchString("Como soy un asistente de inteligencia artificial, no tengo acceso a información en tiempo real") && reNo.MatchString("Como soy un asistente de inteligencia artificial, no tengo acceso a información en tiempo real")) {
		t.Error("negativa real sin rescate")
	}
	if !reNegativa.MatchString("No tengo información en tiempo real sobre el dólar") {
		t.Error("negativa de tiempo real")
	}
	if m := reTexto.FindStringSubmatch(`Usar_expertos(peticion="¿cuántos pesos son 200 euros?")`); m == nil || m[1] != "¿cuántos pesos son 200 euros?" {
		t.Error("mayuscula")
	}
}

func TestPaginaEnIngles(t *testing.T) {
	c := &conversacion{Idioma: "en"}
	if ms := c.todos(); ms[0].Content != sistema || len(ms) != 3 || ms[1].Content != strings.TrimSpace(sistemaIngles) {
		t.Fatalf("sin la instruccion de ingles: %d mensajes", len(ms))
	}
	if ms := (&conversacion{Idioma: "es"}).todos(); len(ms) != 1 || ms[0].Content != sistema {
		t.Fatal("en espanol no va la instruccion de ingles")
	}
}
