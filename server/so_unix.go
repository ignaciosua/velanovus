//go:build !windows

package main

import (
	"errors"
	"os/exec"
	"syscall"
)

// Lo que cambia entre sistemas; la otra mitad está en so_windows.go.

func privados() { syscall.Umask(0o077) } // lo que se crea, solo para esta persona

// atado: el sistema detiene al hijo si Velanovus muere, incluso con SIGKILL. Va atado al hilo que lo crea (ver lanza).
func atado(c *exec.Cmd) { c.SysProcAttr = &syscall.SysProcAttr{Pdeathsig: syscall.SIGTERM} }

// suelto: el hijo sigue vivo cuando Velanovus se detiene (la actualización)
func suelto(c *exec.Cmd) { c.SysProcAttr = &syscall.SysProcAttr{Setsid: true} }

// enGrupo: al cancelar se detiene el comando con todos sus hijos
func enGrupo(c *exec.Cmd) {
	c.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	c.Cancel = func() error { return syscall.Kill(-c.Process.Pid, syscall.SIGKILL) }
}

func pideFin(c *exec.Cmd) { c.Process.Signal(syscall.SIGTERM) }

func rechazada(err error) bool { return errors.Is(err, syscall.ECONNREFUSED) } // nadie escucha en ese puerto

const (
	sinBwrap    = "para que el agente ejecute comandos hace falta bubblewrap: sudo apt install bubblewrap"
	sinGitAviso = "para que el agente cambie archivos hace falta git (así todo se puede deshacer): sudo apt install git"
)

func ordenActualiza() *exec.Cmd {
	return exec.Command("bash", guionActualiza(), "--update", "--no-modify-path")
}

const guionInstala = "get.sh"
