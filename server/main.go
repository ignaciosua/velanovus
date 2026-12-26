package main

import (
	"bufio"
	"bytes"
	"context"
	"crypto/rand"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"io/fs"
	"log"
	"math"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

//go:embed ui
var uiFS embed.FS

var (
	escucha     = flag.String("escucha", "127.0.0.1:8090", "direccion o direcciones separadas por coma (solo este equipo por defecto)")
	trabajador  = flag.String("trabajador", "http://127.0.0.1:8099", "trabajador Python")
	codigoLocal = flag.Bool("ejecuta_codigo", false, "SOLO LOCAL: deja que el chat ejecute Python (experto ejecuta_codigo); en produccion apagado: solo HTML/JS en el navegador")
	llmURL      = flag.String("llm", "http://127.0.0.1:8098", "llama-server del generalista")
	llmAuxURL   = flag.String("llm_aux", os.Getenv("VELANOVUS_LLM_AUX"), "LLM auxiliar opcional en loopback para memoria/resumenes con fallback a -llm")
	dirAPI      = flag.String("dir", filepath.Join(dirBase(), "clientes"), "carpeta de los clientes")
)

var ContextoMax = func() int {
	if n, err := strconv.Atoi(os.Getenv("CONTEXTO_MAX")); err == nil && n >= 4096 {
		return n
	}
	return 8192
}()

const (
	Aviso      = 0.80 // la barra avisa desde aqui
	Conserva   = 4    // mensajes completos que quedan tras compactar
	ChatsMax   = 32   // conversaciones generando a la vez (= hilos de llama-server)
	TareasMax  = 64   // tareas en el trabajador a la vez (= su lote maximo)
	ColaMax    = 256
	VidaTarea  = time.Hour
	MensajeMax = 16000 // caracteres por mensaje de chat (~5k tokens)
)

// Tamano maximo de subida por tipo (bytes); el trabajador ademas recorta duracion de audio y pixeles
var subidaMax = map[string]int64{"imagen": 20 << 20, "audio": 400 << 20, "video": 300 << 20, "documento": 50 << 20, "modelo3d": 50 << 20, "otro": 50 << 20}

func tipoArchivo(nombre string) string {
	switch strings.ToLower(filepath.Ext(nombre)) {
	case ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif":
		return "imagen"
	case ".wav", ".mp3", ".flac", ".ogg", ".m4a", ".opus", ".aac", ".wma", ".amr", ".awb", ".3gp", ".3ga", ".caf", ".aif", ".aiff", ".weba":
		return "audio"
	case ".mp4", ".mkv", ".webm", ".mov", ".avi":
		return "video"
	case ".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".txt", ".md", ".html", ".csv", ".json", ".py":
		return "documento"
	case ".glb":
		return "modelo3d"
	}
	return "otro"
}

func recorta(t string, n int) string {
	t = strings.Join(strings.Fields(t), " ")
	if r := []rune(t); len(r) > n {
		return string(r[:n-1]) + "…"
	}
	return t
}

func nuevoID() string { b := make([]byte, 8); rand.Read(b); return hex.EncodeToString(b) }

func cliente(r *http.Request) string { // la identidad ya verificada por conSesion (sesion.go); nunca un "local" compartido
	id, _ := r.Context().Value(claveCtx{}).(string)
	return id
}

func limpia(c string) string {
	var b strings.Builder
	for _, ch := range c {
		if (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') || (ch >= '0' && ch <= '9') || ch == '-' || ch == '_' {
			b.WriteRune(ch)
		}
	}
	if s := b.String(); s != "" && len(s) <= 64 {
		return s
	}
	return "local"
}

// dentro: la ruta pedida, limpia, debe quedar bajo base (sin .. ni enlaces hacia fuera)
func dentro(base, rel string) (string, bool) {
	b, err := filepath.EvalSymlinks(base)
	if err != nil {
		return "", false
	}
	p := filepath.Join(b, filepath.Clean("/"+rel))
	if r, err := filepath.EvalSymlinks(p); err == nil {
		p = r
	}
	return p, p == b || strings.HasPrefix(p, b+string(os.PathSeparator)) && filepath.IsLocal(p[len(b)+1:])
}

// ---------- SSE ----------
type sse struct {
	w       http.ResponseWriter
	f       http.Flusher
	bit     *bitacora // registro del turno (registros.go)
	conPlan bool      // ya se aviso "usando expertos" con el plan (antes de ejecutar)
}

func nuevoSSE(w http.ResponseWriter) *sse {
	w.Header().Set("Content-Type", "text/event-stream")
	w.Header().Set("Cache-Control", "no-cache")
	w.Header().Set("X-Accel-Buffering", "no")
	f, _ := w.(http.Flusher)
	return &sse{w: w, f: f}
}
func (s *sse) evento(nombre string, dato any) {
	if s.bit != nil {
		s.bit.evento(nombre, dato) // la bitacora guarda el error completo
	}
	b, _ := json.Marshal(publicable(nombre, dato))
	fmt.Fprintf(s.w, "event: %s\ndata: %s\n\n", nombre, b)
	if s.f != nil {
		s.f.Flush()
	}
}

func jsonResp(w http.ResponseWriter, c int, o any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(c)
	json.NewEncoder(w).Encode(o)
}

// ---------- chat con barra de contexto ----------
type mensaje struct {
	Role       string `json:"role"`
	Content    string `json:"content"`
	Razona     string `json:"reasoning_content,omitempty"` // solo mientras dura un encargo del agente
	ToolCalls  []any  `json:"tool_calls,omitempty"`
	ToolCallID string `json:"tool_call_id,omitempty"` // respuesta de la herramienta: el resultado resumido
	oculto     bool   // el "Listo." que cierra un turno de herramienta (no se muestra en la UI)
	tokens     int
	vista      json.RawMessage // para la UI: el resultado de los expertos tal como se mostro (no va a llama-server)
	adj        []int           // para la UI: numeros de los archivos que acompanaron el mensaje
	notado     bool
	uid        string // id de la respuesta (asistente o resultado) para compartirla (compartir.go)
}

type conversacion struct {
	mu             sync.Mutex
	ID, Cliente    string
	Mensajes       []*mensaje
	Resumen        string
	Compactaciones int
	Turnos         int
	Titulo         string // el primer mensaje, recortado (barra lateral)
	Archivos       []*archivoConv
	amu            sync.Mutex // protege Archivos (la lista se lee sin esperar a que termine el turno)
	usado          time.Time
	Idioma         string // "en": la pagina esta en ingles (la UI lo manda en cada turno)
	Memoria        string
	Notado         int
	tokMem         int
	tokRes         struct { // tokens del resumen: se cuentan una vez por resumen, no en cada uso() (4-5 llamadas al tokenizador por turno)
		texto string
		n     int
	}
}

var (
	convs   = map[string]*conversacion{}
	convsMu sync.Mutex
	chats   = make(chan struct{}, ChatsMax)
	cliHTTP = &http.Client{Timeout: 20 * time.Minute, Transport: reintenta{http.DefaultTransport}}
)

func postJSON(url string, o any, dst any) error {
	b, _ := json.Marshal(o)
	r, err := cliHTTP.Post(url, "application/json", bytes.NewReader(b))
	if err != nil {
		return err
	}
	defer r.Body.Close()
	if r.StatusCode >= 300 {
		m, _ := io.ReadAll(r.Body)
		return fmt.Errorf("%s: %s", r.Status, m)
	}
	return json.NewDecoder(r.Body).Decode(dst)
}

func tokens(texto string) int {
	var r struct{ Tokens []int }
	if webAPI != "" || postJSON(*llmURL+"/tokenize", map[string]string{"content": texto}, &r) != nil {
		return len(texto) / 3
	}
	return len(r.Tokens) + 4 // +4: marcas de turno de la plantilla
}

var tokSistema = 0

const sistemaIngles = "\n\nThe user's page is in English: reply in English unless the user writes in another language. The usar_expertos peticion still goes in Spanish."

func (c *conversacion) todos() []*mensaje {
	if c.Memoria != "" && c.tokMem == 0 {
		c.tokMem = tokens(c.Memoria)
	}
	s := sistema
	if *codigoLocal {
		s += sistemaCodigoLocal
	}
	m := []*mensaje{{Role: "system", Content: s, tokens: tokSistema}}
	extra := ""
	if c.Idioma == "en" {
		extra = strings.TrimSpace(sistemaIngles)
	}
	if c.Memoria != "" {
		extra = strings.TrimSpace(extra + "\n\n" + c.Memoria)
	}
	if extra != "" {
		m = append(m, &mensaje{Role: "user", Content: extra, tokens: c.tokMem + 25},
			&mensaje{Role: "assistant", Content: "Entendido, lo tengo en cuenta.", tokens: 12})
	}
	if c.Resumen != "" {
		if c.tokRes.texto != c.Resumen {
			c.tokRes.texto, c.tokRes.n = c.Resumen, tokens(c.Resumen)
		}
		m = append(m, &mensaje{Role: "user", Content: "Te recuerdo lo que hablamos antes:\n" + c.Resumen, tokens: c.tokRes.n + 10},
			&mensaje{Role: "assistant", Content: "Entendido, lo tengo en cuenta.", tokens: 12})
	}
	return append(m, c.Mensajes...)
}

func (c *conversacion) uso() int {
	n := 0
	for _, m := range c.todos() {
		n += m.tokens
	}
	return n
}

type barra struct {
	Usados, Limite int
	Porcentaje     float64
	Aviso          bool
	Compactaciones int
	Texto          string
	Propio         float64
}

func (c *conversacion) barra() barra {
	u := c.uso()
	f := float64(u) / float64(ContextoMax)
	n := int(f*20 + 0.5)
	if n > 20 {
		n = 20
	}
	t := fmt.Sprintf("[%s%s] %3.0f%% (%.1fk de %dk tokens)", strings.Repeat("█", n), strings.Repeat("░", 20-n), f*100, float64(u)/1000, ContextoMax/1000)
	if f >= Aviso {
		t += " | se compactara pronto: lo mas viejo se resumira"
		if *memChat {
			t = strings.Replace(t, "se resumira", "pasara a la memoria del chat (se puede seguir preguntando por ello)", 1)
		}
	}
	p := float64(u-tokSistema) / float64(ContextoMax-tokSistema)
	p = math.Max(0, math.Min(1, p))
	return barra{u, ContextoMax, f, f >= Aviso, c.Compactaciones, t, p}
}

func completa(mensajes []*mensaje, maxTok int) (string, error) { return completaT(mensajes, maxTok, 0) }

func plazoAux(maxTok int) time.Duration {
	return 5*time.Second + time.Duration(maxTok)*25*time.Millisecond
}

var auxOK atomic.Int64

func completaAux(mensajes []*mensaje, maxTok int) (string, error) {
	aux := strings.TrimRight(strings.TrimSpace(*llmAuxURL), "/")
	if aux != "" && (strings.HasPrefix(aux, "http://127.0.0.1:") || strings.HasPrefix(aux, "http://localhost:")) {
		var r struct {
			Choices []struct{ Message struct{ Content string } }
		}
		q := map[string]any{"messages": mensajes, "temperature": 0, "max_tokens": maxTok, "chat_template_kwargs": map[string]bool{"enable_thinking": false}}
		b, _ := json.Marshal(q)
		resp, err := (&http.Client{Timeout: plazoAux(maxTok)}).Post(aux+"/v1/chat/completions", "application/json", bytes.NewReader(b))
		if err == nil {
			ok := resp.StatusCode == 200 && json.NewDecoder(resp.Body).Decode(&r) == nil && len(r.Choices) > 0
			resp.Body.Close()
			if out := ""; ok {
				if out = strings.TrimSpace(r.Choices[0].Message.Content); out != "" {
					log.Printf("enjambre aux: ok (%d servidas)", auxOK.Add(1))
					return out, nil
				}
			}
			err = fmt.Errorf("HTTP %d", resp.StatusCode)
		}
		log.Print("enjambre aux: cae a Bonsai: ", err)
	}
	return completaDirecto(mensajes, maxTok)
}

func completaDirecto(mensajes []*mensaje, maxTok int) (string, error) {
	return completaModo(mensajes, maxTok, 0, false)
}

func completaPiensa(mensajes []*mensaje, maxTok int) (string, error) {
	return completaT(mensajes, maxTok, 1)
}

// completaT: razona con los ajustes oficiales (muestreo.go); temp es para los modelos que no son Bonsai.
func completaT(mensajes []*mensaje, maxTok int, temp float64) (string, error) {
	return completaModo(mensajes, maxTok, temp, chatPiensa)
}

func completaModo(mensajes []*mensaje, maxTok int, temp float64, razona bool) (string, error) {
	modos := []bool{false}
	if razona {
		modos = []bool{true, false}
	}
	for _, piensa := range modos { // si se le acabó el espacio pensando, otra vez directo
		var r struct {
			Choices []struct{ Message struct{ Content string } }
		}
		q := map[string]any{"messages": mensajes, "temperature": temp, "max_tokens": maxTok, "chat_template_kwargs": map[string]bool{"enable_thinking": false}}
		if chatBonsai {
			ajusta(q, piensa, maxTok)
		}
		conLora(q, mensajes)
		if err := postJSON(*llmURL+"/v1/chat/completions", q, &r); err != nil || len(r.Choices) == 0 {
			return "", errors.Join(err, errors.New("sin respuesta"))
		}
		t := r.Choices[0].Message.Content
		if i := strings.LastIndex(t, "</think>"); i >= 0 { // por si el servidor no separa el razonamiento
			t = t[i+len("</think>"):]
		}
		if t = strings.TrimSpace(t); t != "" || !piensa {
			return t, nil
		}
	}
	return "", nil
}

func (c *conversacion) compacta() error {
	if len(c.Mensajes) <= Conserva {
		return nil
	}
	viejos := c.Mensajes[:len(c.Mensajes)-Conserva]
	if *memChat { // memoria del chat (memoria_chat.go): lo viejo pasa entero al registro del chat, no a un resumen que se reescribe
		if !esEscolar(c.Cliente) {
			anotaUsuario(c.Cliente, viejos)
		}
		r, err := compactaChat(c, viejos)
		if r == "" {
			return errors.Join(err, errors.New("memoria del chat vacia"))
		}
		if err != nil {
			log.Print("memoria del chat (resumen): ", err)
		}
		c.Resumen, c.Mensajes = r, append([]*mensaje{}, c.Mensajes[len(c.Mensajes)-Conserva:]...)
		c.Compactaciones++
		return nil
	}
	var b strings.Builder
	if c.Resumen != "" {
		b.WriteString("Resumen previo:\n" + c.Resumen + "\n\n")
	}
	for _, m := range viejos {
		b.WriteString(m.Role + ": " + m.Content + "\n")
	}
	r, err := completaAux([]*mensaje{{Role: "system", Content: pideResumen}, {Role: "user", Content: b.String()}}, 800)
	if err != nil {
		return err
	}
	c.Resumen, c.Mensajes = r, append([]*mensaje{}, c.Mensajes[len(c.Mensajes)-Conserva:]...)
	c.Compactaciones++
	return nil
}

var chatBonsai = entorno("CHAT_MOTOR", "bonsai") == "bonsai"
var chatPiensa = chatBonsai && os.Getenv("CHAT_PIENSA") != "0" // Bonsai razona siempre, salvo que se pida directo

var infografias = flag.Bool("infografias", true, "infografias con AntV Infographic local (documento.go:notaInfografia); false = como antes, para medir")
var razonaExactas = flag.Bool("razona_exactas", true, "preguntas de fisica, matematicas y calculos razonan solas (exactas.go)")

const finBonsai = 248046 // <|im_end|> de Bonsai 2.5 (llama-server /props: eos_token)

var reCortada = regexp.MustCompile(`[\p{L},]$`)

func cortada(t string) bool {
	t = strings.TrimRight(t, " \t")
	return len(t) >= 200 && strings.Count(t, "```")%2 == 0 && reCortada.MatchString(t) // el codigo cortado ya se reescribe aparte
}

func continuaCortada(q map[string]any, texto string) string {
	var base []map[string]any
	b, _ := json.Marshal(q["messages"])
	if json.Unmarshal(b, &base) != nil {
		return ""
	}
	if k, _ := q["chat_template_kwargs"].(map[string]bool); k["enable_thinking"] {
		return "" // con razonamiento el prefill no continua la respuesta
	}
	extra := ""
	for i := 0; i < 2 && cortada(texto+extra); i++ {
		var parte string
		for _, n := range []int{3, 0} { // 3 tokens sin poder cerrar; luego lo que quede, normal
			c := map[string]any{"messages": append(base[:len(base):len(base)], map[string]any{"role": "assistant", "content": texto + extra + parte}),
				"temperature": q["temperature"], "max_tokens": q["max_tokens"], "chat_template_kwargs": q["chat_template_kwargs"]}
			if n > 0 {
				c["max_tokens"], c["logit_bias"] = n, [][]any{{finBonsai, false}}
			}
			var r struct {
				Choices []struct{ Message struct{ Content string } }
			}
			if postJSON(*llmURL+"/v1/chat/completions", c, &r) != nil || len(r.Choices) == 0 {
				return extra + parte
			}
			antes := texto + extra + parte
			parte += strings.TrimPrefix(r.Choices[0].Message.Content, antes) // llama-server devuelve el prefill incluido
		}
		if parte == "" {
			break
		}
		log.Printf("respuesta cortada por el modelo (%d caracteres): se sigue con %d más", len(texto+extra), len(parte))
		extra += parte
	}
	return extra
}

func flujo(ctx context.Context, mensajes []*mensaje, maxTok int, herr bool, lista string, toks chan<- string, piensa bool) (ll *llamada, err error) {
	defer close(toks)
	herr = herr && *trabajador != sinExpertos
	q := map[string]any{"messages": mensajes, "temperature": 0.3, "max_tokens": maxTok, "stream": true, "cache_prompt": true,
		"chat_template_kwargs": map[string]bool{"enable_thinking": false}}
	if chatBonsai {
		ajusta(q, piensa, maxTok)
	}
	conLora(q, mensajes)
	if !herr && lista != "" { // sin herramienta (simulaciones, charla de fondo en voz): la hora y las notas tambien van, solo en esta peticion
		ms := append([]*mensaje{}, mensajes...)
		u := *ms[len(ms)-1]
		u.Content += lista
		ms[len(ms)-1] = &u
		q["messages"] = ms
	}
	if herr {
		ms := []any{mensajes[0]}
		if !chatBonsai {
			ms = append(ms, ejemplos...)
		}
		for _, m := range mensajes[1:] {
			ms = append(ms, m)
		}
		if lista != "" { // los archivos de la conversacion, solo en esta peticion (el historial guardado no cambia)
			u := *mensajes[len(mensajes)-1]
			u.Content += lista
			ms[len(ms)-1] = &u
		}
		q["messages"], q["tools"] = ms, json.RawMessage(herramienta)
		if strings.HasSuffix(lista, notaSinExpertos) {
			q["tool_choice"] = "none"
		} else if reForzar.MatchString(mensajes[len(mensajes)-1].Content) || reExacto.MatchString(mensajes[len(mensajes)-1].Content) || reBotonLeer.MatchString(mensajes[len(mensajes)-1].Content) || reActual.MatchString(mensajes[len(mensajes)-1].Content) || fuerzaLugar(mensajes[len(mensajes)-1].Content) || pideVideoMonitos(mensajes[len(mensajes)-1].Content) || pideCancion(mensajes[len(mensajes)-1].Content) || cambiaDibujo(mensajes, lista) || *codigoLocal && reForzarCodigo.MatchString(mensajes[len(mensajes)-1].Content) {
			q["tool_choice"] = "required" // ejecutar codigo, derivar, integrar: si contesta sola, inventa el resultado ("print(5050)")
		}
	}
	b, _ := json.Marshal(q)
	req, _ := http.NewRequestWithContext(ctx, "POST", *llmURL+"/v1/chat/completions", bytes.NewReader(b))
	req.Header.Set("Content-Type", "application/json")
	resp, err := cliHTTP.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()
	if resp.StatusCode >= 300 {
		m, _ := io.ReadAll(io.LimitReader(resp.Body, 4096))
		return nil, errorModelo(resp.Status, m)
	}
	var args, retenido, crudo, enviado strings.Builder
	enXML, fin := false, ""
	esLlamada, suelto := false, !herr // suelto: ya se sabe que es texto normal
	manda := func(t string) error {
		select {
		case toks <- t:
			enviado.WriteString(t)
			return nil
		case <-ctx.Done():
			return ctx.Err()
		}
	}
	sc := bufio.NewScanner(resp.Body)
	sc.Buffer(make([]byte, 1<<20), 1<<20)
	for sc.Scan() {
		l := sc.Bytes()
		if !bytes.HasPrefix(l, []byte("data: ")) || bytes.HasPrefix(l, []byte("data: [DONE]")) {
			continue
		}
		var d struct {
			Choices []struct {
				Delta struct {
					Content   string
					ToolCalls []struct{ Function struct{ Arguments string } } `json:"tool_calls"`
				}
				FinishReason string `json:"finish_reason"`
			}
		}
		if json.Unmarshal(l[6:], &d) != nil || len(d.Choices) == 0 {
			if bytes.HasPrefix(l, []byte(`data: {"error"`)) { // falló a media respuesta
				return nil, errorModelo("a media respuesta", l[6:])
			}
			continue
		}
		if d.Choices[0].FinishReason != "" {
			fin = d.Choices[0].FinishReason
		}
		for _, tc := range d.Choices[0].Delta.ToolCalls {
			esLlamada = true
			args.WriteString(tc.Function.Arguments)
		}
		t := d.Choices[0].Delta.Content
		if t == "" || esLlamada || enXML {
			if enXML {
				crudo.WriteString(t)
			}
			continue
		}
		if !suelto {
			retenido.WriteString(t)
			x := strings.TrimSpace(retenido.String())
			if lx := strings.ToLower(x); strings.HasPrefix(lx, marca) || strings.HasPrefix(marca, lx) || empiezaNegativa(x) || q["tool_choice"] == "required" && !ciclado(x) { // "Usar_expertos(" tambien
				continue // puede ser una llamada escrita como texto, o una negativa ("no tengo la capacidad..."): se retiene. Con la herramienta obligatoria, lo que escribe antes de llamarla es de memoria: no se muestra
			}
			suelto, t = true, retenido.String()
		}
		if crudo.Len() > 0 || strings.Contains(t, "<") {
			crudo.WriteString(t)
			x := crudo.String()
			// Al resolver fotos Bonsai a veces escribe <tool_use> como respuesta completa.
			// Ocultarla permite el reintento sin herramientas. Conservar ejemplos dentro del texto.
			inicio := strings.TrimSpace(enviado.String()) == "" && strings.HasPrefix(strings.TrimSpace(x), "<")
			if inicio && strings.HasPrefix(strings.TrimSpace(x), "<tool_use>") {
				enXML = true
				continue
			}
			if i := strings.Index(x, "<tool_call>"); i >= 0 {
				if err := manda(x[:i]); err != nil {
					return nil, err
				}
				crudo.Reset()
				crudo.WriteString(x[i:])
				enXML = true
				continue
			}
			if i := strings.LastIndex(x, "<"); i >= 0 && (strings.HasPrefix("<tool_call>", x[i:]) || inicio && strings.HasPrefix("<tool_use>", x[i:])) {
				if err := manda(x[:i]); err != nil {
					return nil, err
				}
				crudo.Reset()
				crudo.WriteString(x[i:])
				continue
			}
			crudo.Reset()
			t = x
		}
		if err := manda(t); err != nil {
			return nil, err
		}
	}
	if enXML { // la llamada escrita como texto: no se muestra; si habia herramienta, se usa
		if m := reXML.FindStringSubmatch(crudo.String()); m != nil && herr && q["tool_choice"] != "none" && strings.HasPrefix(crudo.String(), "<tool_call>") {
			return &llamada{Peticion: strings.TrimSpace(m[1])}, nil
		}
		return nil, nil
	}
	if crudo.Len() > 0 { // un "<" suelto al final que no era llamada
		if err := manda(crudo.String()); err != nil {
			return nil, err
		}
	}
	if fin == "stop" && !esLlamada && chatBonsai && cortada(enviado.String()) {
		if r := continuaCortada(q, enviado.String()); r != "" {
			if err := manda(r); err != nil {
				return nil, err
			}
		}
	}
	if esLlamada {
		var a llamada
		json.Unmarshal([]byte(args.String()), &a)
		if a.Peticion = strings.TrimSpace(a.Peticion); a.Peticion == "" {
			a.Peticion = strings.TrimSpace(mensajes[len(mensajes)-1].Content)
		}
		return &a, nil
	}
	if !suelto && retenido.Len() > 0 && q["tool_choice"] == "none" { // segunda vuelta: lo retenido es su respuesta, aunque empiece como negativa
		return nil, manda(retenido.String())
	}
	if !suelto && retenido.Len() > 0 {
		if m := reTexto.FindStringSubmatch(retenido.String()); m != nil {
			return &llamada{Peticion: strings.TrimSpace(m[1])}, nil
		}
		if strings.HasPrefix(strings.ToLower(strings.TrimSpace(retenido.String())), marca) {
			return &llamada{Peticion: strings.TrimSpace(mensajes[len(mensajes)-1].Content)}, nil
		}
		if reNegativa.MatchString(retenido.String()) && reNo.MatchString(retenido.String()) { // se nego por algo que si hacen los expertos: se le pide de nuevo, obligada a usar la herramienta
			q["stream"], q["tool_choice"] = false, "required"
			var r struct {
				Choices []struct {
					Message struct {
						ToolCalls []struct{ Function struct{ Arguments string } } `json:"tool_calls"`
					}
				}
			}
			if postJSON(*llmURL+"/v1/chat/completions", q, &r) == nil && len(r.Choices) > 0 && len(r.Choices[0].Message.ToolCalls) > 0 {
				var a llamada
				if json.Unmarshal([]byte(r.Choices[0].Message.ToolCalls[0].Function.Arguments), &a) == nil && strings.TrimSpace(a.Peticion) != "" {
					a.Peticion = strings.TrimSpace(a.Peticion)
					return &a, nil
				}
			}
		}
		return nil, manda(retenido.String())
	}
	return nil, nil
}

var inicioNegativa = []string{"no tengo", "no puedo", "lo siento", "como modelo", "como asistente", "como soy un asistente", "como soy un modelo", "como un asistente", "como un modelo", "no me has", "no cuento", "lamentablemente", "para poder", "necesito usar"}

func empiezaNegativa(x string) bool {
	x = strings.ToLower(x)
	if strings.HasPrefix(soyV, x) {
		return true
	}
	x = strings.TrimLeft(strings.TrimPrefix(x, soyV), ".,;: ")
	if x == "" {
		return true
	}
	for _, n := range inicioNegativa {
		if strings.HasPrefix(x, n) || strings.HasPrefix(n, x) {
			return true
		}
	}
	return false
}

var reCiudadMala = regexp.MustCompile(`[^\p{L}\p{N} ,.'-]`)

func notaCiudad(ciudad, idioma string) string {
	ciudad = strings.TrimSpace(reCiudadMala.ReplaceAllString(ciudad, ""))
	if len(ciudad) > 60 {
		ciudad = ciudad[:60]
	}
	if idioma == "en" {
		if ciudad == "" {
			return "\n[The user's city is unknown: for weather or anything local without a place, ask which city instead of assuming one]"
		}
		return fmt.Sprintf("\n[User's city (chosen in the app, not written now): %s. Use it for weather or anything local when no place is given]", ciudad)
	}
	if ciudad == "" {
		return "\n[No se sabe la ciudad del usuario: para el clima o algo local sin lugar, pregúntale de qué ciudad en vez de suponer una]"
	}
	return fmt.Sprintf("\n[Ciudad del usuario (la eligió en la app, no la escribió ahora): %s. Úsala para el clima o algo local cuando no diga el lugar]", ciudad)
}

func proxyGet(ruta string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		resp, err := cliHTTP.Get(*trabajador + ruta)
		if err != nil {
			jsonResp(w, 503, map[string]string{"error": "trabajador no disponible"})
			return
		}
		defer resp.Body.Close()
		w.Header().Set("Content-Type", "application/json")
		io.Copy(w, resp.Body)
	}
}

// salud: ¿responden el chat (llama-server) y el trabajador? 200 si los dos, 503 si no. Publica y sin datos: solo dos booleanos.
func salud(w http.ResponseWriter, r *http.Request) {
	ch, conExpertos := webAPI != "" || vivo(r.Context(), *llmURL+"/health"), *trabajador != sinExpertos // web: el chat está en velanovus.com
	tr := conExpertos && vivo(r.Context(), *trabajador+"/salud")
	jsonResp(w, map[bool]int{true: 200, false: 503}[ch && (tr || !conExpertos)], map[string]any{"chat": ch, "trabajador": tr, "expertos": conExpertos, "version": version, "web": webAPI != "", "tarjeta_llena": tarjetaLlena})
}

func estado(w http.ResponseWriter, r *http.Request) {
	var trab map[string]any
	if resp, err := cliHTTP.Get(*trabajador + "/salud"); err == nil {
		json.NewDecoder(resp.Body).Decode(&trab)
		resp.Body.Close()
	}
	gpu, _ := exec.Command("nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu,power.draw", "--format=csv,noheader,nounits").Output()
	convsMu.Lock()
	nc := len(convs)
	convsMu.Unlock()
	jsonResp(w, 200, map[string]any{"chats_generando": len(chats), "chats_max": ChatsMax, "conversaciones": nc, "tareas_en_trabajador": len(enTrab),
		"tareas_pendientes": len(enCola), "cola_max": ColaMax, "contexto_por_conversacion": ContextoMax, "trabajador": trab, "gpu": strings.TrimSpace(string(gpu))})
}

func rutas() http.Handler { return rutasPara(false) }

func rutasPara(lan bool) http.Handler {
	ui, _ := fs.Sub(uiFS, "ui")
	m := http.NewServeMux()
	m.HandleFunc("POST /v1/sesion", sesion)
	m.HandleFunc("POST /v1/chat", chat)
	m.HandleFunc("GET /v1/conversaciones", listaConversaciones)
	m.HandleFunc("GET /v1/conversaciones/{id}", verConversacion)
	m.HandleFunc("DELETE /v1/conversaciones/{id}", verConversacion)
	m.HandleFunc("POST /v1/conversaciones/{id}/detener", detenerHTTP)
	m.HandleFunc("POST /v1/tareas", nuevaTarea)
	m.HandleFunc("POST /v1/voz", voz)
	m.HandleFunc("POST /v1/reporte", reporte)
	m.HandleFunc("POST /v1/calificacion", calificacion)  // 👍/👎 de cada respuesta (registros.go)
	m.HandleFunc("POST /v1/error_cliente", errorCliente) // errores de JavaScript de la pagina en los telefonos (visitas.go)
	m.HandleFunc("POST /v1/ejemplo", ejemploHTTP)        // ejemplos listos de la portada (ejemplos.go)
	m.HandleFunc("POST /v1/sprites", spritesHTTP)        // pixel art para las simulaciones (sprites.go)
	m.HandleFunc("POST /v1/modelos", modelosHTTP)        // modelos 3D (GLB) para las simulaciones three.js (modelos3d.go)
	m.HandleFunc("POST /v1/sprites/nombres", nombresSpritesHTTP)
	m.HandleFunc("POST /v1/diseno", disenoHTTP)       // menu, espectacular o cartel en PNG o PDF para imprimir (pieza.go)
	m.HandleFunc("POST /v1/fotos", fotosHTTP)         // fotos de FLUX sin letras para menus y espectaculares (pieza.go)
	m.HandleFunc("POST /v1/sonidos", sonidosHTTP)     // efectos de sonido de una pagina (sonidos.go)
	m.HandleFunc("POST /v1/demo", demoHTTP)           // guion de demostracion del ultimo juego (edicion.go)
	m.HandleFunc("POST /v1/documento", documentoHTTP) // crear Word, PDF, Excel o PowerPoint con el texto de la respuesta (documento.go)
	m.HandleFunc("POST /v1/voto", votoHTTP)
	m.HandleFunc("POST /v1/simulacion", corrigeSimulacion) // la UI manda lo que vio su navegador al correr la simulacion (simulacion.go)
	m.HandleFunc("GET /v1/notas", notasHTTP)
	m.HandleFunc("POST /v1/notas", notasHTTP)
	m.HandleFunc("PUT /v1/notas/{id}", notasHTTP)
	m.HandleFunc("DELETE /v1/notas/{id}", notasHTTP)
	m.HandleFunc("GET /v1/memoria", memoriaHTTP)
	m.HandleFunc("POST /v1/memoria", memoriaHTTP)
	m.HandleFunc("DELETE /v1/memoria", memoriaHTTP)
	m.HandleFunc("DELETE /v1/memoria/{n}", memoriaHTTP)
	m.HandleFunc("GET /v1/programadas", rutaDelAgente(programadasHTTP)) // "cada mañana…" (programadas.go); el sitio público no corre tareas de nadie
	m.HandleFunc("POST /v1/programadas", rutaDelAgente(programadasHTTP))
	m.HandleFunc("DELETE /v1/programadas/{id}", rutaDelAgente(programadasHTTP))
	m.HandleFunc("GET /v1/lan", rutaDelAgente(lanHTTP)) // desde el celular en casa (lan.go)
	m.HandleFunc("DELETE /v1/lan/{id}", rutaDelAgente(lanHTTP))
	m.HandleFunc("GET /emparejar", emparejarHTTP)
	m.HandleFunc("POST /v1/habla", hablaHTTP)
	m.HandleFunc("GET /v1/tareas/{id}", verTarea)
	m.HandleFunc("GET /v1/tareas/{id}/eventos", eventosTarea)
	m.HandleFunc("GET /v1/archivos/{cliente}/{ruta...}", archivos)
	m.HandleFunc("GET /p/{cliente}/{ruta...}", paginaHTTP) // documentos como pagina, con enlace firmado (documento.go)
	m.HandleFunc("GET /v1/expertos", expertosPublicos(proxyGet("/expertos")))
	m.HandleFunc("GET /v1/estado", rutaDelAgente(estado))
	m.HandleFunc("GET /v1/actualizacion", rutaDelAgente(actualizacionHTTP)) // aviso de versión nueva (actualizacion.go)
	m.HandleFunc("POST /v1/actualizacion", rutaDelAgente(actualizacionHTTP))
	m.HandleFunc("GET /v1/agente", rutaDelAgente(agenteHTTP)) // agente en carpetas (agente_http.go)
	m.HandleFunc("POST /v1/agente", rutaDelAgente(agenteHTTP))
	m.HandleFunc("POST /v1/agente/responde", rutaDelAgente(respondeAgenteHTTP))
	m.HandleFunc("POST /v1/agente/deshacer", rutaDelAgente(deshacerAgenteHTTP))
	m.HandleFunc("GET /v1/agente/encargo", rutaDelAgente(encargoHTTP))
	m.HandleFunc("POST /v1/agente/detener", rutaDelAgente(detenerAgenteHTTP))
	m.HandleFunc("GET /v1/agente/lecciones", rutaDelAgente(leccionesHTTP))
	m.HandleFunc("DELETE /v1/agente/lecciones", rutaDelAgente(leccionesHTTP))
	m.HandleFunc("GET /v1/agente/explora", rutaDelAgente(exploraAgenteHTTP))
	m.HandleFunc("POST /v1/agente/carpeta", rutaDelAgente(carpetaAgenteHTTP))
	m.HandleFunc("GET /v1/agente/sesiones", rutaDelAgente(sesionesAgenteHTTP))
	m.HandleFunc("GET /v1/guardian", rutaDelAgente(guardianEstadoHTTP)) // Guardián local (guardian_http.go)
	m.HandleFunc("POST /v1/guardian/modo", rutaDelAgente(guardianModoHTTP))
	m.HandleFunc("POST /v1/guardian/escaneo", rutaDelAgente(guardianEscaneoHTTP))
	m.HandleFunc("POST /v1/guardian/hunt", rutaDelAgente(guardianHuntHTTP))
	m.HandleFunc("POST /v1/guardian/hunt/detener", rutaDelAgente(guardianHuntDetenerHTTP))
	m.HandleFunc("POST /v1/guardian/accion", rutaDelAgente(guardianAccionHTTP))
	m.HandleFunc("POST /v1/guardian/cuarentena/restaurar", rutaDelAgente(guardianRestauraHTTP))
	m.HandleFunc("DELETE /v1/guardian/allowlist", rutaDelAgente(guardianAllowlistHTTP))
	m.HandleFunc("POST /v1/guardian/analiza", rutaDelAgente(guardianAnalizaHTTP))
	m.HandleFunc("GET /v1/llave", llaveHTTP) // llave de la API publica (api_publica.go)
	m.HandleFunc("POST /v1/llave", llaveHTTP)
	m.HandleFunc("DELETE /v1/llave", llaveHTTP)
	m.HandleFunc("POST /api/v1/chat/completions", cors(completionsHTTP)) // API publica compatible con OpenAI (api_publica.go)
	m.HandleFunc("GET /api/v1/models", cors(modelosAPI))
	m.HandleFunc("GET /api/v1/archivos/{cliente}/{ruta...}", cors(archivoAPIHTTP))
	m.HandleFunc("OPTIONS /api/v1/", cors(nil))
	m.HandleFunc("GET /v1/salud", salud)
	m.HandleFunc("GET /v1/privacidad", privacidadHTTP)
	m.HandleFunc("POST /v1/privacidad", privacidadHTTP)
	m.HandleFunc("DELETE /v1/mis-datos", borraMisDatos)
	m.HandleFunc("GET /v1/mis-datos", exportaMisDatos)
	m.HandleFunc("POST /v1/sesion/codigo", codigoSesionHTTP) // continuar en otro dispositivo (dispositivo.go)
	m.HandleFunc("POST /v1/sesion/canjea", canjeaCodigoHTTP)
	m.HandleFunc("POST /v1/video3d", video3dHTTP)     // la escena 3D como video (video3d.go)
	m.HandleFunc("POST /v1/kit_redes", kitRedesHTTP)  // kit para redes: miniaturas, textos, SRT y ZIP (kit_redes.go)
	m.HandleFunc("POST /v1/compartir", compartirHTTP) // enlace publico de un resultado (compartir.go)
	m.HandleFunc("DELETE /v1/compartir/{id}", compartirHTTP)
	m.HandleFunc("GET /c/{id}", compartidoHTTP)
	m.HandleFunc("GET /c/{id}/f/{nombre}", compartidoHTTP)
	m.HandleFunc("GET /c/{id}/sim", simCompartidaHTTP) // la simulacion del resultado, aislada (compartir.go)
	for _, f := range []string{"idioma.js", "agente.js", "aviso-version.js", "modo-web.js", "guardian.js"} {
		m.HandleFunc("GET /"+f, jsConIdioma(ui, f))
	}
	m.Handle("GET /", http.FileServer(http.FS(ui)))
	if lan { // el puerto de la red local: solo aparatos emparejados (lan.go); su Host es la IP de la casa
		return seguridad(porIP(lanGate(conSesion(m))))
	}
	return soloHosts(seguridad(porIP(conSesion(m)))) // limite por IP (limite.go) antes de todo lo demas
}

func main() {
	if !banderasDesarrollo(os.Args[1:]) {
		os.Exit(arranque(os.Args[1:]))
	}
	flag.Parse()
	if *exportaPrompt {
		ej := ejemplos
		if chatBonsai {
			ej = []any{}
		}
		json.NewEncoder(os.Stdout).Encode(map[string]any{"sistema": sistema, "ejemplos": ej, "herramienta": json.RawMessage(herramienta), "nota_sprites": notaSprites,
			"sistema_sin_identidad": sistemaBase, "ejemplos_sin_identidad": ejemplosSin(ejemplos)})
		return
	}
	if *sinIdentidad {
		sistema, ejemplos = sistemaBase, ejemplosSin(ejemplos)
	}
	os.MkdirAll(*dirAPI, 0o700)
	cargaClave()
	aplicaBorrados()
	log.Printf("%d conversaciones cargadas del disco", cargaConversaciones())
	mideSistema()
	go limpieza()
	go memorias()
	go programadas()
	log.Printf("API en http://%s (trabajador %s, llm %s)", *escucha, *trabajador, *llmURL)
	log.Fatal(escuchaEn(strings.Split(*escucha, ","), rutas()))
}

// mideSistema: la herramienta y los ejemplos tambien ocupan contexto
func mideSistema() {
	e, _ := json.Marshal(ejemplos)
	tokSistema = tokens(sistema) + tokens(herramienta) + tokens(string(e))
}

// nuevoServidorHTTP: servidor HTTP con limites de cabecera e inactividad contra conexiones lentas (Slowloris),
// sin WriteTimeout global para no cortar el SSE largo del chat.
func nuevoServidorHTTP(dir string, h http.Handler) *http.Server {
	return &http.Server{
		Addr:              strings.TrimSpace(dir),
		Handler:           h,
		ReadHeaderTimeout: 10 * time.Second,
		IdleTimeout:       120 * time.Second,
		MaxHeaderBytes:    64 << 10,
	}
}

func escuchaEn(dirs []string, h http.Handler) error {
	errs := make(chan error, len(dirs))
	for _, d := range dirs {
		go func(d string) { errs <- nuevoServidorHTTP(d, h).ListenAndServe() }(d)
	}
	return <-errs
}
