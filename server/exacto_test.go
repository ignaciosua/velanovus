package main

import (
	"context"
	"fmt"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestReExacto(t *testing.T) {
	for m, quiere := range map[string]bool{
		"¿qué día de la semana cae el 24 de diciembre de 2026?": true, "what day is July 4, 2027?": true, "¿cuántos días faltan para el 2027-01-01?": true,
		"¿cuánto es 15% de 840?": true, "pasa 26 millas a kilómetros": true, "convert 10 kg to pounds": true, "70 grados fahrenheit a centígrados": true,
		"¿qué día es bueno para descansar?": false, "cuéntame un cuento de 3 cochinitos": false, "corrí 5 km en el parque": false, "el 50% de la gente duerme poco": false, "¿por qué el cielo es azul?": false,
	} {
		if reExacto.MatchString(m) != quiere {
			t.Errorf("%q: esperaba %v", m, quiere)
		}
	}
}

// Con la herramienta obligatoria, lo que el modelo escribe antes de llamarla (su respuesta de memoria) no llega a la persona.
func TestTextoAntesDeLlamadaObligada(t *testing.T) {
	l := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, "data: {\"choices\":[{\"delta\":{\"content\":\"Cae en un lunes.\"}}]}\n\n")
		fmt.Fprint(w, "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"function\":{\"name\":\"usar_expertos\",\"arguments\":\"{\\\"peticion\\\":\\\"dia de la semana\\\"}\"}}]}}]}\n\ndata: [DONE]\n\n")
	}))
	defer l.Close()
	defer func(v string) { *llmURL = v }(*llmURL)
	*llmURL = l.URL
	for m, quiere := range map[string]string{"¿qué día de la semana cae el 24 de diciembre de 2026?": "", "hola": "Cae en un lunes."} {
		toks, txt := make(chan string, 10), ""
		ll, err := flujo(context.Background(), []*mensaje{{Role: "system", Content: "x"}, {Role: "user", Content: m}}, 50, true, "", toks, false)
		for s := range toks {
			txt += s
		}
		if err != nil || ll == nil || ll.Peticion != "dia de la semana" || txt != quiere {
			t.Errorf("%q: %v %+v %q", m, err, ll, txt)
		}
	}
}
