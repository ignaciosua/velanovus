package main

// Aviso de versión nueva, para la página, la app de escritorio y `velanovus status` (solo en esta computadora):
//   GET  /v1/actualizacion   {actual, nueva, hay, notas, puede}: puede = instalado con get.sh, así que el botón sirve
//   POST /v1/actualizacion   corre `get.sh --update` aparte (reinstala la más nueva y vuelve a arrancar Velanovus)
// Pregunta a GitHub (la misma redirección de releases/latest que usa get.sh) a lo más cada 12 horas; update_check=false lo apaga.

import (
	"net/http"
	"os"
	"os/exec"
	"path"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"syscall"
	"time"
)

var (
	avisaVersiones bool // update_check (lo pone arranque)
	releases       = envOr("VELANOVUS_RELEASES", "https://github.com/ignaciosua/velanovus/releases")
	muNueva        sync.Mutex
	nuevaVer       string
	nuevaAl        time.Time
)

func envOr(k, d string) string {
	if v := os.Getenv(k); v != "" {
		return v
	}
	return d
}

// masNueva: ¿b (vX.Y.Z) es más nueva que a? Compara número por número; "dev" u otra cosa nunca.
func masNueva(a, b string) bool {
	pa, pb := strings.Split(strings.TrimPrefix(a, "v"), "."), strings.Split(strings.TrimPrefix(b, "v"), ".")
	if len(pa) != 3 || len(pb) != 3 {
		return false
	}
	for i := range pa {
		x, e1 := strconv.Atoi(pa[i])
		y, e2 := strconv.Atoi(pb[i])
		if e1 != nil || e2 != nil {
			return false
		}
		if x != y {
			return y > x
		}
	}
	return false
}

// ultimaVersion: la etiqueta de la release más nueva, o "" si no se sabe (sin red, GitHub caído…).
func ultimaVersion() string {
	muNueva.Lock()
	defer muNueva.Unlock()
	if time.Since(nuevaAl) < 12*time.Hour {
		return nuevaVer
	}
	nuevaAl = time.Now()
	c := &http.Client{Timeout: 10 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	r, err := c.Get(releases + "/latest")
	if err != nil {
		return nuevaVer
	}
	r.Body.Close()
	if v := path.Base(r.Header.Get("Location")); strings.HasPrefix(v, "v") && strings.Contains(r.Header.Get("Location"), "/tag/") {
		nuevaVer = v
	}
	return nuevaVer
}

// getSh: el get.sh de una instalación hecha con el comando de un paso (~/.local/share/velanovus/app/current), si la hay.
func getSh() string {
	f := filepath.Join(filepath.Dir(defaultDataDir()), "app", "current", "scripts", "get.sh")
	if _, err := os.Stat(f); err != nil {
		return ""
	}
	return f
}

func actualizacionHTTP(w http.ResponseWriter, r *http.Request) {
	if r.Method == "POST" {
		f := getSh()
		if f == "" || !masNueva(version, ultimaVersion()) {
			jsonResp(w, 400, map[string]string{"error": "no hay nada que actualizar desde aquí"})
			return
		}
		log, err := os.OpenFile(filepath.Join(defaultStateDir(), "update.log"), os.O_CREATE|os.O_WRONLY|os.O_TRUNC, 0o600)
		if err != nil {
			jsonResp(w, 500, map[string]string{"error": err.Error()})
			return
		}
		defer log.Close()
		c := exec.Command("bash", f, "--update", "--no-modify-path")
		c.Stdout, c.Stderr, c.Stdin = log, log, nil
		c.SysProcAttr = &syscall.SysProcAttr{Setsid: true} // sigue vivo cuando la reinstalación detenga este servidor
		if err := c.Start(); err != nil {
			jsonResp(w, 500, map[string]string{"error": err.Error()})
			return
		}
		go c.Wait()
		jsonResp(w, 200, map[string]bool{"ok": true})
		return
	}
	nueva := ""
	if avisaVersiones && version != "dev" {
		nueva = ultimaVersion()
	}
	hay := masNueva(version, nueva)
	jsonResp(w, 200, map[string]any{"actual": version, "nueva": nueva, "hay": hay, "puede": hay && getSh() != "",
		"notas": releases + "/tag/" + nueva})
}
