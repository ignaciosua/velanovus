package main

import (
	"context"
	"encoding/json"
	"net/http/httptest"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func turnoPrueba(carpeta, sesion string) string {
	return `{"carpeta":"` + carpeta + `","sesion":"` + sesion + `","mensajes":[{"role":"user","content":"crea hola"}]}`
}

func datosPrueba(t *testing.T) { t.Setenv("VELANOVUS_DATA", t.TempDir()) }

func espera(t *testing.T, que string, f func() bool) {
	t.Helper()
	for i := 0; i < 400; i++ {
		if f() {
			return
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatalf("no pasó: %s", que)
}

func hay(evs []map[string]any, ev, clave string, valor any) bool {
	for _, e := range evs {
		if e["_evento"] == ev && (clave == "" || e[clave] == valor) {
			return true
		}
	}
	return false
}

func escribe(ruta, c string) string {
	return llama("escribir", map[string]any{"ruta": ruta, "contenido": c})
}

// La página se cierra a media tarea: el encargo termina igual, y al volver están todos los eventos.
func TestEncargoSigueSinLaPagina(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	datosPrueba(t)
	avisos := make(chan string, 4)
	antes := avisaSistema
	avisaSistema = func(a, b string) { avisos <- a }
	defer func() { avisaSistema = antes }()
	_, fin := modeloFalso(t, escribe("uno.txt", "1"), escribe("dos.txt", "2"), dice("Listo los dos."), dice(`{"completo": true}`))
	defer fin()
	ctx, corta := context.WithCancel(context.Background())
	corta() // la página ya se fue
	r := peticionAgente("POST", "/v1/agente", turnoPrueba(carpeta, "aaaaaaaaaaaa"))
	rutaDelAgente(agenteHTTP)(httptest.NewRecorder(), r.WithContext(context.WithValue(ctx, claveCtx{}, "ana")))
	espera(t, "que termine solo", func() bool { return !trabajando("ana", "aaaaaaaaaaaa") })
	if _, err := os.Stat(filepath.Join(carpeta, "dos.txt")); err != nil {
		t.Fatal("no terminó el trabajo")
	}
	if a := <-avisos; a != "Velanovus terminó" {
		t.Errorf("aviso: %q", a)
	}
	w := httptest.NewRecorder()
	rutaDelAgente(encargoHTTP)(w, peticionAgente("GET", "/v1/agente/encargo?sesion=aaaaaaaaaaaa", ""))
	if s := w.Body.String(); !strings.Contains(s, "uno.txt") || !strings.Contains(s, "Listo los dos.") || !strings.Contains(s, "event: fin") || !strings.Contains(s, "event: revision") {
		t.Fatalf("al volver faltan eventos: %s", s)
	}
	w = httptest.NewRecorder()
	x := peticionAgente("GET", "/v1/agente/encargo?sesion=aaaaaaaaaaaa", "")
	rutaDelAgente(encargoHTTP)(w, x.WithContext(context.WithValue(x.Context(), claveCtx{}, "otra persona")))
	if w.Code != 404 {
		t.Error("otra persona vio el encargo")
	}
}

// Recargar justo cuando termina: si la conversación dice que ya no trabaja, trae la respuesta.
func TestRecargarAlTerminar(t *testing.T) {
	carpeta := preparaAgente(t, ModoAuto)
	datosPrueba(t)
	raiz := carpetaReal(carpeta)
	const id = "cccccccccccc"
	pide := []*mensaje{{Role: "user", Content: strings.Repeat("crea hola ", 300000)}} // larga: el final cae mientras se lee
	lista := []*mensaje{{Role: "user", Content: "crea hola"}, {Role: "assistant", Content: "Listo."}}
	for i := 0; i < 20; i++ {
		x := &encargo{cambio: make(chan struct{}), mirando: 1}
		encargos.Store("ana:"+id, x)
		guardaSesion(raiz, id, pide, nil)
		hecho := make(chan struct{})
		go func() { guardaSesion(raiz, id, lista, nil); x.termina(); close(hecho) }()
		for fin := false; !fin; {
			w := httptest.NewRecorder()
			rutaDelAgente(sesionesAgenteHTTP)(w, peticionAgente("GET", "/v1/agente/sesiones?carpeta="+url.QueryEscape(carpeta)+"&id="+id, ""))
			var g sesionAgente
			if err := json.Unmarshal(w.Body.Bytes(), &g); err != nil || w.Code != 200 {
				t.Fatal(w.Code, err)
			}
			if fin = !g.Trabajando; fin && len(g.Mensajes) != 2 {
				t.Fatalf("vuelta %d: dice que terminó, sin la respuesta", i)
			}
		}
		<-hecho
	}
	encargos.Delete("ana:" + id)
}

func TestEncargoSeDetiene(t *testing.T) {
	carpeta := preparaAgente(t, ModoPreguntar)
	datosPrueba(t)
	_, fin := modeloFalso(t, escribe("uno.txt", "1"), dice("no debe llegar"))
	defer fin()
	evs := eventos(t, rutaDelAgente(agenteHTTP), turnoPrueba(carpeta, "bbbbbbbbbbbb"), func(p map[string]any) {
		if p["estado"] == "pregunta" {
			rutaDelAgente(detenerAgenteHTTP)(httptest.NewRecorder(), peticionAgente("POST", "/v1/agente/detener", `{"sesion":"bbbbbbbbbbbb"}`))
		}
	})
	if hay(evs, "texto", "", nil) || !hay(evs, "fin", "", nil) {
		t.Fatalf("no se detuvo: %v", evs)
	}
	if s, err := cargaSesion(carpetaReal(carpeta), "bbbbbbbbbbbb"); err != nil || s.Vivo != nil {
		t.Errorf("quedó como en marcha: %v %v", s, err)
	}
}

func carpetaReal(c string) string { r, _ := filepath.EvalSymlinks(c); return r }

// En auto, lo que necesita permiso no detiene el trabajo: se pregunta todo al final.
func TestEncargoJuntaPreguntas(t *testing.T) {
	carpeta := preparaAgente(t, ModoAuto)
	datosPrueba(t)
	grande := filepath.Join(carpeta, "g.bin")
	os.WriteFile(grande, nil, 0o644)
	os.Truncate(grande, maxPunto+1)
	vistos, fin := modeloFalso(t, llama("borrar", map[string]any{"ruta": "g.bin"}), escribe("uno.txt", "1"), dice("Falta permiso."), dice("Borrado."), dice("Comprobado."), dice(`{"completo": true}`))
	defer fin()
	orden := []string{}
	evs := eventos(t, rutaDelAgente(agenteHTTP), turnoPrueba(carpeta, "cccccccccccc"), func(p map[string]any) {
		orden = append(orden, p["herramienta"].(string)+" "+p["estado"].(string))
		if p["estado"] == "pregunta" {
			if _, err := os.Stat(grande); err != nil || p["aviso"] == nil {
				t.Errorf("borró sin preguntar o sin avisar que no se deshace: %v", p)
			}
			b, _ := json.Marshal(map[string]any{"id": p["id"], "aprobado": true})
			rutaDelAgente(respondeAgenteHTTP)(httptest.NewRecorder(), peticionAgente("POST", "/v1/agente/responde", string(b)))
		}
	})
	if got := strings.Join(orden, ","); got != "borrar pendiente,escribir hecho,borrar pregunta,borrar hecho" {
		t.Fatalf("orden: %s\n%v", got, evs)
	}
	if _, err := os.Stat(grande); err == nil {
		t.Error("lo aprobado no se hizo")
	}
	if !strings.Contains((*vistos)[3], "Le pregunté al usuario") {
		t.Error("el modelo no supo qué pasó con lo pendiente")
	}
}

func TestEncargoRevisorDevuelveElTrabajo(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	datosPrueba(t)
	vistos, fin := modeloFalso(t, escribe("uno.txt", "1"), dice("Listo."), dice("```json\n{\"completo\": false, \"falta\": \"dos.txt no existe\"}\n```"), dice(`{"cierta": true}`), escribe("dos.txt", "2"), dice("Ahora sí."), dice(`{"cierta": false}`))
	defer fin()
	evs := eventos(t, rutaDelAgente(agenteHTTP), turnoPrueba(carpeta, "dddddddddddd"), nil)
	if !strings.Contains((*vistos)[2], "+1") || !strings.Contains((*vistos)[2], "crea hola") || strings.Contains((*vistos)[2], `"tools"`) {
		t.Errorf("el revisor no vio el pedido y el diff: %s", (*vistos)[2])
	}
	if !strings.Contains((*vistos)[4], "dos.txt no existe") || hay(evs, "texto", "texto", "Listo.") || !hay(evs, "texto", "texto", "Ahora sí.") || !hay(evs, "revision", "ok", true) {
		t.Fatalf("eventos: %v", evs)
	}
	punto, _ := evs[len(evs)-1]["punto"].(string) // deshacer todo el encargo, no solo el último paso
	rutaDelAgente(deshacerAgenteHTTP)(httptest.NewRecorder(), peticionAgente("POST", "/v1/agente/deshacer", `{"carpeta":"`+carpeta+`","punto":"`+punto+`"}`))
	for _, f := range []string{"uno.txt", "dos.txt"} {
		if _, err := os.Stat(filepath.Join(carpeta, f)); err == nil {
			t.Errorf("deshacer todo dejó %s", f)
		}
	}
}

// Cambia una función que usan otros archivos: el agente se entera antes de terminar, y el Revisor también.
func TestEncargoAvisaQuienLoUsa(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	datosPrueba(t)
	for f, c := range map[string]string{"datos.py": "X = {}\n\n\ndef busca(id):\n    return X.get(id, {})\n", "saludo.py": "import datos\nprint(datos.busca(1).get('n'))\n",
		"acciones.py": "ACCIONES = {'ver': 'busca'}\n", "otro.py": "rebusca = 1\n", "LEEME.md": "busca\n"} {
		os.WriteFile(filepath.Join(carpeta, f), []byte(c), 0o644)
	}
	edita := llama("editar", map[string]any{"ruta": "datos.py", "busca": "X.get(id, {})", "reemplaza": "X.get(id)"})
	vistos, fin := modeloFalso(t, llama("leer", map[string]any{"ruta": "datos.py"}), edita, dice("Listo."), dice("Los revisé."), dice(`{"completo": true}`))
	defer fin()
	evs := eventos(t, rutaDelAgente(agenteHTTP), turnoPrueba(carpeta, "abababababab"), nil)
	if len(*vistos) != 5 {
		t.Fatalf("%d pedidos: %v", len(*vistos), evs)
	}
	for _, i := range []int{3, 4} { // al agente, y luego al Revisor
		if v := (*vistos)[i]; !strings.Contains(v, "saludo.py:2:") || !strings.Contains(v, "acciones.py:1:") || strings.Contains(v, "otro.py:") || strings.Contains(v, "LEEME.md:") {
			t.Errorf("pedido %d sin los usos: %s", i, v)
		}
	}
}

// Una revisión que no se puede leer no cuenta como visto bueno, y las rondas se acaban.
func TestEncargoRevisorNoInventaNiCicla(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	datosPrueba(t)
	_, fin := modeloFalso(t, escribe("uno.txt", "1"), dice("Listo."), dice("todo bien"), dice("todo bien, de verdad"))
	evs := eventos(t, rutaDelAgente(agenteHTTP), turnoPrueba(carpeta, "eeeeeeeeeeee"), nil)
	fin()
	if !hay(evs, "revision", "ok", false) || !hay(evs, "texto", "texto", "Listo.") {
		t.Fatalf("eventos: %v", evs)
	}
	falta := dice(`{"completo": false, "falta": "algo"}`)
	_, fin = modeloFalso(t, escribe("uno.txt", "2"), dice("Listo."), falta, dice(`{"cierta": true}`), dice("De verdad."), dice(`{"cierta": true}`))
	defer fin()
	evs = eventos(t, rutaDelAgente(agenteHTTP), turnoPrueba(carpeta, "eeeeeeeeeeef"), nil)
	if !hay(evs, "texto", "texto", "De verdad.") || !hay(evs, "revision", "falta", "algo") {
		t.Fatalf("eventos: %v", evs)
	}
}

func TestEncargoAtorado(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	datosPrueba(t)
	x := llama("leer", map[string]any{"ruta": "no-existe.txt"})
	vistos, fin := modeloFalso(t, x, x, x, x, x, dice("No encontré el archivo; dime cuál es."))
	defer fin()
	evs := eventos(t, rutaDelAgente(agenteHTTP), turnoPrueba(carpeta, "ffffffffffff"), nil)
	if !hay(evs, "atoron", "", nil) || !hay(evs, "alto", "", nil) || !strings.Contains((*vistos)[3], "3 veces") || !hay(evs, "texto", "texto", "No encontré el archivo; dime cuál es.") {
		t.Fatalf("eventos: %v", evs)
	}
	var a atoron // muchos pasos distintos y buenos no son un atorón
	for i := 0; i < 100; i++ {
		if c, alto := a.vio(strings.Repeat("x", i), "código de salida 0\n"); c+alto != "" {
			t.Fatal(c, alto)
		}
	}
}

// Velanovus se apagó a medias: en auto se retoma; en otro modo queda guardado y ya.
func TestEncargoSeRetoma(t *testing.T) {
	carpeta := preparaAgente(t, ModoAuto)
	datosPrueba(t)
	raiz := carpetaReal(carpeta)
	hist := []*mensaje{{Role: "user", Content: "crea hola"}}
	guardaSesion(raiz, "111111111111", hist, &encargoVivo{Cliente: "ana", Modo: ModoAuto})
	guardaSesion(raiz, "222222222222", hist, &encargoVivo{Cliente: "ana", Modo: ModoEditar})
	guardaSesion(raiz, "333333333333", hist, &encargoVivo{Cliente: "ana", Modo: ModoAuto, Reinicios: maxReinicios})
	_, fin := modeloFalso(t, dice("Terminé lo que faltaba."))
	defer fin()
	retomaEncargos()
	espera(t, "que lo retome", func() bool {
		s, err := cargaSesion(raiz, "111111111111")
		return err == nil && len(s.Mensajes) == 2 && s.Vivo == nil
	})
	for _, id := range []string{"222222222222", "333333333333"} {
		if s, _ := cargaSesion(raiz, id); s.Vivo != nil || len(s.Mensajes) != 1 {
			t.Errorf("%s: %+v", id, s)
		}
	}
}

func TestBorrarTodoOlvidaAlAgente(t *testing.T) {
	datosPrueba(t)
	e, _ := espacioPrueba(t)
	guardaSesion(e.Raiz, "444444444444", []*mensaje{{Role: "user", Content: "algo"}}, nil)
	cambiaLecciones(e.Raiz, func([]leccion) []leccion { return []leccion{{ID: "x", Cuando: cuandoComprobar, Haz: "y"}} })
	if len(cargaLecciones(e.Raiz)) != 1 || len(listaSesiones(e.Raiz)) != 1 {
		t.Fatal("no se guardó")
	}
	if err := olvidaAgente(); err != nil || len(cargaLecciones(e.Raiz)) != 0 || len(listaSesiones(e.Raiz)) != 0 {
		t.Fatalf("quedó algo: %v", err)
	}
}

func TestLecciones(t *testing.T) {
	datosPrueba(t)
	e, _ := espacioPrueba(t)
	e.encargo, e.primerPunto = &encargo{}, "p1"
	v := revisor{aprobado: true, comprobado: true, salida: "$ go test ./...\ncódigo de salida 0"}
	aprendeEncargo(e, v, atoron{})
	aprendeEncargo(e, v, atoron{}) // no se repite
	if ls := cargaLecciones(e.Raiz); len(ls) != 1 || !strings.Contains(textoLecciones(e, "lo que sea"), "go test") {
		t.Fatalf("lecciones: %+v", ls)
	}
	for _, malo := range []revisor{{comprobado: true, salida: v.salida}, {aprobado: true, salida: v.salida}, {aprobado: true, comprobado: true, salida: "$ rm -rf x; test"}} {
		e.primerPunto = "p2"
		if aprendeEncargo(e, malo, atoron{}); len(cargaLecciones(e.Raiz)) != 1 {
			t.Fatalf("aprendió sin comprobar: %+v", malo)
		}
	}
	cambiaLecciones(e.Raiz, func(ls []leccion) []leccion {
		return append(ls, leccion{ID: "x", Cuando: "Al editar fechas del calendario", Haz: "usa ISO", Punto: "p3"})
	})
	if !strings.Contains(textoLecciones(e, "arregla el calendario"), "usa ISO") || strings.Contains(textoLecciones(e, "traduce un texto"), "usa ISO") {
		t.Error("no elige las que vienen al caso")
	}
	if olvidaDe(e.Raiz, "p3"); strings.Contains(textoLecciones(e, "arregla el calendario"), "usa ISO") {
		t.Error("deshacer el trabajo no borró lo que enseñó")
	}
	if e.NoAprende = true; textoLecciones(e, "x") != "" {
		t.Error("apagado, no usa lecciones")
	}
}
