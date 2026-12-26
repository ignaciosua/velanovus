//go:build !windows

package main

import (
	"errors"
	"io/fs"
	"os"
	"syscall"
)

func guardianPermisosInseguros(mode os.FileMode) bool {
	return mode.Perm()&0o077 != 0
}

func guardianEsArchivoPropio(info fs.FileInfo) bool {
	if st, ok := info.Sys().(*syscall.Stat_t); ok {
		return int(st.Uid) == os.Getuid()
	}
	return true
}

func guardianSenalProceso(pid int, detener bool) error {
	if pid <= 1 || pid == os.Getpid() {
		return errors.New("ese proceso no se puede tocar")
	}
	p, err := os.FindProcess(pid)
	if err != nil {
		return err
	}
	sig := syscall.SIGSTOP
	if detener {
		sig = syscall.SIGTERM
	}
	return p.Signal(sig)
}
