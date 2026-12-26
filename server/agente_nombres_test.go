package main

import (
	"os"
	"strings"
	"testing"
)

func TestNombresQueFaltan(t *testing.T) {
	e, _ := espacioPrueba(t)
	os.WriteFile(e.Raiz+"/cache.go", []byte("package cache\nfunc New(max int) {}\nfunc (c *Cache) Pon(k string) {}\n// id=total\n"), 0o644)
	if _, err := e.Punto("x"); err != nil {
		t.Skip(err)
	}
	for pedido, faltan := range map[string]string{
		"Escribe la función Nueva(max int) y (c *Cache) Pon(clave string). Revisa el archivo(s).": "Nueva",
		"Crea una página con el elemento con id \"total\" y un botón con clase \"quitar\".":       "quitar",
		"Resume las notas(viejas) del archivo.":                                                   "",
		"Haz un programa que sume.":                                                               "",
	} {
		if r := strings.Join(e.nombresQueFaltan(pedido), ","); r != faltan {
			t.Errorf("%s: %q, debe %q", pedido, r, faltan)
		}
	}
}

// El aviso sale una vez, antes de terminar, y con el nombre corregido el trabajo se aprueba.
func TestEncargoAvisaDeUnNombre(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	datosPrueba(t)
	vistos, fin := modeloFalso(t, escribe("m.py", "def suma(a): pass\n"), dice("Listo."), escribe("m.py", "def total(a): pass\n"), dice("Listo."), dice(`{"completo": true}`))
	defer fin()
	evs := eventos(t, agenteHTTP, strings.Replace(turnoPrueba(carpeta, "aaaaaaaaaaaa"), "crea hola", "crea la función total(lista) en m.py", 1), nil)
	if v := *vistos; len(v) < 3 || strings.Count(v[len(v)-1], "no aparecen en ningún archivo") > 1 || !strings.Contains(v[2], "carpeta: total.") {
		t.Fatalf("no avisó: %d", len(v))
	}
	if !hay(evs, "revision", "ok", true) {
		t.Error("no terminó aprobado")
	}
}
