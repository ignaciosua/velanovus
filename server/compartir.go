package main

import (
	"bytes"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"html"
	"html/template"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/yuin/goldmark"
	"github.com/yuin/goldmark/extension"
)

const (
	CompartidoVida       = 30 * 24 * time.Hour
	CompartidoArchivos   = 4
	CompartidoPorCliente = 50 // enlaces vivos por cliente
	// la conversacion completa: hasta 12 archivos y 400k caracteres (unas 16 versiones de un juego)
	CompartidoConvArchivos = 12
	CompartidoConvTexto    = 400000
	CompartidoMaxBytes     = 50 << 20 // por archivo
	CompartidoMaxTexto     = 100000   // caracteres: un juego completo son ~6k tokens (~25k caracteres); antes 20,000 lo cortaba
)

type ficha struct {
	ID       string    `json:"id"`
	Cliente  string    `json:"cliente"`
	Creado   time.Time `json:"creado"`
	Idioma   string    `json:"idioma"`
	Pregunta string    `json:"pregunta"`
	Texto    string    `json:"texto"`
	Archivos []fArch   `json:"archivos"`
	Turnos   []turnoF  `json:"turnos,omitempty"`
}
type fArch struct{ Nombre, Tipo, Archivo string }
type turnoF struct {
	Pregunta string  `json:"pregunta"`
	Texto    string  `json:"texto"`
	Archivos []fArch `json:"archivos,omitempty"`
}

// todos: los archivos publicados de la ficha (los de una respuesta o los de cada turno)
func (f *ficha) todos() []fArch {
	as := f.Archivos
	for _, t := range f.Turnos {
		as = append(as, t.Archivos...)
	}
	return as
}

// textoSim: el texto donde va la simulacion que corre (en una conversacion, la del ultimo turno que tiene una)
func (f *ficha) textoSim() (int, string) {
	for i := len(f.Turnos) - 1; i >= 0; i-- {
		if ini, _, _, _ := simDe(f.Turnos[i].Texto); ini >= 0 {
			return i, f.Turnos[i].Texto
		}
	}
	return -1, f.Texto
}

func (f *ficha) Pedido() string {
	p := strings.TrimSpace(f.Pregunta)
	if len(strings.Fields(p)) < 4 {
		return ""
	}
	return recorta(p, 400)
}

var reCompartido = regexp.MustCompile(`^[0-9a-f]{32}$`)

func dirCompartidos() string { d, _ := filepath.Abs(filepath.Join(*dirAPI, "compartidos")); return d }

func nuevoMid() string { b := make([]byte, 8); rand.Read(b); return hex.EncodeToString(b) }

// textosDe: los textos de un resultado (sin archivos ni datos sueltos), como en ultimoTexto
func textosDe(x any) (ts []string) {
	switch y := x.(type) {
	case string:
		if len(reLetras.FindAllString(y, 3)) >= 3 {
			ts = append(ts, strings.TrimSpace(y))
		}
	case []any:
		for _, z := range y {
			ts = append(ts, textosDe(z)...)
		}
	case map[string]any:
		if _, archivo := y["archivo"]; !archivo {
			for _, k := range []string{"respuesta", "resumen", "texto", "titulo", "descripcion"} { // orden estable (los mapas no lo tienen)
				if v, ok := y[k]; ok {
					ts = append(ts, textosDe(v)...)
				}
			}
		}
	}
	return
}

// numerosDe: los numeros (#n) de los archivos que trae un resultado
func numerosDe(x any) (ns []int) {
	switch y := x.(type) {
	case []any:
		for _, z := range y {
			ns = append(ns, numerosDe(z)...)
		}
	case map[string]any:
		if _, ok := y["archivo"]; ok {
			if n, ok := y["n"].(float64); ok {
				return []int{int(n)}
			}
		}
		for _, z := range y {
			ns = append(ns, numerosDe(z)...)
		}
	}
	return
}

func (c *conversacion) armaFicha(mid string) (*ficha, []*archivoConv, bool) {
	for j, m := range c.Mensajes {
		if m.uid != mid || (m.Role != "assistant" && m.Role != "tool") {
			continue
		}
		f := &ficha{Idioma: c.Idioma}
		for k := j - 1; k >= 0; k-- {
			if c.Mensajes[k].Role == "user" {
				f.Pregunta, _, _ = strings.Cut(c.Mensajes[k].Content, "\n[archivos:")
				f.Idioma = idiomaDe(f.Pregunta, c.Idioma)
				break
			}
		}
		var as []*archivoConv
		if m.Role == "assistant" {
			f.Texto = m.Content
		} else if len(m.vista) > 0 {
			var v map[string]any
			if json.Unmarshal(m.vista, &v) == nil {
				f.Texto = strings.Join(textosDe(v["respuesta"]), "\n\n")
				vistos := map[int]bool{}
				for _, n := range numerosDe(v["respuesta"]) {
					for _, a := range c.archivos() {
						if a.N == n && a.Origen != "subido" && !vistos[n] && len(as) < CompartidoArchivos {
							vistos[n] = true
							as = append(as, a)
						}
					}
				}
				if f.Texto == "" && len(as) == 0 { // clima, tipo de cambio...: los datos tal cual
					b, _ := json.MarshalIndent(v["respuesta"], "", "  ")
					f.Texto = string(b)
				}
			}
		}
		f.Pregunta, f.Texto = corta(f.Pregunta, 2000), corta(f.Texto, CompartidoMaxTexto)
		return f, as, true
	}
	return nil, nil, false
}

// armaConversacion: todos los turnos visibles, con lo mismo que armaFicha publica de cada respuesta (los archivos generados, no los subidos)
func (c *conversacion) armaConversacion() (*ficha, [][]*archivoConv, bool) {
	f, total, nArch, ultima := &ficha{Idioma: c.Idioma}, 0, 0, "\x00"
	var as [][]*archivoConv
	for _, m := range c.Mensajes {
		if m.uid == "" || m.oculto || (m.Role != "assistant" && m.Role != "tool") {
			continue
		}
		g, a, ok := c.armaFicha(m.uid)
		if !ok || (g.Texto == "" && len(a) == 0) {
			continue
		}
		if total += len(g.Texto); total > CompartidoConvTexto { // ponytail: se corta al final; si hace falta, plegar el codigo de las versiones viejas
			break
		}
		a = a[:min(len(a), CompartidoConvArchivos-nArch)]
		nArch += len(a)
		p := g.Pregunta
		if p == ultima {
			p = ""
		} else {
			ultima = p
		}
		if f.Pregunta == "" {
			f.Pregunta = g.Pregunta
		}
		f.Turnos = append(f.Turnos, turnoF{Pregunta: p, Texto: g.Texto})
		as = append(as, a)
	}
	return f, as, len(f.Turnos) > 0
}

func compartirHTTP(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	if r.Method == "DELETE" {
		id := r.PathValue("id")
		f, err := leeFicha(id)
		if err != nil || f.Cliente != cli {
			jsonResp(w, 404, map[string]string{"error": "no existe"})
			return
		}
		os.RemoveAll(filepath.Join(dirCompartidos(), id))
		jsonResp(w, 200, map[string]bool{"ok": true})
		return
	}
	var q struct {
		Conversacion, Mid string
		Todo              bool
	}
	if json.NewDecoder(io.LimitReader(r.Body, 4096)).Decode(&q) != nil || (q.Mid == "" && !q.Todo) {
		jsonResp(w, 400, map[string]string{"error": "falta el mensaje a compartir"})
		return
	}
	convsMu.Lock()
	c := convs[q.Conversacion]
	convsMu.Unlock()
	if c == nil || c.Cliente != cli {
		jsonResp(w, 404, map[string]string{"error": "no existe"})
		return
	}
	c.mu.Lock()
	var (
		f   *ficha
		as  []*archivoConv
		ast [][]*archivoConv
		ok  bool
	)
	if q.Todo {
		f, ast, ok = c.armaConversacion()
	} else {
		f, as, ok = c.armaFicha(q.Mid)
	}
	c.mu.Unlock()
	if !ok {
		jsonResp(w, 404, map[string]string{"error": "ese mensaje ya no esta en la conversacion"})
		return
	}
	if enlacesDe(cli) >= CompartidoPorCliente {
		jsonResp(w, 429, map[string]string{"error": "Ya tienes muchos enlaces públicos: quita algunos o espera a que caduquen"})
		return
	}
	id := nuevoMid() + nuevoMid()
	d := filepath.Join(dirCompartidos(), id)
	if os.MkdirAll(d, 0o700) != nil {
		jsonResp(w, 500, map[string]string{"error": "no se pudo compartir"})
		return
	}
	f.ID, f.Cliente, f.Creado = id, cli, time.Now()
	k := 0
	guarda := func(as []*archivoConv) (out []fArch) {
		for _, a := range as {
			ruta := a.ruta
			if st, err := os.Stat(ruta); err != nil {
				continue
			} else if st.Size() > CompartidoMaxBytes {
				if a.Tipo != "video" {
					continue
				}
				if ruta = achicaVideo(ruta, CompartidoMaxBytes); ruta == "" {
					continue
				}
			}
			k++
			nom := "f" + strconv.Itoa(k) + strings.ToLower(filepath.Ext(a.ruta))
			if copia(ruta, filepath.Join(d, nom)) == nil {
				out = append(out, fArch{a.Nombre, a.Tipo, nom})
			}
		}
		return
	}
	f.Archivos = guarda(as)
	for i, a := range ast {
		f.Turnos[i].Archivos = guarda(a)
	}
	b, _ := json.Marshal(f)
	if os.WriteFile(filepath.Join(d, "ficha.json"), b, 0o600) != nil {
		os.RemoveAll(d)
		jsonResp(w, 500, map[string]string{"error": "no se pudo compartir"})
		return
	}
	jsonResp(w, 200, map[string]string{"id": id, "url": "/c/" + id})
}

func corta(t string, n int) string {
	t = strings.TrimSpace(t)
	if r := []rune(t); len(r) > n {
		return string(r[:n-1]) + "…"
	}
	return t
}

func copia(de, a string) error {
	x, err := os.Open(de)
	if err != nil {
		return err
	}
	defer x.Close()
	y, err := os.OpenFile(a, os.O_CREATE|os.O_WRONLY|os.O_EXCL, 0o600)
	if err != nil {
		return err
	}
	_, err = io.Copy(y, io.LimitReader(x, CompartidoMaxBytes))
	return errorsJoin(err, y.Close())
}

func errorsJoin(a, b error) error {
	if a != nil {
		return a
	}
	return b
}

func leeFicha(id string) (*ficha, error) {
	if !reCompartido.MatchString(id) {
		return nil, os.ErrNotExist
	}
	b, err := os.ReadFile(filepath.Join(dirCompartidos(), id, "ficha.json"))
	if err != nil {
		return nil, err
	}
	var f ficha
	if err := json.Unmarshal(b, &f); err != nil {
		return nil, err
	}
	if time.Since(f.Creado) > CompartidoVida {
		return nil, os.ErrNotExist
	}
	return &f, nil
}

var plantillaCompartido = template.Must(template.New("c").Parse(`<!DOCTYPE html>
<html lang="{{.Lang}}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>{{.Titulo}} · Velanovus</title>
<meta property="og:title" content="{{.Titulo}}"><meta property="og:description" content="{{.Desc}}"><meta property="og:site_name" content="Velanovus">
<meta property="og:image" content="{{.Imagen}}"><meta name="twitter:card" content="summary_large_image">
<style>body{font:16px/1.55 system-ui,sans-serif;max-width:760px;margin:0 auto;padding:24px 16px;color:#f2f2f2;background:#000;color-scheme:dark}
a{color:#fff}.p{background:#161616;border:1px solid #2a2a2a;border-radius:12px;padding:12px 16px;margin:16px 0}.p small{color:#bdbdbd}.r{white-space:pre-wrap;word-wrap:break-word}
header a{display:inline-flex;align-items:center;gap:10px;text-decoration:none}header img{filter:invert(1)}
img,video{max-width:100%;border-radius:10px}audio{width:100%}footer{margin-top:32px;border-top:1px solid #333;padding-top:16px;color:#d6d6d6}
.md table{border-collapse:collapse;display:block;overflow-x:auto}.md th,.md td{border:1px solid #333;padding:6px 10px}.md pre{background:#111;border:1px solid #2a2a2a;border-radius:10px;padding:12px;overflow-x:auto}
.md code{font:14px ui-monospace,monospace}.sim{overflow:hidden;border-radius:10px}.sim iframe{width:100%;height:min(70vh,520px);border:0;background:#111;display:block}.v3{display:block}.v3 iframe{aspect-ratio:1;height:auto;max-height:70vh;background:#f4f4f4}summary{cursor:pointer;color:#bdbdbd}.md blockquote{margin:0;border-left:3px solid #555;padding-left:12px;color:#d6d6d6}
.b{display:inline-block;margin-top:8px;padding:10px 18px;border-radius:999px;background:#fff;color:#000;text-decoration:none;font-weight:600}</style></head><body>
<header><a href="/" aria-label="Velanovus"><img src="/logo-emblema.svg" alt="" width="34" height="28"><img src="/logo-letras.svg" alt="Velanovus" width="150" height="12"></a></header>
{{range .Turnos}}{{if .Pregunta}}<div class="p"><small>{{$.T.Pidio}}</small><div class="r">{{.Pregunta}}</div></div>{{end}}
{{range .Archivos}}<p>{{if eq .Tipo "imagen"}}<img src="/c/{{$.F.ID}}/f/{{.Archivo}}" alt="{{.Nombre}}">{{else if eq .Tipo "audio"}}<audio controls src="/c/{{$.F.ID}}/f/{{.Archivo}}"></audio>{{else if eq .Tipo "video"}}<video controls src="/c/{{$.F.ID}}/f/{{.Archivo}}"></video>{{else if eq .Tipo "modelo3d"}}<span class="sim v3"><iframe src="/visor3d.html#u=/c/{{$.F.ID}}/f/{{.Archivo}}&amp;l={{$.Lang}}" title="{{$.T.Modelo3D}}"></iframe></span><a class="b" href="/c/{{$.F.ID}}/f/{{.Archivo}}" download="{{.Nombre}}">⬇ {{$.T.Bajar3D}}</a>{{else}}<a href="/c/{{$.F.ID}}/f/{{.Archivo}}">{{.Nombre}}</a>{{end}}</p>{{end}}
{{if .Cuerpo}}<div class="md">{{.Cuerpo}}</div>{{end}}{{end}}
<footer>{{.T.Hecho}}<br>{{with .F.Pedido}}<a class="b" href="/?p={{.}}">{{$.T.Igual}}</a>{{else}}<a class="b" href="/">{{.T.Prueba}}</a>{{end}} <a class="b wa" href="https://wa.me/?text={{printf "%s/c/%s" .Base .F.ID | urlquery}}" target="_blank" rel="noopener">{{.T.WA}}</a><p><small>{{.T.Aviso}}</small></p></footer>
</body></html>`))

var textosCompartido = map[string]map[string]string{
	"es": {"Pidio": "Se pidió", "Hecho": "Hecho con Velanovus.", "Prueba": "Abrir Velanovus", "Igual": "Haz uno igual",
		"Aviso": "Lo compartió quien hizo la petición. El enlace caduca a los 30 días.", "Titulo": "Resultado compartido", "Codigo": "Ver código", "WA": "Mandar por WhatsApp", "Modelo3D": "Modelo 3D", "Bajar3D": "Descargar el modelo 3D (GLB)"},
	"en": {"Pidio": "Request", "Hecho": "Made with Velanovus.", "Prueba": "Open Velanovus", "Igual": "Make one like this",
		"Aviso": "Shared by the person who made the request. The link expires after 30 days.", "Titulo": "Shared result", "Codigo": "View code", "WA": "Send on WhatsApp", "Modelo3D": "3D model", "Bajar3D": "Download the 3D model (GLB)"},
}

// GET /c/{id} (la pagina) y /c/{id}/f/{nombre} (sus archivos); publicas, sin sesion
func compartidoHTTP(w http.ResponseWriter, r *http.Request) {
	f, err := leeFicha(r.PathValue("id"))
	if err != nil {
		http.NotFound(w, r)
		return
	}
	w.Header().Set("X-Robots-Tag", "noindex")
	if nom := r.PathValue("nombre"); nom != "" {
		for _, a := range f.todos() {
			if a.Archivo == nom {
				http.ServeFile(w, r, filepath.Join(dirCompartidos(), f.ID, nom))
				return
			}
		}
		http.NotFound(w, r)
		return
	}
	lang := "es"
	if f.Idioma == "en" {
		lang = "en"
	}
	T := textosCompartido[lang]
	titulo := recorta(strings.Join(strings.Fields(f.Pregunta), " "), 90)
	if titulo == "" {
		titulo = T["Titulo"]
	}
	base := "http://" + hostSeguro(r)
	if r.Header.Get("X-Forwarded-Proto") == "https" && publico(r) {
		base = "https://" + hostSeguro(r)
	}
	img := base + "/icono-512.png"
	for _, a := range f.todos() {
		if a.Tipo == "imagen" {
			img = base + "/c/" + f.ID + "/f/" + a.Archivo
			break
		}
	}
	type vistaTurno struct {
		Pregunta string
		Archivos []fArch
		Cuerpo   template.HTML
	}
	ts, desc := []vistaTurno{{f.Pregunta, f.Archivos, ""}}, f.Texto
	if f.Texto != "" {
		ts[0].Cuerpo = cuerpoCompartido(f.ID, f.Texto, true, T)
	}
	if len(f.Turnos) > 0 {
		si, _ := f.textoSim()
		ts, desc = nil, f.Turnos[0].Texto
		for i, t := range f.Turnos {
			ts = append(ts, vistaTurno{t.Pregunta, t.Archivos, cuerpoCompartido(f.ID, t.Texto, i == si, T)})
		}
	}
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	plantillaCompartido.Execute(w, map[string]any{"F": f, "T": T, "Lang": lang, "Base": base, "Titulo": titulo, "Desc": recorta(strings.Join(strings.Fields(reBloqueCod.ReplaceAllString(desc, "")), " "), 160), "Imagen": img, "Turnos": ts})
}

func enlacesDe(cli string) (n int) {
	ds, _ := os.ReadDir(dirCompartidos())
	for _, d := range ds {
		if f, err := leeFicha(d.Name()); err == nil && f.Cliente == cli {
			n++
		}
	}
	return
}

// limpiaCompartidos: los caducados; con cli, todos los de ese cliente ("Borrar mis datos")
func limpiaCompartidos(cli string) {
	ds, _ := os.ReadDir(dirCompartidos())
	for _, d := range ds {
		b, err := os.ReadFile(filepath.Join(dirCompartidos(), d.Name(), "ficha.json"))
		var f ficha
		if err != nil || json.Unmarshal(b, &f) != nil || time.Since(f.Creado) > CompartidoVida || (cli != "" && f.Cliente == cli) {
			if i, e := d.Info(); err == nil || (e == nil && time.Since(i.ModTime()) > time.Hour) { // una a medio escribir (sin ficha todavia) se deja una hora
				os.RemoveAll(filepath.Join(dirCompartidos(), d.Name()))
			}
		}
	}
}

// simDe: la ultima simulacion del texto (el mismo criterio que la UI: el ultimo bloque html o js, que es el que se abre solo)
func simDe(texto string) (ini, fin int, code, lang string) {
	ini = -1
	for _, m := range reBloqueCod.FindAllStringSubmatchIndex(texto, -1) {
		if l := strings.ToLower(texto[m[2]:m[3]]); reEjecutable.MatchString(l) {
			ini, fin, code, lang = m[0], m[1], texto[m[4]:m[5]], l
		}
	}
	return
}

var (
	reEjecutable = regexp.MustCompile(`^(html?|js|javascript)$`)
	reCodigoEjec = regexp.MustCompile(`(?s)<pre><code class="language-(?:html?|js|javascript)">.*?</code></pre>`) // el que no corre
	mdCompartido = goldmark.New(goldmark.WithExtensions(extension.GFM))                                           // sin WithUnsafe: el HTML crudo del texto no pasa
)

var reCabeza = []*regexp.Regexp{regexp.MustCompile(`(?i)<head(\s[^>]*)?>`), regexp.MustCompile(`(?i)<html[^>]*>`), regexp.MustCompile(`(?i)^\s*<!doctype[^>]*>`)}

const marcaSim = "MARCASIMVELANOVUS"

// cuerpoCompartido: el texto en markdown; la simulacion (si corre), en su iframe aislado con el codigo plegado debajo; el codigo de las
// versiones anteriores de una conversacion, plegado
func cuerpoCompartido(id, txt string, corre bool, T map[string]string) template.HTML {
	orig := txt
	ini, fin, code, _ := simDe(txt)
	if !corre {
		ini = -1
	}
	if ini >= 0 {
		txt = txt[:ini] + "\n\n" + marcaSim + "\n\n" + txt[fin:]
	}
	var b bytes.Buffer
	if mdCompartido.Convert([]byte(txt), &b) != nil {
		return template.HTML("<div class=\"r\">" + html.EscapeString(orig) + "</div>")
	}
	out := reCodigoEjec.ReplaceAllString(b.String(), "<details><summary>"+T["Codigo"]+"</summary>$0</details>")
	if ini >= 0 {
		u := "/c/" + id + "/sim"
		out = strings.Replace(out, "<p>"+marcaSim+"</p>", `<div class="sim"><iframe sandbox="allow-scripts" src="`+u+`" title="Simulación"></iframe></div><script src="/ajusta.js" data-solo></script><details><summary>`+T["Codigo"]+`</summary><pre><code>`+html.EscapeString(code)+`</code></pre></details>`, 1)
	}
	return template.HTML(out)
}

// los nombres de sprite("...") y otros textos cortos en ingles (por si los llama con variables), como preludioSprites de la UI
var (
	reSpriteLit     = regexp.MustCompile("\\bsprite\\(\\s*(?:\"([^\"\\n]{1,80})\"|'([^'\\n]{1,80})'|`([^`\\n]{1,80})`)\\s*\\)")
	reTextoCorto    = regexp.MustCompile("\"([a-z][a-z ]{1,28}[a-z])\"|'([a-z][a-z ]{1,28}[a-z])'|`([a-z][a-z ]{1,28}[a-z])`")
	reNoSprite      = regexp.MustCompile(`^(2d|webgl|px|none|block|flex|center|left|right|top|bottom|auto|absolute|relative|hidden|white|black|red|green|blue|keydown|keyup|click|mousemove|mousedown|mouseup|touchstart|load|resize|canvas|div|span|button|bold|normal|middle|alphabetic|round|butt|square|source over|lighter)$`)
	reTW            = regexp.MustCompile(`(?i)<link[^>]*(tailwind|basecoat)[^>]*>|<script[^>]*(tailwind|basecoat)[^>]*>\s*</script>`)
	reSpritePropioF = regexp.MustCompile(`\bfunction\s+sprite\s*\(`)
	reSpritePropioV = regexp.MustCompile(`\b(const|let|var)\s+sprite\s*=`)
)

func nombresSprites(code string) []string {
	vistos, ns := map[string]bool{}, []string{}
	agrega := func(ms [][]string, filtra bool) {
		for _, m := range ms {
			n := m[1] + m[2] + m[3]
			if !vistos[n] && len(ns) < 40 && !(filtra && reNoSprite.MatchString(n)) {
				vistos[n] = true
				ns = append(ns, n)
			}
		}
	}
	agrega(reSpriteLit.FindAllStringSubmatch(code, -1), false)
	agrega(reTextoCorto.FindAllStringSubmatch(code, -1), true)
	return ns
}

// paginaSim: el documento que corre en el iframe, armado como pagina() de la UI (sin el espia ni la sonda: aqui no hay Bonsai que corregir)
func paginaSim(code, lang string) string {
	mide, _ := uiFS.ReadFile("ui/mide.js")
	tactil, _ := uiFS.ReadFile("ui/tactil.js") // controles en pantalla para jugar en celular
	cab := "<script>" + string(mide) + "</script><script>" + string(tactil) + "</script>"
	if strings.Contains(code, "sprite(") {
		code = reSpritePropioV.ReplaceAllString(reSpritePropioF.ReplaceAllString(code, "function spriteDeGemma("), "$1 spriteDeGemma =")
		d, _ := buscaSprites(nombresSprites(code)) // sin biblioteca: cuadros magenta, como en la UI
		j, _ := json.Marshal(d)
		pre, _ := uiFS.ReadFile("ui/preludio.js")
		cab += "<script>window.SPRITES=" + strings.ReplaceAll(string(j), "<", "\\u003c") + "</script><script>" + string(pre) + "</script>"
	}
	if strings.Contains(code, "sonido(") {
		d, _ := sonidosPagina(nombresSonidos(code))
		j, _ := json.Marshal(d)
		js, _ := uiFS.ReadFile("ui/sonidos.js")
		cab += "<script>window.SONIDOS=" + strings.ReplaceAll(string(j), "<", "\\u003c") + "</script><script>" + string(js) + "</script>"
	}
	if reTHREE.MatchString(code) { // 3D (modelos3d.go): three.js local, los GLB en base64 y modelo()
		code = reModeloPropioV.ReplaceAllString(reModeloPropioF.ReplaceAllString(code, "function modeloDeGemma("), "$1 modeloDeGemma =")
		code = reTerrenoPropio.ReplaceAllString(code, "$1 $2 = window.$3(")
		cab += preludio3dServidor(code)
	}
	if strings.Contains(strings.ToLower(code), "tailwind") {
		if tw, err := uiFS.ReadFile("ui/tailwind.js"); err == nil {
			cab += "<script>window.tailwind = window.tailwind || {};" + strings.ReplaceAll(string(tw), "</script", "<\\/script") + "</script>"
		}
	}
	cab += bibliotecasSim(code)
	if fs := fotosDe(code); len(fs) > 0 {
		d, _ := fotosPagina("", fs, false)
		j, _ := json.Marshal(d)
		cab = "<script>window.__FOTOS=" + strings.ReplaceAll(string(j), "<", "\\u003c") + "</script>" + cab
	}
	doc := code
	if lang != "html" && lang != "htm" {
		doc = `<!doctype html><html><head></head><body style="margin:0;font-family:sans-serif"><canvas id="c" width="800" height="400"></canvas><script>` + code + `</script></body></html>`
	}
	doc = reTW.ReplaceAllString(doc, "")
	for k, re := range reCabeza { // como conCabecera de la UI: dentro de <head>, si no tras <html> (con su <head>), si no tras el doctype
		if loc := re.FindStringIndex(doc); loc != nil {
			if k == 1 {
				cab = "<head>" + cab + "</head>"
			}
			return doc[:loc[1]] + cab + doc[loc[1]:]
		}
	}
	return cab + doc
}

// GET /c/{id}/sim: la simulacion del resultado compartido (CSP cspSim: sandbox, sin red)
func simCompartidaHTTP(w http.ResponseWriter, r *http.Request) {
	f, err := leeFicha(r.PathValue("id"))
	if err != nil {
		http.NotFound(w, r)
		return
	}
	_, txt := f.textoSim()
	ini, _, code, lang := simDe(txt)
	if ini < 0 {
		http.NotFound(w, r)
		return
	}
	w.Header().Set("X-Robots-Tag", "noindex")
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	io.WriteString(w, paginaSim(code, lang))
}

var (
	reChartSim  = regexp.MustCompile(`\bnew\s+Chart\s*\(`)
	reTexSim    = regexp.MustCompile(`\\[(\[]|\$\$`)
	reCartelSim = regexp.MustCompile(`(?i)class=["'][^"']*\b(cartel|espectacular|hoja-trabajo)\b`)
	reIGSim     = regexp.MustCompile(`(?i)class=["']infographic|text/infographic`)
)

func bibliotecasSim(code string) string {
	sc := func(js string) string {
		return "<script>" + strings.ReplaceAll(js, "</script", "<\\/script") + "</script>"
	}
	lee := func(n string) string { b, _ := uiFS.ReadFile("ui/" + n); return string(b) }
	cab := ""
	if reChartSim.MatchString(code) {
		cab += sc(lee("chart.js"))
	}
	if strings.Contains(strings.ToLower(code), "mermaid") {
		cab += sc(lee("mermaid.js"))
	}
	ig, ca, bc := reIGSim.MatchString(code), reCartelSim.MatchString(code), strings.Contains(strings.ToLower(code), "basecoat")
	if ig || ca || bc {
		cab += sc("window.__ICONOS = "+lee("iconos.json")+".iconos;") + sc(lee("iconos.js"))
	}
	if ig {
		cab += sc("/*! @antv/infographic 0.2.20, MIT, https://github.com/antvis/Infographic */\n" + lee("infografia.js"))
	}
	if ca {
		cab += "<style>" + lee("nunito.css") + "</style>"
		if reTexSim.MatchString(code) {
			cab += sc(lee("katex/katex.min.js"))
		}
		cab += sc(lee("cartel.js"))
	}
	if bc {
		cab += "<style>/*! Basecoat 1.3.0, MIT, Ronan Berder */" + fuentesDe(code) + lee("basecoat.css") + "</style>" + sc(lee("basecoat.js")) + sc(lee("sitio.js"))
	}
	return cab
}

func fuentesDe(code string) string {
	var f struct{ Fuentes map[string]string }
	b, _ := uiFS.ReadFile("ui/fuentes.json")
	json.Unmarshal(b, &f)
	low, css := strings.ToLower(code), ""
	nombres := make([]string, 0, len(f.Fuentes))
	for n := range f.Fuentes {
		nombres = append(nombres, n)
	}
	sort.Strings(nombres)
	for _, n := range nombres {
		if strings.Contains(low, strings.ToLower(n)) {
			css += f.Fuentes[n]
		}
	}
	return css
}

// achicaVideo: copia recomprimida (H.264 + AAC, <= 720p) que pesa menos de max, junto al original (<ruta>.ligero.mp4, se reusa);
// "" si no se puede. La tasa sale de la duracion; con menos de 250 kb/s de video ya no se ve: mejor no compartirlo.
func achicaVideo(ruta string, max int64) string {
	sal := strings.TrimSuffix(ruta, filepath.Ext(ruta)) + ".ligero.mp4"
	if st, err := os.Stat(sal); err == nil && st.Size() <= max && st.Size() > 0 {
		return sal
	}
	out, err := exec.Command("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ruta).Output()
	dur, _ := strconv.ParseFloat(strings.TrimSpace(string(out)), 64)
	if err != nil || dur <= 0 {
		return ""
	}
	kbps := int(float64(max)*8*.9/dur/1000) - 96
	if kbps < 250 {
		return ""
	}
	tmp := sal + ".tmp.mp4"
	v := strconv.Itoa(kbps) + "k"
	for _, cod := range [][]string{{"h264_nvenc", "-preset", "p4"}, {"libx264", "-preset", "veryfast"}} {
		args := append([]string{"-nostdin", "-v", "error", "-y", "-i", ruta, "-vf", "scale='min(1280,iw)':-2", "-c:v"}, cod...)
		args = append(args, "-b:v", v, "-maxrate", v, "-bufsize", strconv.Itoa(2*kbps)+"k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", tmp)
		if exec.Command("ffmpeg", args...).Run() == nil {
			if st, err := os.Stat(tmp); err == nil && st.Size() <= max && os.Rename(tmp, sal) == nil {
				return sal
			}
		}
	}
	os.Remove(tmp)
	return ""
}
