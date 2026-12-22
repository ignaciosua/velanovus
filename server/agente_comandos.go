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
	maxSalida = 20000 // lo que se le da al modelo de lo que imprimió (el final)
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

// caja: los argumentos de bwrap. El sistema y las herramientas de desarrollo que existan, solo lectura; la
// carpeta, con escritura y en su misma ruta; HOME y /tmp vacíos y temporales.
func (e *Espacio) caja(red bool) []string {
	a := []string{"--unshare-all", "--die-with-parent", "--new-session", "--ro-bind", "/usr", "/usr", "--ro-bind", "/etc", "/etc",
		"--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--dir", "/tmp/home", "--setenv", "HOME", "/tmp/home", "--setenv", "TMPDIR", "/tmp"}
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
	for _, r := range e.protege {
		p := filepath.Join(e.Raiz, filepath.FromSlash(r))
		a = append(a, "--ro-bind-try", p, p)
	}
	return append(a, "--chdir", e.Raiz,
		"--setenv", "PATH", strings.Join(append(ruta, "/usr/local/sbin", "/usr/local/bin", "/usr/sbin", "/usr/bin", "/sbin", "/bin", home+"/.local/bin"), ":"))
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
	s := out.String()
	if len(s) > maxSalida {
		s = "… (recortado)\n" + s[len(s)-maxSalida:]
	}
	if base.Err() != nil {
		return "", errors.New("detenido")
	}
	if ctx.Err() != nil {
		return s, fmt.Errorf("tiempo agotado (%d s); lo que alcanzó a imprimir:\n%s", segComando, s)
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
