package main

// Encargos: el trabajo del agente vive aquí, no en la página. Se puede cerrar y volver; sigue hasta terminar, se
// detiene solo si se atora, y si Velanovus se reinicia lo retoma (en modo auto) desde el último paso completo.
//   GET  /v1/agente/encargo?sesion=&desde=   los eventos desde el número dado, y los que vayan llegando (SSE)
//   POST /v1/agente/detener {sesion}

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"
)

const (
	pasosAgente     = 200           // tope de seguridad; lo normal es que lo detengan el atorón o el tiempo
	duracionEncargo = 3 * time.Hour // sin contar lo que espere a la persona
	guardaEncargo   = 10 * time.Minute
	maxReinicios    = 3
)

type eventoEncargo struct {
	nombre string
	dato   []byte
}

type encargo struct {
	mu       sync.Mutex
	eventos  []eventoEncargo
	cambio   chan struct{} // se cierra y se renueva con cada evento
	fin      bool
	mirando  int // páginas o terminales conectadas
	cancela  context.CancelFunc
	carpeta  string
	esperado time.Duration // lo que lleva esperando respuestas
}

var encargos sync.Map // cliente + ":" + sesión -> *encargo

func (x *encargo) evento(nombre string, dato any) {
	b, _ := json.Marshal(dato)
	x.mu.Lock()
	x.eventos = append(x.eventos, eventoEncargo{nombre, b})
	close(x.cambio)
	x.cambio = make(chan struct{})
	solo := x.mirando == 0
	x.mu.Unlock()
	if p, ok := dato.(map[string]any); ok && solo && nombre == "paso" && p["estado"] == "pregunta" {
		go avisaSistema("Velanovus necesita una respuesta", filepath.Base(x.carpeta))
	}
}

func (x *encargo) termina() {
	x.mu.Lock()
	x.fin = true
	close(x.cambio)
	x.cambio = make(chan struct{})
	solo := x.mirando == 0
	x.mu.Unlock()
	if solo {
		go avisaSistema("Velanovus terminó", filepath.Base(x.carpeta))
	}
}

// sigue manda los eventos desde el número n hasta que el encargo termine o la página se vaya (el encargo no se entera).
func (x *encargo) sigue(w http.ResponseWriter, r *http.Request, n int) {
	x.mu.Lock()
	x.mirando++
	x.mu.Unlock()
	defer func() { x.mu.Lock(); x.mirando--; x.mu.Unlock() }()
	s := nuevoSSE(w)
	for {
		x.mu.Lock()
		evs, fin, cambio := x.eventos[min(n, len(x.eventos)):], x.fin, x.cambio
		x.mu.Unlock()
		for _, e := range evs {
			s.evento(e.nombre, json.RawMessage(e.dato))
		}
		n += len(evs)
		if fin && len(evs) == 0 {
			return
		}
		if len(evs) > 0 {
			continue
		}
		select {
		case <-cambio:
		case <-r.Context().Done():
			return
		}
	}
}

// empiezaEncargo corre el turno aparte; ok=false si esa conversación ya está trabajando.
func empiezaEncargo(e *Espacio, cli, sesion string, hist []*mensaje, reinicios int) (*encargo, bool) {
	ctx, cancela := context.WithCancel(context.Background())
	x := &encargo{cambio: make(chan struct{}), cancela: cancela, carpeta: e.Raiz}
	clave := cli + ":" + sesion
	if v, hay := encargos.LoadOrStore(clave, x); hay {
		y := v.(*encargo)
		y.mu.Lock()
		fin := y.fin
		y.mu.Unlock()
		if !fin || !encargos.CompareAndSwap(clave, v, x) {
			cancela()
			return y, false
		}
	}
	e.ctx, e.encargo = ctx, x
	e.guarda = func(ms []*mensaje) {
		guardaSesion(e.Raiz, sesion, ms, &encargoVivo{Cliente: cli, Modo: e.Modo, Reinicios: reinicios})
	}
	go func() {
		defer cancela()
		ms := hist
		defer func() {
			if p := recover(); p != nil {
				log.Printf("encargo: %v", p)
				x.evento("error", map[string]string{"error": "error interno del agente"})
			}
			guardaSesion(e.Raiz, sesion, ms, nil)
			x.evento("fin", map[string]any{"mensajes": ms, "sesion": sesion, "punto": e.primerPunto})
			x.termina()
			time.AfterFunc(guardaEncargo, func() { encargos.CompareAndDelete(clave, x) })
		}()
		e.guarda(ms)
		var err error
		if ms, err = turnoAgente(ctx, e, cli, hist, x.evento); err != nil && ctx.Err() == nil {
			x.evento("error", map[string]string{"error": err.Error()})
		}
	}()
	return x, true
}

func encargoHTTP(w http.ResponseWriter, r *http.Request) {
	v, ok := encargos.Load(cliente(r) + ":" + r.URL.Query().Get("sesion"))
	if !ok {
		jsonResp(w, 404, map[string]string{"error": "ese trabajo ya no está en marcha"})
		return
	}
	n, _ := strconv.Atoi(r.URL.Query().Get("desde"))
	v.(*encargo).sigue(w, r, max(n, 0))
}

func detenerAgenteHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct{ Sesion string }
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "petición inválida"})
		return
	}
	if v, ok := encargos.Load(cliente(r) + ":" + q.Sesion); ok {
		v.(*encargo).cancela()
	}
	jsonResp(w, 200, map[string]bool{"ok": true})
}

func trabajando(cli, sesion string) bool {
	v, ok := encargos.Load(cli + ":" + sesion)
	if !ok {
		return false
	}
	x := v.(*encargo)
	x.mu.Lock()
	defer x.mu.Unlock()
	return !x.fin
}

// retomaEncargos (al arrancar, con el modelo ya listo): lo que estaba en marcha sigue, si la carpeta aún lo permite
// en modo auto; lo demás queda como conversación guardada. Uno que ya se cortó varias veces no se vuelve a intentar.
func retomaEncargos() {
	c, err := cargaAgente(rutaAgente)
	if err != nil || webAPI != "" {
		return
	}
	for _, k := range c.Carpetas {
		e, err := c.espacio(k)
		if err != nil {
			continue
		}
		fs, _ := filepath.Glob(filepath.Join(dirSesiones(e.Raiz), "*.json"))
		for _, f := range fs {
			id := strings.TrimSuffix(filepath.Base(f), ".json")
			s, err := cargaSesion(e.Raiz, id)
			if err != nil || s.Vivo == nil {
				continue
			}
			v := *s.Vivo
			if k.Modo != ModoAuto || v.Modo != ModoAuto || v.Reinicios >= maxReinicios || time.Since(s.Actualizada) > 24*time.Hour {
				guardaSesion(e.Raiz, id, s.Mensajes, nil)
				continue
			}
			uno := *e
			uno.Modo = ModoAuto
			log.Printf("agente: retomo un encargo en %s", e.Raiz)
			empiezaEncargo(&uno, v.Cliente, id, s.Mensajes, v.Reinicios+1)
		}
	}
}

// --- el turno ---

const marcaVelanovus = "[Velanovus] " // lo que el servidor le dice al modelo en nombre propio: la página no lo muestra

func propio(m *mensaje) bool { return m.Role == "user" && strings.HasPrefix(m.Content, marcaVelanovus) }

// turnoAgente trabaja hasta terminar. Se detiene antes si se atora (repite lo mismo, o solo hay errores), si llega al
// tope de tiempo o si la persona lo para. Antes de terminar comprueba (agente_revisor.go). Devuelve la conversación
// completa, sin el mensaje de sistema, para el siguiente turno.
func turnoAgente(ctx context.Context, e *Espacio, cli string, hist []*mensaje, evento func(string, any)) ([]*mensaje, error) {
	e.ponHabilidades(ultimoPedido(hist))
	sis := promptAgente(e) + textoHabilidades(e.habs, e.habTotal) + textoLecciones(e, ultimoPedido(hist))
	if m := textoMemoria(cli); m != "" { // el encabezado del chat dice "úsalo para contestar"; el agente tiene que aplicarlo al trabajar
		sis += "\n\n" + strings.Replace(m, encabezadoMemoria, "Lo que sabes del usuario y cómo quiere que trabajes. Aplícalo en lo que hagas (archivos, código, respuestas), como las reglas del proyecto:", 1)
	}
	ms := append([]*mensaje{{Role: "system", Content: sis}}, hist...)
	if len(hist) == 1 && instruccionesProyecto(e) != "" {
		evento("contexto", map[string]string{"archivo": "AGENTS.md"})
	}
	tools := herramientasAgente(e, memActiva(cli))
	at, mo := atoron{}, momentos{}
	rev := revisor{pedido: ultimoPedido(hist)}
	t0 := time.Now()
	alto := ""
	for paso := 0; ; paso++ {
		if ctx.Err() != nil {
			return ms[1:], ctx.Err()
		}
		esperado := time.Duration(0)
		if e.encargo != nil {
			esperado = e.encargo.esperado
		}
		if paso >= pasosAgente || time.Since(t0)-esperado > duracionEncargo {
			alto = "Llegué al tope de trabajo de un encargo."
		}
		if alto != "" { // que lo cuente él, sin herramientas; si no puede, basta el motivo
			pide := append(ms[:len(ms):len(ms)], &mensaje{Role: "user", Content: marcaVelanovus + alto + " Ya no uses herramientas: di en pocas frases qué quedó hecho, qué falta y qué necesitarías."})
			txt, _, err := pideAgente(ctx, pide, nil)
			if err != nil || strings.TrimSpace(txt) == "" {
				txt = alto
			}
			ms = append(ms, &mensaje{Role: "assistant", Content: txt})
			evento("texto", map[string]string{"texto": txt})
			evento("alto", map[string]string{"motivo": alto})
			return ms[1:], nil
		}
		var resumio bool
		if ms, resumio = compactaAgente(ctx, ms, resumenAgente(ctx)); resumio {
			evento("compactado", map[string]string{"texto": "Resumí lo anterior de esta conversación para no llenar la memoria del modelo."})
			if e.plan != "" { // el plan no depende de lo que recuerde el resumen
				ms = append(ms, &mensaje{Role: "user", Content: marcaVelanovus + "Tu plan va así:\n" + e.plan + "\nSigue con lo que falta."})
			}
		}
		txt, lls, err := pideAgente(ctx, ms, tools)
		if err != nil {
			return ms[1:], err
		}
		if len(lls) == 0 {
			if nota := e.preguntaPendientes(ctx, cli, evento); nota != "" { // lo que quedó esperando a la persona, junto
				if strings.Contains(nota, noAprobado) {
					rev.negado = append(rev.negado, corta(nota, 1500))
				}
				ms = append(ms, &mensaje{Role: "assistant", Content: txt}, &mensaje{Role: "user", Content: marcaVelanovus + nota})
				continue
			}
			if nota := rev.revisa(ctx, e, ms, txt, evento); nota != "" {
				ms = append(ms, &mensaje{Role: "assistant", Content: txt}, &mensaje{Role: "user", Content: marcaVelanovus + nota})
				continue
			}
			ms = append(ms, &mensaje{Role: "assistant", Content: txt})
			evento("texto", map[string]string{"texto": txt})
			aprendeEncargo(e, rev, at)
			return ms[1:], nil
		}
		var tcs []any
		for i := range lls {
			if lls[i].Type == "" {
				lls[i].Type = "function"
			}
			if lls[i].ID == "" {
				lls[i].ID = "l" + idPaso()
			}
			tcs = append(tcs, lls[i])
		}
		ms = append(ms, &mensaje{Role: "assistant", Content: txt, ToolCalls: tcs})
		consejo, momento := "", ""
		for _, l := range lls {
			res := hazPaso(ctx, e, cli, l, evento)
			rev.vio(l, res)
			if m := mo.vio(l, res); m != "" {
				momento = m
			}
			var c string
			if c, alto = at.vio(l.Function.Name+l.Function.Arguments, res); c != "" {
				consejo = c
			}
			ms = append(ms, &mensaje{Role: "tool", ToolCallID: l.ID, Content: res})
		}
		if consejo != "" && alto == "" {
			ms = append(ms, &mensaje{Role: "user", Content: marcaVelanovus + consejo})
			evento("atoron", map[string]string{"texto": consejo})
		}
		if nombre, nota := mo.guia(e, momento); nota != "" && alto == "" {
			ms = append(ms, &mensaje{Role: "user", Content: marcaVelanovus + nota})
			evento("guia", map[string]string{"nombre": nombre, "porque": porMomento[momento]})
		}
		if e.guarda != nil && ctx.Err() == nil { // un paso completo: desde aquí se puede retomar
			e.guarda(ms[1:])
		}
	}
}

// atoron: ¿avanza? Repetir la misma llamada con el mismo resultado, o fallar y fallar, no es avanzar.
type atoron struct {
	veces   map[string]int
	errores int // seguidos
	total   int // consejos dados
}

func falloPaso(res string) bool {
	return strings.HasPrefix(res, "error:") || strings.HasPrefix(res, "código de salida ") && !strings.HasPrefix(res, "código de salida 0")
}

func (a *atoron) vio(llamada, res string) (consejo, alto string) {
	if a.veces == nil {
		a.veces = map[string]int{}
	}
	k := llamada + "\x00" + res
	a.veces[k]++
	if falloPaso(res) {
		a.errores++
	} else {
		a.errores = 0
	}
	switch n := a.veces[k]; {
	case n >= 5 || a.errores >= 12:
		return "", "No estoy avanzando: probé varias veces y el resultado es el mismo."
	case n == 3:
		a.total++
		return "Ya hiciste esto 3 veces con el mismo resultado. No lo repitas: prueba otro camino, o termina y di qué falta.", ""
	case a.errores > 0 && a.errores%4 == 0:
		a.total++
		return fmt.Sprintf("Van %d errores seguidos. Detente un momento: vuelve a leer lo que falló, piensa en otra causa y cambia de estrategia.", a.errores), ""
	}
	return "", ""
}

// --- lo que espera a la persona ---

type pendiente struct {
	llamada llamadaLLM
	accion  string
}

// preguntaPendientes: en modo auto, lo que necesitaba permiso se dejó para el final; aquí se pregunta todo.
// Devuelve qué pasó con cada cosa, para que el modelo siga ("" si no había nada).
func (e *Espacio) preguntaPendientes(ctx context.Context, cli string, evento func(string, any)) string {
	ps := e.pendientes
	if len(ps) == 0 {
		return ""
	}
	e.pendientes, e.preguntaYa = nil, true
	defer func() { e.preguntaYa = false }()
	var b strings.Builder
	b.WriteString("Le pregunté al usuario lo que estaba pendiente:\n")
	for _, p := range ps {
		fmt.Fprintf(&b, "- %s\n  resultado: %s\n", p.accion, corta(hazPaso(ctx, e, cli, p.llamada, evento), 1500))
	}
	b.WriteString("Si con eso falta algo, hazlo; si no, termina y di qué hiciste.")
	return b.String()
}

// --- expertos como herramienta ---

// experto: le pide al orquestador un trabajo (transcribir, traducir, leer un PDF, una imagen…) con archivos de la
// carpeta. Recibe copias y deja lo que genera como archivos nuevos: nunca pisa uno que ya existe.
func (e *Espacio) experto(cli, pedido string, archivos []string, red bool) (string, error) {
	if strings.TrimSpace(pedido) == "" {
		return "", fmt.Errorf("falta el pedido")
	}
	id := nuevoID()
	base := filepath.Join(dirCliente(cli), "tareas", id)
	if err := os.MkdirAll(filepath.Join(base, "de"), 0o700); err != nil {
		return "", err
	}
	defer os.RemoveAll(base)
	adj := []string{}
	for _, a := range archivos {
		if a = strings.TrimSpace(a); a == "" {
			continue
		}
		r, err := e.ruta(a)
		if err != nil {
			return "", err
		}
		st, err := os.Stat(r)
		if err != nil || !st.Mode().IsRegular() || st.Size() > 400<<20 {
			return "", fmt.Errorf("%s no es un archivo que pueda usar un experto", a)
		}
		f, err := os.Open(r)
		if err != nil {
			return "", err
		}
		d := filepath.Join(base, "de", limpiaNombre(filepath.Base(r)))
		err = copiaAdjunto(d, f, st.Size())
		f.Close()
		if err != nil {
			return "", err
		}
		adj = append(adj, d)
	}
	b, _ := json.Marshal(map[string]any{"id": id, "cliente": cli, "texto": pedido, "adjuntos": adj, "sin_red": !red})
	ctx := e.ctx
	if ctx == nil {
		ctx = context.Background()
	}
	resp, err := postCtx(ctx, *trabajador+"/tarea", b)
	if err != nil {
		return "", fmt.Errorf("los expertos no contestan: %v", err)
	}
	defer resp.Body.Close()
	var r struct {
		Error     string
		Respuesta json.RawMessage
	}
	if err := json.NewDecoder(resp.Body).Decode(&r); err != nil {
		return "", fmt.Errorf("respuesta ilegible del experto: %v", err)
	}
	if r.Error != "" {
		return "", fmt.Errorf("%s", r.Error)
	}
	res := string(r.Respuesta)
	var suelta string
	if json.Unmarshal(r.Respuesta, &suelta) == nil {
		res = suelta
	}
	res = strings.ReplaceAll(res, "/v1/archivos/"+filepath.Base(dirCliente(cli))+"/tareas/"+id+"/", "")
	hechos := []string{}
	filepath.WalkDir(base, func(f string, d os.DirEntry, err error) error {
		if err != nil {
			return nil
		}
		if d.IsDir() {
			if f == filepath.Join(base, "de") {
				return filepath.SkipDir
			}
			return nil
		}
		b, err := os.ReadFile(f) // ponytail: entero en RAM; los resultados de los expertos son de cientos de MB como mucho
		if err != nil || !d.Type().IsRegular() {
			return nil
		}
		nom := d.Name()
		dest, err := e.paraCambiar(nom)
		for i := 2; err == nil; i++ {
			if _, x := os.Lstat(dest); x != nil {
				break
			}
			ext := filepath.Ext(nom)
			dest, err = e.paraCambiar(fmt.Sprintf("%s-%d%s", strings.TrimSuffix(nom, ext), i, ext))
		}
		if err == nil && escribeAtomico(dest, b) == nil {
			hechos = append(hechos, e.rel(dest))
		}
		return nil
	})
	if len(hechos) > 0 {
		res += "\narchivos creados en la carpeta: " + strings.Join(hechos, ", ")
	}
	return corta(res, maxSalida), nil
}
