package main

import (
	"bytes"
	"context"
	"crypto/hmac"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"mime"
	"mime/multipart"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode"
)

const (
	prefijoAPI   = "api_"
	CuotaMinuto  = 6
	CuotaDia     = 1000
	CuerpoAPIMax = 48 << 20
	modeloAPI    = "velanovus"
)

var (
	llavesMu     sync.Mutex
	llaves       map[string]int
	cuotasMu     sync.Mutex
	pedidosHoy   = map[string]int{}
	diaCuota     string
	enCursoAPI   = map[string]bool{}
	porMinutoAPI = &ventana{n: map[string]int{}}
	apiUnaVez    sync.Mutex
)

func archivoLlaves() string { return filepath.Join(*dirAPI, "llaves.json") }

func versionLlave(ses string) int { // con llavesMu
	if llaves == nil {
		llaves = map[string]int{}
		if b, err := os.ReadFile(archivoLlaves()); err == nil {
			json.Unmarshal(b, &llaves)
		}
	}
	return llaves[ses]
}

func guardaLlaves() { // con llavesMu
	b, _ := json.Marshal(llaves)
	f := archivoLlaves()
	if os.WriteFile(f+".tmp", b, 0o600) == nil {
		os.Rename(f+".tmp", f)
	}
}

func llaveDe(ses string, v int) string { return "vn-" + firma(prefijoAPI+ses+"_"+strconv.Itoa(v)) }

func sesionDeLlave(auth string) string {
	t, ok := strings.CutPrefix(auth, "Bearer vn-")
	if !ok || !strings.Contains(t, ".") {
		return ""
	}
	id, ok := strings.CutPrefix(verifica(t), prefijoAPI)
	i := strings.LastIndexByte(id, '_')
	if !ok || i <= 0 {
		return ""
	}
	v, err := strconv.Atoi(id[i+1:])
	ses := id[:i]
	llavesMu.Lock()
	defer llavesMu.Unlock()
	if err != nil || v <= 0 || versionLlave(ses) != v {
		return ""
	}
	return ses
}

// GET|POST|DELETE /v1/llave: la llave de la API de esta sesion (la ve, la crea o cambia por otra, la revoca)
func llaveHTTP(w http.ResponseWriter, r *http.Request) {
	ses := cliente(r)
	if len(prefijoAPI+ses+"_99999") > 64 {
		jsonResp(w, 400, map[string]string{"error": "esta sesion no puede tener llave"})
		return
	}
	llavesMu.Lock()
	v := versionLlave(ses)
	switch r.Method {
	case "POST":
		if v < 0 {
			v = -v
		}
		v++
		llaves[ses] = v
		guardaLlaves()
	case "DELETE":
		if v > 0 {
			v = -v
			llaves[ses] = v
			guardaLlaves()
		}
	}
	llavesMu.Unlock()
	k := ""
	if v > 0 {
		k = llaveDe(ses, v)
	}
	cuotasMu.Lock()
	hoy := pedidosHoy[ses]
	if diaCuota != time.Now().Format("2006-01-02") {
		hoy = 0
	}
	cuotasMu.Unlock()
	jsonResp(w, 200, map[string]any{"llave": k, "cuota_dia": CuotaDia, "cuota_minuto": CuotaMinuto, "usados_hoy": hoy})
}

// tomaCuota: "" si la llave puede pedir ahora (ya queda contada y en curso: soltar con sueltaCuota); si no, el motivo
func tomaCuota(ses string, ahora time.Time) string {
	cuotasMu.Lock()
	defer cuotasMu.Unlock()
	if d := ahora.Format("2006-01-02"); d != diaCuota {
		diaCuota, pedidosHoy = d, map[string]int{}
	}
	switch {
	case enCursoAPI[ses]:
		return "ya tienes un pedido en curso: la API atiende uno a la vez por llave"
	case pedidosHoy[ses] >= CuotaDia:
		return fmt.Sprintf("se acabo la cuota de hoy (%d pedidos): vuelve manana", CuotaDia)
	case !porMinutoAPI.permite(ses, "api", CuotaMinuto, ahora):
		return fmt.Sprintf("maximo %d pedidos por minuto", CuotaMinuto)
	}
	pedidosHoy[ses]++
	enCursoAPI[ses] = true
	return ""
}

func sueltaCuota(ses string) { cuotasMu.Lock(); delete(enCursoAPI, ses); cuotasMu.Unlock() }

// ---------- formato OpenAI ----------

type parteOAI struct {
	Type     string `json:"type"`
	Text     string `json:"text"`
	ImageURL *struct {
		URL string `json:"url"`
	} `json:"image_url"`
	InputAudio *struct {
		Data   string `json:"data"`
		Format string `json:"format"`
	} `json:"input_audio"`
	File *struct {
		FileData string `json:"file_data"`
		Filename string `json:"filename"`
	} `json:"file"`
}
type mensajeOAI struct {
	Role    string          `json:"role"`
	Content json.RawMessage `json:"content"`
}
type pedidoOAI struct {
	Model               string       `json:"model"`
	Messages            []mensajeOAI `json:"messages"`
	Stream              bool         `json:"stream"`
	MaxTokens           int          `json:"max_tokens"`
	MaxCompletionTokens int          `json:"max_completion_tokens"`
}
type adjuntoAPI struct {
	nombre string
	datos  []byte
}

var extPorMime = map[string]string{"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/gif": ".gif",
	"audio/wav": ".wav", "audio/x-wav": ".wav", "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/ogg": ".ogg", "audio/webm": ".webm",
	"audio/flac": ".flac", "audio/mp4": ".m4a", "video/mp4": ".mp4", "video/webm": ".webm", "application/pdf": ".pdf", "text/plain": ".txt"}

func datosDe(u string) ([]byte, string, error) {
	ext := ""
	if strings.HasPrefix(u, "http://") || strings.HasPrefix(u, "https://") {
		return nil, "", errors.New("no se bajan URLs: manda el archivo en base64 (data:<tipo>;base64,...)")
	}
	if r, ok := strings.CutPrefix(u, "data:"); ok {
		tipo, b64, ok := strings.Cut(r, ",")
		if !ok || !strings.HasSuffix(tipo, ";base64") {
			return nil, "", errors.New("data: URL sin ;base64,")
		}
		tipo = strings.TrimSuffix(tipo, ";base64")
		if ext = extPorMime[tipo]; ext == "" {
			if es, _ := mime.ExtensionsByType(tipo); len(es) > 0 {
				ext = es[0]
			}
		}
		u = b64
	}
	b, err := base64.StdEncoding.DecodeString(strings.TrimSpace(u))
	if err != nil {
		return nil, "", errors.New("base64 invalido")
	}
	return b, ext, nil
}

// partesDe: el texto y los archivos de un mensaje (content es texto o una lista de partes)
func partesDe(m mensajeOAI) (string, []adjuntoAPI, error) {
	var s string
	if json.Unmarshal(m.Content, &s) == nil {
		return s, nil, nil
	}
	var ps []parteOAI
	if json.Unmarshal(m.Content, &ps) != nil {
		return "", nil, errors.New("content debe ser texto o una lista de partes")
	}
	var tx []string
	var adj []adjuntoAPI
	for i, p := range ps {
		var u, nombre string
		switch {
		case p.Type == "text":
			tx = append(tx, p.Text)
			continue
		case p.Type == "image_url" && p.ImageURL != nil:
			u, nombre = p.ImageURL.URL, fmt.Sprintf("imagen%d", i+1)
		case p.Type == "input_audio" && p.InputAudio != nil:
			u, nombre = p.InputAudio.Data, fmt.Sprintf("audio%d.%s", i+1, limpia(p.InputAudio.Format))
		case p.Type == "file" && p.File != nil:
			u, nombre = p.File.FileData, p.File.Filename
		default:
			return "", nil, fmt.Errorf("parte %d: tipo %q no soportado (text, image_url, input_audio, file con file_data)", i+1, p.Type)
		}
		b, ext, err := datosDe(u)
		if err != nil {
			return "", nil, fmt.Errorf("parte %d: %v", i+1, err)
		}
		if nombre == "" {
			nombre = fmt.Sprintf("archivo%d", i+1)
		}
		if filepath.Ext(nombre) == "" {
			nombre += ext
		}
		adj = append(adj, adjuntoAPI{nombre, b})
	}
	return strings.Join(tx, "\n"), adj, nil
}

func conversacionAPI(ms []mensajeOAI) (hist []*mensaje, ultimo string, adj []adjuntoAPI, err error) {
	if len(ms) == 0 || ms[len(ms)-1].Role != "user" {
		return nil, "", nil, errors.New("messages debe terminar con un mensaje de role user")
	}
	for i, m := range ms {
		t, a, e := partesDe(m)
		if e != nil {
			return nil, "", nil, fmt.Errorf("messages[%d]: %v", i, e)
		}
		if i == len(ms)-1 {
			if strings.TrimSpace(t) == "" && len(a) > 0 {
				t = "¿Qué hay en este archivo?"
			}
			return hist, t, a, nil
		}
		switch m.Role {
		case "system", "developer": // ponytail: el prompt del sistema del chat es fijo (en cache); las instrucciones del cliente van como un turno
			hist = append(hist, &mensaje{Role: "user", Content: "Instrucciones para esta conversación: " + t, tokens: tokens(t) + 6},
				&mensaje{Role: "assistant", Content: "De acuerdo.", tokens: 4})
		case "user", "assistant":
			if t != "" {
				hist = append(hist, &mensaje{Role: m.Role, Content: t, tokens: tokens(t)})
			}
		} // tool y function: no se usan (la API no recibe herramientas del cliente)
	}
	return
}

// eventosAPI: recibe lo que chat() escribe (SSE propio o un error JSON) y lo guarda o lo pasa al stream OpenAI
type eventosAPI struct {
	h          http.Header
	codigo     int
	cuerpo     bytes.Buffer // la respuesta que no fue SSE (un 400 o 413 de chat)
	alTexto    func(string) // stream: cada pedazo de texto
	mandado    strings.Builder
	roto       bool // reinicia o reemplaza: lo ya mandado deja de ser el texto final
	err        string
	resultado  json.RawMessage // lo de los expertos tal cual
	monografia bool
	formato    string // pidio un Word, PDF, Excel o PowerPoint: en la web lo arma la UI; aqui el servidor (creaDocumento)
}

func (e *eventosAPI) Header() http.Header { return e.h }
func (e *eventosAPI) WriteHeader(c int) {
	if e.codigo == 0 {
		e.codigo = c
	}
}
func (e *eventosAPI) Flush() {}
func (e *eventosAPI) Write(b []byte) (int, error) { // sse.evento escribe cada evento de una sola vez
	if e.codigo == 0 {
		e.codigo = 200
	}
	r, ok := bytes.CutPrefix(b, []byte("event: "))
	nombre, dato, ok2 := bytes.Cut(r, []byte("\ndata: "))
	if !ok || !ok2 {
		e.cuerpo.Write(b)
		return len(b), nil
	}
	dato = bytes.TrimSpace(dato)
	switch string(nombre) {
	case "token":
		var t string
		json.Unmarshal(dato, &t)
		if !e.roto && e.alTexto != nil {
			e.alTexto(t)
			e.mandado.WriteString(t)
		}
	case "reinicia", "reemplaza":
		e.roto = true
	case "error":
		var m map[string]string
		json.Unmarshal(dato, &m)
		e.err = m["error"]
	case "resultado":
		e.resultado = append(json.RawMessage{}, dato...)
	case "documento":
		var m map[string]string
		json.Unmarshal(dato, &m)
		e.formato, e.monografia = m["formato"], m["monografia"] == "1"
	}
	return len(b), nil
}

func textoFinal(c *conversacion) string {
	c.mu.Lock()
	defer c.mu.Unlock()
	for i := len(c.Mensajes) - 1; i >= 0 && c.Mensajes[i].Role != "user"; i-- {
		if m := c.Mensajes[i]; !m.oculto && m.Content != "" && (m.Role == "assistant" || m.Role == "tool") {
			return m.Content
		}
	}
	return ""
}

// textoResultado: el resultado de los expertos como texto para quien llama (sin el "[Use expertos: ...]" que lee Bonsai;
// una lista de textos o de archivos, como renglones: "un circulo rojo", "[imagen: faro.png]")
func textoResultado(crudo json.RawMessage, t string) string {
	var res map[string]any
	if json.Unmarshal(crudo, &res) != nil {
		return t
	}
	_, r, ok := strings.Cut(resumenResultado(res), "\nResultado: ")
	if !ok {
		return t
	}
	var uno string
	var varios []string
	var nums []json.Number
	if json.Unmarshal([]byte(r), &uno) == nil {
		return uno
	}
	if json.Unmarshal([]byte(r), &varios) == nil {
		for i := range varios {
			varios[i] = strings.TrimSpace(varios[i])
		}
		return strings.Join(varios, "\n\n")
	}
	if json.Unmarshal([]byte(r), &nums) == nil { // [126] → 126
		return strings.Trim(strings.Join(strings.Fields(fmt.Sprint(nums)), ", "), "[]")
	}
	return r
}

// soloWeb: expertos cuyos datos no se pueden dar por API (licencias de las fuentes: Finnhub gratis, titulares de cada medio)
var soloWeb = regexp.MustCompile(`\b(acciones|noticias)\(`)

var avisoSoloWeb = map[string]string{
	"es": "Las noticias y los precios de acciones solo están en la página: sus fuentes no permiten darlos por API.",
	"en": "News and stock prices are only on the page: their sources do not allow serving them through an API.",
}

func firmaArchivo(ruta string) string {
	m := hmac.New(sha256.New, clave)
	m.Write([]byte("archivo-api:" + ruta))
	return hex.EncodeToString(m.Sum(nil))[:32]
}

func archivosAPI(c *conversacion, base string) []map[string]string {
	var out []map[string]string
	for _, a := range c.archivos() {
		if a.Origen == "subido" {
			continue
		}
		out = append(out, map[string]string{"nombre": a.Nombre, "tipo": a.Tipo, "url": enlaceAPI(base, a.URL)})
	}
	return out
}

func enlaceAPI(base, web string) string {
	p := strings.TrimPrefix(web, "/v1/archivos/")
	return base + (&url.URL{Path: "/api/v1/archivos/" + p}).EscapedPath() + "?f=" + firmaArchivo(p)
}

// GET /api/v1/archivos/{cliente}/{ruta...}?f=firma
func archivoAPIHTTP(w http.ResponseWriter, r *http.Request) {
	cli, ruta := r.PathValue("cliente"), r.PathValue("ruta")
	if !strings.HasPrefix(cli, prefijoAPI) || limpia(cli) != cli || !hmac.Equal([]byte(firmaArchivo(cli+"/"+ruta)), []byte(r.URL.Query().Get("f"))) {
		http.NotFound(w, r)
		return
	}
	p, ok := dentro(dirCliente(cli), ruta)
	if !ok {
		http.NotFound(w, r)
		return
	}
	http.ServeFile(w, r, p)
}

var enIngles = []struct {
	re *regexp.Regexp
	en string
}{
	{regexp.MustCompile(`llave invalida o revocada: creala en la pagina, menu, Tus datos`), "invalid or revoked key: create one on the page, menu, Your data"},
	{regexp.MustCompile(`JSON invalido o de mas de (\d+) MB`), "invalid JSON or larger than $1 MB"},
	{regexp.MustCompile(`Velanovus esta ocupado atendiendo la web: intenta en unos segundos`), "Velanovus is busy serving the website: try again in a few seconds"},
	{regexp.MustCompile(`ya tienes un pedido en curso: la API atiende uno a la vez por llave`), "you already have a request in progress: the API serves one at a time per key"},
	{regexp.MustCompile(`se acabo la cuota de hoy \((\d+) pedidos\): vuelve manana`), "today's quota is used up ($1 requests): come back tomorrow"},
	{regexp.MustCompile(`maximo (\d+) pedidos por minuto`), "at most $1 requests per minute"},
	{regexp.MustCompile(`no se bajan URLs: manda el archivo en base64 \(data:<tipo>;base64,\.\.\.\)`), "URLs are not downloaded: send the file in base64 (data:<type>;base64,...)"},
	{regexp.MustCompile(`data: URL sin ;base64,`), "data: URL without ;base64,"},
	{regexp.MustCompile(`base64 invalido`), "invalid base64"},
	{regexp.MustCompile(`content debe ser texto o una lista de partes`), "content must be text or a list of parts"},
	{regexp.MustCompile(`tipo ("[^"]*") no soportado \(text, image_url, input_audio, file con file_data\)`), "type $1 not supported (text, image_url, input_audio, file with file_data)"},
	{regexp.MustCompile(`parte (\d+): `), "part $1: "},
	{regexp.MustCompile(`messages debe terminar con un mensaje de role user`), "messages must end with a message of role user"},
	{regexp.MustCompile(`mensaje de mas de (\d+) caracteres: adjuntalo como documento`), "message longer than $1 characters: attach it as a document"},
	{regexp.MustCompile(`^falta mensaje$`), "missing message"},
	{regexp.MustCompile(`^no hubo respuesta$`), "no answer"},
}

func mensajeAPI(r *http.Request, msg string) string {
	if !strings.HasPrefix(strings.ToLower(strings.TrimSpace(r.Header.Get("Accept-Language"))), "en") {
		return msg
	}
	for _, t := range enIngles {
		msg = t.re.ReplaceAllString(msg, t.en)
	}
	return msg
}

func errorOAI(w http.ResponseWriter, r *http.Request, codigo int, msg, tipo string) {
	jsonResp(w, codigo, map[string]any{"error": map[string]any{"message": mensajeAPI(r, msg), "type": tipo, "code": tipo}})
}

// GET /api/v1/models
func modelosAPI(w http.ResponseWriter, r *http.Request) {
	m := func(id string) map[string]any {
		return map[string]any{"id": id, "object": "model", "created": 1764288000, "owned_by": "velanovus"}
	}
	jsonResp(w, 200, map[string]any{"object": "list", "data": []any{m(modeloAPI), m(modeloAPI + "-razona")}})
}

// POST /api/v1/chat/completions
func completionsHTTP(w http.ResponseWriter, r *http.Request) {
	ses := sesionDeLlave(r.Header.Get("Authorization"))
	if ses == "" {
		errorOAI(w, r, 401, "llave invalida o revocada: creala en la pagina, menu, Tus datos", "invalid_api_key")
		return
	}
	var q pedidoOAI
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, CuerpoAPIMax)).Decode(&q); err != nil {
		errorOAI(w, r, 400, fmt.Sprintf("JSON invalido o de mas de %d MB: %v", CuerpoAPIMax>>20, err), "invalid_request_error")
		return
	}
	hist, ultimo, adj, err := conversacionAPI(q.Messages)
	if err != nil {
		errorOAI(w, r, 400, err.Error(), "invalid_request_error")
		return
	}
	if enChat.Load() >= int32(*lugaresChat) || !apiUnaVez.TryLock() { // la web primero
		w.Header().Set("Retry-After", "20")
		errorOAI(w, r, 429, "Velanovus esta ocupado atendiendo la web: intenta en unos segundos", "server_busy")
		return
	}
	defer apiUnaVez.Unlock()
	if m := tomaCuota(ses, time.Now()); m != "" {
		w.Header().Set("Retry-After", "60")
		errorOAI(w, r, 429, m, "rate_limit_exceeded")
		return
	}
	defer sueltaCuota(ses)

	cli := prefijoAPI + ses
	c := &conversacion{ID: nuevoID(), Cliente: cli, Mensajes: hist, usado: time.Now()}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	var cuerpo bytes.Buffer
	mw := multipart.NewWriter(&cuerpo)
	mw.WriteField("conversacion", c.ID)
	mw.WriteField("mensaje", ultimo)
	mw.WriteField("idioma", idiomaDe(ultimo, "es"))
	if strings.Contains(q.Model, "razona") {
		mw.WriteField("razonar", "1")
	}
	if mt := max(q.MaxTokens, q.MaxCompletionTokens); mt > 0 {
		mw.WriteField("max_tokens", strconv.Itoa(mt))
	}
	for _, a := range adj {
		f, _ := mw.CreateFormFile("archivo", a.nombre)
		f.Write(a.datos)
	}
	mw.Close()
	adj = nil
	rq, _ := http.NewRequestWithContext(context.WithValue(r.Context(), claveCtx{}, cli), "POST", "/v1/chat", &cuerpo)
	rq.Header.Set("Content-Type", mw.FormDataContentType())
	rq.RemoteAddr = r.RemoteAddr

	id, creado, modelo := "chatcmpl-"+nuevoID(), time.Now().Unix(), modeloAPI+map[bool]string{true: "-razona"}[strings.Contains(q.Model, "razona")]
	e := &eventosAPI{h: http.Header{}}
	fl, _ := w.(http.Flusher)
	abierto := false
	var manda func(delta map[string]any, fin any, extra map[string]any)
	manda = func(delta map[string]any, fin any, extra map[string]any) { // un chunk del stream OpenAI
		if !abierto {
			abierto = true
			w.Header().Set("Content-Type", "text/event-stream")
			w.Header().Set("Cache-Control", "no-cache")
			w.Header().Set("X-Accel-Buffering", "no")
			manda(map[string]any{"role": "assistant", "content": ""}, nil, nil)
		}
		ch := map[string]any{"id": id, "object": "chat.completion.chunk", "created": creado, "model": modelo,
			"choices": []any{map[string]any{"index": 0, "delta": delta, "finish_reason": fin}}}
		for k, v := range extra {
			ch[k] = v
		}
		b, _ := json.Marshal(ch)
		fmt.Fprintf(w, "data: %s\n\n", b)
		if fl != nil {
			fl.Flush()
		}
	}
	if q.Stream {
		e.alTexto = func(t string) { manda(map[string]any{"content": t}, nil, nil) }
	}
	chat(e, rq)

	if e.codigo >= 400 {
		var m map[string]string
		json.Unmarshal(e.cuerpo.Bytes(), &m)
		errorOAI(w, r, e.codigo, m["error"], "invalid_request_error")
		return
	}
	texto := textoFinal(c)
	if e.resultado != nil {
		texto = textoResultado(e.resultado, texto)
	}
	if texto == "" {
		msg := "no hubo respuesta"
		if e.err != "" {
			msg = e.err
		}
		if abierto {
			b, _ := json.Marshal(map[string]any{"error": map[string]string{"message": mensajeAPI(r, msg), "type": "server_error"}})
			fmt.Fprintf(w, "data: %s\n\ndata: [DONE]\n\n", b)
			return
		}
		errorOAI(w, r, 502, msg, "server_error")
		return
	}
	host := hostSeguro(r)
	base := "http://" + host
	if r.TLS != nil || (publico(r) && r.Header.Get("X-Forwarded-Proto") == "https") {
		base = "https://" + host
	}
	as := archivosAPI(c, base)
	if soloWeb.Match(e.resultado) {
		texto, as, e.resultado = avisoSoloWeb[idiomaDe(ultimo, "es")], nil, nil
	}
	if e.formato != "" {
		crea := creaDocumento
		if e.monografia {
			crea = monografiaDoc
		}
		if d, err := crea(cli, texto, e.formato); err == nil {
			as = append(as, map[string]string{"nombre": filepath.Base(fmt.Sprint(d["nombre"])), "tipo": "documento", "url": enlaceAPI(base, fmt.Sprint(d["archivo"]))})
			if h, ok := d["html"].(string); ok {
				as = append(as, map[string]string{"nombre": strings.TrimSuffix(filepath.Base(fmt.Sprint(d["nombre"])), filepath.Ext(fmt.Sprint(d["nombre"]))) + ".html", "tipo": "documento", "url": base + h}) // enlace firmado (documento.go:enlacePagina)
			}
		}
	}
	todo := texto
	for i, a := range as {
		if i == 0 {
			todo += "\n\n"
		}
		todo += fmt.Sprintf("- [%s](%s)\n", a["nombre"], a["url"])
	}
	extra := map[string]any{"velanovus": map[string]any{"archivos": as, "resultado": e.resultado}}
	uso := 0
	for _, m := range hist {
		uso += m.tokens
	}
	usage := map[string]int{"prompt_tokens": uso + tokens(ultimo), "completion_tokens": tokens(texto), "total_tokens": uso + tokens(ultimo) + tokens(texto)}
	if q.Stream {
		ya := strings.TrimLeftFunc(e.mandado.String(), unicode.IsSpace)
		resto := strings.TrimPrefix(todo, ya)
		if !strings.HasPrefix(todo, ya) {
			resto = "\n\n---\n\n" + todo
		}
		if resto != "" {
			manda(map[string]any{"content": resto}, nil, nil)
		}
		manda(map[string]any{}, "stop", map[string]any{"velanovus": extra["velanovus"], "usage": usage})
		fmt.Fprint(w, "data: [DONE]\n\n")
		return
	}
	jsonResp(w, 200, map[string]any{"id": id, "object": "chat.completion", "created": creado, "model": modelo,
		"choices":   []any{map[string]any{"index": 0, "message": map[string]any{"role": "assistant", "content": todo}, "finish_reason": "stop"}},
		"usage":     usage,
		"velanovus": extra["velanovus"]})
}

// hostSeguro evita inyeccion de cabecera Host al construir enlaces absolutos de archivos de la API publica.
func hostSeguro(r *http.Request) string {
	h := strings.TrimSpace(r.Host)
	if !hostValido(h) || strings.ContainsAny(h, "/\\ \t\r\n@?") {
		return "127.0.0.1:8090"
	}
	return h
}

// cors: la API se puede llamar desde el JavaScript de cualquier pagina (va con llave Bearer, sin cookies)
func cors(h http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Access-Control-Allow-Origin", "*")
		w.Header().Set("Access-Control-Allow-Headers", "Authorization, Content-Type")
		w.Header().Set("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
		if r.Method == "OPTIONS" {
			w.WriteHeader(204)
			return
		}
		h(w, r)
	}
}
