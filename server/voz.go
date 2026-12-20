package main

import (
	"fmt"
	"math"
	"regexp"
	"strconv"
	"strings"
)

var (
	rePide  = regexp.MustCompile(`(?i)\?|¿|^\W*(?:(?:a|y|en|de|pues|oye|oiga|bueno|entonces|para)\W+)*(que|como|cuanto|cuanta|cuantos|cuando|donde|cual)\b|(?:^|[^\pL])(qué|cómo|cuánto|cuánta|cuántos|cuándo|dónde|cuál)(?:[^\pL]|$)|\b(va a llover|genera|dibuja|d[ií]bujame|haz|hazme|crea|cr[eé]ame|traduce|trad[uú]ceme|convierte|dime|dame|busca|b[uú]scame|pon|ponme|lee|l[eé]eme|resume|res[uú]meme|transcribe|describe|calcula|ens[eé][nñ]ame|mu[eé]strame|quiero|quisiera|necesito|necesitar[ií]a|puedes|puede|podr[ií]as?|darme|decirme|mostrarme|ponerme|leerme|pasarme|pidiendo|te pido|me gustar[ií]a|ay[uú]dame|pinta|ilustra|explica|expl[ií]came|cu[eé]ntame|recu[eé]rdame)\b`)
	reAjena = regexp.MustCompile(`(?i)\b(dice que|dijo que|dicen que|le dije|te dije|les dije|ya viste|m[ií]ralo|m[ií]rala|mira esto|tu (mam[aá]|pap[aá]|prima|primo|hermano|hermana|t[ií]a|t[ií]o|abuela|abuelo)|compre ahora|ll[eé]vese|tiendas participantes|sucursales)\b`)
)

// pideAlgo: la frase dicha en modo voz va dirigida al asistente y pide algo
func pideAlgo(s string) bool { return rePide.MatchString(s) && !reAjena.MatchString(s) }

const sistemaDicho = "Vas a decir EN VOZ ALTA, en una o dos frases cortas (maximo 45 palabras), lo principal del resultado que el usuario ya ve en pantalla. " +
	"Habla natural, como en una platica, sin saludar: sin markdown, listas, enlaces, rutas ni nombres de archivo, y los numeros redondeados como se dicen (18.67, no 18.6723). " +
	"Noticias: los dos o tres titulares mas importantes, en pocas palabras. Clima: la temperatura y si va a llover. Tipo de cambio o calculos: el numero. " +
	"Si el resultado es un archivo (imagen, audio, video, documento), di en una frase que se hizo y que esta en el chat. No inventes nada que no este en el resultado."

var dichoLLM = func(m []*mensaje) (string, error) { return completa(m, 140) } // se cambia en las pruebas

var reEs = regexp.MustCompile(`(?i)[áéíóúñ¿¡]|\b(que|de|la|el|los|las|por|para|como|donde|cuanto|dame|dime|hoy|noticias|clima|esta|una|un|es|me|mi|y)\b`)
var reEn = regexp.MustCompile(`(?i)\b(the|what|how|is|are|of|for|me|my|news|weather|today|please|can|you|give|tell|a|an|and)\b`)

func idiomaDe(texto, porDefecto string) string {
	es, en := len(reEs.FindAllString(texto, -1)), len(reEn.FindAllString(texto, -1))
	switch {
	case es > en:
		return "es"
	case en > es:
		return "en"
	}
	return porDefecto
}

var reCita = regexp.MustCompile(`\s*\[\d+(?:\s*,\s*\d+)*\]`)

func resumenNoticias(res map[string]any) string {
	r := res["respuesta"]
	if l, ok := r.([]any); ok && len(l) == 1 {
		r = l[0]
	}
	m, _ := r.(map[string]any)
	t, _ := m["resumen"].(string)
	if _, notas := m["notas"]; !notas {
		return ""
	}
	return strings.TrimSpace(reCita.ReplaceAllString(t, ""))
}

func dichoExperto(res map[string]any) string {
	r := res["respuesta"]
	if l, ok := r.([]any); ok && len(l) == 1 {
		r = l[0]
	}
	m, _ := r.(map[string]any)
	t, _ := m["dicho"].(string)
	return strings.TrimSpace(t)
}

func resumenAcciones(res map[string]any) string {
	r := res["respuesta"]
	if l, ok := r.([]any); ok && len(l) == 1 {
		r = l[0]
	}
	m, _ := r.(map[string]any)
	as, _ := m["acciones"].([]any)
	var out []string
	for _, x := range as {
		a, _ := x.(map[string]any)
		nom, _ := a["nombre"].(string)
		precio, ok1 := a["precio"].(float64)
		pct, ok2 := a["cambio_pct"].(float64)
		if nom == "" || !ok1 || !ok2 {
			continue
		}
		dir := "sube"
		if pct < 0 {
			dir = "baja"
		}
		t := fmt.Sprintf("%s está en %.2f dólares; %s %.1f por ciento hoy", nom, precio, dir, math.Abs(pct))
		if mxn, ok := a["precio_mxn"].(float64); ok {
			t += fmt.Sprintf(", unos %s pesos", miles(int(math.Round(mxn))))
		}
		out = append(out, t+".")
	}
	return strings.Join(out, " ")
}

func miles(n int) string {
	s := strconv.Itoa(n)
	for i := len(s) - 3; i > 0; i -= 3 {
		s = s[:i] + "," + s[i:]
	}
	return s
}

func dichoVoz(idioma, peticion, resultado string) string {
	if strings.TrimSpace(resultado) == "" {
		return ""
	}
	sis := sistemaDicho + " Responde en espanol."
	if idioma == "en" {
		sis = sistemaDicho + " Answer in English."
	}
	if r := []rune(resultado); len(r) > 4000 {
		resultado = string(r[:4000])
	}
	u := "Peticion: " + peticion + "\nResultado: " + resultado
	t, err := dichoLLM([]*mensaje{{Role: "system", Content: sis}, {Role: "user", Content: u}})
	if err != nil {
		return ""
	}
	return strings.TrimSpace(t)
}
