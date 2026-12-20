// Endpoints y cola de tareas de expertos via trabajador Python (extraido de api/main.go).
package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"path/filepath"
	"strings"
	"sync"
	"time"
	"unicode"
)

// ---------- tareas (expertos via el trabajador) ----------
type tarea struct {
	mu                  sync.Mutex // Estado lo escribe la goroutine de la tarea y lo leen los eventos
	ID, Cliente, Estado string
	Resultado           json.RawMessage
	creada              time.Time
	listo               chan struct{}
}

var (
	tareas   = map[string]*tarea{}
	tareasMu sync.Mutex
	enTrab   = make(chan struct{}, TareasMax)
	enCola   = make(chan struct{}, ColaMax)
)

func (t *tarea) pon(e string)   { t.mu.Lock(); t.Estado = e; t.mu.Unlock() }
func (t *tarea) estado() string { t.mu.Lock(); defer t.mu.Unlock(); return t.Estado }

func nuevaTarea(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	if strings.HasPrefix(r.Header.Get("Content-Type"), "multipart/") {
		r.Body = http.MaxBytesReader(w, r.Body, 415<<20)
	}
	if err := r.ParseMultipartForm(32 << 20); err != nil && !errors.Is(err, http.ErrNotMultipart) {
		jsonResp(w, 400, map[string]string{"error": err.Error()})
		return
	}
	if r.MultipartForm != nil {
		defer r.MultipartForm.RemoveAll()
	}
	q := map[string]any{"cliente": cli, "texto": r.FormValue("texto")}
	if r.FormValue("experto") != "" && publico(r) {
		jsonResp(w, 403, map[string]string{"error": "la llamada directa a un experto solo esta disponible en local"})
		return
	}
	if e := r.FormValue("experto"); e != "" {
		q["experto"] = e
		var p map[string]any
		if err := json.Unmarshal([]byte(r.FormValue("params")), &p); err != nil {
			jsonResp(w, 400, map[string]string{"error": "params debe ser JSON"})
			return
		}
		q["params"] = p
	} else if strings.TrimSpace(r.FormValue("texto")) == "" {
		jsonResp(w, 400, map[string]string{"error": "falta texto (o experto + params)"})
		return
	}
	t := &tarea{ID: nuevoID(), Cliente: cli, Estado: "en cola", creada: time.Now(), listo: make(chan struct{})}
	pub := publico(r)
	q["id"] = t.ID
	if sb, code, err := guardaAdjuntos(r, cli, t.ID); err != nil {
		jsonResp(w, code, map[string]string{"error": paraUsuario(err.Error())})
		return
	} else if len(sb) > 0 {
		var rs []string
		for _, x := range sb {
			rs = append(rs, x.ruta)
		}
		q["adjuntos"] = rs
	}
	select {
	case enCola <- struct{}{}:
	default:
		w.Header().Set("Retry-After", "5")
		jsonResp(w, 429, map[string]string{"error": "cola llena, reintenta en unos segundos"})
		return
	}
	tareasMu.Lock()
	tareas[t.ID] = t
	tareasMu.Unlock()
	go func() {
		defer func() { <-enCola; close(t.listo) }()
		defer func() { // desde internet: sin el detalle interno de los errores (queda en registros/errores.jsonl); antes de avisar que esta listo
			if pub {
				t.Resultado = limpiaJSON(t.Resultado)
			}
		}()
		enTrab <- struct{}{}
		defer func() { <-enTrab }()
		t.pon("procesando")
		b, _ := json.Marshal(q)
		resp, err := cliHTTP.Post(*trabajador+"/tarea", "application/json", bytes.NewReader(b))
		if err != nil {
			t.Resultado, _ = json.Marshal(map[string]string{"error": "trabajador no disponible: " + err.Error()})
			t.pon("error")
			registra("errores.jsonl", map[string]any{"origen": "tareas", "cliente": t.Cliente, "tarea": t.ID, "texto": recorta(fmt.Sprint(q["texto"]), 600), "experto": q["experto"], "error": "trabajador no disponible: " + err.Error()})
			return
		}
		defer resp.Body.Close()
		t.Resultado, _ = io.ReadAll(resp.Body)
		t.pon(map[bool]string{true: "listo", false: "error"}[resp.StatusCode == 200])
		if resp.StatusCode != 200 {
			var r struct {
				Error     any
				Plan      any
				Respuesta struct{ Error any }
			}
			json.Unmarshal(t.Resultado, &r)
			e := r.Error
			if e == nil {
				e = r.Respuesta.Error
			}
			if e == nil {
				e = recorta(string(t.Resultado), 600)
			}
			registra("errores.jsonl", map[string]any{"origen": "tareas", "cliente": t.Cliente, "tarea": t.ID, "texto": recorta(fmt.Sprint(q["texto"]), 600), "experto": q["experto"], "params": q["params"], "plan": r.Plan, "error": e})
		}
	}()
	if r.URL.Query().Get("esperar") != "" { // modo sincrono (curl, scripts)
		<-t.listo
		w.Header().Set("Content-Type", "application/json")
		w.Write(t.Resultado)
		return
	}
	jsonResp(w, 202, map[string]string{"id": t.ID, "eventos": "/v1/tareas/" + t.ID + "/eventos"})
}

func limpiaNombre(n string) string {
	n = filepath.Base(strings.ReplaceAll(n, "\\", "/"))
	var b strings.Builder
	for _, ch := range n {
		if unicode.IsLetter(ch) || unicode.IsDigit(ch) || ch == '.' || ch == '_' || ch == '-' || ch == ' ' || ch == '(' || ch == ')' {
			b.WriteRune(ch)
		}
	}
	s := strings.TrimLeft(strings.TrimSpace(b.String()), ".")
	if s == "" {
		return "archivo"
	}
	if r := []rune(s); len(r) > 160 {
		ext := filepath.Ext(s)
		if er := []rune(ext); len(er) > 0 && len(er) <= 20 {
			s = string(r[:160-len(er)]) + ext
		} else {
			s = string(r[:160])
		}
	}
	return s
}

func buscaTarea(w http.ResponseWriter, r *http.Request) *tarea {
	tareasMu.Lock()
	t := tareas[r.PathValue("id")]
	tareasMu.Unlock()
	if t == nil || t.Cliente != cliente(r) {
		jsonResp(w, 404, map[string]string{"error": "no existe"})
		return nil
	}
	return t
}

func eventosTarea(w http.ResponseWriter, r *http.Request) {
	t := buscaTarea(w, r)
	if t == nil {
		return
	}
	s := nuevoSSE(w)
	tic := time.NewTicker(time.Second)
	defer tic.Stop()
	t0 := time.Now()
	s.evento("estado", map[string]string{"estado": t.estado()})
	for {
		select {
		case <-t.listo:
			s.evento("resultado", t.Resultado)
			s.evento("fin", map[string]any{"estado": t.estado(), "ms": time.Since(t.creada).Milliseconds()})
			return
		case <-tic.C:
			s.evento("estado", map[string]any{"estado": t.estado(), "s": int(time.Since(t0).Seconds())})
		case <-r.Context().Done():
			return
		}
	}
}

func verTarea(w http.ResponseWriter, r *http.Request) {
	if t := buscaTarea(w, r); t != nil {
		jsonResp(w, 200, map[string]any{"id": t.ID, "estado": t.estado(), "resultado": t.Resultado})
	}
}
