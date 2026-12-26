package main

// Lecciones: lo que el agente aprendió en una carpeta, con su evidencia. Solo se guarda después de un encargo que
// terminó bien comprobado (un comando que pasó y la revisión), nunca porque el modelo lo diga. Se usan solo en esa
// carpeta y como pista, no como orden. Deshacer ese trabajo borra lo que se aprendió de él.
//   GET /v1/agente/lecciones?carpeta=   DELETE ...&id= (una) o sin id (todas)

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"time"
)

const maxLecciones = 40

type leccion struct {
	ID     string    `json:"id"`
	Cuando string    `json:"cuando"`
	Haz    string    `json:"haz"`
	Prueba string    `json:"prueba"` // el comando que lo comprobó
	Fecha  time.Time `json:"fecha"`
	Punto  string    `json:"punto,omitempty"` // el trabajo del que salió
}

var leccionesMu sync.Mutex

func dirLecciones() string { return filepath.Join(dirBase(), "agente", "lecciones") }

func rutaLecciones(raiz string) string {
	h := sha256.Sum256([]byte(raiz))
	return filepath.Join(dirLecciones(), hex.EncodeToString(h[:6])+".json")
}

func cargaLecciones(raiz string) (ls []leccion) {
	if b, err := os.ReadFile(rutaLecciones(raiz)); err == nil {
		json.Unmarshal(b, &ls)
	}
	return
}

func cambiaLecciones(raiz string, f func([]leccion) []leccion) error {
	leccionesMu.Lock()
	defer leccionesMu.Unlock()
	ls := f(cargaLecciones(raiz))
	if len(ls) == 0 {
		if err := os.Remove(rutaLecciones(raiz)); err != nil && !os.IsNotExist(err) {
			return err
		}
		return nil
	}
	if len(ls) > maxLecciones { // las más viejas se van
		ls = ls[len(ls)-maxLecciones:]
	}
	if err := os.MkdirAll(dirLecciones(), 0o700); err != nil {
		return err
	}
	b, _ := json.MarshalIndent(ls, "", " ")
	return writeFileAtomic(rutaLecciones(raiz), b)
}

func raices(t string) map[string]bool {
	m := map[string]bool{}
	for _, w := range strings.FieldsFunc(sinAcentos.Replace(strings.ToLower(t)), func(r rune) bool { return !(r >= 'a' && r <= 'z' || r >= '0' && r <= '9') }) {
		if len(w) > 3 {
			m[w[:min(len(w), 6)]] = true
		}
	}
	return m
}

// textoLecciones: las que se parecen al pedido (3 como mucho) y cómo se comprueba esta carpeta.
func textoLecciones(e *Espacio, pedido string) string {
	if e.NoAprende || sinHistorial {
		return ""
	}
	ls := cargaLecciones(e.Raiz)
	p := raices(pedido)
	type par struct {
		l leccion
		n int
	}
	var ps []par
	for i := len(ls) - 1; i >= 0; i-- {
		n := 0
		for w := range raices(ls[i].Cuando) {
			if p[w] {
				n++
			}
		}
		if n > 0 || ls[i].Cuando == cuandoComprobar {
			ps = append(ps, par{ls[i], n})
		}
	}
	sort.SliceStable(ps, func(i, j int) bool { return ps[i].n > ps[j].n })
	var b strings.Builder
	for i, x := range ps {
		if i == 3 {
			break
		}
		fmt.Fprintf(&b, "- %s: %s\n", x.l.Cuando, x.l.Haz)
	}
	if b.Len() == 0 {
		return ""
	}
	return "\n\nLo que aprendiste antes en esta carpeta. Son pistas: compruébalas, porque los archivos pueden haber cambiado.\n" + b.String()
}

const cuandoComprobar = "Para comprobar el trabajo en esta carpeta"

// hayEncargoActivo dice si hay otro trabajo usando el modelo ahora mismo.
func hayEncargoActivo(salvo *encargo) bool {
	activo := false
	encargos.Range(func(_, v any) bool {
		x := v.(*encargo)
		if x == salvo {
			return true
		}
		x.mu.Lock()
		vivo := !x.fin
		x.mu.Unlock()
		if vivo {
			activo = true
			return false
		}
		return true
	})
	return activo
}

// aprendeEncargo: después de responder, sin hacer esperar a nadie ni quitarle el modelo a otro encargo.
func aprendeEncargo(e *Espacio, v revisor, at atoron) {
	if e.NoAprende || sinHistorial || e.encargo == nil || !v.aprobado || !v.comprobado || e.primerPunto == "" {
		return
	}
	prueba := strings.TrimPrefix(v.prueba(), "$ ")
	nueva := leccion{ID: idPaso(), Cuando: cuandoComprobar, Haz: "`" + prueba + "`", Prueba: prueba, Fecha: time.Now(), Punto: e.primerPunto}
	if simple(prueba) && esPrueba(prueba) {
		cambiaLecciones(e.Raiz, func(ls []leccion) []leccion {
			for _, l := range ls {
				if l.Cuando == cuandoComprobar && l.Haz == nueva.Haz {
					return ls
				}
			}
			return append(ls, nueva)
		})
	}
	if at.total == 0 || len(v.fallos) == 0 { // salió a la primera: no hay nada que contar
		return
	}
	raiz, punto, pedido, fallos, este := e.Raiz, e.primerPunto, v.pedido, strings.Join(v.fallos, "\n"), e.encargo
	diff := e.cambiosDesde(punto)
	go func() {
		if hayEncargoActivo(este) {
			return
		}
		ctx, fin := context.WithTimeout(context.Background(), 2*time.Minute)
		defer fin()
		txt, err := pideAgenteSuelto(ctx, []*mensaje{
			{Role: "system", Content: "Lees un trabajo que falló varias veces y al final salió bien. Escribe UNA lección que sirva en otra tarea de esta misma carpeta: en qué situación aplica y qué hacer. " +
				"Solo lo que los fallos y los cambios demuestran; nada general como «ten cuidado», ni claves, contraseñas o datos personales. Contesta solo con JSON: {\"cuando\": \"…\", \"haz\": \"…\"} o {} si no hay lección clara."},
			{Role: "user", Content: "PEDIDO:\n" + corta(pedido, 1500) + "\n\nLO QUE FALLÓ:\n" + corta(fallos, 4000) + "\n\nCÓMO QUEDÓ:\n" + corta(diff, 5000) + "\n\nCOMPROBADO CON:\n" + prueba}}, false, 0)
		if err != nil {
			return
		}
		var r struct{ Cuando, Haz string }
		if json.Unmarshal([]byte(reObjeto.FindString(txt)), &r) != nil || len(r.Cuando) < 8 || len(r.Haz) < 8 {
			return
		}
		cambiaLecciones(raiz, func(ls []leccion) []leccion {
			return append(ls, leccion{ID: idPaso(), Cuando: corta(r.Cuando, 200), Haz: corta(r.Haz, 400), Prueba: prueba, Fecha: time.Now(), Punto: punto})
		})
	}()
}

// esPrueba: el comando es de los que prueban un proyecto (no un ls que salió bien).
func esPrueba(c string) bool {
	for _, p := range []string{"test", "check", "lint", "verify", "build", "vet", "tsc"} {
		if strings.Contains(c, p) {
			return true
		}
	}
	return false
}

func olvidaDe(raiz, punto string) { // se deshizo ese trabajo: lo que enseñó ya no vale
	cambiaLecciones(raiz, func(ls []leccion) (q []leccion) {
		for _, l := range ls {
			if l.Punto != punto {
				q = append(q, l)
			}
		}
		return
	})
}

// olvidaAgente («Borrar todos mis datos»): para los encargos y borra las conversaciones del agente y lo aprendido.
// Los puntos de restauración se quedan: son los que permiten deshacer cambios en tus archivos.
func olvidaAgente() error {
	encargos.Range(func(_, v any) bool { v.(*encargo).cancela(); return true })
	for i := 0; i < 50; i++ { // que terminen de guardar antes de borrar
		vivos := false
		encargos.Range(func(_, v any) bool {
			x := v.(*encargo)
			x.mu.Lock()
			vivos = vivos || !x.fin
			x.mu.Unlock()
			return true
		})
		if !vivos {
			break
		}
		time.Sleep(100 * time.Millisecond)
	}
	encargos.Range(func(k, _ any) bool { encargos.Delete(k); return true })
	leccionesMu.Lock()
	defer leccionesMu.Unlock()
	return errors.Join(os.RemoveAll(dirLecciones()), os.RemoveAll(filepath.Join(dirBase(), "agente", "sesiones")))
}

func leccionesHTTP(w http.ResponseWriter, r *http.Request) {
	e, err := espacioDe(r.URL.Query().Get("carpeta"))
	if err != nil {
		jsonResp(w, 400, map[string]string{"error": err.Error()})
		return
	}
	if r.Method == "DELETE" {
		id := r.URL.Query().Get("id")
		if err := cambiaLecciones(e.Raiz, func(ls []leccion) (q []leccion) {
			for _, l := range ls {
				if id != "" && l.ID != id {
					q = append(q, l)
				}
			}
			return
		}); err != nil {
			jsonResp(w, 500, map[string]string{"error": err.Error()})
			return
		}
	}
	ls := cargaLecciones(e.Raiz)
	if ls == nil {
		ls = []leccion{}
	}
	jsonResp(w, 200, map[string]any{"lecciones": ls, "aprende": !e.NoAprende && !sinHistorial})
}
