package main

import (
	"crypto/rand"
	"encoding/json"
	"net/http"
	"strings"
	"sync"
	"time"
)

const alfabetoCodigo = "ABCDEFGHJKMNPQRSTUVWXYZ23456789" // sin 0/O, 1/I/L
const vidaCodigo = 10 * time.Minute

type codigoSesion struct {
	token string // "id.firma" de la sesion que lo pidio
	vence time.Time
}

var (
	codigosMu sync.Mutex
	codigos   = map[string]codigoSesion{}
)

func nuevoCodigo() string {
	b := make([]byte, 8)
	rand.Read(b)
	for i := range b {
		b[i] = alfabetoCodigo[int(b[i])%len(alfabetoCodigo)]
	}
	return string(b)
}

func normalizaCodigo(s string) string {
	return strings.Map(func(r rune) rune {
		if r == ' ' || r == '-' {
			return -1
		}
		return r
	}, strings.ToUpper(strings.TrimSpace(s)))
}

func codigoSesionHTTP(w http.ResponseWriter, r *http.Request) {
	t, ahora := firma(cliente(r)), time.Now()
	codigosMu.Lock()
	for k, c := range codigos {
		if c.token == t || ahora.After(c.vence) { // uno vivo por sesion; los vencidos se van
			delete(codigos, k)
		}
	}
	k := nuevoCodigo()
	codigos[k] = codigoSesion{t, ahora.Add(vidaCodigo)}
	codigosMu.Unlock()
	jsonResp(w, 200, map[string]any{"codigo": k, "vence_s": int(vidaCodigo.Seconds())})
}

// POST /v1/sesion/canjea {codigo}: este navegador pasa a la sesion que pidio el codigo
func canjeaCodigoHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct{ Codigo string }
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 256)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "codigo invalido"})
		return
	}
	k := normalizaCodigo(q.Codigo)
	codigosMu.Lock()
	c, ok := codigos[k]
	delete(codigos, k) // un solo uso
	codigosMu.Unlock()
	if !ok || time.Now().After(c.vence) || verifica(c.token) == "" {
		jsonResp(w, 404, map[string]string{"error": "Código inválido o vencido: pide otro en tu otro dispositivo"})
		return
	}
	http.SetCookie(w, &http.Cookie{Name: "cliente", Value: c.token, Path: "/", HttpOnly: true, SameSite: http.SameSiteStrictMode, Secure: r.TLS != nil || r.Header.Get("X-Forwarded-Proto") == "https",
		Expires: time.Now().Add(365 * 24 * time.Hour)})
	jsonResp(w, 200, map[string]any{"ok": true, "cliente": c.token})
}
