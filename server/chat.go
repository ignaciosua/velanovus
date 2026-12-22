// Flujo principal del chat SSE, ejecucion de herramientas, consultas al trabajador y manejo de conversaciones (extraido de api/main.go).
package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"regexp"
	"slices"
	"sort"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"time"
)

func chat(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Conversacion, Mensaje, Idioma string
		Zona                          string // zona horaria del navegador (Intl): la hora que se le da al chat
		Ciudad                        string
		Voz                           bool // la UI en modo voz (microfono continuo)
		Dirigido                      bool
		Notas                         bool
		Tutor                         bool
		Razonar                       *bool // sin decirlo, razona
		MaxTokens                     int   `json:"max_tokens"`
		Archivos                      []int
		Dibujo                        string
		Origen                        string
	}
	cli := cliente(r)
	idMsg := nuevoID()
	var subidas []subida
	if strings.HasPrefix(r.Header.Get("Content-Type"), "multipart/") { // con adjuntos (o desde un formulario)
		r.Body = http.MaxBytesReader(w, r.Body, 415<<20)
		if err := r.ParseMultipartForm(32 << 20); err != nil {
			jsonResp(w, 400, map[string]string{"error": err.Error()})
			return
		}
		if r.MultipartForm != nil {
			defer r.MultipartForm.RemoveAll()
		}
		q.Conversacion, q.Mensaje, q.Idioma, q.Voz, q.Dirigido = r.FormValue("conversacion"), r.FormValue("mensaje"), r.FormValue("idioma"), r.FormValue("voz") == "1", r.FormValue("dirigido") == "1"
		q.Ciudad = r.FormValue("ciudad")
		q.Zona, q.Origen, q.Tutor = r.FormValue("zona"), r.FormValue("origen"), r.FormValue("tutor") == "1"
		if v := r.FormValue("razonar"); v != "" {
			si := v == "1"
			q.Razonar = &si
		}
		q.Notas = r.FormValue("notas") == "1"
		fmt.Sscan(r.FormValue("max_tokens"), &q.MaxTokens)
		for _, x := range strings.Split(r.FormValue("archivos"), ",") {
			if n, err := strconv.Atoi(strings.TrimSpace(x)); err == nil {
				q.Archivos = append(q.Archivos, n)
			}
		}
		var code int
		var err error
		if subidas, code, err = guardaAdjuntos(r, cli, idMsg); err != nil {
			jsonResp(w, code, map[string]string{"error": paraUsuario(err.Error())})
			return
		}
	} else if json.NewDecoder(io.LimitReader(r.Body, 1<<20)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "JSON invalido"})
		return
	}
	if strings.TrimSpace(q.Mensaje) == "" {
		jsonResp(w, 400, map[string]string{"error": "falta mensaje"})
		return
	}
	if len(q.Mensaje) > MensajeMax {
		jsonResp(w, 413, map[string]string{"error": fmt.Sprintf("mensaje de mas de %d caracteres: adjuntalo como documento", MensajeMax)})
		return
	}
	piensa := chatPiensa
	if q.Razonar != nil {
		piensa = *q.Razonar
	}
	porDefecto := q.MaxTokens <= 0
	if q.MaxTokens <= 0 { // por defecto 1024; una pagina, simulacion o juego necesita mas (con 1024 los juegos salian cortados a la mitad y no corrian)
		q.MaxTokens = 1024
		if reCodigoLargo.MatchString(q.Mensaje) || reMonografia.MatchString(q.Mensaje) { // una monografia de 1,500 palabras no cabe en 1024
			q.MaxTokens = MaxTokensCodigo
		}
	}
	q.MaxTokens = min(q.MaxTokens, MaxTokensCodigo, ContextoMax-tokSistema-512)
	convsMu.Lock()
	c := convs[q.Conversacion]
	if c == nil || c.Cliente != cli {
		c = &conversacion{ID: nuevoID(), Cliente: cli}
		convs[c.ID] = c
		convsMu.Unlock()
		c.Memoria = textoMemoria(cli)
	} else {
		convsMu.Unlock()
	}
	c.mu.Lock() // una conversacion responde de una en una
	defer c.mu.Unlock()
	c.usado = time.Now()
	if q.MaxTokens == 1024 && c.ultimaConCodigo() {
		q.MaxTokens = MaxTokensCodigo
	}
	c.Turnos++
	if q.Idioma == "en" || q.Idioma == "es" {
		c.Idioma = q.Idioma
	}
	if c.Titulo == "" {
		c.amu.Lock()
		c.Titulo = recorta(q.Mensaje, 60)
		c.amu.Unlock()
	}
	ctx, cancela := context.WithCancelCause(context.WithoutCancel(r.Context()))
	detenciones.Store(c.ID, cancela)
	defer func() { detenciones.Delete(c.ID); cancela(nil) }()
	s := nuevoSSE(w)
	s.bit = &bitacora{cliente: cli, conv: c.ID, mensaje: q.Mensaje, t0: time.Now(), voz: q.Voz, origen: origenValido(q.Origen)}
	for _, sb := range subidas {
		s.bit.adjuntos = append(s.bit.adjuntos, "subido: "+sb.nombre)
	}
	for _, a := range c.porNumero(q.Archivos) {
		s.bit.adjuntos = append(s.bit.adjuntos, fmt.Sprintf("#%d %s", a.N, a.Nombre))
	}
	defer func() { // el turno queda registrado pase lo que pase (con error y contexto si fallo; un panic tambien)
		if p := recover(); p != nil {
			s.bit.err = fmt.Sprint("panic: ", p)
			s.bit.escribe(c, false)
			c.guarda()
			panic(p)
		}
		if !c.vigente() {
			c.descartaTardio()
			return
		}
		s.bit.escribe(c, errors.Is(context.Cause(ctx), errDetenido))
		c.guarda() // en disco: sobrevive a un reinicio (persistencia.go)
	}()
	s.evento("conversacion", map[string]string{"id": c.ID})
	if webAPI != "" { // Velanovus Web: solo el texto sale de esta computadora (web.go)
		if len(subidas) > 0 || len(q.Archivos) > 0 {
			s.evento("error", map[string]string{"error": "Conectado a Velanovus Web: los archivos no se mandan a velanovus.com. Escribe el mensaje sin adjuntos."})
			return
		}
		chatWeb(ctx, s, c, q.Mensaje, piensa, q.MaxTokens)
		return
	}
	t0 := time.Now()
	var fallo decision
	fallido := ""
	usados := c.porNumero(q.Archivos)
	rsSub := make([]string, len(subidas))
	for i, sb := range subidas {
		rsSub[i] = sb.ruta
	}
	esProblema := len(q.Archivos) == 0 && pideProblemaFoto(q.Mensaje, q.Tutor, rsSub)
	for _, sb := range subidas {
		a := c.agrega(sb.ruta, sb.nombre, "subido")
		if !esProblema {
			describeSubida(cli, a)
		}
		usados = append(usados, a)
	}
	leido := ""
	if esProblema {
		s.evento("archivos", c.archivos())
		s.evento("estado", map[string]string{"estado": "📷 leyendo tu problema…"})
		if leido = leeProblema(cli, rsSub); leido != "" {
			usados = nil
			for _, r := range rsSub {
				anotaDescProblema(r, leido)
			}
		} else {
			for _, a := range usados {
				describeSubida(cli, a) // no se pudo leer: el camino de siempre
			}
		}
	}
	if img := imagenDe(usados); !esProblema && pideObjeto3D(q.Mensaje, img != "") {
		if len(usados) > 0 {
			s.evento("archivos", c.archivos())
		}
		d, err := objeto3d(s, cli, q.Mensaje, img)
		if err != nil {
			s.evento("error", map[string]string{"error": err.Error()})
			return
		}
		muestraTarea(s, c, q.Mensaje, q.Mensaje, usados, d, t0, q.Voz)
		return
	}
	if len(usados) > 0 {
		s.evento("archivos", c.archivos())
		var rutas []string
		for _, a := range usados {
			rutas = append(rutas, a.ruta)
		}
		d := consulta(ctx, cli, idMsg, q.Mensaje, "", rutas, true, false, func(p string) {
			s.conPlan = true
			s.evento("estado", map[string]any{"estado": "usando expertos", "plan": p})
		})
		s.bit.colaMs += d.espera.Milliseconds()
		if ctx.Err() != nil {
			return
		}
		if d.err != nil {
			s.evento("error", map[string]string{"error": "trabajador no disponible: " + d.err.Error()})
			return
		}
		if !d.charla {
			if fallido = problema(d); fallido == "" {
				muestraTarea(s, c, q.Mensaje, q.Mensaje, usados, d, t0, q.Voz)
				return
			}
			fallo = d
			s.evento("entendido", map[string]any{"peticion": q.Mensaje, "archivos": nombresDe(usados)})
			s.bit.fallo(d, fallido)
		}
	}
	select { // lugar en llama-server
	case chats <- struct{}{}:
	default:
		s.evento("estado", map[string]string{"estado": "en cola: los 32 lugares del chat estan ocupados"})
		t := time.Now()
		select {
		case chats <- struct{}{}:
			s.bit.colaMs += time.Since(t).Milliseconds()
		case <-ctx.Done():
			return
		}
	}
	defer func() { <-chats }()
	if n := enChat.Add(1) - int32(*lugaresChat); n > 0 {
		s.evento("estado", map[string]any{"estado": "en fila", "fila": n})
	}
	defer enChat.Add(-1)
	if leido != "" {
		c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: conFotoProblema(q.Mensaje, leido), tokens: tokens(conFotoProblema(q.Mensaje, leido))})
	} else {
		c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: q.Mensaje, tokens: tokens(q.Mensaje)})
	}
	if c.uso()+q.MaxTokens >= ContextoMax {
		s.evento("estado", map[string]string{"estado": map[bool]string{false: "compactando: resumiendo lo mas viejo", true: "compactando: lo mas viejo pasa a la memoria del chat"}[*memChat]})
		if err := c.compacta(); err != nil {
			s.evento("error", map[string]string{"error": err.Error()})
			return
		}
		for c.uso()+q.MaxTokens >= ContextoMax && q.MaxTokens > 128 { // un solo mensaje enorme: menos espacio para responder
			q.MaxTokens /= 2
		}
	}
	if porDefecto {
		q.MaxTokens = max(q.MaxTokens, min(MaxTokensCodigo, ContextoMax-c.uso()-512))
	}
	cortes, ciclos, notaExtra := 0, 0, ""
	soloMarcas, vacioReint := false, false
	herr, otraVez, reintento := len(usados) == 0 && !pideHTML(q.Mensaje), false, false
	if fallido != "" {
		c.Mensajes = append(c.Mensajes, intento(q.Mensaje, fallo, fallido, usados)[1:]...)
		herr, reintento = true, true
		s.evento("estado", map[string]any{"estado": map[bool]string{true: "no encontraron nada: te lo digo", false: "hubo un error: reviso que paso"}[fallido == "vacio"], "plan": fallo.res["plan"]})
	}
	var txt strings.Builder
	var primero time.Duration
	var errFlujo error
	n := 0
	notaSp, planSp, sinSp, sin3 := notaDeSprites(c, q.Mensaje), "", false, false
	var ids3 []string // los modelos 3D del plan (para ver si los uso)
	api := strings.HasPrefix(cli, prefijoAPI)
	if api {
		notaSp = ""
	}
	var nombresSp []string
	reglasSp := ""
	art, edita := c.archivoAEditar(q.Mensaje)
	if edita {
		herr = false
	} else if art, edita = c.ultimoArtefacto(); edita && (piezaNueva(q.Mensaje) || reMonografia.MatchString(q.Mensaje) || art.prosa && !pideEditarProsa(q.Mensaje) || !art.prosa && noEsEdicion(q.Mensaje, len(q.Archivos)+len(subidas) > 0) || a3D(q.Mensaje, art.base)) {
		art, edita = artefacto{}, false
	}
	base, ocultos, guardado := art.base, false, false
	if edita && notaSp != "" && !(reOrden.MatchString(q.Mensaje) && regexHTML(q.Mensaje)) {
		notaSp = notaSprites // ni pixel art otra vez: la nota del plan empujaba a reescribir la pagina completa (1,702 tokens); basta saber que sprite() existe
	}
	if !api && edita && reTHREE.MatchString(art.base) && strings.Contains(art.base, "modelo(") {
		notaSp = ""
		if reAgrega3.MatchString(q.Mensaje) && cargaCat3d() == nil {
			s.evento("estado", map[string]string{"estado": "🧊 eligiendo los modelos 3D…"})
			notaSp, _ = planeaModelos(q.Mensaje, cli, generaEscena3d())
		}
	}
	if !api && edita && reTHREE.MatchString(art.base) && reEfecto3d.MatchString(q.Mensaje) {
		notaSp += notaEfectos()
	}
	receta := ""
	if !edita && pideHTML(q.Mensaje) {
		receta = recetaJuego(q.Mensaje)
	}
	pide3 := conTema3D(q.Mensaje, c.Mensajes)
	tres := !api && !edita && reTres.MatchString(q.Mensaje) && (pideHTML(q.Mensaje) || pide3 != q.Mensaje) && cargaCat3d() == nil
	if tres {
		s.evento("estado", map[string]string{"estado": "🧊 eligiendo los modelos 3D…"})
		plan, ids := planeaModelos(pide3+receta, cli, generaEscena3d())
		ids3 = ids
		if slices.ContainsFunc(ids, func(id string) bool { return strings.HasPrefix(id, "gen-") }) {
			s.evento("estado", map[string]string{"estado": "🧊 creando modelos 3D a la medida…"})
		}
		v := "tercera"
		if *usaVistas {
			v = vistaJuego(pide3)
		}
		s.evento("vista", map[string]string{"vista": v})
		notaSp = nota3D + notaEfectos() + notaVista(v) + plan
		if len(ids) > 0 {
			s.evento("estado", map[string]string{"estado": "🧊 modelos: " + strings.Join(ids, ", ")})
		}
	} else if notaSp != "" && notaSp != notaSprites {
		s.evento("estado", map[string]string{"estado": "🎨 eligiendo los sprites…"})
		if plan, nombres := planeaSprites(q.Mensaje + receta); plan != "" {
			notaSp, planSp, nombresSp = notaSp+plan, plan, nombres
			reglas := ""
			if *acomodo {
				v := map[bool]string{true: "arriba", false: "lateral"}[reArriba.MatchString(q.Mensaje)]
				if *usaVistas {
					v = vistaJuego(q.Mensaje)
				}
				reglas = notaVista(v)
				s.evento("vista", map[string]string{"vista": v})
				sinSp = v == "diagrama"
			}
			notaSp, reglasSp = notaSp+reglas, reglas
			s.evento("estado", map[string]string{"estado": "🎨 sprites: " + strings.Join(nombres, ", ")})
			if *planJuego {
				s.evento("estado", map[string]string{"estado": "📝 planeando el juego…"})
				notaSp += planeaJuego(q.Mensaje, nombres, reglas)
			}
		}
	}
	notaSon := map[bool]string{false: notaSonidosPara(q.Mensaje, edita, art.base)}[api]
	notaV := ""
	if v := vistaSinLLM(q.Mensaje); !tres && !edita && reglasSp == "" && *acomodo && *usaVistas && pideHTML(q.Mensaje) && (v == "diagrama" || v == "isometrica") {
		notaV = notaVista(v)
		s.evento("vista", map[string]string{"vista": v})
	}
	notaR := ""
	if !edita && !tres && reJS.MatchString(q.Mensaje) && !pideHTML(q.Mensaje) {
		notaR = recetasPara(q.Mensaje, "js", 3)
	}
	notaC := notaCrisis(q.Mensaje, c.Idioma)
	polemica := false
	notaW := ""
	autoExacta := false
	if piensa && !q.Tutor && !q.Voz && !edita && !tres && *razonaExactas && (leido != "" || len(q.Archivos)+len(subidas) == 0 && esExacta(q.Mensaje)) {
		autoExacta = true // la resuelve él, sin expertos
	}
	if piensa {
		s.evento("razona", map[string]bool{"auto": q.Razonar == nil})
	}
	if !edita && !tres {
		if preguntaEstaPagina(q.Mensaje) {
			notaW = notaEstaPagina
		} else {
			notaW = notaWiki(q.Mensaje, c.Idioma)
		}
		f := formatoPedido(q.Mensaje, len(q.Archivos)+len(subidas) > 0)
		if reMonografia.MatchString(q.Mensaje) && len(q.Archivos)+len(subidas) == 0 {
			if f = "pdf"; regexp.MustCompile(`(?i)\b(word|docx)\b`).MatchString(q.Mensaje) {
				f = "docx"
			}
			tema := temaMonografia(q.Mensaje, usuarioPrevios(c, 1))
			notaPlatica := ""
			if t, ok := temaDeLaPlatica(strings.TrimSpace(reRelleno.ReplaceAllString(reMonografia.ReplaceAllString(reSinTema.ReplaceAllString(tema, " "), " "), " ")), textosRecientes(c, 8)); ok {
				tema, notaPlatica = t, fmt.Sprintf(notaTemaPlatica, t)
			}
			ref := notaWikiTema(tema, c.Idioma) + notaPlatica
			if strings.Contains(ref, "Hechos con cifras") {
				s.evento("estado", map[string]string{"estado": "📚 reuniendo los hechos de los dos lados…"})
			}
			polemica = strings.Contains(ref, "Hechos con cifras")
			notaW = ref + hechosParejos(ref, completa) + notaMonografia
			s.evento("documento", map[string]string{"formato": f, "monografia": "1"})
			f = "" // ya va en el evento: sin la nota de documento normal
		} else if f != "" {
			notaW += notaDocumento(f)
			s.evento("documento", map[string]string{"formato": f})
		}
		if np := notaPieza(q.Mensaje); f == "" && np != "" && !reJS.MatchString(q.Mensaje) {
			notaW += np
		} else if f == "" && *infografias && reInfografia.MatchString(q.Mensaje) && !reJS.MatchString(q.Mensaje) {
			notaW += notaInfografiaPara(q.Mensaje)
		} else if f == "" && reMermaid.MatchString(q.Mensaje) && !reJS.MatchString(q.Mensaje) {
			notaW += notaDiagrama
		} else if f == "" && reGrafica.MatchString(q.Mensaje) && !reJS.MatchString(q.Mensaje) {
			notaW += notaGrafica
		}
	}
	notaN := ""
	if q.Notas {
		notaN = notaNotas(cli, q.Mensaje)
	}
	for {
		toks := make(chan string, 64)
		var ll *llamada
		finFlujo := make(chan struct{})
		lista := ""
		if herr {
			if leido == "" {
				lista = listaArchivos(c.archivos())
			}
			lista += recuerdos(cli, q.Mensaje, c.Memoria) + recuerdosChat(c, q.Mensaje)
		}
		if edita {
			if art.archivo != nil {
				lista += fmt.Sprintf("\n\n[Archivo #%d %s:\n```%s\n%s```]", art.archivo.N, art.archivo.Nombre, art.lang, art.base)
			}
			lista += notaEdicion
			if art.archivo == nil && q.Dibujo != "" && reEjecutable.MatchString(art.lang) {
				lista += notaDibujo(q.Dibujo)
			}
		} else if q.MaxTokens >= MaxTokensCodigo/2 && (reCodigoLargo.MatchString(q.Mensaje) || c.ultimaConCodigo()) {
			lista += notaCompacto
		}
		lista += notaExtra
		lista += receta + notaSp + notaSon + notaV + notaR + notaW + notaC + notaTutorConContexto(q.Tutor, q.Mensaje, c.Mensajes) + notaEscolarPara(esEscolar(cli))
		lista += notaHora(q.Zona, c.Idioma, time.Now()) + notaCiudad(q.Ciudad, c.Idioma) + notaN
		if otraVez || reintento && fallido == "vacio" || c.vozSinExpertos(q.Voz, q.Dirigido, q.Mensaje) {
			lista += notaSinExpertos
		}
		ctxF, cortaFlujo := context.WithCancel(ctx)
		ciclo := false
		go func() {
			ll, errFlujo = flujo(ctxF, c.todos(), q.MaxTokens, herr && !(otraVez && chatBonsai) && !autoExacta && leido == "", lista, toks, piensa)
			close(finFlujo)
		}()
		s.evento("barra", c.barra())
		for t := range toks {
			if n == 0 {
				primero = time.Since(t0)
			}
			n++
			if ciclo {
				continue // ya se corto: solo se vacia el canal
			}
			txt.WriteString(t)
			if n%64 == 0 && ciclado(txt.String()) {
				ciclo = true
				cortaFlujo()
				continue
			}
			if edita && strings.Contains(txt.String(), "<<<<<<<") { // los bloques no se muestran: al final llega el codigo completo ya editado
				if !ocultos {
					ocultos = true
					s.evento("estado", map[string]string{"estado": "✍️ aplicando cambios…"})
				}
				continue
			}
			s.evento("token", t)
		}
		<-finFlujo
		cortaFlujo()
		if ciclo && ctx.Err() == nil {
			errFlujo, ll = nil, nil
			if ciclos < 2 {
				ciclos++
				log.Printf("ciclo en la respuesta (%d tokens): otra vez", n)
				s.evento("reinicia", map[string]int{"intento": ciclos})
				s.evento("estado", map[string]string{"estado": "se quedó repitiendo lo mismo: lo vuelvo a escribir"})
				txt.Reset()
				n = 0
				notaExtra = notaSinCiclos
				if *planCiclo && !*planJuego && nombresSp != nil && ciclos == 1 {
					s.evento("estado", map[string]string{"estado": "📝 planeando el juego…"})
					notaExtra += planeaJuego(q.Mensaje, nombresSp, reglasSp)
				}
				continue
			}
		}
		if t := txt.String(); edita && ll == nil && errFlujo == nil && intentaBloques(t) {
			nuevo, ok := aplicaBloques(base, t)
			if !ok && ctx.Err() == nil { // un bloque no encaja o no cambia nada: se reescribe completo (como antes)
				edita, ocultos = false, false
				s.evento("reinicia", map[string]int{"intento": cortes + 1})
				s.evento("estado", map[string]string{"estado": "✍️ escribo la versión completa"})
				txt.Reset()
				n = 0
				continue
			}
			if ok {
				antes := explicaBreve(t)
				s.evento("cambios", map[string]any{"explica": antes, "bloques": cambiosDe(t)})
				txt.Reset()
				if art.archivo != nil {
					if a, err := c.guardaVersion(art.archivo, nuevo); err == nil {
						txt.WriteString(strings.TrimSpace(antes + guardadaComo(c.Idioma, a)))
						s.evento("archivos", c.archivos())
						guardado = true
					}
				} else {
					txt.WriteString(art.arma(antes, nuevo))
				}
				s.evento("reemplaza", map[string]string{"texto": txt.String()})
			}
		}
		if t := txt.String(); !edita && !soloMarcas && ll == nil && errFlujo == nil && ctx.Err() == nil && soloMarcaRota(t) {
			soloMarcas = true
			s.evento("reinicia", map[string]int{"intento": cortes + 1})
			s.evento("estado", map[string]string{"estado": "✍️ escribo la versión completa"})
			txt.Reset()
			n = 0
			notaExtra = notaSinMarcas
			continue
		}
		if ll == nil && errFlujo == nil && cortes < 2 && ctx.Err() == nil && strings.Count(txt.String(), "```")%2 == 1 {
			cortes++
			s.evento("reinicia", map[string]int{"intento": cortes})
			s.evento("estado", map[string]string{"estado": "el código se cortó: lo vuelvo a escribir más corto"})
			txt.Reset()
			n = 0
			if c.uso()+MaxTokensCodigo >= ContextoMax && len(c.Mensajes) > Conserva {
				c.compacta()
			}
			q.MaxTokens = max(1024, min(MaxTokensCodigo, ContextoMax-c.uso()-512))
			notaExtra = notaReintentoCorto
			continue
		}
		if t := txt.String(); tres && !sin3 && ll == nil && errFlujo == nil && ctx.Err() == nil && strings.Contains(t, "</html>") && sinModelos3D(t, ids3) {
			sin3 = true
			s.evento("reinicia", map[string]int{"intento": cortes + 1})
			if notaExtra = notaUsa3D; reTHREE.MatchString(t) {
				notaExtra = notaUsaModelos
				s.evento("estado", map[string]string{"estado": "🧊 no usó los modelos elegidos, la vuelvo a escribir con ellos"})
			} else {
				s.evento("estado", map[string]string{"estado": "🧊 salió en 2D, la vuelvo a escribir en 3D"})
			}
			txt.Reset()
			n = 0
			continue
		}
		if t := txt.String(); (planSp != "" || notaSp != "" && !edita && cargaBib() == nil) && !tres && !sinSp && ll == nil && errFlujo == nil && ctx.Err() == nil && strings.Contains(t, "</html>") && !strings.Contains(t, "sprite(") {
			sinSp = true
			s.evento("reinicia", map[string]int{"intento": cortes + 1})
			s.evento("estado", map[string]string{"estado": "🎨 no usó los sprites elegidos: lo vuelvo a escribir con ellos"})
			txt.Reset()
			n = 0
			notaExtra = notaUsaSprites
			continue
		}
		if ll == nil && errFlujo == nil && ctx.Err() == nil && strings.TrimSpace(txt.String()) == "" && !vacioReint {
			vacioReint, piensa = true, false // si se le acabó el espacio pensando, contesta directo
			otraVez = true
			txt.Reset()
			n = 0
			continue
		}
		if ll == nil || errFlujo != nil || otraVez {
			break
		}
		if reintento && fallido != "" { // segundo intento tras el error: se quitan la llamada fallida y su error (queda la que funcione)
			c.Mensajes, fallido = c.Mensajes[:len(c.Mensajes)-2], ""
		}
		yo := c.Mensajes[len(c.Mensajes)-1]
		c.Mensajes = c.Mensajes[:len(c.Mensajes)-1]
		rutas, nombres, pet := c.resuelve(numeros(ll.Archivos, c.archivos()), ll.Peticion, q.Mensaje)
		pet = peticionCompleta(pet, q.Mensaje)
		if pideVideoMonitos(q.Mensaje) && len(rutas) == 0 {
			pet = "Video: " + strings.TrimSpace(q.Mensaje)
		} else if pideCancion(q.Mensaje) && len(rutas) == 0 {
			pet = strings.TrimSpace(q.Mensaje)
		}
		rutas, nombres = c.conCancion(q.Mensaje, rutas, nombres)
		pet, rutas, nombres = c.conReferente(pet, rutas, nombres) // "léelo en voz alta" sin el texto: el ultimo texto de la conversacion
		s.evento("entendido", map[string]any{"peticion": pet, "archivos": nombres})
		d := consulta(ctx, cli, idMsg, sinNombres(pet, nombres), q.Mensaje, rutas, false, true, func(p string) {
			s.conPlan = true
			s.evento("estado", map[string]any{"estado": "usando expertos", "plan": p})
		}) // el mensaje: si el texto venia pegado en el (sin archivo), el trabajador lo usa de adjunto
		s.bit.colaMs += d.espera.Milliseconds()
		if ctx.Err() != nil {
			return
		}
		if d.err != nil {
			s.evento("error", map[string]string{"error": "trabajador no disponible: " + d.err.Error()})
			return
		}
		if !d.charla {
			if p := problema(d); p != "" && !reintento {
				c.Mensajes = append(c.Mensajes, yo)
				c.Mensajes = append(c.Mensajes, intento(pet, d, p, c.porNombre(nombres))[1:]...)
				fallido, reintento, herr = p, true, true
				s.bit.fallo(d, p)
				s.evento("estado", map[string]any{"estado": map[bool]string{true: "no encontraron nada: te lo digo", false: "hubo un error: reviso que paso"}[p == "vacio"], "plan": d.res["plan"]})
				continue
			}
			muestraTarea(s, c, q.Mensaje, pet, c.porNombre(nombres), d, t0, q.Voz)
			return
		}
		c.Mensajes, otraVez = append(c.Mensajes, yo), true
		s.evento("estado", map[string]string{"estado": "lo contesto yo"})
	}
	if ctx.Err() != nil || (errFlujo != nil && n == 0) {
		c.Mensajes = c.Mensajes[:len(c.Mensajes)-1]
		if errFlujo != nil && ctx.Err() == nil {
			s.evento("error", map[string]string{"error": errFlujo.Error()})
		}
		return
	}
	resp_ := strings.TrimSpace(txt.String())
	if art.archivo != nil && !guardado { // archivo: si lo reescribio completo (sin bloques), esa version tambien se guarda como archivo nuevo
		var mejor []string
		for _, b := range reBloqueCod.FindAllStringSubmatch(resp_, -1) {
			if len(b[2]) > len(mejor) {
				mejor = b
			}
		}
		if mejor != nil && strings.TrimSpace(mejor[2]) != strings.TrimSpace(art.base) {
			if a, err := c.guardaVersion(art.archivo, mejor[2]); err == nil {
				aviso := guardadaComo(c.Idioma, a)
				s.evento("token", aviso)
				s.evento("archivos", c.archivos())
				resp_ += aviso
			}
		}
	}
	if strings.Count(resp_, "```")%2 == 1 {
		aviso := "\n```\n\n" + avisoCortado
		if c.Idioma == "en" {
			aviso = "\n```\n\n" + avisoCortadoEN
		}
		s.evento("token", aviso)
		resp_ += aviso
	}
	mid := nuevoMid()
	var voto map[string]any
	if !edita && reJS.MatchString(q.Mensaje) && reBloqueJS.MatchString(resp_) {
		if a := conAlias(q.Mensaje, resp_); a != resp_ {
			resp_ = a
			s.evento("reemplaza", map[string]string{"texto": resp_})
		}
	}
	if !edita && *carteles && *revisaCarteles && *infografias && reInfografia.MatchString(q.Mensaje) && reCartelResp.MatchString(resp_) {
		s.evento("estado", map[string]string{"estado": "🧐 revisando la infografía…"})
		if r := revisaCartel(q.Mensaje, resp_, completa); r != resp_ {
			resp_ = r
			s.evento("reemplaza", map[string]string{"texto": resp_})
		}
	}
	if !edita && polemica {
		s.evento("estado", map[string]string{"estado": "⚖️ revisando que quede parejo…"})
		if r := equilibra(resp_, completa); r != resp_ {
			resp_ = r
			s.evento("reemplaza", map[string]string{"texto": resp_})
		}
	}
	if !edita && notaPieza(q.Mensaje) == notaSitio {
		if r := sinVelanovus(q.Mensaje, resp_, completa); r != resp_ {
			resp_ = r
			s.evento("reemplaza", map[string]string{"texto": resp_})
		}
	}
	if !edita && *revisaClaves && reHojaResp.MatchString(resp_) {
		s.evento("estado", map[string]string{"estado": "🧐 revisando la clave…"})
		if r := revisaClave(q.Mensaje, resp_, completaPiensa); r != resp_ {
			resp_ = r
			s.evento("reemplaza", map[string]string{"texto": resp_})
		}
	}
	if !edita && !tres && pideVotoJS(q.Mensaje, resp_) {
		s.evento("estado", map[string]string{"estado": "🗳️ probando otras versiones…"})
		ms := append([]*mensaje{}, c.todos()...)
		u := *ms[len(ms)-1]
		u.Content += notaHora(q.Zona, c.Idioma, time.Now())
		ms[len(ms)-1] = &u
		vs, ll := versionesJS(ms, q.Mensaje, resp_, *votoJS, max(1024, min(q.MaxTokens, MaxTokensCodigo)))
		if len(ll) > 0 {
			sin := make([]bool, len(vs))
			for i, v := range vs {
				sin[i] = v == "" || len(faltanNombres(q.Mensaje, codigoJS(v))) > 0
			}
			votos.Store(mid, vs)
			voto = map[string]any{"versiones": vs, "llamadas": ll, "descarta": sin}
			resp_ = vs[0]
		}
	}
	if !edita && !tres && pideArnes(q.Mensaje, resp_) {
		s.evento("arnes", map[string]string{"pedido": q.Mensaje})
	}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "assistant", Content: resp_, tokens: tokens(resp_), uid: mid})
	if voto != nil {
		s.evento("voto", voto)
	}
	s.evento("fin", map[string]any{"mid": mid, "barra": c.barra(), "primer_token_ms": primero.Milliseconds(), "total_ms": time.Since(t0).Milliseconds(), "tokens": n})
}

// problema: "" si el resultado sirve; "vacio" si no trae nada; si no, el error (de todo el resultado o de todos sus elementos)
func problema(d decision) string {
	if d.res == nil {
		return ""
	}
	if e, ok := d.res["error"].(string); ok && e != "" {
		return e
	}
	var errs []string
	var anda func(v any) (vacio bool)
	anda = func(v any) bool {
		switch x := v.(type) {
		case nil:
			return true
		case string:
			if strings.HasPrefix(strings.TrimSpace(x), "error:") {
				errs = append(errs, strings.TrimSpace(x))
				return false
			}
			return strings.TrimSpace(x) == ""
		case []any:
			for _, y := range x {
				if !anda(y) {
					return false
				}
			}
			return true
		case map[string]any:
			if e, ok := x["error"].(string); ok {
				errs = append(errs, e)
				return false
			}
			return len(x) == 0
		}
		return false
	}
	r, ok := d.res["respuesta"]
	if !ok {
		return ""
	}
	if anda(r) {
		return "vacio"
	}
	if l, ok := r.([]any); ok && len(errs) > 0 && len(errs) == len(l) || len(errs) > 0 && !ok {
		return strings.Join(errs, "; ")
	}
	if _, es := r.(map[string]any); es && len(errs) > 0 {
		return strings.Join(errs, "; ")
	}
	return ""
}

func intento(peticion string, d decision, p string, usados []*archivoConv) []*mensaje {
	var adj []int
	for _, a := range usados {
		adj = append(adj, a.N)
	}
	args, _ := json.Marshal(map[string]any{"peticion": peticion, "archivos": adj})
	id := "t" + nuevoID()
	t := fmt.Sprintf("[Use expertos: %s] ERROR: %s\n(Revisa que paso. Si se puede hacer de otra forma, vuelve a llamar usar_expertos con la peticion corregida: "+
		"otros archivos, el dato que faltaba o mejor redactada. Si no se puede, explicale al usuario en una o dos frases que paso y que puede hacer. No inventes un resultado.)",
		strings.ReplaceAll(strings.TrimSpace(fmt.Sprint(d.res["plan"])), "\n", "; "), recorta(paraUsuario(p), 600))
	if p == "vacio" {
		t = fmt.Sprintf("[Use expertos: %s] Resultado: (vacio: no encontraron nada)\n(Dile al usuario en una frase que no se encontro nada, por ejemplo ningun objeto o ningun texto, y si sirve que puede intentar. No digas que hay en el archivo: no lo has visto.)",
			strings.ReplaceAll(strings.TrimSpace(fmt.Sprint(d.res["plan"])), "\n", "; "))
	}
	return []*mensaje{{Role: "user", Content: peticion, tokens: tokens(peticion)},
		{Role: "assistant", ToolCalls: []any{map[string]any{"id": id, "type": "function", "function": map[string]any{"name": "usar_expertos", "arguments": string(args)}}}, tokens: tokens(string(args)) + 8},
		{Role: "tool", ToolCallID: id, Content: t, tokens: tokens(t)}}
}

func nombresDe(as []*archivoConv) (r []string) {
	for _, a := range as {
		r = append(r, a.Nombre)
	}
	return
}

func (c *conversacion) vozSinExpertos(voz, dirigido bool, m string) bool {
	return voz && !dirigido && !pideAlgo(m) && !c.preguntoIA() && !c.sigueExpertos()
}

func (c *conversacion) sigueExpertos() bool {
	vistoUsuario := false
	for i := len(c.Mensajes) - 1; i >= 0; i-- {
		switch c.Mensajes[i].Role {
		case "user":
			if vistoUsuario {
				return false
			}
			vistoUsuario = true
		case "tool":
			return vistoUsuario
		}
	}
	return false
}

func (c *conversacion) ultimaConCodigo() bool {
	for i := len(c.Mensajes) - 1; i >= 0; i-- {
		if m := c.Mensajes[i]; m.Role == "assistant" && !m.oculto && strings.TrimSpace(m.Content) != "" {
			return strings.Contains(m.Content, "```")
		}
	}
	return false
}

func (c *conversacion) preguntoIA() bool {
	for i := len(c.Mensajes) - 1; i >= 0; i-- {
		if m := c.Mensajes[i]; m.Role == "assistant" && !m.oculto && strings.TrimSpace(m.Content) != "" {
			return strings.HasSuffix(strings.TrimSpace(m.Content), "?")
		}
	}
	return false
}

const notaSinExpertos = "\n\n[Los expertos no tienen nada que hacer con esto: contestalo tu directamente con lo que sabes y con la conversacion, sin usar_expertos. " +
	"Si piden una grafica, simulacion, juego o pagina, escribela tu en un bloque ```html con los datos que dio el usuario (no se los vuelvas a pedir).]"

type llamada struct {
	Peticion string
	Archivos []any
}

func numeros(xs []any, as []*archivoConv) (r []int) {
	for _, x := range xs {
		switch v := x.(type) {
		case float64:
			r = append(r, int(v))
		case string:
			v = strings.TrimSpace(v)
			if n, err := strconv.Atoi(strings.TrimPrefix(v, "#")); err == nil {
				r = append(r, n)
				continue
			}
			for _, a := range as {
				if strings.EqualFold(a.Nombre, v) {
					r = append(r, a.N)
				}
			}
		}
	}
	return
}

var reHTML = regexp.MustCompile(`(?i)\b(3 ?d|tridimensional(es)?|simulaci[oó]n|simula(r|dor)?|animaci[oó]n|animad[oa]|(video|mini)?j(ue|eu|ie)g(o|uito|ito)s?|p[aá]gina|landing|gr[aá]fic[oa]|html|javascript|canvas|simulat(e|ion|or)s?|animat(e|ion|ed)s?|(mini|video)?(game|gmae|gaem)s?|platformer|(bar |line |pie )?(chart|graph)s?|web ?page|website|landing page|sitios? ?web|p[aá]ginas? de internet|(un|el|mi|una|a|an|my) (sitio|portafolio|portfolio|blog|tienda (en l[ií]nea|online)|online store|formulario))\b`)
var reNoHTML = regexp.MustCompile(`(?i)\b(imagen(es)?|foto|dibuj\w*|ilustra\w*|archivo|excel|pdf|documento|audio|video|noticias|clima|acciones|tipo de cambio|images?|photos?|pictures?|drawings?|illustrations?|files?|documents?|news|weather|stocks?|exchange rate)\b|#\d`)

var diasES = [...]string{"domingo", "lunes", "martes", "miercoles", "jueves", "viernes", "sabado"}
var mesesES = [...]string{"enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"}

func notaHora(zona, idioma string, t time.Time) string {
	loc, err := time.LoadLocation(zona)
	if zona == "" || len(zona) > 64 || err != nil {
		zona, loc = "America/Mexico_City", time.FixedZone("CST", -6*3600)
	}
	t = t.In(loc)
	if idioma == "en" {
		return fmt.Sprintf("\n\n[System clock, not written by the user: %s, %s, UTC%s]", t.Format("Monday, January 2, 2006, 3:04 PM"), zona, t.Format("-07:00"))
	}
	return fmt.Sprintf("\n\n[Reloj del sistema, no lo escribio el usuario: %s %d de %s de %d, %s, %s, UTC%s]", diasES[t.Weekday()], t.Day(), mesesES[t.Month()-1], t.Year(), t.Format("15:04"), zona, t.Format("-07:00"))
}

var reXML = regexp.MustCompile(`(?s)<parameter=peticion>\s*(.*?)\s*</parameter>`)

var reBotonLeer = regexp.MustCompile(`(?i)^\s*(l[eé]elo en voz alta|read it aloud):`)
var reCambiaDibujo = regexp.MustCompile(`(?i)^\s*((ahora|mejor|pero|y|no,?)\s+)*(que\s+([^.?!\n]{0,40}\s)?(sean?|est[eé]n?|tengan?|lleven?|salgan?|parezcan?|haya|se\s+vean?)\b|make\s+(it|the)\b)`)
var reUltimoDibujo = regexp.MustCompile(`#\d+ [^#]* \(imagen, (genera|mejora)_imagen[^#]*$`)

// cambiaDibujo: "que el faro sea azul" después de un dibujo es editarlo; sin esto el modelo a veces escribía una página HTML
func cambiaDibujo(ms []*mensaje, lista string) bool {
	m := ms[len(ms)-1].Content
	if len(m) > 160 || !reCambiaDibujo.MatchString(m) || !reUltimoDibujo.MatchString(lista) {
		return false
	}
	for _, x := range ms[1:] { // si en la charla hay una página, el cambio puede ser de ella
		if strings.Contains(x.Content, "```html") {
			return false
		}
	}
	return true
}

var reForzar = regexp.MustCompile(`(?i)\b(deriva(da|r)|integra(l|r)|antiderivada)\b`)

var reActual = regexp.MustCompile(`(?i)\b(tipo de cambio|a c[oó]mo (est[aá]|amaneci[oó]|va|anda|cerr[oó]) el (d[oó]lar|euro|yen)|precio del (d[oó]lar|euro)|cu[aá]ntos (pesos|d[oó]lares|euros) son|(precio|cotizaci[oó]n|a c[oó]mo est[aá]n?) (de )?(la |las )?acci[oó]n(es)?|en la bolsa)\b|\b(dame|darme|dime|decirme|cu[aá]les son|hay|[uú]ltimas|busca|lee|leerme|pidiendo|quiero|quisiera|ver)\b[^.?!\n]{0,20}\bnoticias\b|\bnoticias (de |del )?(hoy|d[ií]a)\b|\bacci[oó]n(es)? de (?-i:[A-Z])|\bqu[eé] pas[oó] hoy\b`)

var reForzarCodigo = regexp.MustCompile(`(?i)\b(ejecuta|ejecutar|ejec[uú]talo|corre|correr|c[oó]rrelo|run)\b[^.?!\n]{0,40}\b(c[oó]digo|script|python|programa)\b`)

var reNo = regexp.MustCompile(`(?i)\bno (tengo|puedo|cuento|me has|me es posible)\b|\bnecesito (usar|utilizar) (la herramienta|los expertos|usar_expertos)`)

const soyV = "soy velanovus"

var reNegativa = regexp.MustCompile(`(?is)^\s*(soy velanovus[.,;:]?\s*)?(no tengo|no puedo|lo siento|como (soy )?(un )?(modelo|asistente)|no me has|no cuento|lamentablemente|para poder|necesito usar).{0,400}(herramienta|usar_expertos|capacidad|acceso|archivo|audio|im[aá]gen|escuchar|ver |leer|en voz alta|reproducir|generar|analizar|tiempo real|en este momento|informaci[oó]n (actual|actualizada|reciente|espec[ií]fica))`)

type decision struct {
	espera time.Duration
	charla bool
	crudo  []byte
	res    map[string]any
	err    error
}

// consulta: el trabajador enruta el mensaje y ejecuta los expertos. Con chat, si el plan es solo conversacion devuelve charla = true sin ejecutar
// alPlan (opcional): antes de ejecutar, el trabajador da el plan (/plan, con el enrutamiento en cache: /tarea no enruta otra vez) y la UI
// muestra los pasos y cuanto suelen tardar; antes el plan solo llegaba al final
var pidePlan = true // las pruebas con trabajadores de imitacion lo apagan (TestMain); TestPlanAntes lo prueba

func consulta(ctx context.Context, cli, id, texto, mensaje string, adjuntos []string, chat, deChat bool, alPlan ...func(string)) decision {
	t0 := time.Now()
	select {
	case enTrab <- struct{}{}:
	case <-ctx.Done():
		return decision{err: ctx.Err()}
	}
	espera := time.Since(t0)
	defer func() { <-enTrab }()
	if ctx.Err() != nil {
		return decision{err: ctx.Err()}
	}
	q := map[string]any{"id": id, "cliente": cli, "texto": texto, "chat": chat, "nivel2": true}
	if len(adjuntos) > 0 {
		q["adjuntos"] = adjuntos
	}
	if mensaje != "" {
		q["mensaje"] = mensaje
	}
	if deChat {
		q["de_chat"] = true
	}
	b, _ := json.Marshal(q)
	if len(alPlan) > 0 && alPlan[0] != nil && pidePlan {
		if r, err := postCtx(ctx, *trabajador+"/plan", b); err == nil {
			var o struct {
				Plan   string
				Charla bool
			}
			if json.NewDecoder(r.Body).Decode(&o) == nil && o.Plan != "" && !o.Charla {
				alPlan[0](o.Plan)
			}
			r.Body.Close()
		}
	}
	if ctx.Err() != nil { // detenido mientras se pedia el plan
		return decision{err: ctx.Err()}
	}
	resp, err := postCtx(ctx, *trabajador+"/tarea", b)
	if err != nil {
		return decision{charla: true, err: err} // sin trabajador: al menos conversa
	}
	defer resp.Body.Close()
	d := decision{espera: espera}
	d.crudo, _ = io.ReadAll(resp.Body)
	if json.Unmarshal(d.crudo, &d.res) != nil || d.res["charla"] == true {
		d.charla = true
	}
	return d
}

// muestraTarea: el resultado de los expertos va al chat y al historial (texto corto; archivos con su numero para seguir usandolos)
func muestraTarea(s *sse, c *conversacion, texto, peticion string, usados []*archivoConv, d decision, t0 time.Time, voz bool) {
	if !s.conPlan {
		s.evento("estado", map[string]string{"estado": "usando expertos"})
	}
	if d.res != nil {
		generalLugar(texto, idiomaDe(texto, c.Idioma), d.res) // lugares: parrafo general de Bonsai encima de los datos (lugares.go)
	}
	nuevos := c.registraResultado(d.res, nombresDe(usados)...)
	vista := json.RawMessage(d.crudo)
	if d.res != nil {
		vista, _ = json.Marshal(d.res) // con los numeros de los archivos nuevos
	}
	s.evento("resultado", vista)
	if d.res != nil {
		limpiaErrores(d.res)
		vista, _ = json.Marshal(d.res)
	} else {
		vista = limpiaJSON(vista)
	}
	u := texto
	var adj []int
	if len(usados) > 0 {
		var p []string
		for _, a := range usados {
			p = append(p, fmt.Sprintf("#%d %s", a.N, a.Nombre))
			adj = append(adj, a.N)
		}
		u += "\n[archivos: " + strings.Join(p, ", ") + "]"
	}
	a := resumenResultado(d.res)
	mid := nuevoMid()
	args, _ := json.Marshal(map[string]any{"peticion": peticion, "archivos": adj})
	idLl := "t" + nuevoID()
	llamadaH := []any{map[string]any{"id": idLl, "type": "function", "function": map[string]any{"name": "usar_expertos", "arguments": string(args)}}}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: u, tokens: tokens(u), adj: adj},
		&mensaje{Role: "assistant", ToolCalls: llamadaH, tokens: tokens(string(args)) + 8},
		&mensaje{Role: "tool", ToolCallID: idLl, Content: a, tokens: tokens(a), vista: vista, uid: mid},
		&mensaje{Role: "assistant", Content: "Listo.", tokens: 6, oculto: true})
	for c.uso() >= ContextoMax && len(c.Mensajes) > Conserva { // un resultado enorme: se compacta igual que el chat
		if c.compacta() != nil {
			break
		}
	}
	var ns []int
	for _, a := range nuevos {
		ns = append(ns, a.N)
	}
	s.evento("fin", map[string]any{"mid": mid, "barra": c.barra(), "total_ms": time.Since(t0).Milliseconds(), "plan": d.res["plan"], "archivos": c.archivos(), "nuevos": ns})
	if voz && d.res != nil { // modo voz: el resultado ya esta en pantalla; se dice un mini resumen (antes solo "Listo, te deje el resultado en el chat")
		ia := idiomaDe(texto, c.Idioma)                         // el idioma en que hablo, no el de la pagina
		if n := resumenNoticias(d.res); n != "" && ia == "es" { // noticias: el resumen completo, sin las fuentes (viene en espanol)
			s.evento("dicho", n)
		} else if n := resumenAcciones(d.res); n != "" && ia == "es" {
			s.evento("dicho", n)
		} else if n := dichoExperto(d.res); n != "" && ia == "es" {
			s.evento("dicho", n)
		} else if t := dichoVoz(ia, peticion, a); t != "" {
			s.evento("dicho", t)
		}
	}
}

func (c *conversacion) porNombre(nombres []string) (r []*archivoConv) {
	for _, a := range c.archivos() {
		for _, n := range nombres {
			if a.Nombre == n {
				r = append(r, a)
				break
			}
		}
	}
	return
}

var (
	detenciones sync.Map
	enChat      atomic.Int32
	lugaresChat = flag.Int("lugares_chat", 2, "usuarios que el chat atiende a la vez (BONSAI_USUARIOS): mas alla, la UI avisa que hay fila")
)

var errDetenido = errors.New("detenido por el usuario")

func postCtx(ctx context.Context, url string, b []byte) (*http.Response, error) {
	q, err := http.NewRequestWithContext(ctx, "POST", url, bytes.NewReader(b))
	if err != nil {
		return nil, err
	}
	q.Header.Set("Content-Type", "application/json")
	return cliHTTP.Do(q)
}

func detenerHTTP(w http.ResponseWriter, r *http.Request) {
	convsMu.Lock()
	c := convs[r.PathValue("id")]
	convsMu.Unlock()
	if c == nil || c.Cliente != cliente(r) {
		jsonResp(w, 404, map[string]string{"error": "no existe"})
		return
	}
	if f, ok := detenciones.Load(c.ID); ok {
		f.(context.CancelCauseFunc)(errDetenido)
	}
	jsonResp(w, 200, map[string]bool{"ok": true})
}

func verConversacion(w http.ResponseWriter, r *http.Request) {
	convsMu.Lock()
	c := convs[r.PathValue("id")]
	convsMu.Unlock()
	if c == nil || c.Cliente != cliente(r) {
		jsonResp(w, 404, map[string]string{"error": "no existe"})
		return
	}
	if r.Method == "DELETE" {
		convsMu.Lock()
		delete(convs, c.ID)
		convsMu.Unlock()
		c.suelta()
		os.Remove(rutaConv(c.Cliente, c.ID))
		borraMemChat(c)
		jsonResp(w, 200, map[string]bool{"borrada": true})
		return
	}
	if r.URL.Query().Get("estado") != "" { // ¿sigue respondiendo? sin esperar al candado (la UI se reconecta tras un corte)
		ocupada := !c.mu.TryLock()
		if !ocupada {
			c.mu.Unlock()
		}
		jsonResp(w, 200, map[string]bool{"ocupada": ocupada})
		return
	}
	c.mu.Lock()
	defer c.mu.Unlock()
	var ms []map[string]any
	for _, m := range c.Mensajes {
		if m.oculto || m.ToolCalls != nil {
			continue
		}
		x := map[string]any{"role": m.Role, "content": m.Content}
		if m.Role == "tool" { // la UI lo pinta como respuesta del asistente con el resultado
			x["role"], x["content"] = "assistant", ""
		}
		if m.vista != nil {
			x["resultado"] = json.RawMessage(limpiaJSON(m.vista))
		}
		if m.adj != nil {
			x["archivos"] = m.adj
		}
		if m.uid != "" {
			x["mid"] = m.uid
		}
		ms = append(ms, x)
	}
	jsonResp(w, 200, map[string]any{"id": c.ID, "mensajes": ms, "resumen": c.Resumen, "barra": c.barra(), "archivos": c.archivos()})
}

// listaConversaciones: las del cliente, la mas reciente primero (para la barra lateral de la UI)
func listaConversaciones(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	convsMu.Lock()
	var cs []*conversacion
	for _, c := range convs {
		if c.Cliente == cli {
			cs = append(cs, c)
		}
	}
	convsMu.Unlock()
	if q := strings.TrimSpace(r.URL.Query().Get("q")); q != "" { // buscar (busqueda.go)
		listaBuscada(w, cli, q, cs)
		return
	}
	sort.Slice(cs, func(i, j int) bool { return cs[i].usado.After(cs[j].usado) })
	out := []map[string]any{}
	for _, c := range cs {
		c.amu.Lock()
		out = append(out, map[string]any{"id": c.ID, "titulo": c.Titulo, "usado": c.usado, "archivos": len(c.Archivos)})
		c.amu.Unlock()
	}
	jsonResp(w, 200, out)
}

// usuarioPrevios: los n mensajes anteriores de la persona, del más viejo al más reciente
func usuarioPrevios(c *conversacion, n int) []string {
	var out []string
	vistos := 0
	for i := len(c.Mensajes) - 1; i >= 0 && len(out) < n; i-- {
		if m := c.Mensajes[i]; m.Role == "user" && !m.oculto {
			if vistos++; vistos >= 2 {
				out = append([]string{recorta(m.Content, 400)}, out...)
			}
		}
	}
	return out
}
