package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"path/filepath"
	"regexp"
	"strings"
)

var (
	reObjeto3D     = regexp.MustCompile(`(?i)\b(modelos?|objetos?|figuras?|piezas?)\s+(en\s+)?(3\s?d|tridimensional(es)?)\b|\b3\s?d\s+(models?|objects?|assets?|figures?)\b|\bglb\b`)
	reConvierte3D  = regexp.MustCompile(`(?i)\b(convi[eé]rte\w*|pasa\w*|vuelve\w*|transforma\w*|haz\w*|convert|turn|make)\b.{0,40}\b(en|a|into|to|in)\s+(3\s?d|tridimensional)\b`)
	reNoObjeto3D   = regexp.MustCompile(`(?i)escena|scene|juego|game|simulaci|p[aá]gina|\bpage\b|\bweb\b|three\.?js|animaci|anima\b`)
	reImagenArch   = regexp.MustCompile(`(?i)\.(png|jpe?g|webp|bmp)$`)
	reCodigoSubida = regexp.MustCompile(`^[0-9a-f]{16}_\d+_`) // el nombre con que se guarda lo subido
	reTipoError    = regexp.MustCompile(`^\w+: `)
	obj3dFila      = make(chan struct{}, 1) // ponytail: uno a la vez en todo el servidor (ocupa la GPU ~1 min); por cliente si hay varias GPU
	nombreObj3d    = func(m string) (string, error) {
		return completaT([]*mensaje{{Role: "user", Content: "Del pedido, escribe en ingles SOLO el objeto que se quiere en 3D (2 a 6 palabras, con su color, material o estilo si lo dice; sin «3D» ni «model»).\nPedido: " + m + "\nObjeto:"}}, 24, 0.1)
	}
	pideObj3d = func(cli string, params map[string]any) (decision, error) {
		var r map[string]any
		q := map[string]any{"id": "o3d_" + nuevoID(), "cliente": cli, "experto": "modelo_3d", "params": params}
		if err := postJSON(*trabajador+"/tarea", q, &r); err != nil {
			return decision{}, errTrabajador(err)
		}
		r["plan"] = "#1=modelo_3d(...)\nresponde(#1)\n"
		return decision{res: r}, nil
	}
)

// errTrabajador: de la respuesta de error del trabajador, solo la explicación para la persona
func errTrabajador(err error) error {
	var x struct {
		Respuesta struct{ Error string }
	}
	if _, j, ok := strings.Cut(err.Error(), ": {"); ok && json.Unmarshal([]byte("{"+j), &x) == nil && x.Respuesta.Error != "" {
		return errors.New(reTipoError.ReplaceAllString(x.Respuesta.Error, ""))
	}
	return err
}

func pideObjeto3D(m string, conImagen bool) bool {
	if reNoObjeto3D.MatchString(m) || reEscena3D.MatchString(m) {
		return false
	}
	return reObjeto3D.MatchString(m) || conImagen && reConvierte3D.MatchString(m)
}

// imagenDe: la primera imagen entre los adjuntos ("" si no hay)
func imagenDe(us []*archivoConv) string {
	for _, a := range us {
		if reImagenArch.MatchString(a.Nombre) || reImagenArch.MatchString(a.ruta) {
			return a.ruta
		}
	}
	return ""
}

// objeto3d: arma los parametros y llama al trabajador. Sin imagen, Bonsai saca el objeto en ingles (FLUX y SigLIP van en ingles).
func objeto3d(s *sse, cli, msg, img string) (decision, error) {
	p := map[string]any{}
	if img != "" {
		p["imagen"] = img
		p["descripcion"] = reCodigoSubida.ReplaceAllString(strings.TrimSuffix(filepath.Base(img), filepath.Ext(img)), "")
	} else {
		n, err := nombreObj3d(msg)
		n = strings.Trim(strings.SplitN(strings.TrimSpace(n), "\n", 2)[0], " .\"'«»")
		if err != nil || n == "" || len(n) > 80 {
			return decision{}, fmt.Errorf("no entendí qué objeto quieres en 3D")
		}
		p["descripcion"] = n
	}
	select {
	case obj3dFila <- struct{}{}:
	default:
		s.evento("estado", map[string]string{"estado": "Esperando a que termine otro modelo 3D"})
		obj3dFila <- struct{}{}
	}
	defer func() { <-obj3dFila }()
	s.evento("estado", map[string]any{"estado": "🧊 creando tu modelo 3D (unos 2 min)", "plan": "#1=modelo_3d(...)\nresponde(#1)\n"})
	return pideObj3d(cli, p)
}
