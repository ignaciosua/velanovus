package main

import (
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

var dirReg = flag.String("registros", filepath.Join(dirBase(), "registros"), "carpeta de los registros de turnos, errores y reportes")
var regMu sync.Mutex

// guardaTexto: los registros y el log pueden llevar trozos de mensajes y respuestas. Solo con las banderas de desarrollo: la instalación normal lo apaga (aplica)
var guardaTexto = true

// deTexto: un texto de la persona o del modelo, para el log
func deTexto(s string) string {
	if !guardaTexto {
		return fmt.Sprintf("(%d caracteres)", len(s))
	}
	return fmt.Sprintf("%.400q", s)
}

const VidaTurnos = 30 * 24 * time.Hour // los turnos de mas de 30 dias se borran (errores y reportes se quedan)

func registra(archivo string, o map[string]any) {
	if !guardaTexto {
		return
	}
	if cli, _ := o["cliente"].(string); cli != "" && noEntrena(cli) {
		o["entrenar"] = false
	}
	b, _ := json.Marshal(o) // sin datos personales (privacidad.go): ida y vuelta por JSON para llegar a cada texto
	var v map[string]any
	json.Unmarshal(b, &v)
	anonimizaJSON(v)
	v["t"] = time.Now().Format("2006-01-02 15:04:05")
	b, _ = json.Marshal(v)
	regMu.Lock()
	defer regMu.Unlock()
	os.MkdirAll(*dirReg, 0o755)
	f, err := os.OpenFile(filepath.Join(*dirReg, archivo), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		log.Print("registro: ", err)
		return
	}
	f.Write(append(b, '\n'))
	f.Close()
}

// contexto: los ultimos n mensajes visibles de la conversacion (llamadas a expertos como "usar_expertos(...)") y sus archivos
func (c *conversacion) contexto(n int) map[string]any {
	var ms []map[string]string
	for _, m := range c.Mensajes {
		if m.oculto {
			continue
		}
		t := m.Content
		if len(m.ToolCalls) > 0 {
			b, _ := json.Marshal(m.ToolCalls)
			t = "usar_expertos " + string(b)
		}
		ms = append(ms, map[string]string{"rol": m.Role, "texto": recorta(t, 400)})
	}
	if len(ms) > n {
		ms = ms[len(ms)-n:]
	}
	var as []string
	for _, a := range c.archivos() {
		as = append(as, fmt.Sprintf("#%d %s (%s, %s)", a.N, a.Nombre, a.Tipo, a.Origen))
	}
	return map[string]any{"mensajes": ms, "archivos": as, "turnos": c.Turnos}
}

// bitacora de un turno: sse.evento le pasa lo que va saliendo; al terminar el turno se escribe (y si hubo error, con contexto)
type bitacora struct {
	cliente, conv, mensaje        string
	adjuntos                      []string
	entendido                     any
	tarea, plan, err              string
	texto                         strings.Builder
	t0                            time.Time
	voz                           bool
	origen                        string // "sugerencia" si salio de un boton de siguiente paso
	totalMs                       any
	reintento                     bool
	entendidoFallido              any
	estados                       []string
	colaMs, primerMs, resultadoMs int64
}

func (b *bitacora) fallo(d decision, p string) {
	b.reintento, b.entendidoFallido = true, b.entendido
	b.tarea, _ = d.res["id"].(string)
	b.plan, _ = d.res["plan"].(string)
	if p != "vacio" {
		b.err = p
	}
}

func (b *bitacora) evento(nombre string, dato any) {
	if (nombre == "token" || nombre == "resultado") && b.primerMs == 0 {
		b.primerMs = max(1, time.Since(b.t0).Milliseconds())
	}
	if nombre == "resultado" && b.resultadoMs == 0 {
		b.resultadoMs = max(1, time.Since(b.t0).Milliseconds())
	}
	switch nombre {
	case "entendido":
		b.entendido = dato
	case "estado":
		if m, ok := dato.(map[string]string); ok && len(b.estados) < 8 && (len(b.estados) == 0 || b.estados[len(b.estados)-1] != m["estado"]) {
			b.estados = append(b.estados, m["estado"])
		}
	case "token":
		if s, ok := dato.(string); ok && b.texto.Len() < 2000 {
			b.texto.WriteString(s)
		}
	case "error":
		if m, ok := dato.(map[string]string); ok {
			b.err = m["error"]
		}
	case "fin":
		if m, ok := dato.(map[string]any); ok {
			b.totalMs = m["total_ms"]
		}
	case "resultado":
		var r map[string]any
		switch x := dato.(type) {
		case json.RawMessage:
			json.Unmarshal(x, &r)
		case map[string]any:
			r = x
		}
		b.tarea, _ = r["id"].(string)
		b.plan, _ = r["plan"].(string)
		if e, ok := r["error"]; ok && e != nil {
			b.err = fmt.Sprint(e)
		} else if m, ok := r["respuesta"].(map[string]any); ok && m["error"] != nil {
			b.err = fmt.Sprint(m["error"])
		}
	}
}

// origenValido: solo valores conocidos llegan al registro (el campo viene del navegador)
func origenValido(s string) string {
	if s == "sugerencia" {
		return s
	}
	return ""
}

func (b *bitacora) escribe(c *conversacion, detenido bool) {
	o := map[string]any{"cliente": b.cliente, "conversacion": b.conv, "turno": c.Turnos, "mensaje": recorta(b.mensaje, 600), "adjuntos": b.adjuntos,
		"entendido": b.entendido, "tarea": b.tarea, "plan": b.plan, "respuesta": recorta(b.texto.String(), 600), "ms": time.Since(b.t0).Milliseconds()}
	if b.voz {
		o["voz"] = true // llego por el microfono (modo voz)
	}
	if b.origen != "" {
		o["origen"] = b.origen // el mensaje salio de un boton de sugerencia (para medir si sirven)
	}
	if len(b.estados) > 0 {
		o["estados"] = b.estados
	}
	if detenido {
		o["detenido"] = true
	}
	for k, v := range map[string]int64{"cola_ms": b.colaMs, "primer_ms": b.primerMs, "resultado_ms": b.resultadoMs} {
		if v > 0 {
			o[k] = v
		}
	}
	if b.reintento {
		o["reintento"], o["entendido_fallido"] = true, b.entendidoFallido
	}
	if b.err != "" && !detenido {
		o["error"] = b.err
	}
	registra("turnos-"+time.Now().Format("2006-01-02")+".jsonl", o)
	if b.err != "" && !detenido {
		o["contexto"] = c.contexto(10)
		registra("errores.jsonl", o)
	}
}

func reporte(w http.ResponseWriter, r *http.Request) {
	var q struct{ Conversacion, Comentario string }
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "JSON invalido"})
		return
	}
	cli := cliente(r)
	convsMu.Lock()
	c := convs[q.Conversacion]
	convsMu.Unlock()
	if c == nil || c.Cliente != cli {
		jsonResp(w, 404, map[string]string{"error": "no existe la conversacion"})
		return
	}
	c.mu.Lock()
	ctx := c.contexto(12)
	c.mu.Unlock()
	registra("reportes.jsonl", map[string]any{"cliente": cli, "conversacion": c.ID, "comentario": recorta(q.Comentario, 1000), "contexto": ctx})
	jsonResp(w, 200, map[string]bool{"ok": true})
}

func limpiaRegistros(vida time.Duration) {
	viejos, _ := filepath.Glob(filepath.Join(*dirReg, "turnos-*.jsonl"))
	for _, f := range viejos {
		if st, err := os.Stat(f); err == nil && time.Since(st.ModTime()) > vida {
			os.Remove(f)
		}
	}
	corte := time.Now().Add(-vida).Format("2006-01-02 15:04:05")
	fs, _ := filepath.Glob(filepath.Join(*dirReg, "*.jsonl"))
	regMu.Lock()
	for _, f := range fs {
		filtraLineas(f, func(l string) bool {
			var o struct{ T string }
			return json.Unmarshal([]byte(l), &o) != nil || o.T == "" || o.T >= corte // sin fecha legible: se queda (no se adivina)
		})
	}
	regMu.Unlock()
	mems, _ := filepath.Glob(filepath.Join(*dirAPI, "*", "memoria", "LOG.txt"))
	for _, f := range mems {
		dir := filepath.Dir(f)
		mu := candado(dir)
		mu.Lock()
		m := cargaDir(dir)
		for i, n := range m.notas {
			if n.Texto != "" && n.T < corte[:10] {
				m.borra(i)
			}
		}
		mu.Unlock()
	}
}

func calificacion(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Conversacion, Mid, Comentario string
		Valor                         int
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<14)).Decode(&q) != nil || q.Valor < -1 || q.Valor > 1 || q.Mid == "" {
		jsonResp(w, 400, map[string]string{"error": "calificacion invalida"})
		return
	}
	cli := cliente(r)
	convsMu.Lock()
	c := convs[q.Conversacion]
	convsMu.Unlock()
	if c == nil || c.Cliente != cli {
		jsonResp(w, 404, map[string]string{"error": "no existe la conversacion"})
		return
	}
	preg, resp := "", ""
	c.mu.Lock()
	for i, m := range c.Mensajes {
		if m.uid != q.Mid {
			continue
		}
		resp = m.Content
		for j := i - 1; j >= 0; j-- {
			if c.Mensajes[j].Role == "user" {
				preg = c.Mensajes[j].Content
				break
			}
		}
		break
	}
	c.mu.Unlock()
	if resp == "" && preg == "" {
		jsonResp(w, 404, map[string]string{"error": "no existe la respuesta"})
		return
	}
	registra("calificaciones.jsonl", map[string]any{"cliente": cli, "conversacion": c.ID, "mid": q.Mid, "valor": q.Valor,
		"comentario": recorta(q.Comentario, 500), "pregunta": recorta(preg, 500), "respuesta": recorta(resp, 1500)})
	jsonResp(w, 200, map[string]bool{"ok": true})
}

// errorCliente: errores de JavaScript que vio la página; quedan solo en los registros de este equipo
func errorCliente(w http.ResponseWriter, r *http.Request) {
	var q struct {
		M, D, UA string
		S        int
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 2048)).Decode(&q) != nil || strings.TrimSpace(q.M) == "" {
		jsonResp(w, 400, map[string]string{"error": "error invalido"})
		return
	}
	registra("errores_cliente.jsonl", map[string]any{"cliente": cliente(r), "m": recorta(q.M, 300), "d": recorta(q.D, 160), "ua": recorta(q.UA, 160), "s": max(0, min(q.S, 86400*7))})
	w.WriteHeader(204)
}
