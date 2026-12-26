package main

// Comandos del agente: en una caja de bubblewrap que solo deja escribir en la carpeta, sin red (salvo que la
// persona lo apruebe en ese momento), sin la carpeta personal (nada de ~/.ssh ni contraseñas), con tiempo límite.

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"time"
)

const (
	maxSalida  = 20000 // lo que se le da al modelo de un archivo o de un experto
	maxComando = 6000  // salida acotada al entrar (cabeza + cola); si excede, la completa queda en /tmp/salida-N.log
)

var segComando = 120 // tiempo máximo de un comando

// Decide si la herramienta h con los argumentos a se hace, se pregunta o no, según el modo y las reglas
// de la carpeta. Lo que pide internet siempre se pregunta; "nunca" gana sobre todo.
func (e *Espacio) Decide(h string, a map[string]any) string {
	accion := herramientas[h]
	if accion == "memoria" { // guardar algo de ti en la memoria: siempre lo apruebas tú, en cualquier modo
		return Pregunta
	}
	if accion != "comando" {
		if h == "experto" && a["red"] == true && decide(e.Modo, accion) == Si {
			return Pregunta
		}
		d := decide(e.Modo, accion)
		if d == Si && e.sinDeshacer(h, a) != "" { // no se podría deshacer: se pregunta en cualquier modo
			return Pregunta
		}
		return d
	}
	c, red, sinCopia := texto(a, "comando"), a["red"] == true, a["sin_copia"] == true
	for _, n := range e.Nunca {
		if contiene(c, n) {
			return No
		}
	}
	switch d := decide(e.Modo, "comando"); {
	case d == No:
		return No
	case sinCopia, red && !(e.Descargas && d == Si):
		return Pregunta
	case d == Si:
		return Si
	}
	for _, s := range e.Siempre {
		if simple(c) && (c == s || strings.HasPrefix(c, s+" ")) {
			return Si
		}
	}
	return Pregunta
}

// simple: un solo comando, sin encadenar ni redirigir; solo a esos se aplica "permitir siempre"
// (si no, "npm test && rm -rf ." pasaría por "npm test").
func simple(c string) bool { return c != "" && !strings.ContainsAny(c, ";&|`$<>()\n\\") }

// contiene: la regla aparece como palabras completas en cualquier parte del comando.
func contiene(c, regla string) bool {
	return regla != "" && regexp.MustCompile(`(^|[^\w-])`+regexp.QuoteMeta(regla)+`($|[^\w-])`).MatchString(c)
}

// ponTemporal: un /tmp propio que dura todo el trabajo y se borra al final. Antes se vaciaba en cada comando: el agente
// compilaba ahí y en el siguiente paso el programa ya no estaba.
func (e *Espacio) ponTemporal() func() {
	d, err := os.MkdirTemp("", "velanovus-tmp-")
	if err != nil {
		return func() {}
	}
	e.temporal = d
	return func() { e.temporal = ""; os.RemoveAll(d) }
}

// caja: los argumentos de bwrap. El sistema y las herramientas de desarrollo que existan, solo lectura; la
// carpeta, con escritura y en su misma ruta; HOME y /tmp vacíos y temporales.
func (e *Espacio) caja(red bool) []string {
	tmp := []string{"--tmpfs", "/tmp"}
	if e.temporal != "" {
		tmp = []string{"--bind", e.temporal, "/tmp"}
	}
	a := append([]string{"--unshare-all", "--die-with-parent", "--new-session", "--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc",
		"--proc", "/proc", "--dev", "/dev"}, tmp...)
	a = append(a, "--dir", "/tmp/home", "--setenv", "HOME", "/tmp/home", "--setenv", "TMPDIR", "/tmp")
	for _, d := range []string{"bin", "lib", "lib64", "sbin"} {
		if l, err := os.Readlink("/" + d); err == nil {
			a = append(a, "--symlink", l, "/"+d)
		} else if _, err := os.Stat("/" + d); err == nil {
			a = append(a, "--ro-bind", "/"+d, "/"+d)
		}
	}
	home, _ := os.UserHomeDir()
	ruta := []string{}
	// ponytail: lista fija de lugares comunes de herramientas; si falta uno, agregarlo aquí (o una opción por carpeta)
	for _, d := range []string{"/opt", "/snap", "/home/linuxbrew/.linuxbrew", home + "/.cargo", home + "/.rustup", home + "/go", home + "/.nvm", home + "/.local/bin", home + "/.local/lib", home + "/.local/share/velanovus/python"} {
		if st, err := os.Stat(d); err == nil && st.IsDir() && d != e.Raiz {
			a = append(a, "--ro-bind", d, d)
			for _, b := range []string{d + "/bin", d + "/.linuxbrew/bin"} {
				if _, err := os.Stat(b); err == nil {
					ruta = append(ruta, b)
				}
			}
		}
	}
	if d := os.Getenv("NVM_BIN"); d != "" {
		ruta = append(ruta, d)
	}
	if red {
		a = append(a, "--share-net")
	}
	a = append(a, "--bind", e.Raiz, e.Raiz)
	if w, base := pythonOficina(); w != "" {
		a = append(a, "--ro-bind", w, dirOficina)
		if !strings.HasPrefix(base, "/usr/") {
			a = append(a, "--ro-bind-try", base, base)
		}
	}
	for _, r := range e.protege {
		p := filepath.Join(e.Raiz, filepath.FromSlash(r))
		a = append(a, "--ro-bind-try", p, p)
	}
	return append(a, "--chdir", e.Raiz,
		"--setenv", "PATH", strings.Join(append(ruta, "/usr/local/sbin", "/usr/local/bin", "/usr/sbin", "/usr/bin", "/sbin", "/bin", home+"/.local/bin"), ":"))
}

const dirOficina = "/tmp/oficina" // dentro de la caja, sin espacios en la ruta

// pythonOficina: el Python de los expertos, si están instalados, con las bibliotecas de Word, Excel y PowerPoint; y la
// carpeta del Python del que salió. Va aparte del python3 del sistema, que es el que esperan los proyectos.
func pythonOficina() (venv, base string) {
	w := filepath.Join(xdgDir("XDG_DATA_HOME", ".local/share"), "worker")
	if hay, _ := filepath.Glob(filepath.Join(w, "lib", "python3*", "site-packages", "openpyxl")); len(hay) == 0 {
		return "", ""
	}
	py, err := filepath.EvalSymlinks(filepath.Join(w, "bin", "python"))
	if err != nil {
		return "", ""
	}
	return w, filepath.Dir(filepath.Dir(py))
}

// puntas deja un tercio del principio y dos del final. Con solo el final, 312 fallas llenaban la conversación de basura
// y la primera, la que explica las demás, no se veía.
func puntas(s string, n int) string {
	if len(s) <= n {
		return s
	}
	return strings.ToValidUTF8(s[:n/3], "") + fmt.Sprintf("\n… (recortado: %d caracteres; imprime solo las primeras fallas)\n", len(s)-n) + strings.ToValidUTF8(s[len(s)-n*2/3:], "")
}

func (e *Espacio) ejecutar(c string, red bool) (string, error) {
	if strings.TrimSpace(c) == "" {
		return "", errors.New("comando vacío")
	}
	if _, err := exec.LookPath("bwrap"); err != nil {
		return "", errors.New(sinBwrap)
	}
	base := e.ctx // «Detener» también para el comando
	if base == nil {
		base = context.Background()
	}
	ctx, fin := context.WithTimeout(base, time.Duration(segComando)*time.Second)
	defer fin()
	args := append(e.caja(red && !e.soloRepos), "bash", "-c", "umask 022\n"+c)
	if red && e.soloRepos {
		yo, err := os.Executable()
		if err != nil {
			return "", err
		}
		dir, cierra, err := abreIntermediario()
		if err != nil {
			return "", err
		}
		defer cierra()
		args = append(e.caja(false), "--ro-bind", yo, "/tmp/velanovus-puente", "--bind", dir, "/tmp/velanovus-red",
			"/tmp/velanovus-puente", argPuente, "/tmp/velanovus-red/s", "umask 022\n"+c)
	}
	cmd := exec.CommandContext(ctx, "bwrap", args...)
	cmd.Env = []string{"LANG=C.UTF-8", "TERM=dumb"}
	enGrupo(cmd)
	var out bytes.Buffer
	cmd.Stdout, cmd.Stderr = &out, &out
	err := cmd.Run()
	raw := out.String()
	s := puntas(raw, maxComando)
	if len(raw) > maxComando && e.temporal != "" {
		e.salidasGuard++
		nom := fmt.Sprintf("salida-%d.log", e.salidasGuard)
		if os.WriteFile(filepath.Join(e.temporal, nom), []byte(raw), 0o600) == nil {
			s += fmt.Sprintf("\n(salida completa de %d bytes guardada en /tmp/%s; puedes filtrarla con sed/grep/tail)", len(raw), nom)
		}
	}
	if base.Err() != nil {
		return "", errors.New("detenido")
	}
	if ctx.Err() != nil {
		return s, fmt.Errorf("tiempo agotado (%d s)%s; lo que alcanzó a imprimir:\n%s", segComando, porqueTardo(c), s)
	}
	cod := 0
	if x := (*exec.ExitError)(nil); errors.As(err, &x) {
		cod = x.ExitCode()
	} else if err != nil {
		return "", err
	}
	if cod != 0 && strings.Contains(s, "bwrap:") && strings.Contains(s, "ermission") {
		return s, errors.New("bubblewrap no pudo crear la caja (en Ubuntu 24.04 lo bloquea AppArmor); ver docs/troubleshooting.md")
	}
	return fmt.Sprintf("código de salida %d\n%s", cod, s), nil
}

var (
	reWait  = regexp.MustCompile(`(?m)(^|[;&]\s*)wait\s*($|[;&#])`)
	reFondo = regexp.MustCompile(`(?m)[^&>]&\s*($|[^&>\s])`)
)

// porqueTardo: la causa más común se ve en el mismo comando, y sin decirla el agente lo intenta otra vez igual.
func porqueTardo(c string) string {
	if reWait.MatchString(c) && reFondo.MatchString(c) {
		return ". «wait» a solas espera también al servidor u otro programa que dejaste con «&»: usa «wait $PID» con los que sí terminan, o apágalo antes"
	}
	return ""
}

// comandos: si hay caja para correrlos.
func comandos() bool { _, err := exec.LookPath("bwrap"); return err == nil }

func permiteDescargas(path, carpeta string) error {
	muConfAgente.Lock()
	defer muConfAgente.Unlock()
	c, err := cargaAgente(path)
	if err != nil {
		return err
	}
	for i := range c.Carpetas {
		if c.Carpetas[i].Ruta == carpeta {
			c.Carpetas[i].Descargas = true
			b, _ := json.MarshalIndent(c, "", "  ")
			return writeFileAtomic(path, append(b, '\n'))
		}
	}
	return fmt.Errorf("%s no es una de las carpetas del agente", carpeta)
}

// guardaRegla agrega un comando a "siempre" o "nunca" de la carpeta en agente.json (sin repetir).
func guardaRegla(path, carpeta, lista, comando string) error {
	muConfAgente.Lock()
	defer muConfAgente.Unlock()
	c, err := cargaAgente(path)
	if err != nil {
		return err
	}
	if lista == "siempre" && !simple(comando) {
		return errors.New("solo se permite siempre un comando simple, sin ; && | ni redirecciones")
	}
	for i, k := range c.Carpetas {
		if k.Ruta != carpeta {
			continue
		}
		l := &c.Carpetas[i].Siempre
		if lista == "nunca" {
			l = &c.Carpetas[i].Nunca
		} else if lista != "siempre" {
			return fmt.Errorf("lista desconocida: %s", lista)
		}
		for _, x := range *l {
			if x == comando {
				return nil
			}
		}
		*l = append(*l, comando)
		b, _ := json.MarshalIndent(c, "", "  ")
		if err := os.MkdirAll(filepath.Dir(path), 0o700); err != nil {
			return err
		}
		return writeFileAtomic(path, append(b, '\n'))
	}
	return fmt.Errorf("%s no es una de las carpetas del agente", carpeta)
}
