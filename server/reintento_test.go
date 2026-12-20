package main

import (
	"encoding/json"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestProblema(t *testing.T) {
	for _, c := range []struct {
		res  string
		want string
	}{
		{`{"respuesta": ["hola"]}`, ""}, {`{"respuesta": [[]]}`, "vacio"}, {`{"respuesta": [""]}`, "vacio"}, {`{"respuesta": null}`, "vacio"},
		{`{"respuesta": {"error": "TypeError: x"}}`, "TypeError: x"}, {`{"error": "sin GPU"}`, "sin GPU"},
		{`{"respuesta": ["error: caracteres no permitidos"]}`, "error: caracteres no permitidos"},
		{`{"respuesta": ["error: a", "42"]}`, ""},                                 // uno bien: se muestra
		{`{"respuesta": [{"imagen": {"archivo": "/x.png"}, "objetos": []}]}`, ""}, // objetos sin nada pero con su imagen: la UI dice "No encontre objetos"
		{`{"respuesta": [{"archivo": "/x.png", "tipo": "imagen"}]}`, ""},
	} {
		var d decision
		json.Unmarshal([]byte(c.res), &d.res)
		if g := problema(d); g != c.want {
			t.Errorf("%s: %q, quiero %q", c.res, g, c.want)
		}
	}
}

func TestReintento(t *testing.T) {
	*dirAPI = t.TempDir()
	*dirReg = t.TempDir()
	l := llmFalso(t)
	defer l.Close()
	*llmURL = l.URL
	w := trabajadorFalso()
	defer w.Close()
	*trabajador = w.URL
	tokSistema = tokens(sistema)
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	conv := func(ev []evento) *conversacion {
		var id struct{ ID string }
		json.Unmarshal(ev[0].dato, &id)
		convsMu.Lock()
		defer convsMu.Unlock()
		return convs[id.ID]
	}
	nombres := func(ev []evento) string {
		var r []string
		for _, e := range ev {
			r = append(r, e.nombre)
			if e.nombre == "estado" {
				r = append(r, string(e.dato))
			}
		}
		return strings.Join(r, ",")
	}
	_, ev := pideChat(t, srv, "ana", "", "rompe algo por favor")
	if j := nombres(ev); !strings.Contains(j, "hubo un error") || !strings.Contains(j, "resultado") || strings.Contains(j, ",error") {
		t.Fatalf("error: %s", j)
	}
	c := conv(ev)
	if n := len(c.Mensajes); n != 4 || strings.Contains(c.Mensajes[2].Content, "ERROR") || strings.Contains(c.Mensajes[1].ToolCalls[0].(map[string]any)["function"].(map[string]any)["arguments"].(string), "rompe") {
		t.Fatalf("historial tras el error: %d %+v", n, c.Mensajes)
	}
	_, ev = pideChat(t, srv, "ana", "", "busca los pajaros en el cielo vacio")
	if j := nombres(ev); !strings.Contains(j, "no encontraron nada") || strings.Contains(j, "resultado") || !strings.Contains(j, "token") {
		t.Fatalf("vacio: %s", j)
	}
	c = conv(ev)
	if n := len(c.Mensajes); n != 4 || !strings.Contains(c.Mensajes[2].Content, "vacio") || c.Mensajes[3].Content != "Hola!" {
		t.Fatalf("historial vacio: %d %+v", n, c.Mensajes)
	}
}
