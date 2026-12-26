// Ajustes del equipo: carpetas, proxy de confianza y nombres de host aceptados.
package main

import (
	"flag"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
)

// dirBase: todo lo que Velanovus guarda vive aquí (VELANOVUS_DATA lo cambia)
func dirBase() string {
	if d := os.Getenv("VELANOVUS_DATA"); d != "" {
		return d
	}
	if d := os.Getenv("XDG_DATA_HOME"); d != "" {
		return filepath.Join(d, "velanovus")
	}
	h, _ := os.UserHomeDir()
	return filepath.Join(h, ".local", "share", "velanovus")
}

// datos: carpeta de un catálogo opcional (sprites, sonidos...); si no existe, esa función se apaga sola
func datos(partes ...string) string {
	return filepath.Join(append([]string{dirBase(), "datos"}, partes...)...)
}

// catalogo: carpeta de un catálogo que baja scripts/models (fuera de los datos de la persona: no cambia con data_dir ni con history=false)
func catalogo(nombre string) string {
	if d := os.Getenv("VELANOVUS_MODELS"); d != "" {
		return filepath.Join(d, nombre)
	}
	return filepath.Join(xdgDir("XDG_DATA_HOME", ".local/share"), "models", nombre)
}

func entorno(nombre, defecto string) string {
	if v := os.Getenv(nombre); v != "" {
		return v
	}
	return defecto
}

var (
	proxyConfiable = flag.String("proxy", os.Getenv("VELANOVUS_PROXY"), "IP de un proxy inverso propio: solo de ella se cree X-Forwarded-For; vacío: sin proxy")
	hostsExtra     = flag.String("hosts", os.Getenv("VELANOVUS_HOSTS"), "nombres de host adicionales que se aceptan, separados por coma (el de tu proxy o tu red)")
)

// hostValido: sin esto, una página cualquiera podría apuntar su dominio a 127.0.0.1 y leer las conversaciones (DNS rebinding)
func hostValido(host string) bool {
	if h, _, err := net.SplitHostPort(host); err == nil {
		host = h
	}
	host = strings.ToLower(strings.Trim(host, "[]"))
	if ip := net.ParseIP(host); host == "localhost" || ip != nil && ip.IsLoopback() {
		return true
	}
	for _, h := range strings.Split(*hostsExtra, ",") {
		if h = strings.ToLower(strings.TrimSpace(h)); h != "" && h == host {
			return true
		}
	}
	return false
}

func soloHosts(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if !hostValido(r.Host) {
			guardianRegistraHTTP(r, http.StatusMisdirectedRequest, "dns_rebinding")
			http.Error(w, "host no permitido (ver -hosts)", http.StatusMisdirectedRequest)
			return
		}
		h.ServeHTTP(w, r)
	})
}
