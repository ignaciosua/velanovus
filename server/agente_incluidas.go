package main

// Habilidades incluidas y «por momento» (docs/skill-caster.md). Unas pocas guías cortas vienen en el programa. El modelo
// las puede cargar como cualquier otra; además, las que tienen "momento:" las entrega el programa cuando pasa lo que
// atienden: algo falla, vuelve a fallar igual después de un cambio, o el cambio ya toca varios archivos.

import (
	"embed"
	"encoding/json"
	"regexp"
	"strings"
)

//go:embed habilidades
var fsIncluidas embed.FS

const (
	guiasPorEncargo = 2 // más texto distrae a un modelo chico
	archivosDelica  = 3
)

type incluida struct{ nombre, desc, momento, cuerpo string }

var incluidas = func() (r []incluida) {
	es, _ := fsIncluidas.ReadDir("habilidades")
	for _, x := range es {
		b, _ := fsIncluidas.ReadFile("habilidades/" + x.Name() + "/SKILL.md")
		t := strings.ReplaceAll(string(b), "\r\n", "\n")
		n, d := cabeceraSkill(t)
		cab, cuerpo, _ := strings.Cut(strings.TrimPrefix(t, "---\n"), "\n---\n")
		h := incluida{nombre: n, desc: d, cuerpo: strings.TrimSpace(cuerpo)}
		for _, l := range strings.Split(cab, "\n") {
			if v, ok := strings.CutPrefix(l, "momento:"); ok {
				h.momento = strings.TrimSpace(v)
			}
		}
		r = append(r, h)
	}
	return
}()

// usaIncluida: "habilidades" en agente.json: "" las carga el modelo si las pide, "momento" además las da el Skill Caster,
// "no" ninguna. De fábrica no se dan solas: con el 27B no mejoraron y con el 4B estorbaron (0 de 16 tareas bien, contra 4).
func (e *Espacio) usaIncluida(nombre string) bool {
	if e.Incluidas == "no" {
		return false
	}
	for _, x := range e.Apagadas {
		if x == nombre {
			return false
		}
	}
	return true
}

type momentos struct {
	dadas    map[string]bool
	n        int
	fallo    string // la última falla, sin números ni rutas
	cambio   bool   // hubo un cambio después de esa falla
	archivos map[string]bool
}

var (
	reFallaReal = regexp.MustCompile(`(?i)traceback|error|fail|assert|panic|exception|fall[oó]|no such file|not found|undefined`)
	reVariable  = regexp.MustCompile(`0x[0-9a-f]+|\d+(\.\d+)?`)
	reSoloBusca = regexp.MustCompile(`^\s*(grep|rg|ls|find|test|\[|diff|cmp|which|type|command|cat|git (diff|status|log))\b`)
)

func firmaFallo(res string) string {
	ls := strings.Split(strings.TrimSpace(res), "\n")
	for i := len(ls) - 1; i > 0; i-- {
		if reFallaReal.MatchString(ls[i]) && !strings.HasPrefix(ls[i], "FAILED (") {
			return reVariable.ReplaceAllString(strings.TrimSpace(ls[i]), "#")
		}
	}
	return ""
}

// vio mira cada paso y dice qué momento es ("" si ninguno).
func (m *momentos) vio(l llamadaLLM, res string) string {
	if m.archivos == nil {
		m.archivos, m.dadas = map[string]bool{}, map[string]bool{}
	}
	var a map[string]any
	json.Unmarshal([]byte(l.Function.Arguments), &a)
	h := l.Function.Name
	switch {
	case h == "habilidad" && !falloPaso(res):
		m.dadas[texto(a, "nombre")] = true // ya la cargó él
	case (h == "escribir" || h == "editar" || h == "mover") && !falloPaso(res) && !strings.HasPrefix(res, "pendiente:") && !strings.HasPrefix(res, "no permitido") && !strings.HasPrefix(res, "el usuario no"):
		m.cambio = true
		if h == "editar" { // lo nuevo todavía no lo usa nadie
			m.archivos[texto(a, "ruta")] = true
		}
		if len(m.archivos) == archivosDelica {
			return "cambio-delicado"
		}
	case h == "ejecutar" && strings.HasPrefix(res, "código de salida ") && falloPaso(res):
		f := firmaFallo(res)
		if f == "" || reSoloBusca.MatchString(texto(a, "comando")) { // buscar y no encontrar no es una falla
			return ""
		}
		igual := f == m.fallo && m.cambio
		m.fallo, m.cambio = f, false
		if igual {
			return "dos-fallas"
		}
		return "falla"
	}
	return ""
}

var porMomento = map[string]string{"falla": "algo falló", "dos-fallas": "volvió a fallar igual después de un cambio", "cambio-delicado": "ya cambiaste varios archivos"}

// guia: lo que hay que decirle al agente en ese momento, una vez cada guía.
func (m *momentos) guia(e *Espacio, momento string) (nombre, nota string) {
	if momento == "" || m.n >= guiasPorEncargo || e.Incluidas != "momento" {
		return "", ""
	}
	for _, h := range incluidas {
		if h.momento == momento && !m.dadas[h.nombre] && e.usaIncluida(h.nombre) {
			for _, x := range e.habs { // una tuya con el mismo nombre gana
				if x.Nombre == h.nombre && !x.incluida {
					if t, err := x.leer(); err == nil {
						h.cuerpo = corta(t, 4000)
					}
				}
			}
			m.dadas[h.nombre] = true
			m.n++
			return h.nombre, "Guía «" + h.nombre + "», porque " + porMomento[momento] + ". Síguela en lo que falta; no la menciones al usuario.\n\n" + h.cuerpo
		}
	}
	return "", ""
}

func (e *Espacio) lasIncluidas() (r []habilidad) {
	for _, h := range incluidas {
		if h := h; e.usaIncluida(h.nombre) {
			r = append(r, habilidad{Nombre: h.nombre, Desc: h.desc, incluida: true, donde: "viene en Velanovus", leer: func() (string, error) { return h.cuerpo, nil }})
		}
	}
	return
}

func tieneHab(hs []habilidad, nombre string) bool {
	for _, h := range hs {
		if h.Nombre == nombre {
			return true
		}
	}
	return false
}

// espacio: la carpeta con lo que se decidió para todas (las habilidades incluidas).
func (c ConfAgente) espacio(k Carpeta) (*Espacio, error) {
	e, err := abreEspacio(k, defaultStateDir())
	if err == nil {
		e.Incluidas, e.Apagadas, e.Hoja, e.Plano = c.Incluidas, c.Apagadas, c.Hoja, c.Plano
	}
	return e, err
}
