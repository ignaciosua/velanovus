package main

import (
	"io"
	"net"
	"os/exec"
	"strings"
	"testing"
	"time"
)

func TestAgenteDescargasSoloDeRepositorios(t *testing.T) {
	e := &Espacio{Modo: ModoAuto}
	red := map[string]any{"comando": "pip install x", "red": true}
	if e.Decide("ejecutar", red) != Pregunta {
		t.Error("sin permiso de descargas, internet pregunta")
	}
	e.Descargas = true
	if e.Decide("ejecutar", red) != Si {
		t.Error("con permiso de descargas, en auto no pregunta")
	}
	if e.Modo = ModoPreguntar; e.Decide("ejecutar", red) != Pregunta {
		t.Error("en modo preguntar se sigue preguntando")
	}

	if exec.Command("bwrap", "--unshare-all", "--ro-bind", "/", "/", "true").Run() != nil {
		t.Skip("bubblewrap no puede crear cajas aquí")
	}
	l, _ := net.Listen("tcp", "127.0.0.1:0") // el repositorio falso: contesta "paquete"
	defer l.Close()
	go func() {
		for {
			c, err := l.Accept()
			if err != nil {
				return
			}
			io.WriteString(c, "paquete\n")
			c.Close()
		}
	}()
	antes := marcaRepositorio
	defer func() { marcaRepositorio = antes }()
	pedido := ""
	marcaRepositorio = func(_, d string, _ time.Duration) (net.Conn, error) {
		pedido = d
		return net.Dial("tcp", l.Addr().String())
	}
	e, _ = espacioPrueba(t)
	e.soloRepos = true
	pide := func(host string) string {
		r, err := e.ejecutar(`p=${https_proxy##*:}; exec 3<>/dev/tcp/127.0.0.1/$p; printf 'CONNECT `+host+` HTTP/1.1\r\nHost: `+host+`\r\n\r\n' >&3; timeout 5 cat <&3`, true)
		if err != nil {
			t.Fatal(err)
		}
		return r
	}
	if r := pide("pypi.org:443"); !strings.Contains(r, "200 OK") || !strings.Contains(r, "paquete") || pedido != "pypi.org:443" {
		t.Errorf("no llegó al repositorio: %q (%s)", r, pedido)
	}
	for _, h := range []string{"example.com:443", "pypi.org:80", "pypi.org.example.com:443", "127.0.0.1:443"} {
		if pedido = ""; !strings.Contains(pide(h), "403") || pedido != "" {
			t.Errorf("dejó salir a %s", h)
		}
	}
	if r, _ := e.ejecutar("exec 3<>/dev/tcp/1.1.1.1/53 && echo salió", true); strings.Contains(r, "salió") {
		t.Error("salió a internet sin pasar por el intermediario")
	}
}
