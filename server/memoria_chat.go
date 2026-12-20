package main

import (
	"encoding/json"
	"flag"
	"log"
	"math"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
)

var memChat = flag.Bool("memoria_chat", true, "memoria de cada chat al estilo OptMem al compactar (false: el resumen unico de antes)")

const (
	ChatLineas   = 16 // lineas de lo anterior en el contexto (hasta ~16 x 70 tokens)
	ChatRecuerda = 2  // mensajes completos de antes que se agregan a cada peticion
	ChatTrozo    = 500
)

func dirMemChat(c *conversacion) string {
	return filepath.Join(dirCliente(c.Cliente), "conversaciones", c.ID)
}

const pideJuntaChat = "Junta estos dos pedazos de una conversacion entre un usuario y un asistente en UNA sola linea de menos de 250 caracteres. " +
	"Conserva nombres, numeros, codigos, fechas, lo que el usuario pidio o conto y lo que se le entrego. Responde solo la linea."

func juntaChat(a, b string) (string, error) {
	return completaAux([]*mensaje{{Role: "system", Content: pideJuntaChat}, {Role: "user", Content: a + "\n" + b}}, 120)
}

// textoMensaje: lo que dice un mensaje para la memoria ("" si no dice nada: el "Listo." oculto)
func textoMensaje(m *mensaje) (rol, t string) {
	if m.oculto {
		return "", ""
	}
	t = m.Content
	if len(m.ToolCalls) > 0 { // solo la peticion: el JSON de la llamada ocupaba la linea entera
		b, _ := json.Marshal(m.ToolCalls)
		var ll []struct{ Function struct{ Arguments string } }
		var a struct{ Peticion string }
		if json.Unmarshal(b, &ll) == nil && len(ll) > 0 && json.Unmarshal([]byte(ll[0].Function.Arguments), &a) == nil {
			t = "pidio a los expertos: " + a.Peticion
		}
	}
	if m.Role == "tool" {
		if _, d, ok := strings.Cut(t, "] Resultado: "); ok {
			t = d
		}
	}
	rol = map[string]string{"user": "Usuario", "assistant": "Asistente", "tool": "Resultado"}[m.Role]
	if rol == "" || strings.TrimSpace(t) == "" {
		return "", ""
	}
	return rol, t
}

func compactaChat(c *conversacion, viejos []*mensaje) (string, error) {
	mu := candado(dirMemChat(c))
	mu.Lock()
	defer mu.Unlock()
	m := cargaDir(dirMemChat(c))
	var hojas []string
	var crudo strings.Builder
	for _, x := range viejos {
		rol, t := textoMensaje(x)
		if rol == "" {
			continue
		}
		hojas = append(hojas, rol+": "+t)
		b, _ := json.Marshal(map[string]string{"rol": rol, "texto": t})
		crudo.Write(append(b, '\n'))
	}
	if m.anota(hojas, false) != len(hojas) {
		return "", os.ErrInvalid
	}
	f, err := os.OpenFile(filepath.Join(m.dir, "crudo.jsonl"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644)
	if err != nil {
		return "", err
	}
	f.WriteString(crudo.String())
	f.Close()
	err = m.resume(juntaChat)
	return strings.Join(m.despierta(ChatLineas), "\n"), err
}

var rePalabra4 = regexp.MustCompile(`[\p{L}\p{N}]{4,}`)

func recuerdosChat(c *conversacion, msg string) string {
	if c.Compactaciones == 0 || !*memChat {
		return ""
	}
	mu := candado(dirMemChat(c))
	mu.Lock()
	b, err := os.ReadFile(filepath.Join(dirMemChat(c), "crudo.jsonl"))
	mu.Unlock()
	if err != nil {
		return ""
	}
	ps := map[string]bool{}
	for _, p := range rePalabra4.FindAllString(strings.ToLower(msg), -1) {
		ps[p] = true
	}
	type linea struct{ rol, texto, low string }
	var ls []linea
	df := map[string]int{}
	for _, l := range strings.Split(strings.TrimSpace(string(b)), "\n") {
		var x struct{ Rol, Texto string }
		if json.Unmarshal([]byte(l), &x) != nil {
			continue
		}
		ls = append(ls, linea{x.Rol, x.Texto, strings.ToLower(x.Texto)})
		for p := range ps {
			if strings.Contains(ls[len(ls)-1].low, p) {
				df[p]++
			}
		}
	}
	type cand struct {
		n int
		k float64
	}
	var cs []cand
	ts, pal := make([]string, len(ls)), make([]bool, len(ls))
	for n, l := range ls {
		k := 0.0
		for p := range ps {
			if strings.Contains(l.low, p) {
				k += math.Log(float64(len(ls)+1) / float64(df[p]))
			}
		}
		if k > 0 {
			cs = append(cs, cand{n, k})
		}
		ts[n], pal[n] = l.texto, k > 0
	}
	sort.SliceStable(cs, func(a, b int) bool { return cs[a].k > cs[b].k })
	if idx, ok := porSignificado(dirMemChat(c), msg, ts, pal, ChatRecuerda); ok { // por significado (e5); sin trabajador, por palabras
		cs = cs[:0]
		for _, i := range idx {
			cs = append(cs, cand{i, 0})
		}
	}
	var r []string
	for i := 0; i < len(cs) && i < ChatRecuerda; i++ {
		l := ls[cs[i].n]
		r = append(r, l.rol+": "+trozo(l.texto, ps))
	}
	if len(r) == 0 {
		return ""
	}
	return "\n\n[De antes en esta conversacion (ya fuera de tu contexto; si la respuesta esta aqui, contestala tu, sin usar_expertos): «" + strings.Join(r, "» | «") + "»]"
}

// trozo: hasta ChatTrozo bytes del texto alrededor de la primera palabra que coincide
func trozo(t string, ps map[string]bool) string {
	if len(t) <= ChatTrozo {
		return t
	}
	low, i := strings.ToLower(t), len(t)
	for p := range ps {
		if j := strings.Index(low, p); j >= 0 && j < i {
			i = j
		}
	}
	ini := max(0, min(i-ChatTrozo/3, len(t)-ChatTrozo))
	for ini > 0 && ini < len(t) && t[ini]&0xC0 == 0x80 { // no partir una letra
		ini--
	}
	fin := min(len(t), ini+ChatTrozo)
	for fin < len(t) && t[fin]&0xC0 == 0x80 {
		fin++
	}
	return "…" + t[ini:fin] + "…"
}

func borraMemChat(c *conversacion) {
	if err := os.RemoveAll(dirMemChat(c)); err != nil {
		log.Print("memoria del chat: ", err)
	}
}
