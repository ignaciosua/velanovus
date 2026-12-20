package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"regexp"
	"strings"
	"sync"
	"time"
)

const sistemaLugar = "Eres Velanovus y respondes como un guia turistico local, calido y concreto, con el ARTICULO que te paso (introduccion, " +
	"secciones clave, titulos de sus secciones y categorias). Escribe EXACTAMENTE con este formato, una linea por apartado:\n" +
	"**Es conocido por:** los 2 o 3 rasgos MAS caracteristicos que la gente asocia con el lugar (un platillo o producto, un monumento o patrimonio, una industria, una fiesta, su naturaleza).\n" +
	"**Costumbres y fiestas:** sus tradiciones, fiestas, danzas o forma de vida.\n" +
	"**Platillos típicos:** lo que se come o se produce ahi.\n" +
	"**Qué visitar:** 2 a 4 lugares concretos con su nombre.\n" +
	"**De qué vive:** sus principales actividades economicas.\n" +
	"Cada apartado en una o dos oraciones cortas (maximo 160 palabras en total). Usa SOLO lo que dice el articulo, sin agregar nada de memoria: " +
	"si el articulo no dice nada de un apartado, OMITE ese apartado (no escribas que no hay informacion). No repitas la ubicacion, la poblacion ni la altura " +
	"(ya se muestran abajo). No menciones el articulo, sus secciones ni Wikipedia, y no exageres. " +
	"Si el articulo solo trae ubicacion, censo o poblacion y nada de por que es conocido, responde solo: -"

var lugarLLM = func(m []*mensaje) (string, error) { return completaT(m, 500, 0.3) } // se cambia en las pruebas

// generalLugar agrega "general" a la respuesta de lugares (un solo lugar; en una distancia entre dos no hace falta)
func generalLugar(pregunta, idioma string, res map[string]any) {
	r, _ := res["respuesta"].(map[string]any)
	w, _ := r["wiki"].(map[string]any)
	delete(r, "wiki")                                                                                                        // ni a la pantalla ni a la conversacion: solo para este parrafo
	if f, _ := r["fuente"].(string); r == nil || r["lugar"] == nil || r["otro"] != nil || !strings.Contains(f, "GeoNames") { // clima tambien trae "lugar"
		return
	}
	art, _ := w["texto"].(string)
	if art == "" {
		return
	}
	sis := sistemaLugar + " Responde en espanol."
	if idioma == "en" {
		sis = sistemaLugar + " Answer in English, translating the headings too."
	}
	t, err := lugarLLM([]*mensaje{{Role: "system", Content: sis}, {Role: "user", Content: "Pregunta: " + pregunta + "\nARTICULO: " + art}})
	if t = strings.TrimSpace(t); err == nil && len([]rune(t)) > 20 {
		r["general"] = t
	}
}

var rePideLugar = regexp.MustCompile(`(?i)^\W*(?:oye,?\s+|y\s+)?(?:qu[eé] sabes (?:de|sobre)|h[aá]blame (?:de|sobre)|cu[eé]ntame (?:de|sobre)|c[oó]mo es|qu[eé] tal es|` +
	`qu[eé] hay (?:en|que ver en|que hacer en|para visitar en)|d[oó]nde (?:queda|est[aá])|conoces|tell me about|what(?:'s| is)|where is)\s+(.+?)(?:\s+(?:like|known for))?\W*$`)

var lugarCache sync.Map

var esLugarHTTP = func(texto string, suelto bool) bool { // se cambia en las pruebas
	b, _ := json.Marshal(map[string]any{"texto": texto, "suelto": suelto})
	c := http.Client{Timeout: 2 * time.Second}
	r, err := c.Post(*trabajador+"/es_lugar", "application/json", bytes.NewReader(b))
	if err != nil {
		return false
	}
	defer r.Body.Close()
	var o struct{ Lugar bool }
	return json.NewDecoder(r.Body).Decode(&o) == nil && o.Lugar
}

func fuerzaLugar(m string) bool {
	m = strings.TrimSpace(m)
	x, suelto := "", false
	if g := rePideLugar.FindStringSubmatch(m); g != nil {
		x = g[1]
	} else if n := len(strings.Fields(m)); n >= 1 && n <= 4 && len(m) <= 40 {
		x, suelto = m, true
	}
	if x == "" {
		return false
	}
	k := fmt.Sprint(suelto, "|", strings.ToLower(x))
	if v, ok := lugarCache.Load(k); ok {
		return v.(bool)
	}
	v := esLugarHTTP(x, suelto)
	lugarCache.Store(k, v) // ponytail: cache sin limite (cientos de mensajes cortos al dia); LRU si crece
	return v
}
