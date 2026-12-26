//go:build windows

package main

import (
	"errors"
	"io/fs"
	"os"
)

func guardianPermisosInseguros(_ os.FileMode) bool {
	return false
}

func guardianEsArchivoPropio(_ fs.FileInfo) bool {
	return true
}

func guardianSenalProceso(pid int, detener bool) error {
	if pid <= 1 || pid == os.Getpid() {
		return errors.New("ese proceso no se puede tocar")
	}
	if !detener {
		return errors.New("pausar procesos (SIGSTOP) solo está disponible en Linux; usa detener o el Administrador de tareas")
	}
	p, err := os.FindProcess(pid)
	if err != nil {
		return err
	}
	return p.Kill()
}
