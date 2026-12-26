package main

import (
	"bufio"
	"encoding/json"
	"errors"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"time"
)

type reemplazo struct {
	re  *regexp.Regexp
	por string
}

var reemplazos = []reemplazo{
	{regexp.MustCompile(`(?i)[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}`), "[correo]"},
	{regexp.MustCompile(`(?i)\b[a-z]{4}\d{6}[hm][a-z]{5}[a-z0-9]\d\b`), "[CURP]"},
	{regexp.MustCompile(`(?i)\b[a-z]{6}\d{8}[hm]\d{3}\b`), "[clave de elector]"},
	{regexp.MustCompile(`(?i)\b[a-z&]{3,4}\d{6}[a-z0-9]{3}\b`), "[RFC]"},
	{regexp.MustCompile(`\b(?:\d[ -]?){12,18}\d\b`), "[número de cuenta]"}, // tarjetas (13-19 digitos) y CLABE (18)
	{regexp.MustCompile(`\b(?:\d{1,3}\.){3}\d{1,3}\b`), "[IP]"},
	{regexp.MustCompile(`(?i)\bc\.?\s?p\.?\s*\d{5}\b`), "[código postal]"},
	{regexp.MustCompile(`(?i)\b(?:calle|av\.|avenida|blvd\.?|boulevard|calzada|calz\.|privada|priv\.|cerrada|andador|carretera|camino)\s+[^\n,;]{2,50}?\s(?:#|no\.?\s|núm\.?\s|número\s)?\s*\d{1,5}\b`), "[dirección]"},
	{regexp.MustCompile(`(?i)\bcol(?:onia|\.)\s+[^\n,;]{2,40}`), "[colonia]"},
}

var reTel = regexp.MustCompile(`(?:\+\d{1,3}[\s.-]?)?\(?\b\d{2,3}\)?[\s.-]?\d{3,4}[\s.-]?\d{4}\b`)

func anonimiza(s string) string {
	for _, r := range reemplazos {
		s = r.re.ReplaceAllString(s, r.por)
	}
	return reTel.ReplaceAllStringFunc(s, func(t string) string { // un telefono tiene 10 a 13 digitos; las fechas y cantidades, menos
		n := 0
		for _, c := range t {
			if c >= '0' && c <= '9' {
				n++
			}
		}
		if n >= 10 && n <= 13 {
			return "[teléfono]"
		}
		return t
	})
}

// anonimizaJSON: cada texto dentro de un valor JSON cualquiera (las claves no)
func anonimizaJSON(v any) any {
	switch x := v.(type) {
	case string:
		return anonimiza(x)
	case []any:
		for i := range x {
			x[i] = anonimizaJSON(x[i])
		}
	case map[string]any:
		for k := range x {
			x[k] = anonimizaJSON(x[k])
		}
	}
	return v
}

func anonimizaCrudo(b json.RawMessage) json.RawMessage {
	var v any
	if len(b) == 0 || json.Unmarshal(b, &v) != nil {
		return b
	}
	out, _ := json.Marshal(anonimizaJSON(v))
	return out
}

// ---------- preferencias y borrado (derechos ARCO desde la propia pagina) ----------

func noEntrena(cli string) bool {
	cli = strings.TrimPrefix(cli, prefijoAPI) // la API (api_<sesion>) sigue la preferencia de la sesion duena de la llave
	_, err := os.Stat(filepath.Join(dirCliente(cli), "no_entrenar"))
	return err == nil
}

// GET|POST /v1/privacidad {entrenar, escolar}: si sus conversaciones (ya sin datos personales) pueden servir para entrenar
func privacidadHTTP(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	if r.Method == "POST" {
		var q struct{ Entrenar, Escolar *bool }
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<10)).Decode(&q) != nil {
			jsonResp(w, 400, map[string]string{"error": "JSON invalido"})
			return
		}
		if q.Entrenar != nil {
			f := filepath.Join(dirCliente(cli), "no_entrenar")
			if *q.Entrenar && !esEscolar(cli) { // en modo escolar no se entrena con sus conversaciones
				os.Remove(f)
			} else if !*q.Entrenar {
				os.MkdirAll(filepath.Dir(f), 0o700)
				os.WriteFile(f, nil, 0o600)
			}
		}
		if q.Escolar != nil {
			ponEscolar(cli, *q.Escolar)
		}
	}
	jsonResp(w, 200, map[string]bool{"entrenar": !noEntrena(cli), "escolar": esEscolar(cli)})
}

func exportaMisDatos(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	convsMu.Lock()
	var cs []*conversacion
	for _, c := range convs {
		if c.Cliente == cli || c.Cliente == prefijoAPI+cli { // y lo que mando por la API (api_publica.go)
			cs = append(cs, c)
		}
	}
	convsMu.Unlock()
	sort.Slice(cs, func(i, j int) bool { return cs[i].usado.Before(cs[j].usado) })
	conv := []map[string]any{}
	for _, c := range cs {
		c.mu.Lock()
		ms := []map[string]string{}
		for _, m := range c.Mensajes {
			if m.oculto || m.Role == "system" || m.Role == "tool" || strings.TrimSpace(m.Content) == "" {
				continue
			}
			ms = append(ms, map[string]string{"rol": m.Role, "texto": m.Content})
		}
		titulo, usado := c.Titulo, c.usado
		c.mu.Unlock()
		c.amu.Lock()
		as := []map[string]string{}
		api := c.Cliente != cli
		for _, a := range c.Archivos {
			u := a.URL
			if api { // la sesion web no abre la carpeta api_<sesion>: enlace firmado
				u = enlaceAPI("", a.URL)
			}
			as = append(as, map[string]string{"nombre": a.Nombre, "tipo": a.Tipo, "origen": a.Origen, "url": u})
		}
		c.amu.Unlock()
		x := map[string]any{"id": c.ID, "titulo": titulo, "ultimo_uso": usado.Format(time.RFC3339), "mensajes": ms, "archivos": as}
		if api {
			x["via"] = "api"
		}
		conv = append(conv, x)
	}
	mu := candado(dirMemoria(cli))
	mu.Lock()
	mem := []map[string]string{}
	for _, n := range cargaDir(dirMemoria(cli)).notas {
		if n.Texto != "" {
			mem = append(mem, map[string]string{"fecha": n.T, "texto": n.Texto})
		}
	}
	mu.Unlock()
	notas, err := leeNotasDisco(cli)
	if err != nil {
		jsonResp(w, 500, map[string]string{"error": "No se pudieron leer tus notas"})
		return
	}
	w.Header().Set("Content-Disposition", `attachment; filename="velanovus-mis-datos-`+time.Now().Format("2006-01-02")+`.json"`)
	w.Header().Set("Cache-Control", "no-store")
	jsonResp(w, 200, map[string]any{"servicio": "Velanovus", "exportado": time.Now().Format(time.RFC3339), "sesion": cli,
		"aviso":        "Las notas manuales se guardan sin vencimiento, tal como las escribiste. Puedes borrarlas en «Notas» o «Tus datos». Las conversaciones vencen tras 30 días sin uso y la memoria automática a los 30 días.",
		"preferencias": map[string]bool{"modo_escolar": esEscolar(cli)}, "conversaciones": conv, "memoria": mem, "notas": notas})
}

// DELETE /v1/mis-datos: conversaciones, archivos, memoria, preferencias y sus lineas en los registros; la sesion sigue (es un id al azar)
func borraMisDatos(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	llavesMu.Lock()
	if v := versionLlave(cli); v > 0 {
		llaves[cli] = -v
		guardaLlaves()
	}
	llavesMu.Unlock()
	if err := borraCliente(cli); err != nil || borraCliente(prefijoAPI+cli) != nil {
		jsonResp(w, 500, map[string]string{"error": "no se pudo borrar todo; intenta de nuevo"})
		return
	}
	if !publico(r) { // el agente es solo de esta computadora: desde fuera no se tocan sus pedidos
		if err := errors.Join(olvidaHabilidades(), olvidaAgente()); err != nil {
			jsonResp(w, 500, map[string]string{"error": "no se pudo borrar todo; intenta de nuevo"})
			return
		}
	}
	jsonResp(w, 200, map[string]bool{"ok": true})
}

// borraCliente: conversaciones, archivos, memoria, enlaces publicos y lineas de los registros de un cliente
func borraCliente(cli string) error {
	if err := marcaBorrado(cli, time.Now()); err != nil {
		return err
	}
	convsMu.Lock()
	for id, c := range convs {
		if c.Cliente == cli {
			delete(convs, id)
		}
	}
	convsMu.Unlock()
	d := dirCliente(cli)
	refsMu.Lock()
	for ruta := range refs {
		if strings.HasPrefix(ruta, d+string(filepath.Separator)) {
			delete(refs, ruta)
		}
	}
	refsMu.Unlock()
	mu := candado(dirMemoria(cli))
	mu.Lock()
	err := os.RemoveAll(d)
	mu.Unlock()
	limpiaCompartidos(cli) // sus enlaces publicos tambien
	if err != nil {
		return err
	}
	quitaDeRegistros(cli)
	olvidaArreglos()
	return nil
}

// quitaDeRegistros: cada .jsonl de -registros sin las lineas de ese cliente
func quitaDeRegistros(cli string) {
	marca := `"cliente":"` + cli + `"`
	fs, _ := filepath.Glob(filepath.Join(*dirReg, "*.jsonl"))
	regMu.Lock()
	defer regMu.Unlock()
	for _, f := range fs {
		filtraLineas(f, func(l string) bool { return !strings.Contains(l, marca) })
	}
}

// filtraLineas: reescribe f con las lineas que pasan (con regMu tomado); si no quita nada, no toca el archivo
func filtraLineas(f string, queda func(string) bool) {
	in, err := os.Open(f)
	if err != nil {
		return
	}
	var b strings.Builder
	s := bufio.NewScanner(in)
	s.Buffer(make([]byte, 1<<20), 64<<20)
	quito := false
	for s.Scan() {
		if l := s.Text(); queda(l) {
			b.WriteString(l + "\n")
		} else {
			quito = true
		}
	}
	in.Close()
	if quito && s.Err() == nil && os.WriteFile(f+".tmp", []byte(b.String()), 0o600) == nil {
		os.Rename(f+".tmp", f)
	}
}

// ---------- internet contra este equipo ----------

func publico(r *http.Request) bool {
	h, _, _ := net.SplitHostPort(r.RemoteAddr)
	return *proxyConfiable != "" && h == *proxyConfiable || desdeLAN(r) // el celular en casa (lan.go) ve lo mismo que internet
}

// soloLocal: rutas de diagnostico que internet no ve (404, como si no existieran)
func soloLocal(h http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if publico(r) {
			http.NotFound(w, r)
			return
		}
		h(w, r)
	}
}

func expertosPublicos(local http.HandlerFunc) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		if !publico(r) {
			local(w, r)
			return
		}
		resp, err := cliHTTP.Get(*trabajador + "/expertos")
		if err != nil {
			jsonResp(w, 503, map[string]string{"error": "trabajador no disponible"})
			return
		}
		defer resp.Body.Close()
		var todos map[string]map[string]any
		json.NewDecoder(resp.Body).Decode(&todos)
		out := map[string]map[string]any{}
		for n, e := range todos {
			if !strings.HasPrefix(n, "enrutador") {
				out[n] = map[string]any{"descripcion": e["descripcion"], "salida": e["salida"], "ejemplos": e["ejemplos"]}
			}
		}
		jsonResp(w, 200, out)
	}
}

const cspPagina = "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; " +
	"media-src 'self' data: blob:; font-src 'self' data:; connect-src 'self' blob: data:; frame-src 'self' blob: data:; worker-src 'self' blob:; object-src 'none'; " +
	"base-uri 'none'; form-action 'self'; frame-ancestors 'none'"

// cspArchivo: un archivo servido (HTML o SVG subido o generado) no ejecuta nada en nuestro origen aunque se abra directo
const cspArchivo = "sandbox; default-src 'none'; img-src 'self' data:; media-src 'self'; style-src 'unsafe-inline'"

// cspCompartido: la pagina publica de un resultado compartido no lleva scripts
const cspCompartido = "default-src 'none'; script-src 'self'; img-src 'self'; media-src 'self'; style-src 'unsafe-inline'; frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"

// cspSim: la simulacion compartida corre como en la UI: origen opaco (sandbox), sin red, solo su propio codigo en linea
const cspSim = "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline' 'unsafe-eval'; style-src 'unsafe-inline'; img-src data: blob:; " +
	"media-src data: blob:; font-src data:; connect-src blob: data:; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"

const cspVisor = "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; img-src 'self' blob: data:; connect-src 'self' blob: data:; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"

func seguridad(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		c := w.Header()
		c.Set("X-Content-Type-Options", "nosniff")
		c.Set("X-Frame-Options", "DENY")
		c.Set("Referrer-Policy", "no-referrer")
		c.Set("Permissions-Policy", "microphone=(self), camera=(), geolocation=(), payment=(), usb=()")
		c.Set("Cross-Origin-Opener-Policy", "same-origin")
		if strings.HasPrefix(r.URL.Path, "/v1/") || strings.HasPrefix(r.URL.Path, "/api/v1/") {
			c.Set("Cache-Control", "no-store")
		}
		if strings.HasSuffix(r.URL.Path, ".json") {
			c.Set("X-Robots-Tag", "noindex")
		}
		if strings.HasPrefix(r.URL.Path, "/v1/archivos/") || strings.HasPrefix(r.URL.Path, "/p/") || strings.HasPrefix(r.URL.Path, "/api/v1/archivos/") || strings.HasPrefix(r.URL.Path, "/c/") && strings.Contains(r.URL.Path, "/f/") {
			c.Set("Content-Security-Policy", cspArchivo)
		} else if strings.HasPrefix(r.URL.Path, "/c/") && strings.HasSuffix(r.URL.Path, "/sim") {
			c.Set("Content-Security-Policy", cspSim)
			c.Set("X-Frame-Options", "SAMEORIGIN")
		} else if strings.HasPrefix(r.URL.Path, "/c/") {
			c.Set("Content-Security-Policy", cspCompartido)
		} else if r.URL.Path == "/agente.html" { // nada en línea ni eval: lo que venga de los archivos nunca se ejecuta
			c.Set("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
		} else if r.URL.Path == "/visor3d.html" {
			c.Set("Content-Security-Policy", cspVisor)
			c.Set("X-Frame-Options", "SAMEORIGIN")
		} else {
			c.Set("Content-Security-Policy", cspPagina)
		}
		if strings.HasPrefix(r.URL.Path, "/v1/") && r.Method != http.MethodGet && r.Method != http.MethodHead && r.Method != http.MethodOptions && !mismaPagina(r) {
			guardianRegistraHTTP(r, 403, "csrf_otro_origen")
			jsonResp(w, 403, map[string]string{"error": "petición no permitida desde otro origen"})
			return
		}
		h.ServeHTTP(w, r)
	})
}
