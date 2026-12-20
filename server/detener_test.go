package main

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

func TestConsultaDetenidaNoMandaNada(t *testing.T) {
	var llamadas atomic.Int32
	w := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { llamadas.Add(1); w.Write([]byte(`{}`)) }))
	defer w.Close()
	viejo := *trabajador
	*trabajador = w.URL
	defer func() { *trabajador = viejo }()
	ctx, cancela := context.WithCancel(context.Background())
	cancela()
	if d := consulta(ctx, "ana", "x", "hola", "", nil, true, false); d.err == nil {
		t.Fatal("una consulta detenida debe devolver error")
	}
	for i := 0; i < cap(enTrab); i++ {
		enTrab <- struct{}{}
	}
	ctx2, cancela2 := context.WithCancel(context.Background())
	listo := make(chan decision)
	go func() { listo <- consulta(ctx2, "ana", "x", "hola", "", nil, true, false) }()
	time.Sleep(50 * time.Millisecond)
	cancela2()
	select {
	case d := <-listo:
		if d.err == nil {
			t.Fatal("sin error tras detener")
		}
	case <-time.After(2 * time.Second):
		t.Fatal("la consulta siguio esperando turno tras «Detener»")
	}
	for i := 0; i < cap(enTrab); i++ {
		<-enTrab
	}
	if n := llamadas.Load(); n != 0 {
		t.Fatalf("el trabajador recibio %d llamadas de consultas detenidas", n)
	}
}

// chatEnCola: llena los lugares del chat, manda un turno y devuelve su conversacion cuando ya espera en la cola.
func chatEnCola(t *testing.T, srv *httptest.Server, ctx context.Context) (string, chan struct{}) {
	for i := 0; i < cap(chats); i++ {
		chats <- struct{}{}
	}
	fin := make(chan struct{})
	b, _ := json.Marshal(map[string]any{"mensaje": "hola", "max_tokens": 64})
	q, _ := http.NewRequestWithContext(ctx, "POST", srv.URL+"/v1/chat", bytes.NewReader(b))
	q.Header.Set("X-Cliente", "ana")
	go func() {
		defer close(fin)
		if r, err := http.DefaultClient.Do(q); err == nil {
			buf := make([]byte, 4096)
			for {
				if _, err := r.Body.Read(buf); err != nil {
					break
				}
			}
			r.Body.Close()
		}
	}()
	var id string
	for i := 0; i < 200 && id == ""; i++ {
		time.Sleep(10 * time.Millisecond)
		detenciones.Range(func(k, _ any) bool { id = k.(string); return false })
	}
	if id == "" {
		t.Fatal("el turno no se registro para «Detener» antes de la cola")
	}
	return id, fin
}

func liberaChats() {
	for i := 0; i < cap(chats); i++ {
		select {
		case <-chats:
		default:
		}
	}
}

func turnosDe(t *testing.T) []map[string]any {
	b, _ := os.ReadFile(filepath.Join(*dirReg, "turnos-"+time.Now().Format("2006-01-02")+".jsonl"))
	var r []map[string]any
	for _, l := range strings.Split(strings.TrimSpace(string(b)), "\n") {
		var m map[string]any
		if json.Unmarshal([]byte(l), &m) == nil {
			r = append(r, m)
		}
	}
	return r
}

func TestDetenerEnColaQuedaRegistrado(t *testing.T) {
	var llm atomic.Int32
	l := llmFalso(t)
	defer l.Close()
	cuenta := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/v1/chat/completions" {
			llm.Add(1)
		}
		q, _ := http.NewRequest(r.Method, l.URL+r.URL.Path, r.Body)
		resp, err := http.DefaultClient.Do(q)
		if err != nil {
			return
		}
		defer resp.Body.Close()
		buf := new(bytes.Buffer)
		buf.ReadFrom(resp.Body)
		w.Write(buf.Bytes())
	}))
	defer cuenta.Close()
	*llmURL = cuenta.URL
	w := trabajadorFalso()
	defer w.Close()
	*trabajador, *dirReg = w.URL, t.TempDir()
	tokSistema = tokens(sistema)
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	defer liberaChats()
	id, fin := chatEnCola(t, srv, context.Background())
	q, _ := http.NewRequest("POST", srv.URL+"/v1/conversaciones/"+id+"/detener", nil)
	q.Header.Set("X-Cliente", "ana")
	if r, err := http.DefaultClient.Do(q); err != nil || r.StatusCode != 200 {
		t.Fatalf("detener: %v %v", r, err)
	}
	select {
	case <-fin:
	case <-time.After(3 * time.Second):
		t.Fatal("el turno detenido siguio esperando lugar en la cola")
	}
	if n := llm.Load(); n != 0 {
		t.Fatalf("un turno detenido en la cola llamo %d veces al LLM", n)
	}
	tu := turnosDe(t)
	if len(tu) != 1 || tu[0]["detenido"] != true {
		t.Fatalf("la detencion no quedo registrada: %v", tu)
	}
}

func TestCorteDeRedTerminaYGuardaUnaVez(t *testing.T) {
	l := llmFalso(t)
	defer l.Close()
	*llmURL = l.URL
	w := trabajadorFalso()
	defer w.Close()
	*trabajador, *dirReg, *dirAPI = w.URL, t.TempDir(), t.TempDir()
	tokSistema = tokens(sistema)
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	ctx, corta := context.WithCancel(context.Background())
	id, fin := chatEnCola(t, srv, ctx)
	corta() // el celular pierde la red mientras espera
	<-fin
	liberaChats()
	var c *conversacion
	for i := 0; i < 300; i++ { // termina sola en segundo plano
		time.Sleep(10 * time.Millisecond)
		if _, ok := detenciones.Load(id); !ok {
			convsMu.Lock()
			c = convs[id]
			convsMu.Unlock()
			break
		}
	}
	if c == nil {
		t.Fatal("el turno no termino tras el corte de red")
	}
	tu := turnosDe(t)
	if len(tu) != 1 || tu[0]["detenido"] != nil {
		t.Fatalf("un corte de red no es «Detener» y el turno va una sola vez: %v", tu)
	}
	c.mu.Lock()
	n := 0
	for _, m := range c.Mensajes {
		if m.Role == "assistant" && strings.TrimSpace(fmt.Sprint(m.Content)) != "" {
			n++
		}
	}
	c.mu.Unlock()
	if n != 1 {
		t.Fatalf("la respuesta debe guardarse una vez, hay %d", n)
	}
}

func TestTiemposPorEtapaEnLaBitacora(t *testing.T) {
	l := llmFalso(t)
	defer l.Close()
	*llmURL = l.URL
	w := trabajadorFalso()
	defer w.Close()
	*trabajador, *dirReg = w.URL, t.TempDir()
	tokSistema = tokens(sistema)
	srv := httptest.NewServer(rutas())
	defer srv.Close()
	pideChat(t, srv, "ana", "", "hola")
	tu := turnosDe(t)
	if len(tu) != 1 {
		t.Fatal(tu)
	}
	p, _ := tu[0]["primer_ms"].(float64)
	ms, _ := tu[0]["ms"].(float64)
	if p <= 0 || p > ms+1 {
		t.Fatalf("primer_ms %v con ms %v", tu[0]["primer_ms"], ms)
	}
}
