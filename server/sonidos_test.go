package main

import (
	"os"
	"path/filepath"
	"strings"
	"testing"
)

// biblioteca falsa: 4 sonidos con vectores unitarios en ejes distintos
func sonidosFalsos(t *testing.T) {
	t.Helper()
	sonBib.una.Do(func() {})
	sonBib.e = []efecto{{ID: "coin-pickup-chime", D: 0.2}, {ID: "energy-shield-collapse", D: 1.2},
		{ID: "rain-loop", D: 9, L: true}, {ID: "rain-drop", D: 0.5}, {ID: "inventory-item-lift", D: 0.4}, {ID: "arcade-kill-confirm-padded-bass-punch", D: 0.3}}
	sonBib.v = make([]float32, len(sonBib.e)*dimVec)
	for i := range sonBib.e {
		sonBib.v[i*dimVec+i] = 1
	}
	sonBib.ve = nil
	sonBib.porID = map[string]int{}
	for i, e := range sonBib.e {
		sonBib.porID[e.ID] = i
	}
	sonBib.err = nil
	sonCache.Range(func(k, _ any) bool { sonCache.Delete(k); return true })
}

func TestAliasDeSonidosEspanolEIngles(t *testing.T) {
	sonidosFalsos(t)
	for n, id := range map[string]string{"coin pickup": "coin-pickup-chime", "recoger moneda": "coin-pickup-chime", "Game Over": "energy-shield-collapse",
		"perdiste": "energy-shield-collapse", "player jump": "inventory-item-lift", "salto": "inventory-item-lift"} {
		if i := aliasDe(n); i < 0 || sonBib.e[i].ID != id {
			t.Errorf("%q -> %d, quiero %s", n, i, id)
		}
	}
	if aliasDe("pointer moved") >= 0 || aliasDe("campfire crackling") >= 0 {
		t.Error("alias de mas")
	}
	if i := aliasDe("lost a life"); i >= 0 && sonBib.e[i].ID == "energy-shield-collapse" {
		t.Error("perder una vida no es game over")
	}
}

func TestEligeSonidoCortoSalvoQuePidaAlgoQueDure(t *testing.T) {
	sonidosFalsos(t)
	q := make([]float32, dimVec)
	q[2], q[3] = 0.5, 0.49 // casi empate entre el loop de lluvia (9 s) y la gota (0.5 s)
	if sonBib.e[eligeSonido("water", q)].ID != "rain-drop" {
		t.Error("un evento debe preferir el corto")
	}
	if sonBib.e[eligeSonido("rain ambience loop", q)].ID != "rain-loop" {
		t.Error("un ambiente debe poder ser largo")
	}
}

func TestEligeSonidoUsaElNombreEnEspanol(t *testing.T) {
	sonidosFalsos(t)
	q := make([]float32, dimVec)
	q[10] = 1 // la consulta no se parece a ningun texto en ingles...
	sonBib.ve = make([]float32, len(sonBib.e)*dimVec)
	sonBib.ve[3*dimVec+10] = 1 // ...pero si al nombre en espanol de la gota
	if sonBib.e[eligeSonido("gota", q)].ID != "rain-drop" {
		t.Error("debe tomar el mejor de los dos vectores")
	}
	sonBib.ve = nil
	if i := aliasDe("punch"); i < 0 || aliasDe("patada") != i {
		t.Error("golpes: alias en ingles y espanol")
	}
}

func TestNombresSonidosLiterales(t *testing.T) {
	code := `sonido("jump"); sonido('coin pickup', {volume: .5}); sonido(` + "`game over`" + `); sonido("jump"); sonido(nombre);`
	if got := strings.Join(nombresSonidos(code), "|"); got != "jump|coin pickup|game over" {
		t.Fatal(got)
	}
}

func TestSonidosHTTPLimite(t *testing.T) {
	sonidosFalsos(t)
	muchos := `{"nombres":["a","b","c","d","e","f","g","h","i","j","k","l","m"]}`
	if w := pideComo("u1", "POST", "/v1/sonidos", muchos, sonidosHTTP, nil); w.Code != 400 {
		t.Fatal("mas de 12 nombres debe dar 400:", w.Code)
	}
}

func TestNotaSonidosSoloEnJuegos(t *testing.T) {
	sonidosFalsos(t)
	if notaSonidosPara("haz un juego de una nave que esquiva asteroides", false, "") == "" {
		t.Error("un juego nuevo lleva la nota")
	}
	if notaSonidosPara("make a game where a cat catches fish", false, "") == "" {
		t.Error("en ingles tambien")
	}
	if notaSonidosPara("haz un juego de memoria sin sonido", false, "") != "" || notaSonidosPara("haz una calculadora en html", false, "") != "" {
		t.Error("sin sonido o sin juego: sin nota")
	}
	if notaSonidosPara("ponle efectos de sonido", true, "<html>") == "" || notaSonidosPara("hazlo mas rapido", true, `sonido("jump")`) == "" {
		t.Error("editando: si pide sonido o el juego ya los usa")
	}
	if notaSonidosPara("hazlo mas rapido", true, "<html>") != "" {
		t.Error("editando sin sonidos: sin nota")
	}
}

func TestPaginaCompartidaConSonidos(t *testing.T) {
	sonidosFalsos(t)
	viejo := *dirSonidos
	defer func() { *dirSonidos = viejo }()
	*dirSonidos = t.TempDir()
	os.MkdirAll(filepath.Join(*dirSonidos, "mp3"), 0o755)
	os.WriteFile(filepath.Join(*dirSonidos, "mp3", "coin-pickup-chime.mp3"), []byte("ID3mp3"), 0o644)
	p := paginaSim(`<script>sonido("coin pickup")</script>`, "es")
	if !strings.Contains(p, `window.SONIDOS={"coin pickup":{"id":"coin-pickup-chime"`) || !strings.Contains(p, "window.sonido=") {
		t.Fatal("la pagina compartida debe traer el MP3 y sonidos.js")
	}
	if strings.Contains(paginaSim(`<script>let x=1</script>`, "es"), "window.SONIDOS") {
		t.Error("sin sonido(): nada de sonidos")
	}
}
