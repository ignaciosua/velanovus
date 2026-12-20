package main

import (
	"net/http"
	"path/filepath"
	"sort"
	"strings"
)

const ZBusqueda = 2.0

func textoBusqueda(c *conversacion) string {
	t := c.Titulo
	if c.mu.TryLock() { // a media respuesta (turno largo): solo el titulo
		for _, m := range c.Mensajes {
			if m.Role == "user" && len(t) < 1500 {
				t += "\n" + m.Content
			}
		}
		c.mu.Unlock()
	}
	if len(t) > 1500 {
		t = t[:1500]
	}
	return t
}

// buscaConversaciones: ids en orden, de cs (las del cliente)
func buscaConversaciones(cli, q string, cs []*conversacion) []*conversacion {
	ps := rePalabra4.FindAllString(strings.ToLower(q), -1)
	ts, pal := make([]string, len(cs)), make([]bool, len(cs))
	for i, c := range cs {
		ts[i] = textoBusqueda(c)
		low := strings.ToLower(ts[i])
		for _, p := range ps {
			if strings.Contains(low, p) {
				pal[i] = true
			}
		}
	}
	var out []*conversacion
	if idx, ok := porSignificadoZ(filepath.Join(dirCliente(cli), "busqueda"), q, ts, pal, len(cs), ZBusqueda); ok {
		for _, i := range idx {
			out = append(out, cs[i])
		}
		return out
	}
	for i, c := range cs { // sin vectores: las que comparten palabras, en el orden de uso
		if pal[i] {
			out = append(out, c)
		}
	}
	return out
}

func listaBuscada(w http.ResponseWriter, cli, q string, cs []*conversacion) {
	sort.Slice(cs, func(i, j int) bool { return cs[i].usado.After(cs[j].usado) })
	out := []map[string]any{}
	for _, c := range buscaConversaciones(cli, q, cs) {
		c.amu.Lock()
		out = append(out, map[string]any{"id": c.ID, "titulo": c.Titulo, "usado": c.usado, "archivos": len(c.Archivos)})
		c.amu.Unlock()
	}
	jsonResp(w, 200, out)
}
