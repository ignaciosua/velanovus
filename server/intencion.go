package main

import (
	"regexp"
	"sort"
	"strings"
	"sync"
)

var reOrden = regexp.MustCompile(`(?i)^\W*(oye\s+|ahora\s+|por ?favor\s+|porfa\s+)?(haz|has|hazme|hasme|aser|hacer|crea|cr[eé]ame|genera|programa|construye|dibuja|grafica|visualiza|simula|anima|ani[mn]ame|make|create|build|code|draw|plot|visualize|simulate|animate|write|podr[ií]as?|podrais|puedes|me haces|quiero|can you|could you)\b`)

var reEstaPagina = regexp.MustCompile(`(?i)\b(qu[eé]|para qu[eé]|c[oó]mo|qui[eé]n|what|how|who)\b.{0,30}\b(esta|este|this) (p[aá]gina|sitio|app|aplicaci[oó]n|web|page|site|website)\b`)

func preguntaEstaPagina(m string) bool { return reEstaPagina.MatchString(m) && !reOrden.MatchString(m) }

const notaEstaPagina = "\n\n[«Esta página» es Velanovus, el sitio donde la persona te escribe ahora: explícale en pocas líneas qué es y qué puede pedirte (charla, imágenes, juegos y sitios web, documentos, audio, datos del día). No escribas código.]"

var rePixelArt = regexp.MustCompile(`(?i)p[ií]xel ?art`)

var intencion struct {
	cache sync.Map
}

var reEscena3D = regexp.MustCompile(`(?i)\bescenas? (en )?(3 ?d|tridimensional)|\b3 ?d scenes?\b`)

var reVideoMonitos = regexp.MustCompile(`(?i)\b(monitos?|mu[nñ]equitos? de palitos|stick ?(figure|man|men)s?)\b`)

var reVideoPieza = regexp.MustCompile(`(?i)\b(v[ií]deos?|shorts?|reels?|tik ?toks?|clips?|animaci[oó]n(es)?|animad[oa]s?|caricaturas?|cartoons?|animations?)\b`)

var reVideoCrea = regexp.MustCompile(`(?i)\b(haz|hazme|haga|crea|creame|crear|creas|genera|generar|generame|hacer|haces|podr[ií]as|make|create)\b`)
var reVideoExplica = regexp.MustCompile(`(?i)\b(reels?|tik ?toks?|(short|animated|explainer) videos?|videos? (about|explaining|that expl\w+)|v[ií]deos? (corto|explicativo|animado|que expli\w+|explicando|sobre|acerca|de la historia))\b`)
var reVideoExiste = regexp.MustCompile(`(?i)\b(este|ese|esta|mi|del|al) (v[ií]deo|short|reel|clip)\b|subt[ií]tul|transcri|dobla|doblaje|recort|traduc|\b3d\b|escena|https?://`)

var reCancionCrea = regexp.MustCompile(`(?i)\b(haz|hazme|haga|hagas|crea|creame|crear|creas|genera|generar|generame|comp[oó]n|comp[oó]nme|componer|compones|c[aá]ntame|canta|cantes|hacer|haces|podr[ií]as|make|create|compose|sing|produce)\b`)
var reCancionPieza = regexp.MustCompile(`(?i)\b(canci[oó]n(es|cita)?|jingles?|raps?|corridos?|himnos?|baladas?|boleros?|serenatas?|rancheras?|cumbias?|reggaet[oó]n(es)?|bachatas?|ballads?|beats?|pistas? (instrumental|musical)(es)?|m[uú]sica (original|instrumental)|songs?|lullab(y|ies)|tunes?|(music|instrumental|lo-?fi|beat) tracks?|perifoneos?|cu[ñn]as? (radial|radiales|musical|musicales)|modelo de m[uú]sica|music model)\b`)
var reCancionNo = regexp.MustCompile(`(?i)\b(letra|lyrics?)\b|\b(esta|esa|mi|la|del|de la|this|that|my) (canci[oó]n|song)\b`)
var reCancionExiste = regexp.MustCompile(`(?i)\b(esta|esa|mi|this|that|my) (canci[oó]n|song)\b`) // el video musical de una cancion adjunta aun no

var reCancionCanta = regexp.MustCompile(`(?i)\b(c[aá]nta\w*|cantad[ao]|con voz|mp3|audio|sing|sung)\b`)
var reCancionVideo = regexp.MustCompile(`(?i)v[ií]deo|monitos|\breels?\b|tik ?toks?|\bclips?\b|animaci|caricatura|https?://`)
var reShortVideo = regexp.MustCompile(`(?i)\b(un|el|mi|este|ese|tu|unos|los)\s+shorts?\b|\bshorts?\s+(de|que|sobre|con|para|explicando)\b|\b(an?|the|this|that|my|one|some)\s+shorts?(\s+(about|that|explaining|on|of|with|for)\b|\s*([.,!?]|$))|youtube shorts?`) // en inglés «short» casi siempre es «corto»: «a short letter» no pide un video

var reVideoMusical = regexp.MustCompile(`(?i)v[ií]deo ?musical|v[ií]deo ?clip|music video|lyric video|karaoke`)
var reBandaMonitos = regexp.MustCompile(`(?i)(banda|grupo|band)\s+de\s+monitos|monitos\s+(tocando|cantando)|stick ?(man|figure)s?\s+band`) // con una cancion: el video musical de la banda (orquesta.py:BANDA)

func pideCancion(m string) bool {
	if (reVideoMusical.MatchString(m) || reBandaMonitos.MatchString(m) && reCancionPieza.MatchString(m)) && reCancionCrea.MatchString(m) && !reJuego.MatchString(m) && !regexHTML(m) && !reCancionExiste.MatchString(m) {
		return true
	}
	if !reCancionCrea.MatchString(m) || !reCancionPieza.MatchString(m) || reCancionVideo.MatchString(m) || reShortVideo.MatchString(m) || reJuego.MatchString(m) || rePixelArt.MatchString(m) || regexHTML(m) { // un juego o una pagina sobre canciones es HTML
		return false
	}
	return !reCancionNo.MatchString(m) || reCancionCanta.MatchString(m)
}

func pideVideoMonitos(m string) bool {
	if rePixelArt.MatchString(m) || reJuego.MatchString(m) || pideCancion(m) {
		return false
	}
	return reVideoMonitos.MatchString(m) && reVideoPieza.MatchString(m) || reVideoCrea.MatchString(m) && (reVideoExplica.MatchString(m) || reShortVideo.MatchString(m)) && !reVideoExiste.MatchString(m)
}

func regexHTML(m string) bool { return reHTML.MatchString(m) && !reNoHTML.MatchString(m) }

func pideHTML(m string) bool {
	if preguntaEstaPagina(m) {
		return false
	}
	if pideFuncionJS(m) { // una funcion de JavaScript es codigo, no una pagina (voto.go)
		return false
	}
	if pideCancion(m) {
		return false
	}
	if pideVideoMonitos(m) || reVideoMonitos.MatchString(m) && !rePixelArt.MatchString(m) && !reJuego.MatchString(m) { // un juego de monitos si es pagina; un short que explica algo es video, no animacion HTML
		return false
	}
	if reOrden.MatchString(m) && (regexHTML(m) || rePixelArt.MatchString(m)) {
		return true
	}
	if reEscena3D.MatchString(m) {
		return true
	}
	if notaPieza(m) != "" {
		return true
	}
	if reCambiaDibujo.MatchString(m) { // "que el faro sea azul" cambia algo que ya existe, no pide una pagina nueva
		return false
	}
	if r, ok := intencion.cache.Load(m); ok {
		return r.(bool)
	}
	r, ok := e5HTML(m)
	if !ok {
		return regexHTML(m)
	}
	intencion.cache.Store(m, r) // ponytail: cache sin limite; un mapa por mensaje distinto (cientos al dia). LRU si crece
	return r
}

func e5HTML(m string) (bool, bool) {
	if strings.TrimSpace(m) == "" {
		return false, false
	}
	v := refsHTML.vectores()
	if len(refsHTML.y) < 3 || v == nil {
		return false, false
	}
	q, err := pideVectores([]string{m}, "consulta")
	if err != nil || len(q) != 1 || len(q[0]) != dimVec {
		return false, false
	}
	type par struct {
		s float32
		y int
	}
	ps := make([]par, len(refsHTML.y))
	for i, y := range refsHTML.y {
		ps[i] = par{punto(v[i*dimVec:(i+1)*dimVec], q[0]), y}
	}
	sort.Slice(ps, func(a, b int) bool { return ps[a].s > ps[b].s })
	si := ps[0].y + ps[1].y + ps[2].y
	return si >= 2, true
}
