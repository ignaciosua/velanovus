package main

// El contexto del agente no se desborda. Antes de cada llamada al modelo, si pasa del 85 % de lo que cabe: 1) las salidas
// viejas de herramientas se recortan; 2) si no basta, lo anterior al pedido actual se resume con el mismo modelo en un
// solo mensaje. Resumir es olvidar: lo que se pensó vuelve a hacerse y los archivos se vuelven a leer. Por eso el agente
// usa todo el espacio del servidor (espacioModelo), y lo que aparta para razonar depende de cuánto lleva la conversación.

import (
	"context"
	"encoding/json"
	"fmt"
	"strings"
	"sync/atomic"
)

const (
	salidasCompletas = 2   // las últimas salidas de herramientas quedan enteras
	recorteSalida    = 400 // de las demás, solo el principio
	marcaResumen     = "[Resumen de la conversación anterior, hecho para no llenar la memoria]\n"
)

// tokReal corrige la cuenta de tokAprox con lo que dijo el servidor en la última respuesta (en milésimas).
var tokReal atomic.Int64

func mideTok(ms []*mensaje, conHerramientas bool, usados int) {
	n := tokCrudo(ms)
	if conHerramientas {
		n += tokHerramientas
	}
	if usados > 500 { // con poco texto manda el formato, no el contenido
		tokReal.Store(int64(min(max(usados*1000/n, 600), 1600)))
	}
}

func tokAprox(ms []*mensaje) int {
	if k := tokReal.Load(); k > 0 {
		return tokCrudo(ms) * int(k) / 1000
	}
	return tokCrudo(ms)
}

func tokCrudo(ms []*mensaje) int { // bytes/3, sin llamar al tokenizador en cada paso
	n := 0
	for _, m := range ms {
		n += len(m.Content)/3 + len(m.Razona)/3 + 8
		for _, t := range m.ToolCalls {
			n += len(fmt.Sprint(t)) / 3
		}
	}
	return n
}

const (
	tokHerramientas = 1500
	piensaMin       = 4096  // lo que siempre queda para razonar
	guardaRazona    = 24000 // cubre pensarPaso entero sin recortar el inicio, para no romper el KV cache (LCP)
	largoAgente     = 65536 // escala con la VRAM disponible (espacioModelo) sin recortar artificialmente a 32k
)

// espacioRespuesta: tokens para contestar o para lo que lleva una herramienta. Un archivo de 12 KB no cabía en 4,096.
func espacioRespuesta() int {
	if espacioModelo() >= 49152 {
		return 8192
	}
	return 4096
}

// presupuestoAgente: lo que puede ocupar la conversación, sin la respuesta, las herramientas ni el razonamiento.
func presupuestoAgente() int {
	return max(min(espacioModelo()-espacioRespuesta()-tokHerramientas-piensaMin, largoAgente), 2048)
}

// piensaAgente: para razonar, lo que deja libre la conversación. Si otra conversación ocupa el espacio común, el servidor
// detiene la más nueva y la termina después.
func piensaAgente(ms []*mensaje) int {
	return min(piensaMax, max(espacioModelo()-espacioRespuesta()-tokHerramientas-tokAprox(ms)*11/10, 1024))
}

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

// loPensado: lo que el modelo razonó sigue a la vista en los pasos que siguen, como espera su plantilla. Sin eso, un
// encargo de 25 minutos pensó tres veces la misma solución, 6 minutos cada vez, antes de escribir la primera línea.
func loPensado(t string) string {
	if t = strings.TrimSpace(t); len(t) > guardaRazona {
		return cortado + strings.ToValidUTF8(t[len(t)-guardaRazona:], "")
	}
	return t
}

const cortado = "…" // con esto empieza un razonamiento del que solo se guardó el final

// olvidaRazones quita los razonamientos, menos los últimos n.
func olvidaRazones(ms []*mensaje, n int) {
	for i := len(ms) - 1; i >= 0; i-- {
		if ms[i].Razona == "" {
			continue
		}
		if n--; n < 0 {
			m := *ms[i]
			m.Razona = ""
			ms[i] = &m
		}
	}
}

// seCorto: la llamada a la herramienta quedó a medias, casi siempre por escribir demasiado de una vez.
func seCorto(err error) bool {
	return strings.Contains(err.Error(), "tool call arguments") || strings.Contains(err.Error(), "parse tool call")
}

func noCupo(err error) bool {
	return strings.Contains(err.Error(), "exceeds the available context size") || strings.Contains(err.Error(), "exceed_context_size")
}

// aprietaSalidas deja como mucho n caracteres de cada salida de herramienta: el principio y el final.
func aprietaSalidas(ms []*mensaje, n int) (cambio bool) {
	for i, m := range ms {
		r := []rune(m.Content)
		if m.Role != "tool" || len(r) <= n+200 {
			continue
		}
		ms[i] = &mensaje{Role: "tool", ToolCallID: m.ToolCallID, Content: string(r[:n*2/3]) +
			fmt.Sprintf("\n… (no cabía: %d caracteres menos; pide solo la parte que necesites)\n", len(r)-n) + string(r[len(r)-n/3:])}
		cambio = true
	}
	return cambio
}

// compactaAgente recibe la conversación con el mensaje de sistema en [0]; devuelve la que cabe y si resumió.
func compactaAgente(ctx context.Context, ms []*mensaje, resume func(string) (string, error)) ([]*mensaje, bool) {
	tope := presupuestoAgente()
	if tokAprox(ms) <= tope*85/100 {
		return ms, false
	}
	olvidaRazones(ms, 1)
	recortaSalidas(ms)
	if tokAprox(ms) <= tope*7/10 { // que quede aire: recortar obliga a releer desde ahí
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
		if propio(m) && strings.HasPrefix(m.Content, marcaVelanovus+inicioGuia) {
			continue // la guía se vuelve a entregar tal cual
		}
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
	if pedido != "" {
		t = "(El último pedido ya se conserva completo aparte: no lo repitas ni enlistes lo que pide.)\n" + t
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

// comoVa: el archivo en el que trabaja, como está ahora. El resumen no lo trae, y sin verlo cambiaba renglones de memoria.
func (e *Espacio) comoVa(p string) string {
	if p == "" {
		return ""
	}
	t, err := e.leer(p)
	if err != nil || len(t) > 9000 {
		return ""
	}
	return "Así está ahora " + p + ":\n" + t
}

func resumenAgente(ctx context.Context) func(string) (string, error) {
	return func(t string) (string, error) {
		txt, err := pideAgenteSuelto(ctx, []*mensaje{
			{Role: "system", Content: "Compacta esta conversación de trabajo en un estado estructurado y denso para continuar sin perder datos ni repetir intentos fallidos. " +
				"Usa estas secciones cortas en el idioma del usuario:\n" +
				"- Objetivo y datos exactos del usuario (nombres, números, reglas, preferencias tal cual)\n" +
				"- Archivos vistos o cambiados (ruta y estado actual)\n" +
				"- Decisiones, hallazgos y caminos ya descartados (para no repetirlos)\n" +
				"- Comprobaciones hechas y qué falta\n" +
				"Si hay un resumen anterior, conserva todos sus datos vigentes. Solo el estado compacto, sin relleno."},
			{Role: "user", Content: t}}, false, 0)
		return txt, err
	}
}
