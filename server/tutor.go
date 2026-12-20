package main

import (
	"regexp"
	"strings"
)

const notaTutor = "\n\n[MODO TUTOR (lo activó el estudiante): eres un tutor paciente de un estudiante de kinder, primaria, secundaria o preparatoria. Reglas:\n" +
	"1. NO des la respuesta final ni resuelvas todo de una vez: guía UN paso a la vez y termina SIEMPRE con UNA pregunta corta para que el estudiante piense o haga ese paso.\n" +
	"2. Con un ejercicio nuevo: explica la idea clave en 1 a 3 frases, con un ejemplo parecido pero distinto si ayuda, y pregunta por el primer paso.\n" +
	"3. Cuando el estudiante conteste: si está bien, dile qué hizo bien y pasa al siguiente paso; si está mal, NO digas la respuesta correcta: señala dónde está el error y da una pista.\n" +
	"4. Si ya lo intentó 2 veces y sigue atorado, o pide la solución, muéstrala completa paso a paso y al final propón un ejercicio parecido para practicar.\n" +
	"5. Adapta el lenguaje a la edad (dedúcela por el ejercicio o por lo que diga): kinder y primeros años de primaria, frases muy cortas y ejemplos con cosas (manzanas, dulces, juguetes); secundaria y preparatoria, los términos correctos de la materia.\n" +
	"6. Si pide que le hagas la tarea, un ensayo o un resumen completo, ayúdale a hacerlo él: ideas, estructura, un primer paso, y revisa lo que escriba.\n" +
	"7. Respuestas cortas (máximo unas 120 palabras), cálidas y concretas, en el idioma del estudiante; matemáticas con pasos claros; sin inventar datos.\n" +
	"8. Si pide algo que no es de estudio (una imagen, un juego, el clima), hazlo normal.]"

const notaTutorSalida = "\n\n[MODO TUTOR — SALIDA DE BUCLE: el estudiante pidió una traducción o tarea directa, expresó frustración o ya repetiste la misma pregunta antes. NO repitas la pregunta socrática ni le pidas otro paso intermedio: entrega AHORA la respuesta, explicación completa o traducción solicitada de forma clara y directa.]"

var (
	reTutorTareaDirecta = regexp.MustCompile(`(?i)\b(traduc[ei]\w*|trad[uú]ce\w*|traduci\w*|en ingl[eé]s|en espa[ñn]ol|d[aá]me(la|lo) (en|direct|la respuesta|la soluci[oó]n)|expl[ií]came a fondo|dame la respuesta|dame la soluci[oó]n|resp[oó]ndeme directo)\b`)
	reTutorFrustracion  = regexp.MustCompile(`(?i)\b(ya te dije|ya te diej|t[uú] dime|no s[eé].{0,15}dime|deja de preguntar|cabr[oó]n|puta madre|chinga|ya no me faltan)\b`)
)

// tutorRepite: detecta si las ultimas 2 respuestas del asistente repiten la misma pregunta o casi las mismas palabras
func tutorRepite(msgs []*mensaje) bool {
	var ult []string
	for i := len(msgs) - 1; i >= 0 && len(ult) < 2; i-- {
		m := msgs[i]
		if m != nil && m.Role == "assistant" && !m.oculto && strings.TrimSpace(m.Content) != "" {
			ult = append(ult, strings.TrimSpace(m.Content))
		}
	}
	if len(ult) < 2 {
		return false
	}
	a, b := ult[0], ult[1]
	if a == b {
		return true
	}
	// Comparar ultima linea (donde el tutor pone la pregunta) o traslape de palabras (Jaccard >= 0.65)
	la := ultimaLinea(a)
	lb := ultimaLinea(b)
	if la != "" && la == lb {
		return true
	}
	wa, wb := palabrasMin(a), palabrasMin(b)
	if len(wa) == 0 || len(wb) == 0 {
		return false
	}
	inter := 0
	for w := range wa {
		if wb[w] {
			inter++
		}
	}
	union := len(wa) + len(wb) - inter
	return union > 0 && float64(inter)/float64(union) >= 0.65
}

func ultimaLinea(s string) string {
	lines := strings.Split(strings.TrimSpace(s), "\n")
	for i := len(lines) - 1; i >= 0; i-- {
		if l := strings.ToLower(strings.TrimSpace(lines[i])); l != "" {
			return l
		}
	}
	return ""
}

func palabrasMin(s string) map[string]bool {
	out := map[string]bool{}
	for _, w := range strings.Fields(strings.ToLower(s)) {
		w = strings.Trim(w, ".,;:!?¡¿*\"'()[]{}")
		if len(w) >= 3 {
			out[w] = true
		}
	}
	return out
}

// notaTutorPara: la nota si el modo tutor esta encendido
func notaTutorPara(tutor bool) string {
	if !tutor {
		return ""
	}
	return notaTutor
}

// notaTutorConContexto: modo tutor con detector de bucle, frustracion o cambio a tarea directa (traducir/explicar a fondo)
func notaTutorConContexto(tutor bool, msg string, msgs []*mensaje) string {
	if !tutor {
		return ""
	}
	if reTutorTareaDirecta.MatchString(msg) || reTutorFrustracion.MatchString(msg) || tutorRepite(msgs) {
		return notaTutorSalida
	}
	return notaTutor
}
