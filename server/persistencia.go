package main

// Conversaciones en disco: <cliente>/conversaciones/<id>.json despues de cada turno; se cargan al arrancar.
// Antes vivian solo en memoria: al reiniciar, la UI seguia mostrando la conversacion vieja y el servidor creaba otra vacia
// (sin historial ni archivos): los chats "se mezclaban". mensaje no lleva sus campos internos en su JSON (es el formato de
// llama-server), por eso se guardan aparte.
import (
	"encoding/json"
	"log"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

const VidaConv = 30 * 24 * time.Hour // una conversacion sin usar 30 dias se borra (con sus archivos)

var reID = regexp.MustCompile(`^[0-9a-f]{16}$`)

type mensajeDisco struct {
	M      *mensaje        `json:"m"`
	Oculto bool            `json:"oculto,omitempty"`
	Tokens int             `json:"tokens"`
	Vista  json.RawMessage `json:"vista,omitempty"`
	Adj    []int           `json:"adj,omitempty"`
	Notado bool            `json:"notado,omitempty"`
	UID    string          `json:"uid,omitempty"`
}
type archivoDisco struct {
	A    *archivoConv `json:"a"`
	Ruta string       `json:"ruta"`
}
type convDisco struct {
	ID, Cliente, Resumen, Titulo, Memoria string
	Compactaciones, Turnos, Notado        int
	Usado                                 time.Time
	Mensajes                              []mensajeDisco
	Archivos                              []archivoDisco
}

func rutaConv(cli, id string) string {
	return filepath.Join(dirCliente(cli), "conversaciones", id+".json")
}

// guarda: con c.mu tomado (al final de cada turno). Escribe a un temporal y renombra: un corte a medias no deja un JSON roto
func (c *conversacion) guarda() {
	// en disco sin datos personales (privacidad.go); en memoria sigue el original para contestar
	d := convDisco{ID: c.ID, Cliente: c.Cliente, Resumen: anonimiza(c.Resumen), Titulo: anonimiza(c.Titulo), Memoria: anonimiza(c.Memoria), Compactaciones: c.Compactaciones, Turnos: c.Turnos, Notado: c.Notado, Usado: c.usado}
	for _, m := range c.Mensajes {
		a := *m
		a.Content = anonimiza(m.Content)
		if len(m.ToolCalls) > 0 {
			b, _ := json.Marshal(m.ToolCalls)
			json.Unmarshal(anonimizaCrudo(b), &a.ToolCalls)
		}
		d.Mensajes = append(d.Mensajes, mensajeDisco{&a, m.oculto, m.tokens, anonimizaCrudo(m.vista), m.adj, m.notado, m.uid})
	}
	for _, a := range c.archivos() {
		d.Archivos = append(d.Archivos, archivoDisco{a, a.ruta})
	}
	b, err := json.Marshal(d)
	if err == nil {
		r := rutaConv(c.Cliente, c.ID)
		os.MkdirAll(filepath.Dir(r), 0o755)
		if err = os.WriteFile(r+".tmp", b, 0o644); err == nil {
			err = os.Rename(r+".tmp", r)
		}
	}
	if err != nil {
		log.Print("guardar conversacion: ", err)
	}
}

// cargaConversaciones: al arrancar, las de todos los clientes (solo ids validos y archivos dentro de la carpeta de su cliente)
// rebasa: la ruta guardada es absoluta; si -dir cambio (restauracion en otro lugar u otra maquina), lo que sigue a /<cliente>/ se
// cuelga de la carpeta actual del cliente. Una ruta sin /<cliente>/ queda igual (y la revision de abajo la rechaza).
func rebasa(ruta, cli, base string) string {
	sep := string(filepath.Separator)
	if i := strings.LastIndex(ruta, sep+cli+sep); i >= 0 && !strings.HasPrefix(ruta, base+sep) {
		return filepath.Join(base, ruta[i+len(cli)+2:])
	}
	return ruta
}

func cargaConversaciones() int {
	fs, _ := filepath.Glob(filepath.Join(*dirAPI, "*", "conversaciones", "*.json"))
	n := 0
	for _, f := range fs {
		b, err := os.ReadFile(f)
		var d convDisco
		if err != nil || json.Unmarshal(b, &d) != nil || !reID.MatchString(d.ID) || filepath.Base(f) != d.ID+".json" || limpia(d.Cliente) != d.Cliente ||
			filepath.Base(filepath.Dir(filepath.Dir(f))) != d.Cliente {
			log.Print("conversacion ilegible, se ignora: ", f)
			continue
		}
		c := &conversacion{ID: d.ID, Cliente: d.Cliente, Resumen: d.Resumen, Titulo: d.Titulo, Memoria: d.Memoria, Compactaciones: d.Compactaciones, Turnos: d.Turnos, Notado: d.Notado, usado: d.Usado}
		if c.Notado == 0 && time.Since(c.usado) > time.Hour { // de antes de la memoria (o ya vieja): no se anota hacia atras
			c.Notado = c.Turnos
		}
		for _, m := range d.Mensajes {
			if m.M == nil {
				continue
			}
			m.M.oculto, m.M.tokens, m.M.vista, m.M.adj, m.M.notado, m.M.uid = m.Oculto, m.Tokens, m.Vista, m.Adj, m.Notado, m.UID
			c.Mensajes = append(c.Mensajes, m.M)
		}
		base := dirCliente(d.Cliente)
		for _, a := range d.Archivos {
			if a.A == nil {
				continue
			}
			a.Ruta = rebasa(a.Ruta, d.Cliente, base)
			if rel, err := filepath.Rel(base, a.Ruta); err != nil || rel == ".." || len(rel) > 2 && rel[:3] == "../" {
				continue // fuera de la carpeta del cliente: no se acepta
			}
			a.A.ruta = a.Ruta
			c.Archivos = append(c.Archivos, a.A)
			refsMu.Lock()
			refs[a.Ruta] = c.ID
			refsMu.Unlock()
		}
		convsMu.Lock()
		convs[c.ID] = c
		convsMu.Unlock()
		n++
	}
	return n
}
