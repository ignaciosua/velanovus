package main

import (
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func TestLlamadaXMLComoTexto(t *testing.T) {
	antes := chatBonsai
	defer func() { chatBonsai = antes }()
	chatBonsai = true
	trozos := []string{"Voy a consultar.\n\n<", "tool", "_call>\n<function=usar_expertos>\n<parameter=peticion>\nprecios de leche\n</parameter>\n</function>\n</tool_call>"}
	l := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		io.ReadAll(r.Body)
		for _, x := range trozos {
			b, _ := json.Marshal(map[string]any{"choices": []any{map[string]any{"delta": map[string]string{"content": x}}}})
			io.WriteString(w, "data: "+string(b)+"\n\n")
		}
		io.WriteString(w, "data: [DONE]\n\n")
	}))
	defer l.Close()
	*llmURL = l.URL
	corre := func(lista string) (*llamada, string) {
		toks := make(chan string, 64)
		ll, err := flujo(context.Background(), []*mensaje{{Role: "system", Content: sistema}, {Role: "user", Content: "cuanto cuesta la leche"}}, 100, true, lista, toks, false)
		if err != nil {
			t.Fatal(err)
		}
		var b strings.Builder
		for x := range toks {
			b.WriteString(x)
		}
		return ll, b.String()
	}
	if ll, txt := corre(""); ll == nil || ll.Peticion != "precios de leche" || strings.Contains(txt, "<") {
		t.Errorf("con herramienta: llamada %v, texto %q", ll, txt)
	}
	if ll, txt := corre(notaSinExpertos); ll != nil || strings.TrimSpace(txt) != "Voy a consultar." {
		t.Errorf("sin expertos: llamada %v, texto %q", ll, txt)
	}
	trozos = []string{"Si a ", "< b, entonces ", "<b>ok</b>"}
	if ll, txt := corre(""); ll != nil || txt != "Si a < b, entonces <b>ok</b>" {
		t.Errorf("texto con <: llamada %v, texto %q", ll, txt)
	}
	trozos = []string{"<to", "ol_u", "se>\n<tool_name>usar_expertos</tool_name>\n", `<tool_input>{"peticion":"Suma 2/3 + 1/6"}</tool_input></tool_use>`}
	if ll, txt := corre(notaSinExpertos); ll != nil || strings.TrimSpace(txt) != "" {
		t.Errorf("el XML interno debe dejar la respuesta vacía para que el chat reintente, recibí %v %q", ll, txt)
	}
	trozos = []string{"Ejemplo de etiqueta: <tool_", "use>."}
	if ll, txt := corre(""); ll != nil || txt != "Ejemplo de etiqueta: <tool_use>." {
		t.Errorf("una explicación legítima debe conservarse, recibí %v %q", ll, txt)
	}
}

func TestDichoExperto(t *testing.T) { // precios trae su propio resumen para la voz
	if d := dichoExperto(map[string]any{"respuesta": []any{map[string]any{"dicho": " Compra todo en Bodega Aurrera: unos 211 pesos. "}}}); d != "Compra todo en Bodega Aurrera: unos 211 pesos." {
		t.Errorf("dicho %q", d)
	}
	if dichoExperto(map[string]any{"respuesta": []any{"a", "b"}}) != "" || dichoExperto(map[string]any{}) != "" {
		t.Error("sin dicho debe ser vacio")
	}
}
