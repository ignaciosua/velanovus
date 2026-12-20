package main

import (
	"bytes"
	"io"
	"mime/multipart"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
)

func chatConFoto(t *testing.T, cli string, datos []byte) *httptest.ResponseRecorder {
	t.Helper()
	var b bytes.Buffer
	form := multipart.NewWriter(&b)
	if err := form.WriteField("mensaje", "ayúdame con este problema"); err != nil {
		t.Fatal(err)
	}
	f, err := form.CreateFormFile("archivo", "fracciones.png")
	if err != nil {
		t.Fatal(err)
	}
	if _, err = f.Write(datos); err != nil {
		t.Fatal(err)
	}
	if err = form.Close(); err != nil {
		t.Fatal(err)
	}
	req := httptest.NewRequest("POST", "/v1/chat", &b)
	req.Header.Set("Content-Type", form.FormDataContentType())
	req.Header.Set("X-Cliente", cli)
	w := httptest.NewRecorder()
	conSesion(http.HandlerFunc(chat)).ServeHTTP(w, req)
	return w
}

func TestFotoFraccionesReintentaSinMostrarHerramienta(t *testing.T) {
	antesD, antesL, antesT := *dirAPI, *llmURL, *trabajador
	antesB, antesP := chatBonsai, chatPiensa
	defer func() {
		*dirAPI, *llmURL, *trabajador = antesD, antesL, antesT
		chatBonsai, chatPiensa = antesB, antesP
		invalidaCacheDisco()
	}()
	*dirAPI = t.TempDir()
	chatBonsai, chatPiensa = true, false
	var leidas, respuestas atomic.Int32
	ocr := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		body, _ := io.ReadAll(r.Body)
		if r.URL.Path != "/tarea" || !bytes.Contains(body, []byte(`"fracciones":true`)) {
			t.Errorf("petición inesperada al trabajador %q", r.URL.Path)
		}
		leidas.Add(1)
		io.WriteString(w, `{"respuesta":["Suma las fracciones y simplifica 2/3 + 1/6"]}`)
	}))
	defer ocr.Close()
	llm := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/v1/chat/completions" {
			io.WriteString(w, `{"tokens":[1,2,3]}`)
			return
		}
		body, _ := io.ReadAll(r.Body)
		if !bytes.Contains(body, []byte("2/3 + 1/6")) {
			t.Error("el modelo no recibió la suma")
		}
		if respuestas.Add(1) == 1 {
			io.WriteString(w, "data: "+`{"choices":[{"delta":{"content":"<tool_"}}]}`+"\n\n")
			io.WriteString(w, "data: "+`{"choices":[{"delta":{"content":"use><tool_name>usar_expertos</tool_name></tool_use>"},"finish_reason":"stop"}]}`+"\n\n")
		} else {
			io.WriteString(w, "data: "+`{"choices":[{"delta":{"content":"La suma es 5/6."},"finish_reason":"stop"}]}`+"\n\n")
		}
		io.WriteString(w, "data: [DONE]\n\n")
	}))
	defer llm.Close()
	*llmURL, *trabajador = llm.URL, ocr.URL
	w := chatConFoto(t, "prueba_fracciones", []byte("PNG"))
	sse := w.Body.String()
	if w.Code != 200 || leidas.Load() != 1 || respuestas.Load() != 2 ||
		!strings.Contains(sse, "5/6") || strings.Contains(sse, "tool_") || strings.Contains(sse, "usar_expertos") {
		t.Fatalf("OCR=%d, respuestas=%d, SSE=%s", leidas.Load(), respuestas.Load(), sse)
	}
}

func TestPideProblemaFoto(t *testing.T) {
	foto := []string{"salidas/api/u1/entrada/x_0_tarea.jpg"}
	for _, m := range []string{"ayúdame con este problema", "resuelve el ejercicio 4", "no entiendo esta tarea", "help me with this problem", "¿cómo se resuelve?", "solve this"} {
		if !pideProblemaFoto(m, false, foto) {
			t.Errorf("problema no detectado: %q", m)
		}
	}
	for _, m := range []string{"quítale el fondo", "describe esta foto", "traduce lo que dice", "¿qué hay en la imagen?", "mejora la foto del problema", "hola"} {
		if pideProblemaFoto(m, false, foto) {
			t.Errorf("no es problema: %q", m)
		}
	}
	if !pideProblemaFoto("hola", true, foto) || pideProblemaFoto("quítale el fondo", true, foto) {
		t.Error("con el tutor cualquier foto es problema, salvo pedir editarla")
	}
	if pideProblemaFoto("ayúdame con este problema", false, []string{"a/tarea.pdf"}) || pideProblemaFoto("resuelve", false, nil) ||
		pideProblemaFoto("resuelve", false, []string{"a.jpg", "b.jpg", "c.jpg", "d.jpg"}) || pideProblemaFoto("resuelve", false, []string{"a.jpg", "b.mp3"}) {
		t.Error("solo de 1 a 3 imagenes")
	}
	if !pideProblemaFoto("resuelve", false, []string{"a.JPG", "b.png", "c.webp"}) {
		t.Error("extensiones de imagen en mayusculas y webp")
	}
	m := conFotoProblema("ayúdame", "Suma: 2/3 + 1/6")
	if m != "ayúdame\n\nSuma: 2/3 + 1/6" || conFotoProblema("hola", "") != "hola" {
		t.Errorf("nota: %q", m)
	}
}
