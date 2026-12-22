package main

import (
	"encoding/json"
	"regexp"
	"strings"
)

const (
	errGenerico = "Algo salió mal con esta tarea. Ya quedó registrado para revisarlo; puedes intentarlo de otra forma."
	errServicio = "El servicio está ocupado o reiniciándose; intenta de nuevo en un momento."
)

var (
	reInterno = regexp.MustCompile(`(?i)/media/|\b[a-z]:\\|/home/|/tmp/|/usr/|/salidas/|\.py\b|traceback|0x[0-9a-f]{4,}|dial tcp|127\.0\.0\.1|localhost|\[errno|exit status|connection refused|context deadline|\bEOF\b`)
	reClase   = regexp.MustCompile(`^([A-Za-z_.]*(?:Error|Exception|Iteration|Exit|Interrupt))\s*:?\s*([\s\S]*)$`)
	reEspanol = regexp.MustCompile(`(?i)[áéíóúñ¿]|\b(no|de|la|el|que|en|falta|puedo|hay|para|con|una?|esa?|tengo|encontr[eé])\b`)
	clasesOK  = map[string]bool{"": true, "ValueError": true, "PermissionError": true, "RuntimeError": true, "LookupError": true}
)

func paraUsuario(e string) string {
	e = strings.TrimSpace(strings.TrimPrefix(strings.TrimSpace(e), "error:"))
	if strings.HasPrefix(e, "trabajador no disponible") || strings.Contains(e, "dial tcp") || strings.Contains(e, "connection refused") {
		return errServicio
	}
	clase, msg := "", e
	if m := reClase.FindStringSubmatch(e); m != nil {
		clase, msg = m[1], strings.TrimSpace(m[2])
	}
	if e == "" || !clasesOK[clase] || msg == "" || reInterno.MatchString(e) || !reEspanol.MatchString(msg) || len(msg) > 300 {
		return errGenerico
	}
	return msg
}

func limpiaErrores(v any) any {
	switch x := v.(type) {
	case map[string]any:
		for k, y := range x {
			if k == "error" {
				if s, ok := y.(string); ok {
					x[k] = paraUsuario(s)
					continue
				}
			}
			x[k] = limpiaErrores(y)
		}
	case []any:
		for i, y := range x {
			x[i] = limpiaErrores(y)
		}
	case string:
		if strings.HasPrefix(strings.TrimSpace(x), "error:") {
			return "error: " + paraUsuario(x)
		}
	}
	return v
}

// limpiaJSON: lo mismo sobre JSON crudo (si no es JSON, lo deja igual)
func limpiaJSON(b []byte) []byte {
	var v any
	if json.Unmarshal(b, &v) != nil {
		return b
	}
	out, err := json.Marshal(limpiaErrores(v))
	if err != nil {
		return b
	}
	return out
}

// publicable: lo que sale al navegador por SSE (la bitacora ya guardo el original)
func publicable(nombre string, dato any) any {
	switch nombre {
	case "error":
		if m, ok := dato.(map[string]string); ok {
			return map[string]string{"error": paraUsuario(m["error"])}
		}
	case "resultado":
		switch x := dato.(type) {
		case json.RawMessage:
			return json.RawMessage(limpiaJSON(x))
		case []byte:
			return json.RawMessage(limpiaJSON(x))
		case map[string]any:
			b, _ := json.Marshal(x)
			return json.RawMessage(limpiaJSON(b))
		}
	}
	return dato
}
