package main

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestLeerRangoPaginado(t *testing.T) {
	e, _ := espacioPrueba(t)
	// Archivo corto: se devuelve tal cual (sin cabecera que estorbe a editar).
	corto, err := e.leerRango("src/a.txt", 0, 0)
	if err != nil || corto != "hola\nmundo\n" {
		t.Fatalf("archivo corto alterado: %q %v", corto, err)
	}
	// Archivo largo (700 líneas): por defecto acota a 400 líneas con guía para seguir leyendo.
	var b strings.Builder
	for i := 1; i <= 700; i++ {
		fmt.Fprintf(&b, "linea-%03d valor=%d\n", i, i*2)
	}
	os.WriteFile(filepath.Join(e.Raiz, "largo.txt"), []byte(b.String()), 0o644)
	p1, err := e.leerRango("largo.txt", 0, 0)
	if err != nil || !strings.Contains(p1, "linea-001") || !strings.Contains(p1, "linea-400") || strings.Contains(p1, "linea-401") || !strings.Contains(p1, "desde=401") {
		t.Fatalf("paginación por defecto incorrecta: len=%d", len(p1))
	}
	// Rango explícito: devuelve exactamente ese tramo.
	p2, err := e.leerRango("largo.txt", 401, 450)
	if err != nil || !strings.HasPrefix(p2, "(líneas 401–450 de 701 de largo.txt)\n") || !strings.Contains(p2, "linea-401") || !strings.Contains(p2, "linea-450") || strings.Contains(p2, "linea-451") {
		t.Fatalf("rango explícito incorrecto: %q %v", corta(p2, 300), err)
	}
	// Fuera de rango: aviso claro sin error fatal.
	p3, err := e.leerRango("largo.txt", 900, 950)
	if err != nil || !strings.Contains(p3, "fuera de rango") {
		t.Fatalf("fuera de rango: %q %v", p3, err)
	}
	// Escape de carpeta sigue bloqueado.
	if _, err := e.leerRango("../secreto.txt", 1, 10); err == nil {
		t.Fatal("leerRango permitió salir de la carpeta")
	}
	// entero() acepta números JSON y cadenas.
	if entero(map[string]any{"desde": float64(42)}, "desde") != 42 || entero(map[string]any{"desde": "17"}, "desde") != 17 {
		t.Fatal("entero() no parseó float64 o string")
	}
}

func TestEjecutarGuardaSalidaLargaEnTmp(t *testing.T) {
	if !comandos() {
		t.Skip("sin bubblewrap")
	}
	e := espacioDePrueba(t)
	defer e.ponTemporal()()
	res, err := e.ejecutar("python3 -c 'for i in range(600): print(f\"fila-{i:04d}-xxxxxxxxxxxxxxxxxxxx\")'", false)
	if err != nil {
		t.Fatal(err)
	}
	if !strings.Contains(res, "/tmp/salida-1.log") || !strings.Contains(res, "fila-0000") || !strings.Contains(res, "fila-0599") {
		t.Fatalf("salida larga sin puntero a /tmp/salida-1.log: %s", corta(res, 600))
	}
	b, err := os.ReadFile(filepath.Join(e.temporal, "salida-1.log"))
	if err != nil || !strings.Contains(string(b), "fila-0300") {
		t.Fatalf("no guardó salida completa en /tmp/salida-1.log: %v", err)
	}
}

func TestExplorarSubagenteAislado(t *testing.T) {
	carpeta := preparaAgente(t, ModoPlanear)
	datosPrueba(t)
	os.MkdirAll(filepath.Join(carpeta, "docs"), 0o755)
	os.WriteFile(filepath.Join(carpeta, "docs", "nota.txt"), []byte("Precio del pan: 14 pesos la pieza.\n"), 0o644)

	// Flujo:
	// 0) Agente principal llama explorar
	// 1) Subagente intenta escribir (debe ser rechazado) y lee docs/nota.txt
	// 2) Subagente devuelve resumen conciso
	// 3) Agente principal contesta al usuario viendo solo el resumen, no la conversación interna
	vistos, fin := modeloFalso(t,
		llama("explorar", map[string]any{"pregunta": "cuál es el precio del pan", "ruta": "docs"}),
		`{"choices":[{"message":{"content":"","tool_calls":[{"id":"s1","type":"function","function":{"name":"escribir","arguments":"{\"ruta\":\"x.txt\",\"contenido\":\"no\"}"}},{"id":"s2","type":"function","function":{"name":"leer","arguments":"{\"ruta\":\"docs/nota.txt\"}"}}]}}]}`,
		dice("Hallazgo: el pan cuesta 14 pesos la pieza (docs/nota.txt:1)."),
		dice("El pan cuesta 14 pesos según docs/nota.txt."),
	)
	defer fin()
	evs := eventos(t, agenteHTTP, turnoPrueba(carpeta, "e1e2e3e4e5e6"), nil)
	v := *vistos
	if len(v) != 4 {
		t.Fatalf("esperaba 4 llamadas (padre + 2 subagente + cierre padre), hubo %d", len(v))
	}
	if _, err := os.Stat(filepath.Join(carpeta, "x.txt")); err == nil {
		t.Fatal("subagente explorador no debe poder escribir")
	}
	if !strings.Contains(v[2], "herramienta no permitida") || !strings.Contains(v[2], "14 pesos") {
		t.Fatalf("el subagente no recibió rechazo de escribir o lectura: %s", v[2])
	}
	if strings.Contains(v[3], "herramienta no permitida") || !strings.Contains(v[3], "Archivos consultados: docs/nota.txt") {
		t.Fatalf("el padre no recibió resumen aislado limpio: %s", v[3])
	}
	if !hay(evs, "texto", "texto", "El pan cuesta 14 pesos según docs/nota.txt.") {
		t.Fatalf("eventos: %v", evs)
	}

	// Revisor registra archivos citados por explorar.
	var rev revisor
	rev.vio(llamada2("explorar", `{"pregunta":"x"}`), "Hallazgo ok.\n\nArchivos consultados: docs/nota.txt")
	if !tiene(rev.leidos, "docs/nota.txt") {
		t.Fatalf("revisor no registró archivos consultados por explorar: %v", rev.leidos)
	}
}

func TestResumenEstructuradoYPresupuesto64k(t *testing.T) {
	antes, p := ContextoMax, paralelo
	defer func() { ContextoMax, paralelo = antes, p }()
	ContextoMax, paralelo = 65536, 2
	if got := presupuestoAgente(); got != 65536 {
		t.Fatalf("presupuestoAgente con 65536×2: %d, se espera 65536", got)
	}
	vistos, fin := modeloFalso(t, dice("- Objetivo: prueba"))
	defer fin()
	if _, err := resumenAgente(context.Background())("user: hola"); err != nil {
		t.Fatal(err)
	}
	if !strings.Contains((*vistos)[0], "caminos ya descartados") || !strings.Contains((*vistos)[0], `"enable_thinking":false`) {
		t.Fatalf("resumenAgente sin formato estructurado o con thinking: %s", (*vistos)[0])
	}
}
