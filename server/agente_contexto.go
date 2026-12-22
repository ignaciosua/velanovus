package main

// El contexto del agente no se desborda: con 12k tokens por conversación, unas cuantas lecturas de archivos lo llenaban.
// Antes de cada llamada al modelo: 1) las salidas viejas de herramientas se recortan; 2) si aun así pasa del 70 % de lo
// que cabe, lo anterior al pedido actual se resume con el mismo modelo en un solo mensaje.

import (
	"context"
	"encoding/json"
	"fmt"
	"strings"
)

const (
	salidasCompletas = 2   // las últimas salidas de herramientas quedan enteras
	recorteSalida    = 400 // de las demás, solo el principio
	marcaResumen     = "[Resumen de la conversación anterior, hecho para no llenar la memoria]\n"
)

func tokAprox(ms []*mensaje) int { // ponytail: bytes/3, sin llamar al tokenizador en cada paso; exacto basta con el margen del 70 %
	n := 0
	for _, m := range ms {
		n += len(m.Content)/3 + 8
		for _, t := range m.ToolCalls {
			n += len(fmt.Sprint(t)) / 3
		}
	}
	return n
}

func presupuestoAgente() int { return max(ContextoMax-4096-1500, 2048) } // menos la respuesta (max_tokens) y las herramientas

// recortaSalidas: deja enteras las últimas salidasCompletas salidas de herramientas; de las demás, el principio y un aviso.
func recortaSalidas(ms []*mensaje) bool {
	vistas, cambio := 0, false
	for i := len(ms) - 1; i >= 0; i-- {
		m := ms[i]
		if m.Role != "tool" {
			continue
		}
		if vistas++; vistas <= salidasCompletas || len(m.Content) <= recorteSalida+80 {
			continue
		}
		ms[i] = &mensaje{Role: "tool", ToolCallID: m.ToolCallID, Content: m.Content[:recorteSalida] +
			fmt.Sprintf("\n… (recortado para ahorrar memoria: %d caracteres más; vuelve a leerlo si lo necesitas)", len(m.Content)-recorteSalida)}
		cambio = true
	}
	return cambio
}

// compactaAgente recibe la conversación con el mensaje de sistema en [0]; devuelve la que cabe y si resumió.
func compactaAgente(ctx context.Context, ms []*mensaje, resume func(string) (string, error)) ([]*mensaje, bool) {
	tope := presupuestoAgente()
	if tokAprox(ms) <= tope*7/10 {
		return ms, false
	}
	recortaSalidas(ms)
	if tokAprox(ms) <= tope*7/10 {
		return ms, false
	}
	// lo anterior al último pedido de la persona se resume (no se parte una llamada de su resultado)
	ult := -1
	for i := len(ms) - 1; i > 0; i-- {
		if ms[i].Role == "user" && !strings.HasPrefix(ms[i].Content, marcaResumen) && !propio(ms[i]) {
			ult = i
			break
		}
	}
	if ult < 1 {
		return ms, false
	}
	// corte: o justo antes del pedido actual, o, si el pedido solo ya no cabe, en uno de sus pasos (siempre al
	// empezar una llamada del asistente, así ningún resultado queda sin su llamada); el texto del pedido se conserva
	j, pedido := ult, ""
	if ult == 1 || tokAprox(append([]*mensaje{ms[0]}, ms[ult:]...)) > tope*7/10 {
		j = -1
		for k := ult + 1; k < len(ms); k++ {
			if ms[k].Role == "assistant" && tokAprox(ms[k:]) <= tope/2 {
				j = k
				break
			}
		}
		if j < 0 {
			return ms, false // ni así: ya se recortó lo posible
		}
		pedido = ms[ult].Content
	}
	var b strings.Builder
	for _, m := range ms[1:j] {
		c, tope := m.Content, 1500
		switch {
		case strings.Contains(c, marcaResumen): // el resumen anterior va entero: lo que dijo la persona al principio vive ahí
			tope = len(c)
		case m.Role == "tool": // del contenido de un archivo basta el principio; que se leyó queda en la llamada
			tope = 300
		}
		if len(c) > tope {
			c = c[:tope] + " …"
		}
		if len(m.ToolCalls) > 0 { // en memoria son llamadaLLM; de vuelta del cliente, mapas: el JSON sirve para los dos
			j, _ := json.Marshal(m.ToolCalls)
			c += " [herramientas: " + recorta(string(j), 300) + "]"
		}
		fmt.Fprintf(&b, "%s: %s\n", m.Role, c)
	}
	t := b.String()
	if max := tope * 3 * 6 / 10; len(t) > max { // lo más reciente es lo que más sirve
		t = "…" + t[len(t)-max:]
	}
	res, err := resume(t)
	if err != nil || strings.TrimSpace(res) == "" {
		res = "(no se pudo resumir; se quitaron los mensajes viejos)"
	}
	if pedido != "" { // el pedido sigue siendo lo que se está haciendo; sus primeros pasos van en el resumen
		return append([]*mensaje{ms[0], {Role: "user", Content: pedido + "\n\n" + marcaResumen + strings.TrimSpace(res)}}, ms[j:]...), true
	}
	return append([]*mensaje{ms[0], {Role: "user", Content: marcaResumen + strings.TrimSpace(res)}, {Role: "assistant", Content: "Entendido."}}, ms[j:]...), true
}

func resumenAgente(ctx context.Context) func(string) (string, error) {
	return func(t string) (string, error) {
		txt, _, err := pideAgente(ctx, []*mensaje{
			{Role: "system", Content: "Resume esta conversación de trabajo en una carpeta para poder seguirla: qué pidió el usuario, qué archivos se " +
				"vieron o cambiaron y cómo quedaron, qué falta y cualquier decisión, y TODO dato que el usuario dio de sí mismo o de lo que quiere " +
				"(nombres, números, preferencias), tal cual. Si hay un resumen anterior, conserva sus datos. En viñetas cortas, en el idioma del usuario. Solo el resumen."},
			{Role: "user", Content: t}}, nil)
		return txt, err
	}
}
