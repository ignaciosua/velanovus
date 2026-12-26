package main

import (
	"context"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

func tope(pide string) (n int) {
	fmt.Sscanf(pide[strings.Index(pide, `"thinking_budget_tokens":`):], `"thinking_budget_tokens":%d`, &n)
	return n
}

// Lo que pensó en un paso llega al siguiente (solo el final si es largo), y no se queda en la conversación guardada.
func TestAgenteRecuerdaLoQuePenso(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	largo := "PRINCIPIO" + strings.Repeat("ñ", guardaRazona) + "CONCLUSION"
	con := func(r, piensa string) string {
		return strings.Replace(r, `"message":{`, `"message":{"reasoning_content":"`+piensa+`",`, 1)
	}
	vistos, fin := modeloFalso(t, con(llama("listar", map[string]any{}), largo), con(llama("listar", map[string]any{}), "corto"), dice("Listo."))
	defer fin()
	evs := eventos(t, agenteHTTP, turnoPrueba(carpeta, "aaaaaaaaaaaa"), nil)
	v := *vistos
	if len(v) != 3 || strings.Contains(v[0], "reasoning_content") || !strings.Contains(v[1], "CONCLUSION") || strings.Contains(v[1], "PRINCIPIO") {
		t.Fatalf("el segundo paso no ve lo pensado: %d", len(v))
	}
	// después de pensar hasta el tope, el siguiente paso es para hacer; el que sigue vuelve a tener su espacio
	if a, b := tope(v[1]), tope(v[2]); a > pensarCorto || b != pensarPaso {
		t.Error("tope después de pensar mucho", a, b)
	}
	if !hay(evs, "fin", "", nil) || strings.Contains(fmt.Sprint(evs), "reasoning_content") {
		t.Error("lo pensado se guardó en la conversación")
	}

	ms := []*mensaje{{Role: "assistant", Razona: "uno"}, {Role: "tool"}, {Role: "assistant", Razona: "dos"}}
	viejo := ms[0]
	if olvidaRazones(ms, 1); ms[0].Razona != "" || ms[2].Razona != "dos" || viejo.Razona != "uno" {
		t.Error("debe quedar solo el último, sin tocar el mensaje original")
	}
}

// Tope de pensamiento acotado tras queja del Revisor y en el cierre comprobado.
func TestTopePensarAcotado(t *testing.T) {
	if got := topePensar(3, true, atoron{}, revisor{falta: "dos títulos", corrigiendo: true}); got != pensarCorto {
		t.Errorf("corrección del revisor: %d, se espera %d", got, pensarCorto)
	}
	if got := topePensar(4, true, atoron{}, revisor{falta: "dos títulos", corrigiendo: false, comprobado: true}); got != pensarCierre {
		t.Errorf("cierre comprobado: %d, se espera %d", got, pensarCierre)
	}
	if got := topePensar(4, true, atoron{errores: 1}, revisor{falta: "algo"}); got != pensarPaso {
		t.Errorf("con error real debe conservar pensarPaso: %d", got)
	}
}

// SSE con bucle de duda: corta el stream antes de acabar y conserva lo pensado al pedir la acción final.
func TestPideAgenteRCortaDudaYConservaRazona(t *testing.T) {
	var llamadas atomic.Int32
	var segundaPeticion string
	var envioExtra atomic.Bool
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/v1/models" {
			fmt.Fprint(w, `{"data":[{"id":"bonsai-27b.gguf"}]}`)
			return
		}
		n := llamadas.Add(1)
		body, _ := io.ReadAll(r.Body)
		if n == 1 {
			w.Header().Set("Content-Type", "text/event-stream")
			fl := w.(http.Flusher)
			bloque := strings.Repeat("analizando el título ", 14) + "Espera, déjame reconsiderar una última vez. "
			for i := 0; i < 40; i++ {
				if r.Context().Err() != nil {
					return
				}
				if i == 35 {
					envioExtra.Store(true)
				}
				fmt.Fprintf(w, "data: {\"choices\":[{\"delta\":{\"reasoning_content\":%q}}]}\n\n", bloque)
				fl.Flush()
				select {
				case <-r.Context().Done():
					return
				case <-time.After(5 * time.Millisecond):
				}
			}
			fmt.Fprint(w, "data: [DONE]\n\n")
			fl.Flush()
			return
		}
		segundaPeticion = string(body)
		w.Header().Set("Content-Type", "application/json")
		fmt.Fprint(w, `{"choices":[{"message":{"content":"Listo.","tool_calls":[{"id":"c1","type":"function","function":{"name":"editar","arguments":"{\"ruta\":\"a.txt\"}"}}]}}]}`)
	}))
	defer srv.Close()
	antes := *llmURL
	*llmURL = srv.URL
	defer func() { *llmURL = antes }()
	m, lls, err := pideAgenteR(context.Background(), []*mensaje{{Role: "user", Content: "corrige el título"}}, []any{}, true, pensarPaso)
	if err != nil {
		t.Fatal(err)
	}
	if llamadas.Load() != 2 {
		t.Fatalf("esperaba 2 llamadas (stream cortado + acción), fueron %d", llamadas.Load())
	}
	if envioExtra.Load() || len(m.Razona) >= 6000 {
		t.Errorf("no cortó pronto el stream en bucle de duda (envioExtra=%v, len=%d)", envioExtra.Load(), len(m.Razona))
	}
	if !strings.Contains(segundaPeticion, "déjame reconsiderar") {
		t.Errorf("la segunda llamada perdió lo pensado: %s", segundaPeticion)
	}
	if !strings.HasPrefix(m.Razona, cortado) || len(lls) != 1 || lls[0].Function.Name != "editar" {
		t.Errorf("resultado inesperado: %+v %+v", m, lls)
	}
}

// SSE normal con tool_calls divididos en varios fragmentos y usage al final.
func TestPideAgenteRStreamToolCalls(t *testing.T) {
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/v1/models" {
			fmt.Fprint(w, `{"data":[{"id":"bonsai-27b.gguf"}]}`)
			return
		}
		w.Header().Set("Content-Type", "text/event-stream")
		fmt.Fprint(w, "data: {\"choices\":[{\"delta\":{\"reasoning_content\":\"plan claro\"}}]}\n\n")
		fmt.Fprint(w, "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":0,\"id\":\"t1\",\"type\":\"function\",\"function\":{\"name\":\"escri\",\"arguments\":\"{\\\"ruta\\\":\"}}]}}]}\n\n")
		fmt.Fprint(w, "data: {\"choices\":[{\"delta\":{\"tool_calls\":[{\"index\":0,\"function\":{\"name\":\"bir\",\"arguments\":\"\\\"x.txt\\\"}\"}}]}}]}\n\n")
		fmt.Fprint(w, "data: {\"choices\":[],\"usage\":{\"prompt_tokens\":600}}\n\n")
		fmt.Fprint(w, "data: [DONE]\n\n")
	}))
	defer srv.Close()
	antes := *llmURL
	*llmURL = srv.URL
	defer func() { *llmURL = antes }()
	m, lls, err := pideAgenteR(context.Background(), []*mensaje{{Role: "user", Content: "crea x.txt"}}, []any{}, true, pensarCorto)
	if err != nil {
		t.Fatal(err)
	}
	if m.Razona != "plan claro" || len(lls) != 1 || lls[0].ID != "t1" || lls[0].Function.Name != "escribir" || lls[0].Function.Arguments != `{"ruta":"x.txt"}` {
		t.Fatalf("ensamblado SSE incorrecto: %+v %+v", m, lls)
	}
}

// Revisor: sin sesgo adversarial y con tolerancia explícita a normalizar datos sucios (folios/espacios/mayúsculas).
func TestRevisorAceptaNormalizacionYFalsosPositivos(t *testing.T) {
	vistos, fin := modeloFalso(t,
		dice(`{"completo": false, "pedido": "folio que no existe en ventas", "falta": "faltan a4 y A5 en Sin venta"}`),
		dice(`{"prueba": "a4 y A5 coinciden al normalizar", "cierta": false}`),
	)
	defer fin()
	pedido := `Las que traen un folio que no existe en ventas van en la hoja "Sin venta".`
	ok, falta, err := revisaTrabajo(context.Background(), pedido, "A\tresumen.xlsx", "$ python3\ncódigo de salida 0", "Listo.", nil)
	if err != nil || !ok || falta != "" {
		t.Fatalf("esperaba aprobación tras descartar falso positivo: ok=%v falta=%q err=%v", ok, falta, err)
	}
	if len(*vistos) != 2 {
		t.Fatalf("esperaba 2 llamadas (buscaFalta + confirmaFalta), hubo %d", len(*vistos))
	}
	if strings.Contains((*vistos)[0], "busca lo que falla, no razones para aprobar") {
		t.Error("buscaFalta conserva sesgo adversarial")
	}
	if !strings.Contains((*vistos)[0], "normalizar mayúsculas, espacios o acentos") || !strings.Contains((*vistos)[1], "espacios, mayúsculas o acentos") {
		t.Error("los prompts del Revisor no cubren normalización de datos sucios")
	}
	if a, b := tope((*vistos)[0]), tope((*vistos)[1]); a != pensarRevisor || b != pensarRevisor {
		t.Errorf("tope del Revisor: %d y %d, se espera %d", a, b, pensarRevisor)
	}
	for i, v := range *vistos {
		if !strings.Contains(v, "transcribir") || !strings.Contains(v, "descansos") {
			t.Errorf("llamada %d del Revisor sin guardas de incapacidad honesta o traza numérica", i)
		}
	}
	if !strings.Contains((*vistos)[0], "rutas exactas") {
		t.Error("buscaFalta no pide comprobar rutas exactas de carpetas/archivos")
	}
}

// resumenAgente debe correr sin razonamiento largo (evita 2–3 min de pensamiento al compactar).
func TestResumenAgenteSinRazonar(t *testing.T) {
	vistos, fin := modeloFalso(t, dice("- resumen corto"))
	defer fin()
	txt, err := resumenAgente(context.Background())("user: hola\nassistant: listo")
	if err != nil || txt != "- resumen corto" {
		t.Fatalf("resumenAgente: %q %v", txt, err)
	}
	if len(*vistos) != 1 || !strings.Contains((*vistos)[0], `"enable_thinking":false`) {
		t.Fatalf("resumenAgente activó thinking: %v", *vistos)
	}
}

// Borrar carpetas regenerables (__pycache__) o pruebas temporales no borra v.comprobado.
func TestRevisorIgnoraBorradoDeRegenerables(t *testing.T) {
	var v revisor
	v.vio(llamada2("escribir", `{"ruta":"libres.py"}`), "escribí libres.py")
	v.vio(llamada2("ejecutar", `{"comando":"python3 -m unittest"}`), "código de salida 0\nOK")
	for _, r := range []string{"__pycache__", "sub/.pytest_cache", "prueba_extra.py"} {
		v.vio(llamada2("borrar", `{"ruta":"`+r+`"}`), "borré "+r)
		if !v.comprobado {
			t.Fatalf("borrar %s limpió v.comprobado", r)
		}
	}
	v.vio(llamada2("borrar", `{"ruta":"libres.py"}`), "borré libres.py")
	if !v.comprobado {
		t.Fatal("borrar archivo en v.escritos se comporta igual que antes")
	}
	v.vio(llamada2("borrar", `{"ruta":"datos_usuario.csv"}`), "borré datos_usuario.csv")
	if v.comprobado {
		t.Fatal("borrar un archivo ajeno debe limpiar v.comprobado")
	}
}

// Llamadas auxiliares de un solo tiro (Revisor, resumenAgente, elige) mandan cache_prompt=false para no evictar el slot del agente.
func TestAuxiliaresNoContaminanCachePrompt(t *testing.T) {
	vistos, fin := modeloFalso(t,
		dice(`{"completo": false, "pedido": "crea a.txt", "falta": "falta"}`),
		dice(`{"prueba": "ok", "cierta": false}`),
		dice("- resumen"),
		dice("hola"),
	)
	defer fin()
	if _, _, err := revisaTrabajo(context.Background(), "crea a.txt", "A\tb.txt", "", "listo", nil); err != nil {
		t.Fatal(err)
	}
	if _, err := resumenAgente(context.Background())("user: x"); err != nil {
		t.Fatal(err)
	}
	if _, _, err := pideAgenteR(context.Background(), []*mensaje{{Role: "user", Content: "x"}}, nil, false, 0); err != nil {
		t.Fatal(err)
	}
	v := *vistos
	for i := 0; i < 3; i++ {
		if !strings.Contains(v[i], `"cache_prompt":false`) {
			t.Errorf("llamada auxiliar %d debe llevar cache_prompt=false: %s", i, v[i])
		}
	}
	if !strings.Contains(v[3], `"cache_prompt":true`) {
		t.Errorf("llamada principal debe conservar cache_prompt=true: %s", v[3])
	}
	// El Revisor acota su salida JSON a respRevisor (512) + pensarRevisor (1536) en vez de 8192+1536=9728.
	if !strings.Contains(v[0], `"max_tokens":512`) && !strings.Contains(v[0], `"max_tokens":2048`) {
		t.Errorf("revisor debe acotar max_tokens <= 2048: %s", v[0])
	}
}

// leeStreamAgente corta también un bucle de repetición en Delta.Content (sin tool calls).
func TestCortaBucleEnContent(t *testing.T) {
	var b strings.Builder
	bloque := "Repito exactamente la misma frase de cierre una y otra vez sin terminar nunca. "
	for i := 0; i < 60; i++ {
		fmt.Fprintf(&b, "data: {\"choices\":[{\"delta\":{\"content\":%q}}]}\n\n", bloque)
	}
	b.WriteString("data: [DONE]\n\n")
	cancelado := false
	c, _, _, _, _, err := leeStreamAgente(strings.NewReader(b.String()), func() { cancelado = true })
	if err != nil {
		t.Fatal(err)
	}
	if !cancelado {
		t.Fatalf("debió cortar el bucle repetitivo en Content (len=%d)", len(c))
	}
}

func TestCacheRAMAdaptativo(t *testing.T) {
	antes := ramDisponibleMiB
	defer func() { ramDisponibleMiB = antes }()
	ramDisponibleMiB = func() int { return 8192 }
	if g := cacheRAMMiB("Ternary-Bonsai-2.5-27B-Q2_0-mtp.gguf"); g != 1024 {
		t.Fatalf("con 8 GiB debe quedar en 1024, dio %d", g)
	}
	ramDisponibleMiB = func() int { return 48000 }
	if g := cacheRAMMiB("Ternary-Bonsai-2.5-27B-Q2_0-mtp.gguf"); g != 6144 {
		t.Fatalf("con 48 GiB y 27B debe subir a 6144, dio %d", g)
	}
	if g := cacheRAMMiB("Bonsai-4B.gguf"); g != 1024 {
		t.Fatalf("modelos chicos siguen en 1024, dio %d", g)
	}
}

// Comprobación determinista (0 ms) de archivos de salida pedidos por nombre exacto (p. ej. movimientos.csv vs movements.csv).
func TestArchivosQueFaltanDeterminista(t *testing.T) {
	e, _ := espacioPrueba(t)
	os.WriteFile(filepath.Join(e.Raiz, "foto.jpg"), []byte("x"), 0o644)
	p, err := e.Punto("antes")
	if err != nil {
		t.Skip(err)
	}
	os.Remove(filepath.Join(e.Raiz, "foto.jpg"))
	os.WriteFile(filepath.Join(e.Raiz, "movements.csv"), []byte("de,a\n"), 0o644)
	e.Punto("después")
	pedido := "Ordena foto.jpg en fotos/AAAA/MM/ como AAAA-MM-DD_NN.jpg, borra viejo.txt y deja movimientos.csv (por ejemplo ejemplo.csv)."
	faltan := e.archivosQueFaltan(pedido, p)
	if len(faltan) != 1 || faltan[0] != "movimientos.csv" {
		t.Fatalf("archivosQueFaltan=%v, se espera [movimientos.csv]", faltan)
	}
	os.WriteFile(filepath.Join(e.Raiz, "movimientos.csv"), []byte("de,a\n"), 0o644)
	e.Punto("arreglado")
	if faltan = e.archivosQueFaltan(pedido, p); len(faltan) != 0 {
		t.Fatalf("tras crear movimientos.csv aún faltan: %v", faltan)
	}
}
