package main

import (
	"os"
	"strings"
	"testing"
)

func TestEjemplosPortada(t *testing.T) {
	d := t.TempDir()
	*dirAPI, *dirReg = d, d
	if w := pideComo("u1", "POST", "/v1/ejemplo", `{"id":"nada"}`, ejemploHTTP, nil); w.Code != 404 {
		t.Fatalf("ejemplo inexistente: %d", w.Code)
	}
	vistos := map[string]bool{}
	for id, es := range ejemplosPortada {
		for _, e := range es {
			if vistos[e.Respuesta+e.Imagen] || !strings.Contains(e.Pedido, " ") || !strings.Contains(e.PedidoEN, " ") {
				t.Fatalf("%s: repetido o sin pedido: %+v", id, e)
			}
			vistos[e.Respuesta+e.Imagen] = true
			c, err := conEjemplo("u1", e, id == "imagen")
			if err != nil || c.Mensajes[0].Content == "" || c.Turnos != 1 {
				t.Fatalf("%s: %v", id, err)
			}
			if e.Imagen == "" {
				if m := c.Mensajes[1]; m.Role != "assistant" || !strings.Contains(m.Content, "```html") || m.uid == "" {
					t.Fatalf("juego: %+v", m)
				}
				continue
			}
			as := c.archivos()
			tipo := map[bool]string{true: "imagen", false: "video"}[e.Experto == ""]
			if len(as) != 1 || as[0].N != 1 || as[0].Tipo != tipo || as[0].Origen != map[bool]string{true: "genera_imagen", false: e.Experto}[e.Experto == ""] {
				t.Fatalf("%s: %+v", id, as)
			}
			if id == "imagen" && (c.Idioma != "en" || !strings.HasPrefix(c.Mensajes[0].Content, "generate")) {
				t.Fatalf("imagen en ingles: %+v", c.Mensajes[0])
			}
			if st, err := os.Stat(as[0].ruta); err != nil || st.Size() < 10000 || !strings.HasPrefix(as[0].ruta, dirCliente("u1")) {
				t.Fatal("la imagen no quedo en la carpeta del cliente")
			}
			if m := c.Mensajes[2]; m.Role != "tool" || m.ToolCallID == "" || !strings.Contains(string(m.vista), as[0].URL) || !strings.Contains(m.Content, "#1") {
				t.Fatalf("resultado: %+v", m)
			}
		}
	}
	if w := pideComo("u1", "POST", "/v1/ejemplo", `{"id":"imagen","n":99}`, ejemploHTTP, nil); w.Code != 404 {
		t.Fatalf("n fuera de rango: %d", w.Code)
	}
	if w := pideComo("u1", "POST", "/v1/ejemplo", `{"id":"juego","idioma":"es"}`, ejemploHTTP, nil); w.Code != 200 || !strings.Contains(w.Body.String(), "conversacion") {
		t.Fatalf("http: %d %s", w.Code, w.Body)
	}
}
