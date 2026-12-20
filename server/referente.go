package main

import (
	"encoding/json"
	"regexp"
	"strings"
)

var (
	reLeer      = regexp.MustCompile(`(?i)en voz alta|\baloud\b|\bread (it|this|that)\b`)
	reOrdenLeer = regexp.MustCompile(`(?i)\b(l[eé]e(lo|la|me|melo|mela)?|d[ií](lo|la|melo)?|en voz alta|aloud|read( it| this| that)?( out)?|por favor|please|con voz de (hombre|mujer)|en (espa[nñ]ol|ingl[eé]s)|el texto|la descripci[oó]n|eso|esto)\b`)
	reLetras    = regexp.MustCompile(`[\p{L}]{2,}`)
)

// leerSinTexto: es una peticion de leer en voz alta que, sin los nombres de archivo y las palabras de la orden, no trae nada que leer
func leerSinTexto(pet string, nombres []string) bool {
	if !reLeer.MatchString(pet) {
		return false
	}
	return len(reLetras.FindAllString(reOrdenLeer.ReplaceAllString(sinNombres(pet, nombres), " "), -1)) < 2
}

func (c *conversacion) ultimoTexto() string {
	for i := len(c.Mensajes) - 1; i >= 0; i-- {
		m := c.Mensajes[i]
		if m.Role == "assistant" && !m.oculto && strings.TrimSpace(m.Content) != "" {
			return strings.TrimSpace(m.Content)
		}
		if m.Role == "tool" && len(m.vista) > 0 {
			var v map[string]any
			if json.Unmarshal(m.vista, &v) == nil {
				var ts []string
				var anda func(x any)
				anda = func(x any) {
					switch y := x.(type) {
					case string:
						if len(reLetras.FindAllString(y, 3)) >= 3 {
							ts = append(ts, strings.TrimSpace(y))
						}
					case []any:
						for _, z := range y {
							anda(z)
						}
					case map[string]any:
						if _, archivo := y["archivo"]; !archivo {
							for _, z := range y {
								anda(z)
							}
						}
					}
				}
				anda(v["respuesta"])
				if len(ts) > 0 {
					return strings.Join(ts, "\n")
				}
			}
		}
	}
	return ""
}

func (c *conversacion) conReferente(pet string, rutas, nombres []string) (string, []string, []string) {
	if !leerSinTexto(pet, nombres) {
		return pet, rutas, nombres
	}
	t := c.ultimoTexto()
	if t == "" {
		return pet, rutas, nombres
	}
	if r := []rune(t); len(r) > 2000 {
		t = string(r[:2000])
	}
	return strings.TrimRight(strings.TrimSpace(sinNombres(pet, nombres)), ": ") + ": " + t, nil, nil
}

var reEstaCancion = regexp.MustCompile(`(?i)\b(esta|esa|la|mi|this|that|the|my) (canci[oó]n|m[uú]sica|song|track)\b`)

func (c *conversacion) conCancion(msg string, rutas, nombres []string) ([]string, []string) {
	if !reEstaCancion.MatchString(msg) {
		return rutas, nombres
	}
	as := c.archivos()
	for _, n := range nombres {
		for _, a := range as {
			if a.Nombre == n && a.Tipo == "audio" {
				return rutas, nombres
			}
		}
	}
	for i := len(as) - 1; i >= 0; i-- {
		if as[i].Tipo == "audio" && as[i].Origen == "cancion" {
			return []string{as[i].ruta}, []string{as[i].Nombre}
		}
	}
	return rutas, nombres
}
