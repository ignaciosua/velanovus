package main

import "regexp"

// reExacto: lo que un modelo chico contesta de memoria y mal (día de la semana, días entre fechas, conversiones, porcentajes).
// Con estas preguntas la herramienta es obligatoria.
var reExacto = regexp.MustCompile(`(?i)\bqu[eé] d[ií]a (de la semana )?(es|era|fue|cae|cay[oó]|ser[aá])\b.*\d|\b(what|which) (day|weekday)\b.*\d|` +
	`\bcu[aá]ntos d[ií]as (hay|faltan|pasaron|van|son)\b.*\d|\bhow many days\b.*\d|` +
	`\d\s*(%|por ciento|percent)\s*(de|of|a|menos|m[aá]s|off)\b.*\d|` +
	`\d\s*(km|kil[oó]metros?|millas?|miles?|metros?|meters?|pies|feet|pulgadas?|inch(es)?|cm|kg|kilos?|libras?|pounds?|lbs?|onzas?|ounces?|litros?|liters?|galon(es)?|gallons?|°|grados)\b.*\b(a|en|to|in|son|cu[aá]nt[ao]s)\b\s*(km|kil[oó]metros?|millas?|miles?|metros?|meters?|pies|feet|pulgadas?|inch(es)?|cm|kg|kilos?|libras?|pounds?|lbs?|onzas?|ounces?|litros?|liters?|galon(es)?|gallons?|°|grados|celsius|fahrenheit|cent[ií]grados)`)
