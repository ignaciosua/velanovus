package main

import (
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
)

// Habilidades: el estándar SKILL.md (agentskills.io) que usan otros agentes. Cada una es una carpeta con SKILL.md, que empieza con
// "---\nname: …\ndescription: …\n---". En el prompt van solo nombre y descripción; el texto entero se carga cuando el modelo la pide.
// Las de ~/.config/velanovus/skills sirven en todas las carpetas; las de <carpeta>/.agents/skills, solo ahí (y ganan si se llaman igual).
// Velanovus nunca las crea solo.

type habilidad struct {
	Nombre, Desc string
	leer         func() (string, error)
	donde        string // para el modelo: dónde están sus otros archivos
}

const (
	maxHabilidades = 30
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
	if rutaAgente != "" { // las tuyas: tu carpeta de configuración, fuera de la jaula
		dir := filepath.Join(filepath.Dir(rutaAgente), "skills")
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
	if len(r) > maxHabilidades { // ponytail: tope fijo; si alguien tiene cientos, buscar por palabras en vez de listarlas todas
		r = r[:maxHabilidades]
	}
	return r
}

func textoHabilidades(hs []habilidad) string {
	if len(hs) == 0 {
		return ""
	}
	var b strings.Builder
	b.WriteString("\n\nHabilidades instaladas (guías para tareas concretas). Si una viene al caso, cárgala con la herramienta habilidad antes de empezar:")
	for _, h := range hs {
		fmt.Fprintf(&b, "\n- %s: %s", h.Nombre, h.Desc)
	}
	return b.String()
}

func cargaHabilidad(hs []habilidad, nombre string) (string, error) {
	for _, h := range hs {
		if h.Nombre == nombre {
			t, err := h.leer()
			if err != nil {
				return "", err
			}
			if len(t) > maxSkillMD {
				t = t[:maxSkillMD] + "\n… (cortado)"
			}
			return "Habilidad " + nombre + " (" + h.donde + "). Síguela sin salirte de la carpeta ni de los permisos del modo:\n\n" + t, nil
		}
	}
	return "", fmt.Errorf("no hay una habilidad llamada %q", nombre)
}
