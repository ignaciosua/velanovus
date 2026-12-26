package main

import (
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func espacioDePrueba(t *testing.T) *Espacio {
	if !comandos() {
		t.Skip("sin bubblewrap")
	}
	e, err := abreEspacio(Carpeta{Ruta: t.TempDir(), Modo: ModoAuto}, t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	return e
}

func ptr[T any](x T) *T { return &x }

// El corredor: compara todo lo que se pide, no toca la carpeta, dice la primera falla y lo que se rompió.
func TestPlanoCorre(t *testing.T) {
	e := espacioDePrueba(t)
	defer e.ponTemporal()()
	guion := func(s string) { os.WriteFile(filepath.Join(e.Raiz, "p.sh"), []byte(s), 0o755) }
	p := &plano{Compila: "chmod +x p.sh", Casos: []caso{
		{N: 1, Comando: "./p.sh hola", esperado: esperado{Sale: ptr("hola\n"), Codigo: ptr(0)}},
		{N: 2, Comando: "./p.sh", Entrada: "ñ 'x' $(date)\n\n", esperado: esperado{Sale: ptr("ñ 'x' $(date)\n\n")}},
		{N: 3, Comando: "./p.sh mal", esperado: esperado{Sale: ptr(""), Error: ptr("no se puede"), Codigo: ptr(3)}},
		{N: 4, Comando: "./p.sh copia", Archivos: map[string]string{"sub dir/a.txt": "uno"}, esperado: esperado{Deja: map[string]string{"sub dir/b.txt": "uno"}}},
	}}
	if s := p.corre(e); !strings.Contains(s, "no se pudo preparar") || len(p.mal) != 4 {
		t.Error("sin programa", s)
	}
	bueno := "#!/bin/bash\ncase \"$1\" in '') cat;; mal) echo 'no se puede: x' >&2; exit 3;; copia) cp 'sub dir/a.txt' 'sub dir/b.txt';; *) echo \"$1\";; esac\n"
	guion(bueno)
	if s := p.corre(e); s != "Casos: pasan los 4." {
		t.Error(s)
	}
	guion(strings.Replace(strings.Replace(bueno, "exit 3", "exit 1", 1), "cp ", "echo ", 1))
	if s := p.corre(e); !strings.Contains(s, "pasan 2 de 4; fallan 3, 4. Antes pasaban y ahora no: 3, 4.") || !strings.Contains(s, "código que dio: 1") || !strings.Contains(s, "no se puede: x") || strings.Contains(s, "no dejó") {
		t.Error(s)
	}
	guion("#!/bin/bash\nsleep 30\n")
	uno := &plano{Casos: p.Casos[:1]}
	if s := uno.corre(e); !strings.Contains(s, "no terminó en") {
		t.Error(s)
	}
	guion("#!/bin/bash\ntouch \"" + e.Raiz + "/ajeno\" 2>/dev/null; touch nuevo; echo hola\n")
	uno.corre(e)
	if fs, _ := os.ReadDir(e.Raiz); len(fs) != 1 {
		t.Error("los casos tocaron la carpeta", fs)
	}
	if s := (*plano)(nil); s.corre(e) != "" || s.pendiente(e) != "" || s.va() != "" {
		t.Error("sin plano no dice nada")
	}
}

func TestPlanoCasosValidos(t *testing.T) {
	e := espacioDePrueba(t)
	// Un repositorio real con .git y node_modules NO debe desactivar los casos del Plano.
	os.MkdirAll(filepath.Join(e.Raiz, ".git", "objects"), 0o755)
	os.WriteFile(filepath.Join(e.Raiz, ".git", "HEAD"), []byte("ref: refs/heads/main\n"), 0o644)
	os.MkdirAll(filepath.Join(e.Raiz, "node_modules", "pkg"), 0o755)
	os.WriteFile(filepath.Join(e.Raiz, "node_modules", "pkg", "a.js"), make([]byte, 4096), 0o644)
	e.Nunca = []string{"git push"}
	cs := []caso{{Comando: "ls"}, {Comando: "git push", esperado: esperado{Codigo: ptr(0)}}, {Comando: "ls", Archivos: map[string]string{"../x": ""}, esperado: esperado{Codigo: ptr(0)}}, {Comando: "ls", Archivos: map[string]string{"/etc/x": ""}, esperado: esperado{Codigo: ptr(0)}}, {Comando: "ls", esperado: esperado{Codigo: ptr(0)}}}
	if r := e.casosValidos(cs); len(r) != 1 || r[0].N != 1 {
		t.Error("casosValidos en repo con .git:", r)
	}
	if p := pesaPlano(e.Raiz, 1024); p != 0 {
		t.Errorf("pesaPlano debe ignorar .git y node_modules, dio %d", p)
	}
	os.WriteFile(filepath.Join(e.Raiz, "grande.bin"), make([]byte, 2048), 0o644)
	if p := pesaPlano(e.Raiz, 1024); p <= 1024 {
		t.Errorf("pesaPlano debe detectar exceso de límite: %d", p)
	}
	// Si falla la compilación, el guion debe cortar en vez de correr todos los casos.
	g := (&plano{Compila: "false", Casos: []caso{{N: 1, Comando: "echo no-debe-correr", esperado: esperado{Codigo: ptr(0)}}}}).guion()
	if !strings.Contains(g, `|| exit 0`) {
		t.Error("guion sin corte temprano al fallar compila:", g)
	}
	falta := e.loQueFalta(plano{Programas: []string{"bash", "programa-que-no-existe", "x; rm -rf ."}, Necesita: []string{"dato_persona", "inventada", "internet"}})
	if len(falta) != 2 || falta[0] != "el programa programa-que-no-existe" {
		t.Error(falta)
	}
	// Con trabajador vivo pero sin el experto de audio instalado, audio_a_texto debe marcarse como faltante y leer_foto disponible.
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path == "/expertos" {
			fmt.Fprint(w, `{"ocr":{"tipo":"externo"}}`)
			return
		}
		http.NotFound(w, r)
	}))
	defer srv.Close()
	antesTrab := *trabajador
	*trabajador = srv.URL
	defer func() { *trabajador = antesTrab }()
	faltaExp := e.loQueFalta(plano{Necesita: []string{"audio_a_texto", "leer_foto"}})
	if len(faltaExp) != 1 || !strings.Contains(faltaExp[0], "audio") {
		t.Errorf("loQueFalta con /expertos parcial: %v", faltaExp)
	}
}

// Toda la vuelta: el caso en que no coinciden las dos lecturas no entra, cada cambio se comprueba, la objeción se decide
// aparte y no se termina con un caso que falla.
func TestPlanoVuelta(t *testing.T) {
	if !comandos() {
		t.Skip("sin bubblewrap")
	}
	antes := ContextoMax
	ContextoMax = 32768
	defer func() { ContextoMax = antes }()
	trab := *trabajador
	*trabajador = sinExpertos
	defer func() { *trabajador = trab }()
	carpeta := preparaAgente(t, ModoAuto)
	datosPrueba(t)
	os.WriteFile(rutaAgente, []byte(`{"plano":"si","carpetas":[{"ruta":"`+carpeta+`","modo":"auto"}]}`), 0o600)
	c := func(n int, sale string) string {
		return fmt.Sprintf(`{"n":%d,"reglas":[1],"comando":"bash s.sh %d","sale":"%s"}`, n, n, sale)
	}
	vistos, fin := modeloFalso(t,
		dice(`{"entrega":"s.sh","reglas":["suma uno"],"supuestos":["con texto"],"programas":["bash"],"necesita":["audio_a_texto"],"casos":[`+c(1, "2")+","+c(2, "3")+","+c(3, "99")+","+c(4, "50")+`]}`),
		dice(`{"casos":[`+c(1, "2")+","+c(2, "3")+","+c(3, "4")+","+c(4, "50")+`]}`),
		escribe("s.sh", "echo $1"),
		escribe("s.sh", "echo $(($1+1))"),
		dice("Listo."),
		llama("objeta", map[string]any{"caso": "3", "porque": "4 más uno es 5"}),
		dice(`{"calculo":"4+1=5","vale":false}`),
		dice("Listo."),
		dice(`{"completo":true}`))
	defer fin()
	evs := eventos(t, agenteHTTP, turnoPrueba(carpeta, "bbbbbbbbbbbb"), nil)
	v := *vistos
	if len(v) != 9 {
		t.Fatalf("%d llamadas", len(v))
	}
	if strings.Contains(v[1], "99") {
		t.Error("el control vio lo esperado")
	}
	for i, debe := range map[int]string{2: "entender lo que se dice en un audio", 3: "fallan 1, 2, 3", 4: "pasan 2 de 3; fallan 3", 5: "Todavía no terminas", 7: "Quité el caso 3"} {
		if !strings.Contains(v[i], debe) {
			t.Errorf("a la llamada %d le falta %q: %s", i, debe, cola(v[i], 900))
		}
	}
	if !hay(evs, "fin", "", nil) || !strings.Contains(fmt.Sprint(evs), "quitados:1") {
		t.Error("eventos")
	}
}
