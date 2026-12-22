package main

// Sesiones del agente que se retoman: cada conversación queda en la carpeta de datos (con history: false, en memoria
// y se borra al salir, como el chat), por carpeta de trabajo. La página y `velanovus -c` leen las mismas.

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"sync"
	"time"
)

const sesionesPorCarpeta = 20

var reSesion = regexp.MustCompile(`^[0-9a-f]{12}$`)

// En Windows no se puede reemplazar un archivo que alguien está leyendo: sin esto se perdería el guardado.
// ponytail: un candado para todas; uno por conversación si algún día estorba.
var archivoSesion sync.RWMutex

type sesionAgente struct {
	ID          string       `json:"id"`
	Titulo      string       `json:"titulo"`
	Actualizada time.Time    `json:"actualizada"`
	Mensajes    []*mensaje   `json:"mensajes,omitempty"`
	Trabajando  bool         `json:"trabajando,omitempty"` // solo al contestar: hay un encargo en marcha
	Vivo        *encargoVivo `json:"vivo,omitempty"`
}

// encargoVivo: el encargo no había terminado cuando se guardó; con esto se retoma si Velanovus se reinicia.
type encargoVivo struct {
	Cliente   string `json:"cliente"`
	Modo      string `json:"modo"`
	Reinicios int    `json:"reinicios,omitempty"`
}

func dirSesiones(raiz string) string {
	h := sha256.Sum256([]byte(raiz))
	return filepath.Join(dirBase(), "agente", "sesiones", hex.EncodeToString(h[:6]))
}

func guardaSesion(raiz, id string, ms []*mensaje, vivo *encargoVivo) {
	if !reSesion.MatchString(id) || len(ms) == 0 {
		return
	}
	s := sesionAgente{ID: id, Actualizada: time.Now(), Mensajes: ms, Vivo: vivo}
	for _, m := range ms {
		if m.Role == "user" && !strings.HasPrefix(m.Content, marcaResumen) {
			s.Titulo = recorta(strings.SplitN(m.Content, "\n\n"+marcaResumen, 2)[0], 60)
			break
		}
	}
	d := dirSesiones(raiz)
	if os.MkdirAll(d, 0o700) != nil {
		return
	}
	b, _ := json.Marshal(s)
	archivoSesion.Lock()
	err := writeFileAtomic(filepath.Join(d, id+".json"), b)
	archivoSesion.Unlock()
	if err != nil {
		log.Printf("agente: no se guardó la conversación: %v", err)
	}
	if ls := listaSesiones(raiz); len(ls) > sesionesPorCarpeta { // las más viejas se van
		for _, v := range ls[sesionesPorCarpeta:] {
			os.Remove(filepath.Join(d, v.ID+".json"))
		}
	}
}

func cargaSesion(raiz, id string) (*sesionAgente, error) {
	if !reSesion.MatchString(id) {
		return nil, os.ErrNotExist
	}
	archivoSesion.RLock()
	b, err := os.ReadFile(filepath.Join(dirSesiones(raiz), id+".json"))
	archivoSesion.RUnlock()
	if err != nil {
		return nil, err
	}
	var s sesionAgente
	return &s, json.Unmarshal(b, &s)
}

// listaSesiones: de la más reciente a la más vieja, sin los mensajes
func listaSesiones(raiz string) []sesionAgente {
	fs, _ := filepath.Glob(filepath.Join(dirSesiones(raiz), "*.json"))
	var ls []sesionAgente
	for _, f := range fs {
		if s, err := cargaSesion(raiz, strings.TrimSuffix(filepath.Base(f), ".json")); err == nil {
			s.Mensajes = nil
			ls = append(ls, *s)
		}
	}
	sort.Slice(ls, func(i, j int) bool { return ls[i].Actualizada.After(ls[j].Actualizada) })
	return ls
}

// GET /v1/agente/sesiones?carpeta=… (lista) o …&id=… (una, con sus mensajes)
func sesionesAgenteHTTP(w http.ResponseWriter, r *http.Request) {
	e, err := espacioDe(r.URL.Query().Get("carpeta"))
	if err != nil {
		jsonResp(w, 400, map[string]string{"error": err.Error()})
		return
	}
	if id := r.URL.Query().Get("id"); id != "" {
		sigue := trabajando(cliente(r), id) // antes de leer: si termina en medio, la página pide los eventos que faltan
		s, err := cargaSesion(e.Raiz, id)
		if err != nil {
			jsonResp(w, 404, map[string]string{"error": "no encontré esa conversación"})
			return
		}
		s.Trabajando, s.Vivo = sigue, nil
		jsonResp(w, 200, s)
		return
	}
	ls := listaSesiones(e.Raiz)
	for i := range ls {
		ls[i].Trabajando, ls[i].Vivo = trabajando(cliente(r), ls[i].ID), nil
	}
	jsonResp(w, 200, map[string]any{"sesiones": ls})
}
