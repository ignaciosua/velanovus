package main

import (
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"time"
)

var (
	cuotaClienteMax int64 = 1 << 30 // 1 GiB por sesion/cliente
	cuotaGlobalMax  int64 = 40 << 30

	// El mismo candado protege las reservas y el paso del temporal al nombre definitivo.
	discoMu         sync.Mutex
	reservasDisco   = map[string]int64{}
	discoCacheBytes int64
	discoCacheHora  time.Time
	discoCacheTTL   = 30 * time.Second
)

func tamanoCarpeta(ruta string) int64 {
	return tamanoConReservas(ruta, nil)
}

func tamanoConReservas(ruta string, reservas map[string]int64) int64 {
	var total int64
	filepath.WalkDir(ruta, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return nil
		}
		if d.IsDir() {
			if n, ok := reservas[p]; ok {
				total += n // incluye lo pendiente de copiar sin contar dos veces lo ya escrito
				return filepath.SkipDir
			}
			return nil
		}
		if info, e := d.Info(); e == nil {
			total += info.Size()
		}
		return nil
	})
	return total
}

func usoGlobalDisco() int64 { // con discoMu
	if time.Since(discoCacheHora) < discoCacheTTL && discoCacheHora.Unix() > 0 {
		return discoCacheBytes
	}
	base, _ := filepath.Abs(*dirAPI)
	discoCacheBytes = tamanoConReservas(base, reservasDisco)
	discoCacheHora = time.Now()
	return discoCacheBytes
}

func invalidaCacheDisco() {
	discoMu.Lock()
	discoCacheHora = time.Time{}
	discoMu.Unlock()
}

// Con discoMu, comprueba el límite por cliente (413) y el tope global (507).
func verificaCuotaDisco(cli string, nuevos int64) (int, error) {
	if cuotaClienteMax > 0 {
		usadoCli := tamanoConReservas(dirCliente(cli), reservasDisco)
		if usadoCli+nuevos > cuotaClienteMax {
			return 413, fmt.Errorf("tu carpeta alcanzó el límite de espacio (%d MB); borra conversaciones o espera la limpieza automática", cuotaClienteMax>>20)
		}
	}
	if cuotaGlobalMax > 0 {
		usadoGlob := usoGlobalDisco()
		if usadoGlob+nuevos > cuotaGlobalMax {
			return 507, fmt.Errorf("el servidor alcanzó el límite temporal de almacenamiento (%d GB); intenta más tarde", cuotaGlobalMax>>30)
		}
	}
	return 0, nil
}

func reservaAdjuntos(cli string, nuevos int64) (string, int, error) {
	discoMu.Lock()
	defer discoMu.Unlock()
	if code, err := verificaCuotaDisco(cli, nuevos); err != nil {
		return "", code, err
	}
	d := filepath.Join(dirCliente(cli), "entrada")
	if err := os.MkdirAll(d, 0o755); err != nil {
		return "", 500, err
	}
	tmp, err := os.MkdirTemp(d, ".adjuntos-")
	if err != nil {
		return "", 500, err
	}
	reservasDisco[tmp] = nuevos
	discoCacheHora = time.Time{}
	return tmp, 0, nil
}

// Solo se publican lotes con todas las copias cerradas. Un error revierte también
// los archivos de este lote que ya habían cambiado de nombre.
func terminaAdjuntos(tmp string, lote []subida) error {
	discoMu.Lock()
	defer discoMu.Unlock()
	defer func() {
		os.RemoveAll(tmp)
		delete(reservasDisco, tmp)
		discoCacheHora = time.Time{}
	}()
	for i, a := range lote {
		if err := os.Rename(filepath.Join(tmp, filepath.Base(a.ruta)), a.ruta); err != nil {
			for _, previo := range lote[:i] {
				os.Remove(previo.ruta)
			}
			return err
		}
	}
	return nil
}

type archivoPoda struct {
	ruta string
	tam  int64
	mod  time.Time
}

func podaDiscoGlobal(base string, tope int64) int64 {
	if tope <= 0 {
		return 0
	}
	total := tamanoCarpeta(base)
	if total <= tope {
		return 0
	}
	meta := tope * 85 / 100
	var cand []archivoPoda
	filepath.WalkDir(base, func(p string, d fs.DirEntry, err error) error {
		if err != nil || d.IsDir() {
			return nil
		}
		q := filepath.ToSlash(p)
		if strings.Contains(q, "/entrada/.adjuntos-") {
			return nil
		}
		if strings.Contains(q, "/pregenera3d/") || !(strings.Contains(q, "/entrada/") || strings.Contains(q, "/tareas/")) {
			return nil
		}
		refsMu.Lock()
		_, usado := refs[p]
		refsMu.Unlock()
		if usado {
			return nil
		}
		if info, e := d.Info(); e == nil {
			cand = append(cand, archivoPoda{ruta: p, tam: info.Size(), mod: info.ModTime()})
		}
		return nil
	})
	sort.Slice(cand, func(i, j int) bool { return cand[i].mod.Before(cand[j].mod) })
	var liberado int64
	for _, f := range cand {
		if total-liberado <= meta {
			break
		}
		if os.Remove(f.ruta) == nil {
			liberado += f.tam
		}
	}
	if liberado > 0 {
		invalidaCacheDisco()
	}
	return liberado
}
