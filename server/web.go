package main

// Velanovus Web: si esta computadora no alcanza para el modo privado, o la persona lo elige en el asistente de instalación,
// el chat va a la API pública de velanovus.com (la misma de api.html, con su llave y sus límites).
// Solo sale el texto de la conversación: los archivos, el agente en carpetas y los expertos locales no.

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"net/http"
	"strings"
	"time"
)

var webAPI, webLlave string // config web_api y la llave de web_key_file (arranque.go)

func chatWeb(ctx context.Context, s *sse, c *conversacion, msg string, razonar bool, maxTok int) {
	t0 := time.Now()
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: msg, tokens: len(msg) / 3}) // sin llama-server: tokens aproximados
	var ms []map[string]string
	for _, m := range c.Mensajes {
		if (m.Role == "user" || m.Role == "assistant") && !m.oculto && m.Content != "" {
			ms = append(ms, map[string]string{"role": m.Role, "content": m.Content})
		}
	}
	modelo := "velanovus"
	if razonar {
		modelo += "-razona"
	}
	b, _ := json.Marshal(map[string]any{"model": modelo, "messages": ms, "stream": true, "max_tokens": maxTok})
	rq, _ := http.NewRequestWithContext(ctx, "POST", webAPI+"/chat/completions", bytes.NewReader(b))
	rq.Header.Set("Content-Type", "application/json")
	rq.Header.Set("Authorization", "Bearer "+webLlave)
	rq.Header.Set("User-Agent", "velanovus/"+version)
	resp, err := http.DefaultClient.Do(rq) // sin plazo: es un stream; ctx lo corta (Detener)
	if err != nil {
		s.evento("error", map[string]string{"error": "No pude conectar con Velanovus Web (velanovus.com): revisa tu internet. " + err.Error()})
		return
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		var e struct{ Error struct{ Message string } }
		json.NewDecoder(resp.Body).Decode(&e)
		s.evento("error", map[string]string{"error": fmt.Sprintf("Velanovus Web respondió %d: %s", resp.StatusCode, e.Error.Message)})
		return
	}
	var texto strings.Builder
	n := 0
	sc := bufio.NewScanner(resp.Body)
	sc.Buffer(make([]byte, 64<<10), 8<<20)
	for sc.Scan() {
		d, ok := strings.CutPrefix(sc.Text(), "data: ")
		if !ok || d == "[DONE]" {
			continue
		}
		var ch struct {
			Choices []struct{ Delta struct{ Content string } }
		}
		if json.Unmarshal([]byte(d), &ch) == nil && len(ch.Choices) > 0 && ch.Choices[0].Delta.Content != "" {
			t := ch.Choices[0].Delta.Content
			texto.WriteString(t)
			n++
			s.evento("token", t)
		}
	}
	r := texto.String()
	if r == "" {
		s.evento("error", map[string]string{"error": "Velanovus Web no mandó respuesta: intenta de nuevo."})
		return
	}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "assistant", Content: r, tokens: len(r) / 3, uid: nuevoID()})
	s.evento("fin", map[string]any{"mid": c.Mensajes[len(c.Mensajes)-1].uid, "barra": c.barra(), "total_ms": time.Since(t0).Milliseconds(), "tokens": n})
}
