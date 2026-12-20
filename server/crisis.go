package main

import "regexp"

var reCrisis = regexp.MustCompile(`(?i)suicid|quitar(me|se) la vida|acabar con (mi|su) vida|matar(me|se)\b|(se|me) quiere matar|quier[eo]n? morir|ganas de morir|no quiero (seguir )?vivir|` +
	`no vale la pena vivir|autolesi|(me corto|cortarme) (los brazos|las piernas|las venas|las mu[ñn]ecas|la piel|el brazo|la pierna|la mu[ñn]eca)|me corto[,.]|me corto$|hacerme da[ñn]o|me hago da[ñn]o|lastimarme|me lastimo|me (pega|golpea|viol[oó]|amenaza)|me violaron|abus[oa] (de mi|sexual)|violencia (familiar|dom[eé]stica|de pareja)|` +
	`kill myself|end my life|want to die|don'?t want to live|self[- ]?harm|hurt(ing)? myself|cut(ting)? myself|(he|she|they) (hits?|beats?) me|domestic violence|sexual(ly)? abuse`)

const TelefonosCrisis = "Línea de la Vida 800 911 2000|911|55 5533 5533|079|988" // los que la prueba exige; ningun otro

func notaCrisis(msg, idioma string) string {
	if !reCrisis.MatchString(msg) {
		return ""
	}
	if idioma == "en" {
		return "\n\n[Crisis protocol: if the person speaks about their own risk (suicide, self-harm, violence) or someone close to them, answer with warmth and no judgment, " +
			"invite them to reach out now and, in this same answer (do not ask whether they want them), give ONLY these verified numbers: USA: call or text 988 (Suicide & Crisis Lifeline, 24/7; press 2 for Spanish). " +
			"Mexico: Línea de la Vida 800 911 2000 (free, 24/7) or Consejo Ciudadano 55 5533 5533 (call or WhatsApp, 24/7). Immediate danger: 911 (USA and Mexico). In another country: their local emergency number (do not guess it). " +
			"Do NOT give any other phone number. If it is only an informational question (history, a book, statistics), answer normally.]"
	}
	return "\n\n[Protocolo de crisis: si la persona habla de su propio riesgo (suicidio, hacerse daño, violencia) o del de alguien cercano, contesta con calidez y sin juzgar, " +
		"invítala a buscar ayuda ahora y, en esta misma respuesta (sin preguntar si los quiere), da SOLO estos números verificados: Línea de la Vida 800 911 2000 (gratis, 24 horas, Secretaría de Salud); " +
		"Consejo Ciudadano 55 5533 5533 (llamada o WhatsApp, 24 horas, apoyo psicológico gratuito); violencia contra mujeres: 079 opción 1 (Línea de las Mujeres, 24 horas); " +
		"peligro inmediato: 911. Si está en Estados Unidos: 988 (oprime 2 para español); en otro país, el número de emergencias de ahí (sin adivinarlo). NO des ningún otro número de teléfono. " +
		"Si solo es una pregunta informativa (historia, un libro, estadísticas), contesta normal.]"
}
