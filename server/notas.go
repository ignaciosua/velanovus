package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"
)

const (
	NotasMax      = 500 // notas por cliente
	NotaTituloMax = 60
	NotaTextoMax  = 20000 // caracteres por nota
	NotasEnteras  = 6000  // si todas juntas caben (caracteres, ~1.5k tokens) van completas
	NotaTrozo     = 900   // caracteres por pedazo al buscar
	NotasTrozos   = 4     // pedazos por mensaje
	NotasTitulos  = 30    // titulos que se listan
	ZNotas        = 1.0   // mas bajo que la memoria: la persona encendio sus notas a proposito
)

type notaU struct {
	ID     int    `json:"id"`
	Titulo string `json:"titulo"`
	Texto  string `json:"texto"`
	Creada string `json:"creada"`
	Cambio string `json:"cambio"`
	Conv   string `json:"conv,omitempty"` // conversacion de donde salio (si salio del chat)
	Fija   bool   `json:"fija,omitempty"`
}

func archivoNotas(cli string) string { return filepath.Join(dirCliente(cli), "notas.json") }

func leeNotas(cli string) []notaU {
	ns, _ := leeNotasDisco(cli)
	return ns
}

func leeNotasDisco(cli string) ([]notaU, error) {
	b, err := os.ReadFile(archivoNotas(cli))
	if errors.Is(err, os.ErrNotExist) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	var ns []notaU
	if err := json.Unmarshal(b, &ns); err != nil {
		return nil, err
	}
	return ns, nil
}

func guardaNotas(cli string, ns []notaU) error {
	f := archivoNotas(cli)
	if err := os.MkdirAll(filepath.Dir(f), 0o755); err != nil {
		return err
	}
	tmp, err := os.CreateTemp(filepath.Dir(f), ".notas-*.tmp")
	if err != nil {
		return err
	}
	defer os.Remove(tmp.Name())
	err = json.NewEncoder(tmp).Encode(ns)
	if err = errors.Join(err, tmp.Close()); err != nil {
		return err
	}
	return os.Rename(tmp.Name(), f)
}

var reEncabezado = regexp.MustCompile(`^[#>*\-\s]+|[*_` + "`" + `]+`)

// tituloNota: el que dio la persona o la primera linea con texto (sin marcas de markdown), hasta 60 caracteres
func tituloNota(titulo, texto string) string {
	if strings.TrimSpace(titulo) != "" {
		return titulo
	}
	t := ""
	for _, l := range strings.Split(texto, "\n") {
		if l = strings.TrimSpace(reEncabezado.ReplaceAllString(l, "")); l != "" {
			t = l
			break
		}
	}
	if utf8.RuneCountInString(t) > NotaTituloMax {
		r := []rune(t)[:NotaTituloMax]
		t = strings.TrimSpace(string(r)) + "…"
	}
	if t == "" {
		t = "Nota"
	}
	return t
}

func cortaNota(s string, n int) string {
	if utf8.RuneCountInString(s) <= n {
		return s
	}
	return string([]rune(s)[:n])
}

// GET /v1/notas[?q=]: todas (fijas primero, luego la mas reciente) o las que coinciden. POST {titulo, texto, conv}: nueva.
// PUT /v1/notas/{id} {titulo, texto, fija}: cambia. DELETE /v1/notas/{id}: borra.
func notasHTTP(w http.ResponseWriter, r *http.Request) {
	gestionaNotas(w, r, guardaNotas)
}

func gestionaNotas(w http.ResponseWriter, r *http.Request, escribe func(string, []notaU) error) {
	cli := cliente(r)
	mu := candado(archivoNotas(cli))
	mu.Lock()
	defer mu.Unlock()
	ns, err := leeNotasDisco(cli)
	if err != nil {
		jsonResp(w, 500, map[string]string{"error": "No se pudieron leer tus notas"})
		return
	}
	guardar := func() bool {
		if escribe(cli, ns) != nil {
			jsonResp(w, 500, map[string]string{"error": "No se pudieron guardar los cambios"})
			return false
		}
		return true
	}
	ahora := time.Now().Format("2006-01-02 15:04")
	id, _ := strconv.Atoi(r.PathValue("id"))
	pos := -1
	for i, n := range ns {
		if n.ID == id {
			pos = i
		}
	}
	switch r.Method {
	case "POST", "PUT":
		var q struct {
			Titulo, Texto, Conv string
			Fija                *bool
		}
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<17)).Decode(&q) != nil {
			jsonResp(w, 400, map[string]string{"error": "JSON invalido"})
			return
		}
		if utf8.RuneCountInString(q.Texto) > NotaTextoMax {
			jsonResp(w, 400, map[string]string{"error": "La nota supera los 20 000 caracteres"})
			return
		}
		if utf8.RuneCountInString(q.Titulo) > NotaTituloMax && (pos < 0 || q.Titulo != ns[pos].Titulo) {
			jsonResp(w, 400, map[string]string{"error": "El título supera los 60 caracteres"})
			return
		}
		if (q.Texto != "" || r.Method == "POST") && strings.TrimSpace(q.Texto) == "" {
			jsonResp(w, 400, map[string]string{"error": "La nota está vacía"})
			return
		}
		if r.Method == "POST" {
			if len(ns) >= NotasMax {
				jsonResp(w, 400, map[string]string{"error": fmt.Sprintf("Llegaste al máximo de %d notas: borra alguna para guardar otra", NotasMax)})
				return
			}
			nid := 1
			for _, n := range ns {
				nid = max(nid, n.ID+1)
			}
			n := notaU{ID: nid, Titulo: tituloNota(q.Titulo, q.Texto), Texto: q.Texto, Creada: ahora, Cambio: ahora, Conv: cortaNota(q.Conv, 64)}
			ns = append(ns, n)
			if !guardar() {
				return
			}
			jsonResp(w, 200, n)
			return
		}
		if pos < 0 {
			jsonResp(w, 404, map[string]string{"error": "no existe esa nota"})
			return
		}
		n := &ns[pos]
		if q.Texto != "" {
			n.Texto = q.Texto
		}
		if q.Titulo != "" || q.Texto != "" {
			n.Titulo = tituloNota(q.Titulo, n.Texto)
		}
		if q.Fija != nil {
			n.Fija = *q.Fija
		}
		n.Cambio = ahora
		if !guardar() {
			return
		}
		jsonResp(w, 200, *n)
		return
	case "DELETE":
		if pos < 0 {
			jsonResp(w, 404, map[string]string{"error": "no existe esa nota"})
			return
		}
		ns = append(ns[:pos], ns[pos+1:]...)
		if !guardar() {
			return
		}
	}
	if q := strings.TrimSpace(r.URL.Query().Get("q")); q != "" {
		ns = buscaNotas(cli, ns, q)
	} else {
		ordenaNotas(ns)
	}
	if ns == nil {
		ns = []notaU{} // [] y no null: la UI pintaba sin fin con null
	}
	jsonResp(w, 200, map[string]any{"notas": ns, "max": NotasMax})
}

func ordenaNotas(ns []notaU) {
	sort.SliceStable(ns, func(a, b int) bool {
		if ns[a].Fija != ns[b].Fija {
			return ns[a].Fija
		}
		if ns[a].Cambio != ns[b].Cambio {
			return ns[a].Cambio > ns[b].Cambio
		}
		return ns[a].ID > ns[b].ID // mismo minuto: la mas nueva arriba
	})
}

// buscaNotas (buscador del panel): las que tienen todas las palabras, y si no hay, las parecidas por significado
func buscaNotas(cli string, ns []notaU, q string) []notaU {
	ps := strings.Fields(strings.ToLower(q))
	var out []notaU
	for _, n := range ns {
		t, ok := strings.ToLower(n.Titulo+"\n"+n.Texto), true
		for _, p := range ps {
			ok = ok && strings.Contains(t, p)
		}
		if ok {
			out = append(out, n)
		}
	}
	if len(out) > 0 || len(ns) == 0 {
		ordenaNotas(out)
		return out
	}
	ts := make([]string, len(ns))
	for i, n := range ns {
		ts[i] = n.Titulo + "\n" + cortaNota(n.Texto, 1500)
	}
	idx, _ := porSignificadoZ(filepath.Join(dirCliente(cli), "notas_vec"), q, ts, make([]bool, len(ts)), 10, ZNotas)
	for _, i := range idx {
		out = append(out, ns[i])
	}
	return out
}

type trozoNota struct{ titulo, texto string }

// trozosNotas: cada nota en pedazos de hasta NotaTrozo caracteres por parrafos (un parrafo enorme se parte en seco)
func trozosNotas(ns []notaU) []trozoNota {
	var out []trozoNota
	for _, n := range ns {
		cur := ""
		suelta := func() {
			if strings.TrimSpace(cur) != "" {
				out = append(out, trozoNota{n.Titulo, strings.TrimSpace(cur)})
			}
			cur = ""
		}
		for _, p := range strings.Split(n.Texto, "\n\n") {
			for utf8.RuneCountInString(p) > NotaTrozo {
				suelta()
				r := []rune(p)
				cur, p = string(r[:NotaTrozo]), string(r[NotaTrozo:])
				suelta()
			}
			if utf8.RuneCountInString(cur)+utf8.RuneCountInString(p) > NotaTrozo {
				suelta()
			}
			cur += p + "\n\n"
		}
		suelta()
	}
	return out
}

const encabezadoNotas = "\n\n[El usuario encendió «Usar mis notas». Son SUS notas guardadas: si la respuesta está en ellas, úsalas y di de qué nota la sacaste por su título (por ejemplo «según tu nota «X»»); no inventes lo que no dicen. Si no vienen al caso, contesta normal sin mencionarlas."

func notaNotas(cli, msg string) string {
	mu := candado(archivoNotas(cli))
	mu.Lock()
	ns := leeNotas(cli)
	mu.Unlock()
	if len(ns) == 0 {
		return "\n\n[El usuario encendió «Usar mis notas» pero todavía no tiene notas guardadas; si pregunta por ellas, díselo.]"
	}
	ordenaNotas(ns)
	total := 0
	for _, n := range ns {
		total += utf8.RuneCountInString(n.Titulo + n.Texto)
	}
	var b strings.Builder
	b.WriteString(encabezadoNotas)
	if total <= NotasEnteras { // pocas: completas (mejor que buscar)
		for _, n := range ns {
			fmt.Fprintf(&b, "\n\nNota «%s» (%s):\n%s", n.Titulo, n.Cambio[:10], n.Texto)
		}
		return b.String() + "]"
	}
	b.WriteString("\n\nTitulos de sus notas: ")
	for i, n := range ns {
		if i == NotasTitulos {
			fmt.Fprintf(&b, "… y %d más", len(ns)-i)
			break
		}
		if i > 0 {
			b.WriteString(" | ")
		}
		b.WriteString(n.Titulo)
	}
	tz := trozosNotas(ns)
	ts, pal := make([]string, len(tz)), make([]bool, len(tz))
	ps := rePalabra4.FindAllString(strings.ToLower(msg), -1)
	for i, t := range tz {
		ts[i] = t.titulo + "\n" + t.texto
		low := strings.ToLower(ts[i])
		for _, p := range ps {
			pal[i] = pal[i] || strings.Contains(low, p)
		}
	}
	idx, ok := porSignificadoZ(filepath.Join(dirCliente(cli), "notas_vec"), msg, ts, pal, NotasTrozos, ZNotas)
	if !ok { // sin trabajador: por palabras
		idx = nil
		for i := range pal {
			if pal[i] && len(idx) < NotasTrozos {
				idx = append(idx, i)
			}
		}
	}
	if len(idx) == 0 {
		b.WriteString("\n\n(Ningún pedazo de sus notas se parece a este mensaje.)")
	}
	for _, i := range idx {
		fmt.Fprintf(&b, "\n\nDe la nota «%s»:\n%s", tz[i].titulo, tz[i].texto)
	}
	return b.String() + "]"
}
