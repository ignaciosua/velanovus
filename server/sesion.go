package main

import (
	"context"
	"crypto/hmac"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"flag"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"
)

var sinFirma = flag.Bool("sin_firma", false, "acepta X-Cliente sin firma (solo pruebas; nunca en produccion)")
var clave []byte

type claveCtx struct{}

func cargaClave() {
	f := filepath.Join(*dirAPI, ".clave")
	if b, err := os.ReadFile(f); err == nil && len(b) == 32 {
		clave = b
		return
	}
	clave = make([]byte, 32)
	rand.Read(clave)
	if err := os.WriteFile(f, clave, 0o600); err != nil {
		log.Fatal("no se pudo guardar la clave de sesiones: ", err)
	}
}

func firma(id string) string {
	m := hmac.New(sha256.New, clave)
	m.Write([]byte(id))
	return id + "." + hex.EncodeToString(m.Sum(nil))[:32]
}

func verifica(t string) string {
	i := strings.LastIndexByte(t, '.')
	if i <= 0 || limpia(t[:i]) != t[:i] {
		if *sinFirma && t != "" && !strings.Contains(t, ".") && limpia(t) == t {
			return t
		}
		return ""
	}
	if hmac.Equal([]byte(firma(t[:i])), []byte(t)) {
		return t[:i]
	}
	return ""
}

func token(r *http.Request) string {
	if t := r.Header.Get("X-Cliente"); t != "" {
		return t
	}
	if c, err := r.Cookie("cliente"); err == nil {
		return c.Value
	}
	return ""
}

// conSesion: toda ruta /v1/ (menos /v1/sesion) necesita una identidad valida; el id va en el contexto (cliente(r) lo lee)
func conSesion(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !strings.HasPrefix(r.URL.Path, "/v1/") || r.URL.Path == "/v1/sesion" || r.URL.Path == "/v1/salud" {
			h.ServeHTTP(w, r)
			return
		}
		id := verifica(token(r))
		if id == "" {
			jsonResp(w, 401, map[string]string{"error": "sin sesion valida: abre la pagina de nuevo (POST /v1/sesion)"})
			return
		}
		h.ServeHTTP(w, r.WithContext(context.WithValue(r.Context(), claveCtx{}, id)))
	})
}

// POST /v1/sesion: devuelve la sesion valida que ya trae, o una nueva
func sesion(w http.ResponseWriter, r *http.Request) {
	t := token(r)
	if desdeLAN(r) { // el celular en casa entra con la llave de su aparato (lan.go); la de la sesión no sale de la computadora
		jsonResp(w, 200, map[string]any{"id": verifica(t), "publico": true})
		return
	}
	if verifica(t) == "" || !strings.Contains(t, ".") {
		b := make([]byte, 8)
		rand.Read(b)
		t = firma("u" + hex.EncodeToString(b))
	}
	http.SetCookie(w, &http.Cookie{Name: "cliente", Value: t, Path: "/", HttpOnly: true, SameSite: http.SameSiteStrictMode, Secure: r.TLS != nil || r.Header.Get("X-Forwarded-Proto") == "https",
		Expires: time.Now().Add(365 * 24 * time.Hour)})
	jsonResp(w, 200, map[string]any{"cliente": t, "id": verifica(t), "publico": publico(r)}) // publico: la UI esconde lo tecnico
}
