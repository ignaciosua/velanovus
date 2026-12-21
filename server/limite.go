package main

import (
	"net"
	"net/http"
	"strings"
	"sync"
	"time"
)

// peticiones por minuto y por IP; lo que no esta aqui no se limita (lecturas, archivos, la UI)
var limitePorMinuto = map[string]int{
	"POST /v1/chat": 20, "POST /v1/tareas": 20, "POST /v1/habla": 20, "POST /v1/simulacion": 20, "POST /v1/voto": 20, "POST /v1/documento": 20,
	"POST /v1/sesion": 10, "POST /v1/ejemplo": 10,
	"POST /v1/compartir": 6, "POST /v1/video3d": 3, "POST /v1/kit_redes": 4, // compartir copia archivos al disco; video3d ocupa GPU; kit_redes arma miniaturas/ZIP/Short en CPU
	"POST /v1/diseno": 6, "POST /v1/fotos": 10, "POST /v1/sprites": 15, "POST /v1/modelos": 15, // diseno abre Chromium; fotos/sprites/modelos consumen GPU o disco
	"POST /v1/demo": 10, "POST /v1/sonidos": 15, "POST /v1/reporte": 10, "POST /v1/notas": 30, "POST /v1/memoria": 30, // escrituras en disco, LLM o audio
	"DELETE /v1/mis-datos": 3, "GET /v1/mis-datos": 6, // borrado reescribe registros/*.jsonl con candado global; exportacion lee toda la sesion
	"POST /v1/sesion/canjea": 5, "POST /v1/sesion/codigo": 6, "POST /v1/lan/empareja": 5, // codigos de otro dispositivo: sin fuerza bruta (dispositivo.go, lan.go)
	"POST /v1/calificacion": 60, "POST /v1/error_cliente": 30,
	"POST /v1/llave": 5, "POST /api/v1/chat/completions": 20, // la API publica ademas tiene cuota por llave (api_publica.go)
	"POST /v1/voz": 240, // el dictado transcribe ~2 veces por segundo mientras se habla
}

func ipCliente(r *http.Request) string {
	h, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		h = r.RemoteAddr
	}
	if *proxyConfiable != "" && h == *proxyConfiable {
		if vs := r.Header.Values("X-Forwarded-For"); len(vs) > 0 {
			for i := len(vs) - 1; i >= 0; i-- {
				p := strings.Split(vs[i], ",")
				for j := len(p) - 1; j >= 0; j-- {
					if ip := strings.TrimSpace(p[j]); ip != "" {
						return ip
					}
				}
			}
		}
	}
	return h
}

type ventana struct {
	inicio time.Time
	n      map[string]int
	mu     sync.Mutex
}

var limites = &ventana{n: map[string]int{}}

// permite cuenta la peticion y dice si cabe en el limite (todo el mapa se vacia al cambiar de minuto)
func (v *ventana) permite(ip, ruta string, max int, ahora time.Time) bool {
	v.mu.Lock()
	defer v.mu.Unlock()
	if ahora.Sub(v.inicio) >= time.Minute {
		v.inicio, v.n = ahora, map[string]int{}
	}
	k := ip + " " + ruta
	v.n[k]++
	return v.n[k] <= max
}

func porIP(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		ruta := r.Method + " " + r.URL.Path
		if max, ok := limitePorMinuto[ruta]; ok {
			if ip := ipCliente(r); ip != "127.0.0.1" && ip != "::1" && !limites.permite(ip, ruta, max, time.Now()) {
				w.Header().Set("Retry-After", "60")
				jsonResp(w, 429, map[string]string{"error": "demasiadas peticiones desde tu conexion: espera un minuto"})
				return
			}
		}
		h.ServeHTTP(w, r)
	})
}
