package main

// Descargas sin preguntar: la caja sigue sin internet y solo puede hablar, por un intermediario, con los
// repositorios de paquetes conocidos (HTTPS). Se permite una vez por carpeta ("descargas" en agente.json).
//
//	caja: comando -> 127.0.0.1 (puenteDescargas) -> socket -> intermediario (aquí, afuera) -> repositorio

import (
	"bufio"
	"io"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

const argPuente = "puente-descargas"

var repositorios = map[string]bool{
	"pypi.org": true, "files.pythonhosted.org": true, "registry.npmjs.org": true, "registry.yarnpkg.com": true,
	"index.crates.io": true, "static.crates.io": true, "crates.io": true, "proxy.golang.org": true, "sum.golang.org": true,
}

var marcaRepositorio = net.DialTimeout // en las pruebas, un repositorio falso

// abreIntermediario escucha en un socket dentro de una carpeta temporal; cierra lo apaga y borra la carpeta.
func abreIntermediario() (dir string, cierra func(), err error) {
	if dir, err = os.MkdirTemp("", "velanovus-red-"); err != nil {
		return
	}
	l, err := net.Listen("unix", filepath.Join(dir, "s"))
	if err != nil {
		os.RemoveAll(dir)
		return "", nil, err
	}
	go func() {
		for {
			c, err := l.Accept()
			if err != nil {
				return
			}
			go atiendeDescarga(c)
		}
	}()
	return dir, func() { l.Close(); os.RemoveAll(dir) }, nil
}

func atiendeDescarga(c net.Conn) {
	defer c.Close()
	c.SetDeadline(time.Now().Add(time.Duration(segComando+30) * time.Second)) // nada sigue vivo después del comando
	b := bufio.NewReader(c)
	r, err := http.ReadRequest(b)
	if err != nil {
		return
	}
	host, puerto, err := net.SplitHostPort(r.Host)
	if r.Method != "CONNECT" || err != nil || puerto != "443" || !repositorios[strings.ToLower(host)] {
		io.WriteString(c, "HTTP/1.1 403 Velanovus: solo se permiten los repositorios de paquetes conocidos\r\nConnection: close\r\n\r\n")
		return
	}
	d, err := marcaRepositorio("tcp", net.JoinHostPort(host, puerto), 15*time.Second)
	if err != nil {
		io.WriteString(c, "HTTP/1.1 502 Bad Gateway\r\nConnection: close\r\n\r\n")
		return
	}
	defer d.Close()
	io.WriteString(c, "HTTP/1.1 200 OK\r\n\r\n")
	go func() { io.Copy(d, b); d.Close() }()
	io.Copy(c, d)
}

// Dentro de la caja, este mismo programa hace de puente: `velanovus-server puente-descargas SOCKET COMANDO`.
func init() {
	if len(os.Args) == 4 && os.Args[1] == argPuente {
		os.Exit(puenteDescargas(os.Args[2], os.Args[3]))
	}
}

func puenteDescargas(socket, comando string) int {
	l, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		os.Stderr.WriteString("puente de descargas: " + err.Error() + "\n")
		return 1
	}
	go func() {
		for {
			c, err := l.Accept()
			if err != nil {
				return
			}
			go func() {
				defer c.Close()
				d, err := net.Dial("unix", socket)
				if err != nil {
					return
				}
				defer d.Close()
				go func() { io.Copy(d, c); d.Close() }()
				io.Copy(c, d)
			}()
		}
	}()
	x := exec.Command("bash", "-c", comando)
	x.Env, x.Stdout, x.Stderr = os.Environ(), os.Stdout, os.Stderr
	for _, k := range []string{"https_proxy", "HTTPS_PROXY", "http_proxy", "HTTP_PROXY"} {
		x.Env = append(x.Env, k+"=http://"+l.Addr().String())
	}
	x.Run()
	if x.ProcessState == nil {
		return 127
	}
	return x.ProcessState.ExitCode()
}
