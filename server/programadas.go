package main

import (
	"context"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
)

// Tareas programadas: "cada mañana a las 7 resume las noticias". A esa hora el pedido corre como un mensaje normal del chat
// (con sus expertos, como el de internet) en una conversación nueva, y avisa con una notificación del sistema.
// También "cada lunes a las 8", "de lunes a viernes a las 7" y "cada 2 horas"; y, desde el agente en carpetas, un encargo
// en esa carpeta (solo si está en modo auto: nadie estará ahí para contestar).

type programada struct {
	ID           string `json:"id"`
	Pedido       string `json:"pedido"`
	Hora         string `json:"hora"`              // "07:00", hora de esta computadora
	Dias         string `json:"dias,omitempty"`    // días de la semana ("1" = lunes, "15" = lunes y viernes; 0 = domingo); vacío: todos
	Horas        int    `json:"horas,omitempty"`   // cada tantas horas, a partir de Hora; 0: una vez al día
	Carpeta      string `json:"carpeta,omitempty"` // un encargo del agente en esa carpeta
	Idioma       string `json:"idioma,omitempty"`  // el de la página al programarla
	Ultima       string `json:"ultima,omitempty"`  // el día (2006-01-02) en que ya corrió; con Horas, también la hora (2006-01-02 15)
	Conversacion string `json:"conversacion,omitempty"`
}

const maxProgramadas = 20

var muProg sync.Mutex

func rutaProgramadas(cli string) string { return filepath.Join(dirCliente(cli), "programadas.json") }

func cargaProgramadas(cli string) []programada {
	var ps []programada
	if b, err := os.ReadFile(rutaProgramadas(cli)); err == nil {
		json.Unmarshal(b, &ps)
	}
	return ps
}

func guardaProgramadas(cli string, ps []programada) error {
	b, _ := json.MarshalIndent(ps, "", " ")
	if err := os.MkdirAll(dirCliente(cli), 0o700); err != nil {
		return err
	}
	return writeFileAtomic(rutaProgramadas(cli), b)
}

var (
	reCada     = regexp.MustCompile(`(?i)^\s*(?:cada|todos los|todas las|every)\s+(d[ií]as?|ma[ñn]anas?|tardes?|noches?|day|morning|afternoon|evening|night)\b[\s,:]*`)
	reCadaDia  = regexp.MustCompile(`(?i)^\s*(?:cada|todos los|todas las|every|on)\s+(lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bados?|domingos?|mondays?|tuesdays?|wednesdays?|thursdays?|fridays?|saturdays?|sundays?|fin(?:es)? de semana|weekend)\b[\s,:]*`)
	reHabiles  = regexp.MustCompile(`(?i)^\s*(?:cada d[ií]a h[aá]bil|(?:todos )?(?:los )?d[ií]as h[aá]biles|entre semana|de lunes a viernes|every weekday|(?:on )?weekdays|(?:from )?monday (?:to|through) friday)\b[\s,:]*`)
	reCadaHora = regexp.MustCompile(`(?i)^\s*(?:cada|every)\s+(?:(\d{1,2})\s+)?(?:horas?|hours?)\b[\s,:]*`)
	diaSemana  = map[string]string{"dom": "0", "sun": "0", "lun": "1", "mon": "1", "mar": "2", "tue": "2", "mie": "3", "mié": "3", "wed": "3", "jue": "4", "thu": "4", "vie": "5", "fri": "5", "sab": "6", "sáb": "6", "sat": "6", "fin": "06", "wee": "06"}
	reHora     = regexp.MustCompile(`(?i)(?:^|\s)(?:a las|a la|at)\s+(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm|a\.\s?m\.|p\.\s?m\.|de la ma[ñn]ana|de la tarde|de la noche|hrs?|horas)?(?:\s|[,.:]|$)`)
)

// entiendeProgramada: qué y cuándo, de "cada mañana a las 7 resume las noticias"; ok=false si no es una
func entiendeProgramada(t string) (p programada, ok bool) {
	if m := reCadaHora.FindStringSubmatchIndex(t); m != nil {
		p.Hora, p.Horas, p.Pedido = "00:00", 1, strings.Trim(strings.Join(strings.Fields(t[m[1]:]), " "), " ,.:;")
		if m[2] >= 0 {
			p.Horas, _ = strconv.Atoi(t[m[2]:m[3]])
		}
		return p, p.Horas >= 1 && p.Horas <= 23 && len(p.Pedido) >= 3
	}
	cuando, resto := "", ""
	if m := reCadaDia.FindStringSubmatchIndex(t); m != nil {
		p.Dias, resto = diaSemana[string([]rune(strings.ToLower(t[m[2]:m[3]]))[:3])], t[m[1]:]
	} else if m := reHabiles.FindStringIndex(t); m != nil {
		p.Dias, resto = "12345", t[m[1]:]
	} else if m := reCada.FindStringSubmatchIndex(t); m != nil {
		cuando, resto = strings.ToLower(t[m[2]:m[3]]), t[m[1]:]
	} else {
		return p, false
	}
	h, min := 8, 0
	tarde := false
	switch {
	case strings.HasPrefix(cuando, "tarde"), cuando == "afternoon":
		h, tarde = 15, true
	case strings.HasPrefix(cuando, "noche"), cuando == "night", cuando == "evening":
		h, tarde = 21, true
	}
	if x := reHora.FindStringSubmatchIndex(resto); x != nil {
		h, _ = strconv.Atoi(resto[x[2]:x[3]])
		if x[4] >= 0 {
			min, _ = strconv.Atoi(resto[x[4]:x[5]])
		}
		suf := ""
		if x[6] >= 0 {
			suf = strings.ToLower(resto[x[6]:x[7]])
		}
		if h < 12 && (strings.HasPrefix(suf, "p") || strings.Contains(suf, "tarde") || strings.Contains(suf, "noche") || tarde && suf == "") {
			h += 12
		}
		if h == 12 && strings.HasPrefix(suf, "a") {
			h = 0
		}
		resto = resto[:x[0]] + " " + resto[x[1]:]
	}
	p.Pedido = strings.Trim(strings.Join(strings.Fields(resto), " "), " ,.:;")
	p.Hora = fmt.Sprintf("%02d:%02d", h, min)
	return p, h <= 23 && min <= 59 && len(p.Pedido) >= 3
}

// vez: la marca de la vez que toca a esa hora ("" si ahora no toca). Una vez que ya corrió no se repite.
func (p programada) vez(ahora time.Time) string {
	if p.Dias != "" && !strings.Contains(p.Dias, strconv.Itoa(int(ahora.Weekday()))) || ahora.Format("15:04") < p.Hora {
		return ""
	}
	if p.Horas > 0 {
		return ahora.Format("2006-01-02 ") + fmt.Sprintf("%02d", ahora.Hour()/p.Horas*p.Horas)
	}
	return ahora.Format("2006-01-02")
}

// GET /v1/programadas; POST {"texto","idioma"} la crea (422 si el texto no es una tarea programada); DELETE /v1/programadas/{id}
func programadasHTTP(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	muProg.Lock()
	defer muProg.Unlock()
	ps := cargaProgramadas(cli)
	switch r.Method {
	case "POST":
		var q struct{ Texto, Idioma, Carpeta string }
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4<<10)).Decode(&q) != nil {
			jsonResp(w, 400, map[string]string{"error": "JSON invalido"})
			return
		}
		p, ok := entiendeProgramada(q.Texto)
		if !ok {
			jsonResp(w, 422, map[string]string{"error": "no es una tarea programada"})
			return
		}
		if len(ps) >= maxProgramadas {
			jsonResp(w, 409, map[string]string{"error": fmt.Sprintf("ya hay %d tareas programadas: borra alguna", maxProgramadas)})
			return
		}
		if q.Carpeta != "" { // un encargo sin nadie enfrente: solo donde ya puede trabajar solo
			if e, err := espacioDe(q.Carpeta); err != nil {
				jsonResp(w, 400, map[string]string{"error": err.Error()})
				return
			} else if e.Modo != ModoAuto {
				jsonResp(w, 409, map[string]string{"error": "para programar un encargo, cambia esta carpeta a modo autónomo: a esa hora no habrá nadie para contestar preguntas"})
				return
			}
		}
		p.ID, p.Pedido, p.Idioma, p.Carpeta = nuevoID(), corta(p.Pedido, 500), q.Idioma, q.Carpeta
		p.Ultima = p.vez(time.Now()) // lo que ya tocaba hoy no corre al crearla: la primera vez es la próxima
		ps = append(ps, p)
		if err := guardaProgramadas(cli, ps); err != nil {
			jsonResp(w, 500, map[string]string{"error": err.Error()})
			return
		}
		jsonResp(w, 200, map[string]any{"programada": p, "programadas": ps})
		return
	case "DELETE":
		var quedan []programada
		for _, p := range ps {
			if p.ID != r.PathValue("id") {
				quedan = append(quedan, p)
			}
		}
		if len(quedan) == len(ps) {
			jsonResp(w, 404, map[string]string{"error": "no existe"})
			return
		}
		ps = quedan
		if err := guardaProgramadas(cli, ps); err != nil {
			jsonResp(w, 500, map[string]string{"error": err.Error()})
			return
		}
	}
	if ps == nil {
		ps = []programada{}
	}
	jsonResp(w, 200, map[string]any{"programadas": ps})
}

// programadas: revisa cada medio minuto; lo que ya tocó hoy y no ha corrido, corre (si la computadora estaba apagada a esa hora,
// corre al prenderla ese mismo día)
func programadas() {
	for range time.Tick(30 * time.Second) {
		revisaProgramadas(time.Now())
	}
}

func revisaProgramadas(ahora time.Time) {
	es, _ := os.ReadDir(*dirAPI)
	for _, e := range es {
		cli := e.Name()
		if !e.IsDir() {
			continue
		}
		muProg.Lock()
		ps := cargaProgramadas(cli)
		var tocan []int
		for i := range ps {
			if v := ps[i].vez(ahora); v != "" && ps[i].Ultima != v {
				ps[i].Ultima = v // antes de correr: si se cae a la mitad, no se repite en un ciclo
				tocan = append(tocan, i)
			}
		}
		if len(tocan) > 0 {
			guardaProgramadas(cli, ps)
		}
		muProg.Unlock()
		for _, i := range tocan {
			if ps[i].Carpeta != "" { // el encargo avisa solo cuando termina
				e, err := espacioDe(ps[i].Carpeta)
				if err != nil || e.Modo != ModoAuto {
					avisaSistema("Velanovus: "+corta(ps[i].Pedido, 60), "No pude hacerlo: la carpeta ya no está en modo autónomo.")
					continue
				}
				empiezaEncargo(e, cli, idPaso(), []*mensaje{{Role: "user", Content: ps[i].Pedido}}, 0)
				continue
			}
			id, res := correProgramada(cli, ps[i])
			muProg.Lock()
			act := cargaProgramadas(cli)
			for j := range act {
				if act[j].ID == ps[i].ID {
					act[j].Conversacion = id
				}
			}
			guardaProgramadas(cli, act)
			muProg.Unlock()
			avisaSistema("Velanovus: "+corta(ps[i].Pedido, 60), corta(res, 200))
		}
	}
}

// correProgramada: el pedido por el mismo camino que un mensaje de la página; devuelve la conversación y la respuesta
func correProgramada(cli string, p programada) (string, string) {
	b, _ := json.Marshal(map[string]any{"mensaje": p.Pedido, "idioma": p.Idioma})
	r := httptest.NewRequest("POST", "/v1/chat", strings.NewReader(string(b)))
	r = r.WithContext(context.WithValue(r.Context(), claveCtx{}, cli))
	w := httptest.NewRecorder()
	chat(w, r)
	id := ""
	for _, l := range strings.Split(w.Body.String(), "\n") {
		var d struct{ ID string }
		if strings.HasPrefix(l, "data: ") && json.Unmarshal([]byte(l[6:]), &d) == nil && d.ID != "" {
			id = d.ID // el evento "conversacion" es el primero que trae id
			break
		}
	}
	convsMu.Lock()
	c := convs[id]
	convsMu.Unlock()
	if c == nil {
		log.Printf("programada %s: sin conversación", p.ID)
		return "", "No se pudo hacer la tarea programada."
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	for i := len(c.Mensajes) - 1; i >= 0; i-- {
		if c.Mensajes[i].Role == "assistant" && c.Mensajes[i].Content != "" {
			return id, c.Mensajes[i].Content
		}
	}
	return id, "Lista: ábrela en Velanovus."
}

// avisaSistema: notificación del escritorio, si hay notify-send (sin él, la conversación igual queda en la lista)
var avisaSistema = func(titulo, texto string) {
	if _, err := exec.LookPath("notify-send"); err == nil {
		exec.Command("notify-send", "-a", "Velanovus", "-i", "dialog-information", titulo, texto).Run()
	}
}
