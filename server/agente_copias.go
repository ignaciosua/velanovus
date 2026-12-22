package main

// Qué puede deshacerse de verdad. El punto de restauración guarda la carpeta entera menos:
//   - los archivos de más de 50 MB, y las carpetas ignoradas por .gitignore que son grandes;
//   - los .git (el de la carpeta y los de repositorios de adentro).
// Eso es «sin copia»: el agente pregunta antes de tocarlo, en cualquier modo, y los comandos que corren sin
// preguntar lo ven de solo lectura. Los archivos ignorados chicos (.env, ajustes locales) sí se guardan.
// Lo que se vuelve a generar (node_modules, cachés) no se guarda ni se protege.

import (
	"io/fs"
	"os"
	"path/filepath"
	"strings"
)

const (
	maxIgnorado  = 20 << 20 // una carpeta ignorada se guarda si pesa menos
	maxIgnorados = 200 << 20
	maxNIgnorado = 2000
)

var regenerables = map[string]bool{"node_modules": true, ".venv": true, "venv": true, "__pycache__": true, ".pytest_cache": true, ".mypy_cache": true,
	".ruff_cache": true, "target": true, "dist": true, "build": true, ".next": true, ".nuxt": true, ".cache": true, ".gradle": true, ".tox": true, "coverage": true}

// pesa: bytes y archivos de una carpeta; deja de contar al pasarse.
func pesa(d string) (total int64, n int) {
	filepath.WalkDir(d, func(f string, x fs.DirEntry, err error) error {
		if err != nil {
			total = maxIgnorados + 1 // no se puede leer completa: tampoco se puede guardar
			return filepath.SkipAll
		}
		if x.Name() == ".git" {
			total = maxIgnorados + 1
			return filepath.SkipAll
		}
		if i, err := x.Info(); err == nil && i.Mode().IsRegular() {
			total += i.Size()
			n++
		}
		if total > maxIgnorado || n > maxNIgnorado {
			return filepath.SkipAll
		}
		return nil
	})
	return
}

// revisaCopias separa lo que no entra al punto (sin, rutas relativas) de lo ignorado que sí se guarda a la fuerza.
func (e *Espacio) revisaCopias() (sin, guarda []string) {
	filepath.WalkDir(e.Raiz, func(f string, d fs.DirEntry, err error) error {
		if err != nil {
			if d != nil && d.IsDir() && f != e.Raiz {
				sin = append(sin, e.rel(f))
				return filepath.SkipDir
			}
			return nil
		}
		if d.Name() == ".git" && f != e.Raiz {
			if p := filepath.Dir(f); p != e.Raiz { // un repositorio adentro: git no guarda su contenido
				sin = append(sin, e.rel(p))
				return filepath.SkipDir
			}
			sin = append(sin, e.rel(f))
			if d.IsDir() {
				return filepath.SkipDir
			}
			return nil
		}
		if d.IsDir() {
			if f != e.Raiz && regenerables[d.Name()] {
				return filepath.SkipDir
			}
			return nil
		}
		if i, err := d.Info(); err == nil && i.Mode().IsRegular() && i.Size() > maxPunto {
			sin = append(sin, e.rel(f))
		}
		return nil
	})
	if _, err := os.Stat(e.git); err != nil {
		os.MkdirAll(filepath.Dir(e.git), 0o700)
		if _, err := e.g("init", "-q"); err != nil {
			return
		}
	}
	s, err := e.g("ls-files", "-z", "-o", "-i", "--exclude-per-directory=.gitignore", "--directory")
	if err != nil {
		return
	}
	var total int64
	for _, p := range strings.Split(s, "\x00") {
		r := strings.TrimSuffix(p, "/")
		if r == "" || tocaRuta(sin, r) || deRegenerable(r) {
			continue
		}
		t, n := pesa(filepath.Join(e.Raiz, filepath.FromSlash(r)))
		if t > maxIgnorado || n > maxNIgnorado || total+t > maxIgnorados {
			sin = append(sin, r)
			continue
		}
		total += t
		guarda = append(guarda, r)
	}
	return
}

func deRegenerable(r string) bool {
	for _, x := range strings.Split(r, "/") {
		if regenerables[x] {
			return true
		}
	}
	return false
}

// tocaRuta: r es una de las rutas de ls, está dentro de una o contiene alguna.
func tocaRuta(ls []string, r string) bool {
	for _, x := range ls {
		if r == x || strings.HasPrefix(r, x+"/") || strings.HasPrefix(x, r+"/") {
			return true
		}
	}
	return false
}

// sinDeshacer: lo que toca la acción y no se podría deshacer ("" si todo se puede).
func (e *Espacio) sinDeshacer(h string, a map[string]any) string {
	if herramientas[h] != "cambiar" {
		return ""
	}
	var sin []string
	for i, k := range []string{"ruta", "de", "a"} {
		p := texto(a, k)
		if p == "" {
			continue
		}
		r, err := e.ruta(p)
		if err != nil {
			continue // usa() dará el error
		}
		if _, err := os.Lstat(r); err != nil && k != "a" {
			continue // todavía no existe: crearlo se deshace borrándolo
		}
		if i == 0 || sin == nil {
			sin, _ = e.revisaCopias()
		}
		if tocaRuta(sin, e.rel(r)) {
			return e.rel(r)
		}
	}
	return ""
}
