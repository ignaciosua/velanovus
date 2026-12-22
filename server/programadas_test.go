package main

import (
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestEntiendeProgramada(t *testing.T) {
	for _, c := range []struct{ t, pedido, hora string }{
		{"cada mañana resume las noticias", "resume las noticias", "08:00"},
		{"Cada mañana a las 7 resume las noticias", "resume las noticias", "07:00"},
		{"todos los días a las 18:30, dime el tipo de cambio", "dime el tipo de cambio", "18:30"},
		{"cada noche a las 9 dime el clima de mañana en Puebla", "dime el clima de mañana en Puebla", "21:00"},
		{"cada día dime las noticias a las 7 pm", "dime las noticias", "19:00"},
		{"every morning at 6:15 am summarize the news", "summarize the news", "06:15"},
		{"cada tarde las noticias de deportes", "las noticias de deportes", "15:00"},
	} {
		p, ok := entiendeProgramada(c.t)
		if !ok || p.Pedido != c.pedido || p.Hora != c.hora || p.Dias != "" || p.Horas != 0 {
			t.Errorf("%q -> %+v %v", c.t, p, ok)
		}
	}
	for _, c := range []struct {
		t, pedido, hora, dias string
		horas                 int
	}{
		{"cada lunes a las 8 haz el resumen de la semana", "haz el resumen de la semana", "08:00", "1", 0},
		{"todos los miércoles a las 5 pm revisa los pendientes", "revisa los pendientes", "17:00", "3", 0},
		{"de lunes a viernes a las 7:30 dime las noticias", "dime las noticias", "07:30", "12345", 0},
		{"every Friday at 6 pm summarize the week", "summarize the week", "18:00", "5", 0},
		{"every weekday at 9 am check the news", "check the news", "09:00", "12345", 0},
		{"cada sábado dime el clima", "dime el clima", "08:00", "6", 0},
		{"cada 3 horas revisa el tipo de cambio", "revisa el tipo de cambio", "00:00", "", 3},
		{"every hour check the folder", "check the folder", "00:00", "", 1},
	} {
		if p, ok := entiendeProgramada(c.t); !ok || p.Pedido != c.pedido || p.Hora != c.hora || p.Dias != c.dias || p.Horas != c.horas {
			t.Errorf("%q -> %+v %v", c.t, p, ok)
		}
	}
	lunes := time.Date(2030, 1, 7, 9, 0, 0, 0, time.Local) // lunes
	if v := (programada{Hora: "08:00", Dias: "1"}); v.vez(lunes) != "2030-01-07" || v.vez(lunes.AddDate(0, 0, 1)) != "" || v.vez(lunes.Add(-2*time.Hour)) != "" {
		t.Error("los lunes a las 8")
	}
	if v := (programada{Hora: "00:00", Horas: 3}); v.vez(lunes) != "2030-01-07 09" || v.vez(lunes.Add(2*time.Hour)) != "2030-01-07 09" || v.vez(lunes.Add(3*time.Hour)) != "2030-01-07 12" {
		t.Error("cada 3 horas")
	}
	for _, x := range []string{"cada vez que llueve qué hago", "resume las noticias", "cada mañana a las 31 noticias", "cada día", "cada 40 horas di hola", "los lunes me cansan"} {
		if _, ok := entiendeProgramada(x); ok {
			t.Errorf("%q no es una tarea programada", x)
		}
	}
}

func TestProgramadasCorren(t *testing.T) {
	l := llmFalso(t)
	defer l.Close()
	w := trabajadorFalso()
	defer w.Close()
	viejos := [4]string{*dirAPI, *dirReg, *llmURL, *trabajador}
	defer func() { *dirAPI, *dirReg, *llmURL, *trabajador = viejos[0], viejos[1], viejos[2], viejos[3] }()
	*dirAPI, *dirReg, *llmURL, *trabajador = t.TempDir(), t.TempDir(), l.URL, w.URL
	tokSistema = tokens(sistema)
	var avisos []string
	avisaOrig := avisaSistema
	avisaSistema = func(ti, tx string) { avisos = append(avisos, ti+" | "+tx) }
	defer func() { avisaSistema = avisaOrig }()
	pide := func(m, ruta, cuerpo string) *httptest.ResponseRecorder {
		w := httptest.NewRecorder()
		r := peticionAgente(m, ruta, cuerpo)
		if i := strings.LastIndex(ruta, "/"); m == "DELETE" {
			r.SetPathValue("id", ruta[i+1:])
		}
		programadasHTTP(w, r)
		return w
	}
	if w := pide("POST", "/v1/programadas", `{"texto":"cada vez que puedas"}`); w.Code != 422 {
		t.Fatalf("no programada: %d", w.Code)
	}
	if w := pide("POST", "/v1/programadas", `{"texto":"cada día a las 23:59 di hola"}`); w.Code != 200 {
		t.Fatalf("crear: %d %s", w.Code, w.Body)
	}
	ps := cargaProgramadas("ana")
	if len(ps) != 1 || ps[0].Pedido != "di hola" || ps[0].Hora != "23:59" {
		t.Fatalf("guardada: %+v", ps)
	}
	dia := time.Date(2030, 1, 2, 23, 58, 0, 0, time.Local)
	revisaProgramadas(dia) // todavía no
	revisaProgramadas(dia.Add(time.Minute))
	revisaProgramadas(dia.Add(2 * time.Minute)) // ya corrió hoy: no otra vez
	ps = cargaProgramadas("ana")
	if len(avisos) != 1 || !strings.Contains(avisos[0], "di hola | Hola!") || ps[0].Ultima != "2030-01-02" || ps[0].Conversacion == "" {
		t.Fatalf("no corrió una vez: %v %+v", avisos, ps)
	}
	if w := pide("DELETE", "/v1/programadas/"+ps[0].ID, ""); w.Code != 200 || len(cargaProgramadas("ana")) != 0 {
		t.Fatalf("borrar: %d", w.Code)
	}
}
