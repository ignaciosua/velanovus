package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"sync"
	"time"
)

// Habilidades: el estándar SKILL.md (agentskills.io) que usan otros agentes. Cada una es una carpeta con SKILL.md, que empieza con
// "---\nname: …\ndescription: …\n---". En el prompt van solo nombre y descripción; el texto entero se carga cuando el modelo la pide.
// Las de ~/.config/velanovus/skills sirven en todas las carpetas; las de <carpeta>/.agents/skills, solo ahí (y ganan si se llaman igual).
// Velanovus nunca las crea solo; trae unas pocas (agente_incluidas.go), que pierden ante una tuya con el mismo nombre.
// Skill Caster (docs/skill-caster.md): con más de maxHabilidades no caben en el prompt; el trabajador elige las que vienen al caso (expertos/habilidades.py), aprende de
// las que se usan y el modelo puede buscar otras. Sin trabajador, las primeras por nombre.

type habilidad struct {
	Nombre, Desc string
	leer         func() (string, error)
	donde        string // para el modelo: dónde están sus otros archivos
	incluida     bool   // viene en Velanovus (agente_incluidas.go)
	ruta, raiz   string // las elegidas por el trabajador: su SKILL.md y su carpeta de habilidades
}

const (
	maxHabilidades = 30
	habsPorPedido  = 8
	maxSkillMD     = 20000
)

var reNombreHab = regexp.MustCompile(`^[a-z0-9][a-z0-9-]{0,63}$`)

// cabeceraSkill: name y description del frontmatter (YAML simple, una línea cada uno)
func cabeceraSkill(t string) (nombre, desc string) {
	t = strings.ReplaceAll(t, "\r\n", "\n")
	if !strings.HasPrefix(t, "---\n") {
		return "", ""
	}
	fin := strings.Index(t[4:], "\n---")
	if fin < 0 {
		return "", ""
	}
	for _, l := range strings.Split(t[4:4+fin], "\n") {
		k, v, ok := strings.Cut(l, ":")
		v = strings.Trim(strings.TrimSpace(v), `"'`)
		switch {
		case !ok:
		case k == "name":
			nombre = v
		case k == "description":
			desc = v
		}
	}
	return nombre, desc
}

func habilidades(e *Espacio) []habilidad {
	hs := map[string]habilidad{}
	agrega := func(t string, h habilidad, carpeta string) {
		n, d := cabeceraSkill(t)
		if n == "" {
			n = carpeta
		}
		if !reNombreHab.MatchString(n) || d == "" {
			return
		}
		h.Nombre, h.Desc = n, corta(d, 300)
		hs[n] = h
	}
	for _, h := range e.lasIncluidas() {
		hs[h.Nombre] = h
	}
	if dir := misHabilidades(); dir != "" { // las tuyas: tu carpeta de configuración, fuera de la jaula
		es, _ := os.ReadDir(dir)
		for _, x := range es {
			f := filepath.Join(dir, x.Name(), "SKILL.md")
			if b, err := os.ReadFile(f); err == nil {
				agrega(string(b), habilidad{leer: func() (string, error) { b, err := os.ReadFile(f); return string(b), err },
					donde: "sus otros archivos están fuera de esta carpeta y no los puedes leer"}, x.Name())
			}
		}
	}
	if d, err := e.ruta(".agents/skills"); err == nil { // las del proyecto: por la misma jaula que leer
		es, _ := os.ReadDir(d)
		for _, x := range es {
			rel := ".agents/skills/" + x.Name()
			if t, err := e.leer(rel + "/SKILL.md"); err == nil {
				agrega(t, habilidad{leer: func() (string, error) { return e.leer(rel + "/SKILL.md") },
					donde: "sus otros archivos están en " + rel + "/ (léelos con leer si los menciona)"}, x.Name())
			}
		}
	}
	var r []habilidad
	for _, h := range hs {
		r = append(r, h)
	}
	sort.Slice(r, func(i, j int) bool { return r[i].Nombre < r[j].Nombre })
	if len(r) > maxHabilidades {
		r = r[:maxHabilidades]
	}
	return r
}

func textoHabilidades(hs []habilidad, total int) string {
	if len(hs) == 0 && total == 0 {
		return ""
	}
	var b strings.Builder
	if total > 0 {
		fmt.Fprintf(&b, "\n\nHay %d habilidades instaladas (guías para tareas concretas). Estas son las que más se parecen al pedido; si una viene al caso y no se te entregó ya al inicio, cárgala con la herramienta habilidad antes de empezar. Si ninguna sirve y la tarea lo necesita, busca otra con buscar_habilidad:", total)
	} else {
		b.WriteString("\n\nHabilidades instaladas (guías para tareas concretas). Si una viene al caso y no se te entregó ya al inicio, cárgala con la herramienta habilidad antes de empezar:")
	}
	for _, h := range hs {
		fmt.Fprintf(&b, "\n- %s: %s", h.Nombre, h.Desc)
	}
	return b.String()
}

func (e *Espacio) cargaHabilidad(nombre string) (string, error) {
	if e.habsDadas[nombre] {
		return "La habilidad " + nombre + " ya se entregó completa al inicio de este turno; síguela desde ahí sin volver a cargarla.", nil
	}
	hay := false
	for _, h := range e.habs {
		hay = hay || h.Nombre == nombre
	}
	if !hay && e.habTotal > 0 { // la nombró (el usuario o AGENTS.md) pero no estaba entre las elegidas
		if hs, _, err := e.pideHabilidades(nombre, habsPorPedido); err == nil {
			e.habs = append(e.habs, hs...)
		}
	}
	for _, h := range e.habs {
		if h.Nombre == nombre {
			t, err := h.leer()
			if err != nil {
				return "", err
			}
			if len(t) > maxSkillMD {
				t = t[:maxSkillMD] + "\n… (cortado)"
			}
			if h.ruta != "" {
				ev := eventoHab{Raices: []string{h.raiz}, Consulta: e.habPedido, Ruta: h.ruta, Bueno: true}
				ultimaHab.Store(e.Raiz, ev)
				go avisaHab(ev)
			}
			return "Habilidad " + nombre + " (" + h.donde + "). Síguela sin salirte de la carpeta ni de los permisos del modo:\n\n" + t, nil
		}
	}
	return "", fmt.Errorf("no hay una habilidad llamada %q", nombre)
}

func misHabilidades() string {
	if rutaAgente == "" {
		return ""
	}
	return filepath.Join(filepath.Dir(rutaAgente), "skills")
}

// ponHabilidades: las de este turno. Pocas, todas; muchas, las que el trabajador elija para el pedido.
func (e *Espacio) ponHabilidades(pedido string) {
	e.habTotal, e.habPedido, e.habsDadas = 0, pedido, nil
	proy, _ := e.ruta(".agents/skills")
	n := 0
	for _, d := range []string{misHabilidades(), proy} {
		if f, err := os.Open(d); err == nil {
			ns, _ := f.Readdirnames(maxHabilidades + 1) // sin leer un millón de nombres
			n += len(ns)
			f.Close()
		}
	}
	if n > maxHabilidades && *trabajador != sinExpertos {
		if hs, total, err := e.pideHabilidades(pedido, habsPorPedido); err == nil {
			for _, h := range e.lasIncluidas() { // son pocas: van siempre, salvo que haya una tuya igual
				if !tieneHab(hs, h.Nombre) {
					hs = append(hs, h)
				}
			}
			e.habs = hs
			if total > maxHabilidades {
				e.habTotal = total
			}
			return
		}
	}
	e.habs = habilidades(e)
}

var habHTTP = &http.Client{Timeout: 10 * time.Minute} // la primera vez carga el modelo de vectores, y el de chat razona

func postHab(ruta string, q, r any) error {
	b, _ := json.Marshal(q)
	resp, err := habHTTP.Post(*trabajador+ruta, "application/json", bytes.NewReader(b))
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != 200 {
		return fmt.Errorf("habilidades: %s", resp.Status)
	}
	return json.NewDecoder(resp.Body).Decode(r)
}

// pideHabilidades: las k más útiles según el trabajador. Lo que contesta se comprueba aquí: solo un SKILL.md directamente
// dentro de una de las dos carpetas (y el del proyecto se lee por la jaula, como cualquier archivo).
func (e *Espacio) pideHabilidades(consulta string, k int) ([]habilidad, int, error) {
	proy, _ := e.ruta(".agents/skills")
	mias, _ := filepath.EvalSymlinks(misHabilidades())
	raices := []string{}
	for _, d := range []string{proy, mias} { // la del proyecto gana si dos se llaman igual
		if filepath.IsAbs(d) {
			raices = append(raices, d)
		}
	}
	var r struct {
		Total       int
		Habilidades []struct{ Nombre, Descripcion, Ruta string }
	}
	if err := postHab("/habilidades", map[string]any{"raices": raices, "consulta": consulta, "k": k}, &r); err != nil {
		return nil, 0, err
	}
	var hs []habilidad
	for _, x := range r.Habilidades {
		real, err := filepath.EvalSymlinks(x.Ruta)
		if err != nil || filepath.Base(real) != "SKILL.md" || !reNombreHab.MatchString(x.Nombre) {
			continue
		}
		h := habilidad{Nombre: x.Nombre, Desc: corta(x.Descripcion, 300), ruta: x.Ruta}
		switch dir := filepath.Dir(real); filepath.Dir(dir) {
		case proy:
			rel := ".agents/skills/" + filepath.Base(dir)
			h.raiz, h.leer = proy, func() (string, error) { return e.leer(rel + "/SKILL.md") }
			h.donde = "sus otros archivos están en " + rel + "/ (léelos con leer si los menciona)"
		case mias:
			h.raiz, h.leer = mias, func() (string, error) { b, err := os.ReadFile(real); return string(b), err }
			h.donde = "sus otros archivos están fuera de esta carpeta y no los puedes leer"
		default:
			continue
		}
		hs = append(hs, h)
	}
	return hs, r.Total, nil
}

func (e *Espacio) buscaHabilidad(consulta string) (string, error) {
	if e.habTotal == 0 || strings.TrimSpace(consulta) == "" {
		return "", fmt.Errorf("di qué necesitas hacer (consulta)")
	}
	hs, _, err := e.pideHabilidades(consulta, habsPorPedido)
	if err != nil {
		return "", err
	}
	e.habPedido = consulta
	var b strings.Builder
	for _, h := range hs {
		fmt.Fprintf(&b, "- %s: %s\n", h.Nombre, h.Desc)
	}
	e.habs = append(hs, e.habs...)
	if len(hs) == 0 {
		return "no encontré ninguna", nil
	}
	return b.String(), nil
}

// Lo que se aprende del uso: cargar una habilidad cuenta a favor; deshacer lo que se hizo con ella, en contra.
type eventoHab struct {
	Raices   []string `json:"raices"`
	Consulta string   `json:"consulta"`
	Ruta     string   `json:"ruta"`
	Bueno    bool     `json:"bueno"`
}

var ultimaHab sync.Map // carpeta -> la última habilidad cargada ahí

var sinHistorial bool // history: false: los pedidos no se guardan, tampoco para aprender

var avisaHab = func(ev eventoHab) {
	if !sinHistorial {
		postHab("/habilidades/evento", ev, &struct{}{})
	}
}

// olvidaHabilidades: borra los pedidos con los que aprendió. Sin trabajador, borra el índice entero (se rehace solo).
func olvidaHabilidades() error {
	d := filepath.Join(xdgDir("XDG_DATA_HOME", ".local/share"), "habilidades")
	if _, err := os.Stat(d); err != nil {
		return nil
	}
	if *trabajador != sinExpertos && postHab("/habilidades/olvida", map[string]any{}, &struct{}{}) == nil {
		return nil
	}
	return os.RemoveAll(d)
}

func deshizoHabilidad(carpeta string) {
	if v, ok := ultimaHab.LoadAndDelete(carpeta); ok {
		ev := v.(eventoHab)
		ev.Bueno = false
		go avisaHab(ev)
	}
}

func ultimoPedido(hist []*mensaje) string {
	for i := len(hist) - 1; i >= 0; i-- {
		if hist[i].Role == "user" && !propio(hist[i]) {
			return corta(hist[i].Content, 4000)
		}
	}
	return ""
}
