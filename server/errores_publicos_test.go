package main

import (
	"encoding/json"
	"strings"
	"testing"
)

func TestErroresParaUsuario(t *testing.T) {
	for in, want := range map[string]string{
		"TypeError: int() argument must be a string, a bytes-like object or a real number, not 'list'": errGenerico,
		"AttributeError: 'numpy.ndarray' object has no attribute 'encode'":                             errGenerico,
		"TypeError: usa() missing 1 required positional argument: 'textos'":                            errGenerico,
		"StopIteration: ": errGenerico,
		"CalledProcessError: Command '['ffmpeg', '-v', 'quiet', '-i', '/home/ana/velanovus/clientes/u0000000000000000/entrada/x.pdf']' returned non-zero exit status 1": errGenerico,
		"ValueError: could not convert string to float: 'abc'":                                     errGenerico,
		"ValueError: no encontré /home/ana/velanovus/datos/clima/smn/diario.json":                  errGenerico,
		"trabajador no disponible: dial tcp 127.0.0.1:8099: connect: connection refused":           errServicio,
		"Post \"http://127.0.0.1:8098/v1/chat/completions\": EOF":                                  errGenerico,
		"PermissionError: No puedo generar esa imagen: va contra los términos de uso de Velanovus": "No puedo generar esa imagen: va contra los términos de uso de Velanovus",
		"ValueError: no se puede convertir km a m/s":                                               "no se puede convertir km a m/s",
		"error: falta el lugar: ¿de qué ciudad quieres el clima?":                                  "falta el lugar: ¿de qué ciudad quieres el clima?",
		"archivo de mas de 410 MB":                                                                 "archivo de mas de 410 MB",
		"":                                                                                         errGenerico,
	} {
		if got := paraUsuario(in); got != want {
			t.Errorf("%q -> %q, quiero %q", in, got, want)
		}
	}
}

func TestResultadoPublicable(t *testing.T) { // el resultado que va al navegador: errores en cualquier nivel, lo demas igual
	raw := json.RawMessage(`{"plan":"#1=x()","error":"TypeError: boom","respuesta":[{"error":"KeyError: 'a'"},"error: IndexError: list index out of range","hola",{"archivo":"/v1/archivos/u/x.png"}]}`)
	b, _ := json.Marshal(publicable("resultado", raw))
	s := string(b)
	if strings.Contains(s, "TypeError") || strings.Contains(s, "KeyError") || strings.Contains(s, "IndexError") || !strings.Contains(s, "hola") || !strings.Contains(s, "/v1/archivos/u/x.png") || strings.Count(s, "Algo salió mal") != 3 {
		t.Fatal(s)
	}
	if m := publicable("error", map[string]string{"error": "trabajador no disponible: dial tcp 127.0.0.1:8099"}).(map[string]string); m["error"] != errServicio {
		t.Fatal(m)
	}
	if publicable("token", "hola") != "hola" {
		t.Fatal("los demas eventos no cambian")
	}
}
