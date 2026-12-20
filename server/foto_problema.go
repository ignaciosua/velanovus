package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"strings"
)

var (
	reProblemaFoto   = regexp.MustCompile(`(?i)\b(problemas?|ejercicios?|tarea|resu[eé]lve\w*|resolver|soluci[oó]n|ecuaci[oó]n|calcula\w*|ay[uú]da(me)?|expl[ií]ca\w*|entiendo|c[oó]mo se (hace|resuelve|saca)|homework|exercises?|problems?|solve|solution|equation|help me|explain|how do i)\b`)
	reNoProblemaFoto = regexp.MustCompile(`(?i)fondo|recort|quit|borr|mejora|colore|estilo|genera|convier|traduc|transcrib|describ|qu[eé] (hay|ves)|qui[eé]n|background|remove|enhance|translat|transcrib|describe|convert|what do you see|who is|imagen nueva|edita`)
	reImagenProblema = regexp.MustCompile(`(?i)\.(jpe?g|png|webp|bmp)$`)
)

const notaFotoProblema = "\n\n%s"

func pideProblemaFoto(msg string, tutor bool, rutas []string) bool {
	if len(rutas) == 0 || len(rutas) > 3 || reNoProblemaFoto.MatchString(msg) {
		return false
	}
	for _, r := range rutas {
		if !reImagenProblema.MatchString(r) {
			return false
		}
	}
	return tutor || reProblemaFoto.MatchString(msg)
}

// leeProblema: el texto de las fotos (OCR del trabajador); "" si no se pudo o si casi no tienen texto (entonces sigue el camino de siempre)
func leeProblema(cli string, rutas []string) string {
	abs := make([]string, len(rutas))
	for i, r := range rutas {
		abs[i], _ = filepath.Abs(r)
	}
	b, _ := json.Marshal(map[string]any{"id": "ocr_" + nuevoID(), "cliente": cli, "experto": "ocr", "params": map[string]any{"imagenes": abs, "fracciones": true}})
	resp, err := cliHTTP.Post(*trabajador+"/tarea", "application/json", bytes.NewReader(b))
	if err != nil {
		return ""
	}
	defer resp.Body.Close()
	var o struct{ Respuesta []string }
	if json.NewDecoder(resp.Body).Decode(&o) != nil {
		return ""
	}
	t := strings.TrimSpace(strings.Join(o.Respuesta, "\n\n"))
	if len([]rune(t)) < 8 {
		return ""
	}
	if r := []rune(t); len(r) > 4000 { // una pagina entera de libro cabe; mas no (el contexto es de todos)
		t = string(r[:4000])
	}
	return t
}

func conFotoProblema(msg, leido string) string {
	if leido == "" {
		return msg
	}
	return msg + fmt.Sprintf(notaFotoProblema, leido)
}

func rutasDe(as []*archivoConv) []string {
	rs := make([]string, len(as))
	for i, a := range as {
		rs[i] = a.ruta
	}
	return rs
}

// anotaDescProblema: la descripcion del archivo en la lista de la conversacion es lo que dice la foto (no la de Florence)
func anotaDescProblema(ruta, leido string) {
	d := "foto de un problema: " + strings.Join(strings.Fields(leido), " ")
	if r := []rune(d); len(r) > 140 {
		d = string(r[:140])
	}
	os.WriteFile(archivoDesc(ruta), []byte(d), 0o644)
	descs.Store(ruta, d)
}
