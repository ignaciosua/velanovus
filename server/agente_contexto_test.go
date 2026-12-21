package main

import (
	"context"
	"fmt"
	"strings"
	"testing"
)

func TestAgenteCompacta(t *testing.T) {
	antes := ContextoMax
	ContextoMax = 12288
	defer func() { ContextoMax = antes }()
	grande := strings.Repeat("línea de un archivo largo\n", 120) // ~3 KB
	sesion := func(pedidos, lecturas int) []*mensaje {
		ms := []*mensaje{{Role: "system", Content: "sistema"}}
		for p := 0; p < pedidos; p++ {
			ms = append(ms, &mensaje{Role: "user", Content: fmt.Sprintf("pedido %d", p)})
			for l := 0; l < lecturas; l++ {
				id := fmt.Sprintf("c%d_%d", p, l)
				ms = append(ms, &mensaje{Role: "assistant", ToolCalls: []any{map[string]any{"id": id, "type": "function",
					"function": map[string]any{"name": "leer", "arguments": `{"ruta":"a.go"}`}}}},
					&mensaje{Role: "tool", ToolCallID: id, Content: grande})
			}
			ms = append(ms, &mensaje{Role: "assistant", Content: fmt.Sprintf("listo %d", p)})
		}
		return ms
	}
	var pedido string
	resume := func(t string) (string, error) { pedido = t; return "- leyó a.go muchas veces", nil }

	// pocas lecturas: no se toca nada
	ms := sesion(1, 2)
	if r, ok := compactaAgente(context.Background(), ms, resume); ok || len(r) != len(ms) || r[2+1].Content != grande {
		t.Fatal("tocó una conversación que cabía")
	}
	// 10 pedidos de 4 lecturas: recorta y resume; cabe, guarda el último pedido y no deja un resultado sin su llamada
	ms = sesion(10, 4)
	r, ok := compactaAgente(context.Background(), ms, resume)
	if !ok || tokAprox(r) > presupuestoAgente() || !strings.HasPrefix(r[1].Content, marcaResumen) || !strings.Contains(r[1].Content, "leyó a.go") {
		t.Fatalf("no compactó bien: resumió=%v tokens=%d de %d", ok, tokAprox(r), presupuestoAgente())
	}
	if r[0].Content != "sistema" || r[3].Content != "pedido 9" || !strings.Contains(pedido, "pedido 8") {
		t.Fatalf("perdió el sistema o el pedido actual: %q %q", r[0].Content, r[3].Content)
	}
	llamadas := map[string]bool{}
	for _, m := range r {
		for _, c := range m.ToolCalls {
			llamadas[c.(map[string]any)["id"].(string)] = true
		}
		if m.Role == "tool" && !llamadas[m.ToolCallID] {
			t.Fatalf("un resultado quedó sin su llamada: %s", m.ToolCallID)
		}
	}
	// un solo pedido con 30 lecturas: se resumen sus primeros pasos, el texto del pedido queda
	ms = sesion(1, 30)
	r, _ = compactaAgente(context.Background(), ms, resume)
	if tokAprox(r) > presupuestoAgente() || r[len(r)-2].Content != grande || !strings.HasPrefix(r[1].Content, "pedido 0\n\n"+marcaResumen) || r[2].Role != "assistant" {
		t.Fatalf("un pedido largo no cupo o perdió su texto: %d de %d, %q", tokAprox(r), presupuestoAgente(), recorta(r[1].Content, 60))
	}
	// si el resumen falla, se quitan los viejos igual y lo dice
	r, ok = compactaAgente(context.Background(), sesion(10, 4), func(string) (string, error) { return "", fmt.Errorf("x") })
	if !ok || !strings.Contains(r[1].Content, "no se pudo resumir") {
		t.Fatal("sin resumen no avisó")
	}
}

func TestAgenteCompactaConservaResumen(t *testing.T) {
	ms := []*mensaje{{Role: "system", Content: "s"}, {Role: "user", Content: marcaResumen + strings.Repeat("a", 2000) + " me llamo Ernesto"}, {Role: "assistant", Content: "Entendido."}}
	for i := 0; i < 6; i++ {
		ms = append(ms, &mensaje{Role: "user", Content: "lee"}, &mensaje{Role: "assistant", ToolCalls: []any{map[string]any{"id": "c"}}},
			&mensaje{Role: "tool", ToolCallID: "c", Content: strings.Repeat("x", 9000)}, &mensaje{Role: "assistant", Content: "listo"})
	}
	ms = append(ms, &mensaje{Role: "user", Content: "cómo me llamo?"})
	var visto string
	_, ok := compactaAgente(context.Background(), ms, func(t string) (string, error) { visto = t; return "r", nil })
	if !ok || !strings.Contains(visto, "me llamo Ernesto") || strings.Contains(visto, strings.Repeat("x", 301)) {
		t.Fatalf("resumió=%v; el resumen anterior debe ir entero y las salidas cortas: %d bytes", ok, len(visto))
	}
}
