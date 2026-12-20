package main

import (
	"bytes"
	"compress/flate"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net/http"
	"regexp"
	"strings"
	"time"
)

const MaxTokensCodigo = 6144

const notaCompacto = "\n\n[Escribe el html COMPLETO en un solo bloque, legible y breve: una instruccion por linea con sangria de 2 espacios, sin comentarios, maximo unas 250 lineas; " +
	"usa bucles y funciones en vez de repetir codigo. Desde el primer cuadro muestra ya el tema armado: si el usuario agrega cosas con clics, arranca con un ejemplo puesto, no vacio. " +
	"Despues, una o dos frases de como se usa.]"

const notaReintentoCorto = "\n\n[Tu respuesta anterior a este mensaje se corto por ser demasiado larga. Escribe una version MAS CORTA y sencilla (maximo unas 150 lineas), completa en un solo bloque html.]"

const notaUsaSprites = "\n\n[Tu respuesta anterior a este mensaje dibujo todo con figuras e ignoro los sprites elegidos. Escribela de nuevo, completa en un solo bloque html, " +
	"dibujando cada personaje, animal y objeto con sprite(\"nombre\") de la lista de abajo (ctx.drawImage) en vez de fillRect o arc.]"

const notaConservaSprites = "\n[Conserva los sprite(\"...\") que ya usa la pagina (la funcion sprite() ya existe): no los cambies por figuras.]"

const avisoCortadoEN = "(The code got cut off because it was too long. Ask me to «make it shorter» or for a simpler version and I'll rewrite it complete.)"

// guardadaComo: el aviso que cierra una correccion guardada como archivo nuevo, en el idioma de la conversacion
func guardadaComo(idioma string, a *archivoConv) string {
	if idioma == "en" {
		return fmt.Sprintf("\n\nI saved the corrected version as #%d %s.", a.N, a.Nombre)
	}
	return fmt.Sprintf("\n\nGuardé la versión corregida como #%d %s.", a.N, a.Nombre)
}

const avisoCortado = "(El código se cortó porque salió demasiado largo. Pídeme «hazlo más corto» o una versión más sencilla y lo vuelvo a escribir completo.)"

var (
	reSinTHREE    = regexp.MustCompile(`(?i)\bTHREE\b.*(not defined|no est[aá] definid)|variable: THREE\b`)
	reBloqueHTM   = regexp.MustCompile("(?s)```html?[ \t]*\n(.*?)(```|$)") // sin cerrar: se corto al llegar a max_tokens (tambien se corrige)
	reCerrado     = regexp.MustCompile("(?s)```html?[ \t]*\n.*?```")
	reCodigoLargo = regexp.MustCompile(`(?i)simula|j(ue|eu|ie)g(o|uito|ito)|(game|gmae|gaem)s?\b|platformer|animat|chart|graph|interactive|calculator|clock|webpage|website|animaci|html|p[aá]gina|gr[aá]fic|pixel|sprite|visualiza|interactiv|calculadora|reloj|canvas|\b2d\b`)
	// sin streaming: la version corregida reemplaza a la anterior entera. Temperatura 0.3 como el chat: a 0 Bonsai se ciclaba repitiendo una linea
	corrigeHTML = func(ms []*mensaje, maxTok int) (string, error) { return completaT(ms, maxTok, 0.3) }
	// corrigePiensa: con razonamiento (Bonsai); el razonamiento no cuenta en maxTok
	corrigePiensa = func(ms []*mensaje, maxTok int) (string, error) {
		if !chatBonsai {
			return completaT(ms, maxTok, 0.3)
		}
		return completaPiensa(ms, maxTok)
	}
)

const notaCorrige = "Probé la página en el navegador y %s. Corrígela: devuélveme la página COMPLETA en un solo bloque ```html " +
	"(sin recursos externos), que funcione sin errores y que se vea algo desde el inicio. Después del bloque, una frase que diga qué muestra."

var corrigeDirecto = flag.Bool("corrige_directo", true, "correccion de simulaciones por bloques con un pedido sin contradiccion (t_corrige.py)")

const notaCorrigeBloques = "Probé la página en el navegador y %s. Corrígela cambiando SOLO los renglones necesarios: NO la reescribas completa. " +
	"Devuelve únicamente los cambios, en uno o más bloques con este formato exacto:\n<<<<<<< BUSCA\n(renglones completos copiados EXACTOS de la página actual, " +
	"los mínimos para que sean únicos)\n=======\n(los renglones nuevos)\n>>>>>>> REEMPLAZA\nPara quitar algo, deja vacío el reemplazo. " +
	"Antes de los bloques, una frase de lo que corregiste; después, nada más."

func queFallo(error string) string {
	if error == "termina" {
		return "el juego se termina solo: llega a game over o se queda sin vidas en los primeros segundos sin que nadie toque nada"
	}
	if error == "" {
		return "no dibuja nada visible después de 1.5 segundos (canvas vacío o sin elementos). Causas comunes: el estado inicial está vacío " +
			"(llénalo, por ejemplo al azar), se dibuja fuera del área visible o nunca se llama a la función que dibuja"
	}
	return "dio estos errores de JavaScript: «" + recorta(error, 600) + "»"
}

func corrigeSimulacion(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Conversacion, Error, Observacion string
		Termina                          bool // sonda.js: game over o vidas en 0 sin que nadie lo tocara
		Acomodo, Dibujo                  string
		Resultado                        string // la UI al final de la prueba: "ok", "falla" o "sin_probar" (memoria de arreglos, arreglos.go)
		Rev                              int    // cuantas correcciones lleva
		Juega                            string
		Funcion                          bool
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "JSON invalido"})
		return
	}
	cli := cliente(r)
	convsMu.Lock()
	c := convs[q.Conversacion]
	convsMu.Unlock()
	if c == nil || c.Cliente != cli {
		jsonResp(w, 404, map[string]string{"error": "no existe la conversacion"})
		return
	}
	if q.Resultado != "" {
		registra("correcciones-"+time.Now().Format("2006-01-02")+".jsonl", map[string]any{"cliente": cli, "conversacion": q.Conversacion,
			"resultado": recorta(q.Resultado, 12), "rev": q.Rev, "tipo": map[bool]string{true: "funcion_js", false: ""}[q.Funcion]})
		w.WriteHeader(204)
		return
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	n := len(c.Mensajes) - 1
	if q.Funcion && n >= 0 && c.Mensajes[n].Role == "assistant" {
		corrigeFuncion(w, c, n, q.Error, cli, q.Conversacion, q.Rev)
		return
	}
	if n < 0 || c.Mensajes[n].Role != "assistant" || !reBloqueHTM.MatchString(c.Mensajes[n].Content) {
		jsonResp(w, 409, map[string]string{"error": "la ultima respuesta no es una simulacion"})
		return
	}
	e := strings.TrimSpace(q.Error)
	if reSinTHREE.MatchString(e) && reTHREE.MatchString(c.Mensajes[n].Content) {
		jsonResp(w, 409, map[string]string{"error": "el motor 3D no cargo en el navegador: no es el codigo"}) // reescribia la escena 3D en 2D
		return
	}
	if q.Termina && e == "" {
		e = "termina"
	}
	que := queFallo(e)
	pedido := ""
	for i := n - 1; i >= 0; i-- {
		if c.Mensajes[i].Role == "user" {
			pedido = c.Mensajes[i].Content
			break
		}
	}
	if q.Acomodo != "" && e == "" {
		que = "se ve mal acomodada: " + recorta(q.Acomodo, 400) + ". Arregla SOLO el acomodo (posiciones, tamanos, cuantos), sin cambiar lo demas: " +
			acomodoSegun(vistaDe(pedidoDelJuego(c.Mensajes, n, pedido)))
		if q.Dibujo != "" {
			que += "." + notaDibujo(q.Dibujo)
		}
	}
	if q.Juega != "" && e == "" && q.Acomodo == "" {
		que = recorta(q.Juega, 500) + ". Arregla la logica para que se pueda jugar como dice el pedido, sin cambiar el dibujo"
	}
	if q.Observacion != "" {
		que += "." + notaObservacion(q.Observacion)
	}
	if !reCerrado.MatchString(c.Mensajes[n].Content) {
		que = "quedó CORTADA a la mitad (era demasiado larga y no cabía en la respuesta). Hazla más corta: menos de 150 líneas, sin comentarios"
	}
	if fijo, si := arreglaDeclaracion(c.Mensajes[n].Content, e); si && q.Acomodo == "" { // declarada dos veces: sin Bonsai (declaraciones.go)
		registra("correcciones-"+time.Now().Format("2006-01-02")+".jsonl", map[string]any{"cliente": cli, "conversacion": q.Conversacion, "rev": q.Rev,
			"tipo": tipoFallo(e, q.Acomodo, que), "error": recorta(e, 600), "modo": "declaracion", "s": 0})
		c.Mensajes[n] = &mensaje{Role: "assistant", Content: fijo, tokens: tokens(fijo), uid: c.Mensajes[n].uid}
		c.guarda()
		jsonResp(w, 200, map[string]any{"texto": fijo, "barra": c.barra()})
		return
	}
	todos := c.todos()
	ms := []*mensaje{todos[0]}
	for i := n - 1; i >= 0; i-- {
		if c.Mensajes[i].Role == "user" {
			ms = append(ms, c.Mensajes[i])
			break
		}
	}
	pide := fmt.Sprintf(notaCorrige, que) + notaCompacto
	if strings.Contains(c.Mensajes[n].Content, "sprite(") {
		pide += notaConservaSprites
	}
	era3D := reTHREE.MatchString(c.Mensajes[n].Content)
	if era3D {
		pide += notaConserva3D
	}
	ms = append(ms, c.Mensajes[n], &mensaje{Role: "user", Content: pide})
	usa := 0
	for _, m := range ms {
		usa += m.tokens
	}
	var nuevo, modo, bloques string
	var err error
	t00 := time.Now()
	if r := reHTMLBloque.FindStringSubmatch(c.Mensajes[n].Content); r != nil && reCerrado.MatchString(c.Mensajes[n].Content) {
		pideEd := *ms[len(ms)-1]
		pideEd.Content = fmt.Sprintf(notaCorrige, que) + notaEdicion
		if *corrigeDirecto {
			pideEd.Content = fmt.Sprintf(notaCorrigeBloques, que)
			if e != "termina" && e != "" && q.Acomodo == "" {
				pideEd.Content += notaEjemplos(e)
			}
			if strings.Contains(c.Mensajes[n].Content, "sprite(") {
				pideEd.Content += notaConservaSprites
			}
			if era3D {
				pideEd.Content += notaConserva3D
			}
		}
		ed := append(append([]*mensaje{}, ms[:len(ms)-1]...), &pideEd)
		corrige := corrigeHTML
		if q.Termina || q.Acomodo != "" || q.Juega != "" {
			corrige = corrigePiensa
		}
		t0 := time.Now()
		if t, e := corrige(ed, 2048); e == nil {
			bloques = strings.Join(reBloqueEd.FindAllString(t, -1), "\n")
			if cod, ok := aplicaBloques(r[1], t); ok {
				modo = "bloques"
				nuevo = strings.TrimSpace(explicaBreve(t) + "\n\n```html\n" + cod + "```")
				log.Printf("corrige simulacion: bloques (%d) en %.1f s, %d tokens", len(reBloqueEd.FindAllString(t, -1)), time.Since(t0).Seconds(), tokens(t))
			} else if *corrigeDirecto && reCerrado.MatchString(t) && !strings.Contains(t, "<<<<<<<") { // la escribio completa de todos modos: se usa, no se pide otra vez
				nuevo, modo = t, "completa"
				log.Printf("corrige simulacion: completa en el intento por bloques, se usa (%.1f s, %d tokens)", time.Since(t0).Seconds(), tokens(t))
			} else {
				log.Printf("corrige simulacion: bloques NO encajan (%d bloques) en %.1f s: reescribe; %s", len(reBloqueEd.FindAllString(t, -1)), time.Since(t0).Seconds(), deTexto(t))
			}
		}
	}
	if nuevo == "" {
		t0 := time.Now()
		nuevo, err = corrigeHTML(ms, max(1024, min(MaxTokensCodigo, ContextoMax-usa-512)))
		modo = "reescrita"
		log.Printf("corrige simulacion: reescrita en %.1f s, %d tokens (%v)", time.Since(t0).Seconds(), tokens(nuevo), err)
	}
	ok := err == nil && reBloqueHTM.MatchString(nuevo)
	if ok && otroJuego(c.Mensajes[n].Content, nuevo) {
		ok, modo = false, modo+" (otro juego)"
	}
	if ok && era3D && !reTHREE.MatchString(nuevo) { // 3D siempre 3D: se queda la escena como estaba
		ok, modo = false, modo+" (perdio el 3D)"
	}
	if !ok {
		modo += " (fallo)"
	}
	registra("correcciones-"+time.Now().Format("2006-01-02")+".jsonl", map[string]any{"cliente": cli, "conversacion": q.Conversacion, "rev": q.Rev,
		"tipo": tipoFallo(e, q.Acomodo, que), "error": recorta(e, 600), "acomodo": recorta(q.Acomodo, 400), "juega": recorta(q.Juega, 300), "modo": modo, "s": time.Since(t00).Round(100 * time.Millisecond).Seconds(),
		"bloques": corta(bloques, 4000)})
	if !ok {
		jsonResp(w, 502, map[string]string{"error": "no se pudo corregir"})
		return
	}
	c.Mensajes[n] = &mensaje{Role: "assistant", Content: nuevo, tokens: tokens(nuevo), uid: c.Mensajes[n].uid}
	c.guarda()
	jsonResp(w, 200, map[string]any{"texto": nuevo, "barra": c.barra()})
}

var loraCodigo = flag.Int("lora_codigo", -1, "id del LoRA de herramientas en el llama-server del chat, para pedidos de codigo y simulaciones (-1: sin LoRA)")

var escalaIdentidad = flag.Float64("lora_identidad_escala", 0.3, "fuerza del LoRA de identidad (0-1)")

var loraIdentidad = flag.Int("lora_identidad", -1, "id del LoRA de identidad en el llama-server del chat: va en todo el chat salvo pedidos de codigo (-1: sin LoRA)")

func conLora(q map[string]any, mensajes []*mensaje) {
	if len(mensajes) == 0 || chatBonsai {
		return
	}
	if u := mensajes[len(mensajes)-1]; *loraCodigo >= 0 && u.Role == "user" && reCodigoLargo.MatchString(u.Content) {
		q["lora"] = []map[string]any{{"id": *loraCodigo, "scale": 1.0}}
	} else if *loraIdentidad >= 0 {
		q["lora"] = []map[string]any{{"id": *loraIdentidad, "scale": *escalaIdentidad}}
	}
}

func ciclado(t string) bool {
	if len(t) < 2500 {
		return false
	}
	if strings.Count(t, t[len(t)-300:]) >= 3 { // un párrafo o una carta entera, otra vez y otra vez
		return true
	}
	w := t[len(t)-2000:]
	var b bytes.Buffer
	z, _ := flate.NewWriter(&b, flate.DefaultCompression)
	z.Write([]byte(w))
	z.Close()
	return float64(b.Len()) < 0.12*float64(len(w))
}

const notaSinCiclos = "\n\n[Tu respuesta anterior se quedo repitiendo lo mismo una y otra vez. Escribela de nuevo, completa y mas corta: " +
	"sin repetir lineas parecidas (usa arreglos y ciclos for) y sin inventar variables de mas.]"

func pedidoDelJuego(ms []*mensaje, n int, ultimo string) string {
	origen := ultimo
	for i := n; i >= 0; i-- {
		if ms[i].Role == "assistant" && !reHTMLBloque.MatchString(ms[i].Content) {
			break
		}
		if ms[i].Role == "user" {
			origen = ms[i].Content
		}
	}
	return origen
}

// otroJuego: la correccion cambio casi todos los dibujos (sprite("...")): ya no es el mismo juego, se descarta y queda el de antes
func otroJuego(antes, despues string) bool {
	nombres := func(t string) map[string]bool {
		m := map[string]bool{}
		for _, x := range reSpriteLit.FindAllStringSubmatch(t, -1) {
			m[strings.ToLower(x[1]+x[2]+x[3])] = true
		}
		return m
	}
	a, d := nombres(antes), nombres(despues)
	if len(a) < 2 {
		return false // sin dibujos que comparar
	}
	n := 0
	for k := range a {
		if d[k] {
			n++
		}
	}
	return n*2 < len(a) // conserva menos de la mitad
}
