package main

import (
	"bufio"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"time"
)

var (
	dirBorrados = flag.String("borrados", filepath.Join(os.Getenv("HOME"), ".local/state/velanovus"), "carpeta fuera del respaldo con las marcas de «Borrar mis datos»")
	borradosMu  sync.Mutex
)

func hashCliente(cli string) string { s := sha256.Sum256([]byte(cli)); return hex.EncodeToString(s[:]) }

func archivosBorrados() []string {
	r := []string{filepath.Join(*dirReg, "borrados.txt")}
	if *dirBorrados != "" {
		r = append(r, filepath.Join(*dirBorrados, "borrados.txt"))
	}
	return r
}

// marcaBorrado: antes de borrar, para que ni un turno tardio ni una restauracion lo traigan de vuelta
func marcaBorrado(cli string, t time.Time) error {
	borradosMu.Lock()
	defer borradosMu.Unlock()
	l := fmt.Sprintf("%s %d\n", hashCliente(cli), t.UnixNano())
	var primero error
	for i, f := range archivosBorrados() {
		os.MkdirAll(filepath.Dir(f), 0o700)
		h, err := os.OpenFile(f, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600)
		if err == nil {
			_, err = h.WriteString(l)
			if e := h.Close(); err == nil {
				err = e
			}
		}
		if err != nil && i == 0 {
			primero = err
		}
	}
	return primero
}

func marcas() map[string]time.Time {
	borradosMu.Lock()
	defer borradosMu.Unlock()
	m := map[string]time.Time{}
	for _, f := range archivosBorrados() {
		h, err := os.Open(f)
		if err != nil {
			continue
		}
		s := bufio.NewScanner(h)
		for s.Scan() {
			p := strings.Fields(s.Text())
			if len(p) != 2 || len(p[0]) != 64 {
				continue
			}
			if n, err := strconv.ParseInt(p[1], 10, 64); err == nil && time.Unix(0, n).After(m[p[0]]) {
				m[p[0]] = time.Unix(0, n)
			}
		}
		h.Close()
	}
	return m
}

// vigente: la conversacion sigue registrada (un turno en curso de una conversacion borrada ya no guarda nada)
func (c *conversacion) vigente() bool {
	convsMu.Lock()
	defer convsMu.Unlock()
	return convs[c.ID] == c
}

// descartaTardio: un turno que termino despues de borrar: sus archivos nuevos se quitan del disco
func (c *conversacion) descartaTardio() {
	base := dirCliente(c.Cliente) + string(filepath.Separator)
	for _, a := range c.archivos() {
		if strings.HasPrefix(a.ruta, base) {
			os.Remove(a.ruta)
		}
	}
	os.Remove(rutaConv(c.Cliente, c.ID))
}

// aplicaBorrados (al arrancar): una copia restaurada no devuelve lo borrado antes de su marca
func aplicaBorrados() int {
	m := marcas()
	if len(m) == 0 {
		return 0
	}
	n := 0
	ds, _ := filepath.Glob(filepath.Join(*dirAPI, "*"))
	for _, d := range ds {
		cli := filepath.Base(d)
		t, ok := m[hashCliente(cli)]
		if !ok {
			continue
		}
		fs, _ := filepath.Glob(filepath.Join(d, "conversaciones", "*.json"))
		for _, f := range fs {
			var x struct {
				Usado    time.Time
				Archivos []struct{ Ruta string }
			}
			if b, err := os.ReadFile(f); err == nil && json.Unmarshal(b, &x) == nil && x.Usado.After(t) {
				continue // de despues del borrado: la sesion siguio
			}
			n++
			os.Remove(f)
		}
		filepath.Walk(d, func(p string, i os.FileInfo, err error) error { // archivos y memoria anteriores al borrado
			if err == nil && !i.IsDir() && !strings.Contains(p, string(filepath.Separator)+"conversaciones"+string(filepath.Separator)) && !i.ModTime().After(t) {
				os.Remove(p)
			}
			return nil
		})
	}
	fs, _ := filepath.Glob(filepath.Join(*dirReg, "*.jsonl"))
	regMu.Lock()
	defer regMu.Unlock()
	for _, f := range fs {
		filtraLineas(f, func(l string) bool {
			var x struct {
				Cliente string
				T       string
			}
			if json.Unmarshal([]byte(l), &x) != nil || x.Cliente == "" {
				return true
			}
			t, ok := m[hashCliente(strings.TrimPrefix(x.Cliente, prefijoAPI))]
			if !ok {
				t, ok = m[hashCliente(x.Cliente)]
			}
			if !ok {
				return true
			}
			cuando, err := time.ParseInLocation("2006-01-02 15:04:05", x.T, time.Local)
			if err != nil {
				cuando, err = time.Parse(time.RFC3339, x.T)
			}
			return err == nil && cuando.After(t)
		})
	}
	if n > 0 {
		log.Printf("borrados: %d conversaciones de una copia restaurada se quitaron otra vez", n)
	}
	return n
}
