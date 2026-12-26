// Subida de adjuntos, descarga segura dentro de la jaula del cliente y limpieza periodica (extraido de api/main.go).
package main

import (
	"errors"
	"fmt"
	"io"
	"io/fs"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"
)

type subida struct{ ruta, nombre string }

// guardaAdjuntos: cada "archivo" del formulario va a la carpeta del cliente (entrada/)
func guardaAdjuntos(r *http.Request, cli, id string) (out []subida, code int, err error) {
	if r.MultipartForm == nil || len(r.MultipartForm.File["archivo"]) == 0 {
		return nil, 0, nil
	}
	var totalNuevos int64
	for _, h := range r.MultipartForm.File["archivo"] {
		tipo := tipoArchivo(h.Filename)
		if h.Size > subidaMax[tipo] {
			return nil, 413, fmt.Errorf("%s: %s de %d MB; maximo %d MB", h.Filename, tipo, h.Size>>20, subidaMax[tipo]>>20)
		}
		totalNuevos += h.Size
	}
	tmp, code, err := reservaAdjuntos(cli, totalNuevos)
	if err != nil {
		return nil, code, err
	}
	defer func() {
		// Un retorno por error entrega un lote nil, que solo libera el temporal y la cuota.
		if e := terminaAdjuntos(tmp, out); e != nil {
			out, code, err = nil, 500, e
			return
		}
		for _, s := range out {
			guardianRevisaSubida(s.ruta, s.nombre)
		}
	}()
	d := filepath.Dir(tmp)
	lote := make([]subida, 0, len(r.MultipartForm.File["archivo"]))
	for i, h := range r.MultipartForm.File["archivo"] {
		f, e := h.Open()
		if e != nil {
			return nil, 400, e
		}
		nom := limpiaNombre(h.Filename)
		ruta := filepath.Join(d, fmt.Sprintf("%s_%d_%s", id, i, nom))
		e = copiaAdjunto(filepath.Join(tmp, filepath.Base(ruta)), f, h.Size)
		if e = errors.Join(e, f.Close()); e != nil {
			return nil, 500, e
		}
		lote = append(lote, subida{ruta, nom})
	}
	return lote, 0, nil
}

func copiaAdjunto(ruta string, origen io.Reader, tam int64) error {
	f, err := os.OpenFile(ruta, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o600)
	if err != nil {
		return err
	}
	_, err = io.CopyN(f, origen, tam)
	return errors.Join(err, f.Close())
}

// ---------- archivos, expertos, estado ----------
func archivos(w http.ResponseWriter, r *http.Request) {
	if limpia(r.PathValue("cliente")) != cliente(r) {
		http.Error(w, "no es tu carpeta", 403)
		return
	}
	p, ok := dentro(filepath.Join(*dirAPI, cliente(r)), r.PathValue("ruta"))
	if !ok {
		http.Error(w, "fuera de tu carpeta", 403)
		return
	}
	http.ServeFile(w, r, p)
}

// limpieza: tareas y adjuntos de mas de una hora, salvo los archivos de una conversacion viva; conversaciones sin uso en 24 h
func limpieza() {
	for range time.Tick(5 * time.Minute) {
		limpiaUnaVez(VidaTarea, VidaConv)
		limpiaRegistros(VidaTurnos)
	}
}

func limpiaUnaVez(vida, vidaConv time.Duration) {
	tareasMu.Lock()
	for id, t := range tareas {
		if time.Since(t.creada) > vida {
			delete(tareas, id)
		}
	}
	tareasMu.Unlock()
	convsMu.Lock()
	var viejas []*conversacion
	for id, c := range convs {
		if time.Since(c.usado) > vidaConv {
			delete(convs, id)
			viejas = append(viejas, c)
		}
	}
	convsMu.Unlock()
	for _, c := range viejas {
		c.suelta()
		os.Remove(rutaConv(c.Cliente, c.ID))
		borraMemChat(c)
	}
	limpiaCompartidos("") // enlaces publicos de mas de 30 dias
	base, _ := filepath.Abs(*dirAPI)
	filepath.WalkDir(base, func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() || !(strings.Contains(filepath.ToSlash(p), "/entrada/") || strings.Contains(filepath.ToSlash(p), "/tareas/")) {
			return nil
		}
		refsMu.Lock()
		_, usado := refs[p]
		refsMu.Unlock()
		if i, e := d.Info(); e == nil && !usado && time.Since(i.ModTime()) > vida {
			os.Remove(p)
		}
		return nil
	})
	podaDiscoGlobal(base, cuotaGlobalMax)
}
