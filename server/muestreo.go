package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"path/filepath"
	"strings"
	"sync"
)

// Los ajustes que recomienda Prism ML para Bonsai (docs.prismml.com, "Best practices", 2026-12-21). Cada modo lleva
// los suyos completos: mezclarlos empeora las respuestas. Razonar es lo normal en Bonsai, y aquí también.

// piensaMax: tope de tokens para razonar. Piden al menos 8,192 de salida, y 16,384 para el 27B.
const piensaMax = 16384

var modeloVisto struct {
	sync.Mutex
	url, nombre string
}

// nombreModelo: el archivo que atiende llama-server, en minúsculas ("" si no se sabe todavía).
func nombreModelo() string {
	modeloVisto.Lock()
	defer modeloVisto.Unlock()
	if modeloVisto.nombre == "" || modeloVisto.url != *llmURL {
		modeloVisto.url, modeloVisto.nombre = *llmURL, ""
		if r, err := cliHTTP.Get(*llmURL + "/v1/models"); err == nil {
			var d struct{ Data []struct{ ID string } }
			if r.StatusCode == 200 && json.NewDecoder(r.Body).Decode(&d) == nil && len(d.Data) > 0 {
				modeloVisto.nombre = strings.ToLower(filepath.Base(d.Data[0].ID))
			}
			r.Body.Close()
		}
	}
	return modeloVisto.nombre
}

const sinMemoria = "La tarjeta de video se quedó sin memoria. Cierra otros programas que la usen y vuelve a intentarlo; si sigue igual, baja «context» en la configuración."

// errorModelo: por qué no contestó el servidor del modelo, dicho para una persona.
func errorModelo(estado string, cuerpo []byte) error {
	t := string(cuerpo)
	if b := strings.ToLower(t); strings.Contains(b, "outofdevicememory") || strings.Contains(b, "out of memory") || strings.Contains(b, "failed to allocate") {
		return errors.New(sinMemoria)
	}
	var r struct{ Error struct{ Message string } }
	if json.Unmarshal(cuerpo, &r) == nil && r.Error.Message != "" {
		t = r.Error.Message
	}
	return fmt.Errorf("el modelo no pudo contestar (%s): %s", estado, recorta(t, 200))
}

// ajusta pone en la petición los ajustes oficiales. maxTok es solo para la respuesta: el razonamiento va aparte y con
// tope, porque si llena el contexto la respuesta sale vacía. Un modelo que no es Bonsai no los usa (devuelve false).
func ajusta(q map[string]any, piensa bool, maxTok int) bool {
	n := nombreModelo()
	if n != "" && !strings.Contains(n, "bonsai") {
		return false
	}
	q["chat_template_kwargs"] = map[string]bool{"enable_thinking": piensa}
	q["top_k"], q["min_p"], q["repeat_penalty"], q["repeat_last_n"] = 20, 0.0, 1.0, 64 // sin min_p, llama.cpp pone 0.05
	if !piensa {
		q["temperature"], q["top_p"], q["presence_penalty"], q["max_tokens"] = 0.7, 0.8, 1.5, maxTok
		return true
	}
	q["temperature"], q["top_p"], q["presence_penalty"] = 1.0, 0.95, 1.0 // los chicos la necesitan para no repetirse
	if strings.Contains(n, "27b") {
		q["presence_penalty"] = 0.0
	}
	tope := min(piensaMax, max(espacioModelo()-ContextoMax, 1024)) // la conversación y su respuesta caben en ContextoMax
	q["max_tokens"], q["thinking_budget_tokens"] = maxTok+tope, tope
	return true
}

// espacioModelo: lo que una conversación puede ocupar en llama-server. Las conversaciones comparten el mismo espacio
// (--kv-unified), así que una sola puede usar el de las demás para razonar.
func espacioModelo() int { return ContextoMax * max(paralelo, 2) }

var paralelo = 2 // config parallel (arranque.go)
