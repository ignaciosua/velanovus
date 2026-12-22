package main

import (
	"errors"
	"log"
	"os/exec"
	"syscall"
	_ "time/tzdata" // Windows no trae las zonas horarias por nombre
	"unsafe"
)

// Windows: los permisos son los de la carpeta de la persona (su perfil ya es privado) y no hay señales.
// Un «job» que se cierra con Velanovus detiene a los hijos (el modelo y los expertos), también si se cae.

func privados() {
	k := syscall.NewLazyDLL("kernel32.dll")
	job, _, err := k.NewProc("CreateJobObjectW").Call(0, 0)
	if job == 0 {
		log.Printf("job: %v", err)
		return
	}
	// JOBOBJECT_EXTENDED_LIMIT_INFORMATION (amd64: 144 bytes) con LimitFlags (byte 16) = KILL_ON_JOB_CLOSE | BREAKAWAY_OK
	var info [18]uint64
	info[2] = 0x2800
	yo, _ := syscall.GetCurrentProcess()
	if ok, _, err := k.NewProc("SetInformationJobObject").Call(job, 9, uintptr(unsafe.Pointer(&info[0])), unsafe.Sizeof(info)); ok == 0 {
		log.Printf("job: %v", err)
	} else if ok, _, err := k.NewProc("AssignProcessToJobObject").Call(job, uintptr(yo)); ok == 0 {
		log.Printf("job: %v", err)
	}
	// job no se cierra a propósito: lo cierra Windows cuando este proceso termina
}

const sinVentana = 0x08000000 // CREATE_NO_WINDOW

func atado(c *exec.Cmd) {
	c.SysProcAttr = &syscall.SysProcAttr{CreationFlags: sinVentana, HideWindow: true}
}
func suelto(c *exec.Cmd) { // fuera del job: la actualización sigue viva cuando este servidor se detiene
	c.SysProcAttr = &syscall.SysProcAttr{CreationFlags: sinVentana | 0x01000000, HideWindow: true} // CREATE_BREAKAWAY_FROM_JOB
}
func enGrupo(c *exec.Cmd) { atado(c) }
func pideFin(c *exec.Cmd) { c.Process.Kill() }

func rechazada(err error) bool { return errors.Is(err, syscall.Errno(10061)) } // WSAECONNREFUSED

const (
	sinBwrap    = "en Windows el agente todavía no ejecuta comandos: solo lee, crea y edita archivos"
	sinGitAviso = "para que el agente cambie archivos hace falta git (así todo se puede deshacer): winget install Git.Git"
)

func ordenActualiza() *exec.Cmd {
	return exec.Command("powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", guionActualiza(), "-Update", "-NoModifyPath")
}

const guionInstala = "get.ps1"
