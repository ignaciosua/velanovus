package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode/utf8"
)

type archivoConv struct {
	N      int    `json:"n"`
	Nombre string `json:"nombre"`
	Tipo   string `json:"tipo"`   // imagen, audio, video, documento, otro
	Origen string `json:"origen"` // "subido" o el experto que lo genero
	URL    string `json:"url"`
	Turno  int    `json:"turno"`
	Nota   string `json:"nota,omitempty"`
	ruta   string // absoluta, dentro de la carpeta del cliente
}

const (
	TextoArchivo = 1500 // en el historial un resultado se recorta a esto
	TextoGuarda  = 200  // un resultado de texto mas largo queda ademas como .txt: "traducelo", "leelo en voz alta" lo usan completo
)

var (
	refs   = map[string]string{}
	refsMu sync.Mutex
)

func dirCliente(cli string) string { d, _ := filepath.Abs(filepath.Join(*dirAPI, cli)); return d }

// agrega: registra un archivo que ya esta en la carpeta del cliente
func (c *conversacion) agrega(ruta, nombre, origen string) *archivoConv {
	rel, _ := filepath.Rel(dirCliente(c.Cliente), ruta)
	nombre = reRaro.ReplaceAllString(nombre, "_")
	nombre = strings.ReplaceAll(strings.ReplaceAll(nombre, "_.", "."), "__", "_")
	for _, x := range c.archivos() {
		if x.Nombre == nombre {
			e := filepath.Ext(nombre)
			nombre = fmt.Sprintf("%s_%d%s", strings.TrimSuffix(nombre, e), len(c.Archivos)+1, e)
			break
		}
	}
	a := &archivoConv{N: len(c.Archivos) + 1, Nombre: nombre, Tipo: tipoArchivo(nombre), Origen: origen, URL: "/v1/archivos/" + c.Cliente + "/" + filepath.ToSlash(rel), Turno: c.Turnos, ruta: ruta}
	c.amu.Lock()
	c.Archivos = append(c.Archivos, a)
	c.amu.Unlock()
	refsMu.Lock()
	refs[ruta] = c.ID
	refsMu.Unlock()
	return a
}

// suelta: la conversacion se borra o vence; sus archivos vuelven a la limpieza normal y su carpeta de textos se borra
func (c *conversacion) suelta() {
	refsMu.Lock()
	for r, id := range refs {
		if id == c.ID {
			delete(refs, r)
		}
	}
	refsMu.Unlock()
	os.RemoveAll(filepath.Join(dirCliente(c.Cliente), "conversaciones", c.ID))
}

func (c *conversacion) archivos() []*archivoConv {
	c.amu.Lock()
	defer c.amu.Unlock()
	return append([]*archivoConv{}, c.Archivos...)
}

var queEs = map[string]string{"separa_musica": "solo una pista separada (la voz o la música), no el audio completo", "limpia_voz": "la voz sin el ruido de fondo"}

func listaArchivos(as []*archivoConv) string {
	if len(as) == 0 {
		return ""
	}
	if len(as) > 20 {
		as = as[len(as)-20:]
	}
	var p []string
	for _, a := range as {
		d := ""
		if x := descDe(a.ruta); x != "" {
			d = ": " + x
		}
		if a.Nota != "" {
			d += "; " + a.Nota
		}
		if x := queEs[a.Origen]; x != "" {
			d += "; " + x
		}
		p = append(p, fmt.Sprintf("#%d %s (%s, %s%s)", a.N, a.Nombre, a.Tipo, a.Origen, d))
	}
	return "\n\n[Archivos de esta conversacion: " + strings.Join(p, ", ") + ". No los puedes ver ni oir: lo que dice aqui de cada uno (descripcion, tamano, colores, duracion) es real y lo puedes usar para contestar; para mas detalle de su contenido o para cambiarlos usa usar_expertos]"
}

var reNum = regexp.MustCompile(`#(\d+)`)
var reRaro = regexp.MustCompile(`[^\pL\pN._-]+`)

func sinNombres(pet string, nombres []string) string {
	for _, n := range nombres {
		pet = strings.ReplaceAll(pet, n, "")
	}
	return strings.Join(strings.Fields(pet), " ")
}

var genericas = map[string]bool{} // palabras que estan en los nombres sin nombrar a ninguno (genera_una_imagen_de_...)

func init() {
	for _, p := range strings.Fields("imagen imagenes imágenes foto fotos audio audios video videos archivo archivos documento texto todas todos esta este estas estos para sobre corre detecta detector objetos genera haz quita fondo mejora escala resolucion resolución describe una uno unas unos") {
		genericas[p] = true
	}
}

var reUltimo = regexp.MustCompile(`(?i)\b(la|el)\s+(u|ú)ltim[ao]\b`) // singular: "las ultimas fotos" son varias

var (
	reCancion    = regexp.MustCompile(`(?i)\b(canci[oó]n|song)\b`)
	reOyeCancion = regexp.MustCompile(`(?i)\b(sonidos?|instrumentos?|sounds?|instruments?)\b`)
	reSoloPista  = regexp.MustCompile(`(?i)\b(pistas?|separad[ao]s?|aislad[ao]s?|instrumental|voces|voz|tracks?|isolated|vocals?|stems?|solo|only)\b`)
)

// Una pista separada no contiene todos los sonidos. Si hay varias fuentes y el
// nombre de la pista no identifica a una sola, se respeta la elección del modelo.
func mezclaCancion(as []*archivoConv, n int, mensaje string) int {
	pista := as[n-1]
	if pista.Origen != "separa_musica" || !reCancion.MatchString(mensaje) || !reOyeCancion.MatchString(mensaje) ||
		reSoloPista.MatchString(mensaje) || reNum.MatchString(mensaje) || strings.Contains(strings.ToLower(mensaje), strings.ToLower(pista.Nombre)) {
		return n
	}
	fuente := 0
	for _, a := range as[:n-1] {
		if a.Tipo != "audio" || a.Origen == "separa_musica" {
			continue
		}
		prefijo := "separa_musica_" + deFuente([]string{a.Nombre}, 0, nil)
		if prefijo == "separa_musica_" || !strings.HasPrefix(pista.Nombre, prefijo) {
			continue
		}
		if fuente != 0 {
			return n
		}
		fuente = a.N
	}
	if fuente != 0 {
		if _, err := os.Stat(as[fuente-1].ruta); err == nil {
			return fuente
		}
	}
	return n
}

var palabrasTipo = []struct {
	re   *regexp.Regexp
	tipo string
}{
	{regexp.MustCompile(`(?i)imagen|foto|dibujo|ilustraci`), "imagen"},
	{regexp.MustCompile(`(?i)audio|grabaci|canci|voz|nota de voz`), "audio"},
	{regexp.MustCompile(`(?i)video`), "video"},
	{regexp.MustCompile(`(?i)documento|texto|pdf|transcripci|informe`), "documento"},
}

func (c *conversacion) resuelve(nums []int, peticion, mensaje string) (rutas, nombres []string, pet string) {
	as := c.archivos()
	sel := map[int]bool{}
	var orden []int
	usa := func(n int) {
		if n >= 1 && n <= len(as) && !sel[n] {
			if _, err := os.Stat(as[n-1].ruta); err == nil {
				sel[n] = true
				orden = append(orden, n)
			}
		}
	}
	for _, n := range nums {
		usa(n)
	}
	if len(orden) == 0 {
		for _, m := range reNum.FindAllStringSubmatch(peticion, -1) {
			n, _ := strconv.Atoi(m[1])
			usa(n)
		}
		for _, a := range as {
			if strings.Contains(peticion, a.Nombre) {
				usa(a.N)
			}
		}
	}
	if len(orden) == 0 {
		for _, pt := range palabrasTipo {
			if pt.re.MatchString(peticion) {
				for i := len(as) - 1; i >= 0; i-- {
					if as[i].Tipo == pt.tipo {
						usa(as[i].N)
						break
					}
				}
				if len(orden) > 0 {
					break
				}
			}
		}
	}
	if len(orden) == 1 {
		orden[0] = mezclaCancion(as, orden[0], mensaje)
	}
	original := reOriginal.MatchString(peticion) || reOriginal.MatchString(mensaje)
	if len(orden) == 1 && original && as[orden[0]-1].Origen != "subido" {
		for i := orden[0] - 2; i >= 0; i-- {
			if as[i].Tipo == as[orden[0]-1].Tipo && as[i].Origen == "subido" {
				orden = []int{as[i].N}
				break
			}
		}
	}
	if len(orden) > 1 && original {
		var sub []int
		for _, n := range orden {
			if as[n-1].Origen == "subido" {
				sub = append(sub, n)
			}
		}
		if len(sub) == 0 {
			sub = []int{slices.Min(orden)}
		}
		orden = sub
	}
	for _, po := range palabrasOrigen { // "la transcripcion", "la traduccion": de varios, el que genero ese experto (el mas reciente)
		if len(orden) > 1 && po.re.MatchString(peticion) {
			for i := len(orden) - 1; i >= 0; i-- {
				if as[orden[i]-1].Origen == po.origen {
					orden = []int{orden[i]}
					break
				}
			}
		}
	}
	if len(orden) > 1 { // las imagenes con cajas de una deteccion son para ver: con otras elegidas, no se vuelven a usar ("en todas" detectaba sobre las cajas)
		var sin []int
		for _, n := range orden {
			if as[n-1].Origen != "objetos" && !(as[n-1].Origen == "busca_objeto" && as[n-1].Tipo == "imagen") { // y los cuadros de una busqueda en video
				sin = append(sin, n)
			}
		}
		if len(sin) > 0 {
			orden = sin
		}
	}
	if len(orden) > 1 {
		var nom []int
		for _, p := range rePalabra4.FindAllString(strings.ToLower(mensaje), -1) {
			if genericas[p] {
				continue
			}
			for _, n := range orden {
				if strings.Contains(strings.ToLower(as[n-1].Nombre), p) && !slices.Contains(nom, n) {
					nom = append(nom, n)
				}
			}
		}
		if len(nom) > 0 && len(nom) < len(orden) {
			slices.Sort(nom)
			orden = nom
		}
	}
	if len(orden) > 1 && (reUltimo.MatchString(peticion) || reUltimo.MatchString(mensaje)) {
		tipo := ""
		for _, pt := range palabrasTipo {
			if pt.re.MatchString(peticion + " " + mensaje) {
				tipo = pt.tipo
				break
			}
		}
		u := 0
		for _, n := range orden {
			if n > u && (tipo == "" || as[n-1].Tipo == tipo) {
				u = n
			}
		}
		if u > 0 {
			orden = []int{u}
		}
	}
	pet = reNum.ReplaceAllStringFunc(peticion, func(s string) string {
		if n, _ := strconv.Atoi(s[1:]); n >= 1 && n <= len(as) {
			return as[n-1].Nombre
		}
		return s
	})
	for _, n := range orden {
		rutas, nombres = append(rutas, as[n-1].ruta), append(nombres, as[n-1].Nombre)
	}
	return
}

func (c *conversacion) porNumero(nums []int) (r []*archivoConv) {
	as := c.archivos()
	for _, n := range nums {
		if n >= 1 && n <= len(as) {
			r = append(r, as[n-1])
		}
	}
	return
}

var reExperto = regexp.MustCompile(`(\w+)\(`)
var reNumFinal = regexp.MustCompile(`_\d+$`)

func (c *conversacion) prefijos() []string {
	p := map[string]bool{"sin_fondo_": true, "escalada_": true}
	for _, a := range c.Archivos {
		if a.Origen != "subido" {
			p[a.Origen+"_"] = true
		}
	}
	var r []string
	for k := range p {
		r = append(r, k)
	}
	return r
}

func deFuente(fs []string, k int, prefijos []string) string {
	var f string
	switch {
	case len(fs) == 1:
		f = fs[0]
	case k < len(fs):
		f = fs[k]
	default:
		return ""
	}
	f = reNumFinal.ReplaceAllString(strings.TrimSuffix(f, filepath.Ext(f)), "")
	for otra := true; otra; {
		otra = false
		for _, p := range prefijos {
			if strings.HasPrefix(f, p) && len(f) > len(p) {
				f, otra = reNumFinal.ReplaceAllString(f[len(p):], ""), true
			}
		}
	}
	if len(f) > 20 {
		f = f[:20]
		for len(f) > 0 && !utf8.ValidString(f) {
			f = f[:len(f)-1]
		}
	}
	if f = strings.Trim(f, "_- ."); f == "" {
		return ""
	}
	return f + "_"
}

var reGenerico = regexp.MustCompile(`^(imagen|audio)_\d+(\.\w+)$`)
var palabrasOrigen = []struct {
	re     *regexp.Regexp
	origen string
}{{regexp.MustCompile(`(?i)transcripci`), "futo"}, {regexp.MustCompile(`(?i)traducci`), "traduce"}, {regexp.MustCompile(`(?i)\bresumen`), "resume"}}
var reOp = regexp.MustCompile(`\bop="(\w+)"`)
var reOriginal = regexp.MustCompile(`(?i)\boriginal|\bprimer[ao]?\b`)

// experto: el ultimo paso del plan que no es responde (de donde sale el resultado)
func experto(plan string) string {
	e := "experto"
	for _, m := range reExperto.FindAllStringSubmatch(plan, -1) {
		if m[1] != "responde" {
			e = m[1]
		}
	}
	return e
}

var datosDelDia = map[string]bool{"clima": true, "tipo_cambio": true, "noticias": true, "acciones": true, "precios": true, "busca_web": true, "lugares": true}

func (c *conversacion) registraResultado(res map[string]any, fuentes ...string) (nuevos []*archivoConv) {
	if res == nil {
		return
	}
	if r, ok := res["respuesta"].(map[string]any); ok && r["error"] != nil {
		return
	}
	origen := experto(fmt.Sprint(res["plan"]))
	etiqueta := origen
	if m := reOp.FindStringSubmatch(fmt.Sprint(res["plan"])); m != nil {
		etiqueta = map[string]string{"quita_fondo": "sin_fondo", "escala": "escalada"}[m[1]]
		if etiqueta == "" {
			etiqueta = origen + "_" + m[1]
		}
	}
	if e, ok := res["experto"].(string); ok && e != "" {
		origen = e
	}
	pre := "/v1/archivos/" + c.Cliente + "/"
	var textos []string
	k := 0
	var anda func(v any)
	anda = func(v any) {
		switch x := v.(type) {
		case map[string]any:
			if u, ok := x["archivo"].(string); ok && strings.HasPrefix(u, pre) && x["tipo"] != "carpeta" {
				base := dirCliente(c.Cliente)
				ruta := filepath.Join(base, filepath.FromSlash(strings.TrimPrefix(u, pre)))
				if r, err := filepath.Rel(base, ruta); err != nil || !filepath.IsLocal(r) {
					return
				}
				nom := filepath.Base(ruta)
				if m := reGenerico.FindStringSubmatch(nom); m != nil {
					nom = fmt.Sprintf("%s_%s%d%s", etiqueta, deFuente(fuentes, k, c.prefijos()), len(c.Archivos)+1, m[2])
					k++
				}
				a := c.agrega(ruta, nom, origen)
				x["n"], x["etiqueta"] = a.N, a.Nombre
				if nt, ok := x["nota"].(string); ok {
					a.Nota = nt
				}
				describeSubida(c.Cliente, a)
				nuevos = append(nuevos, a)
				return
			}
			claves := make([]string, 0, len(x))
			for k := range x {
				claves = append(claves, k)
			}
			sort.Strings(claves)
			for _, k := range claves {
				anda(x[k])
			}
		case []any:
			for _, y := range x {
				anda(y)
			}
		case string:
			if len(x) > TextoGuarda {
				textos = append(textos, x)
			}
		}
	}
	if l, ok := res["respuesta"].([]any); ok && len(fuentes) > 1 && len(l) == len(fuentes) { // un resultado por fuente: el k-esimo lleva el nombre de la k-esima
		for i, y := range l { // (contando solo archivos, una imagen sin objetos corria los nombres)
			k = i
			anda(y)
		}
	} else {
		anda(res["respuesta"])
	}
	if t := strings.Join(textos, "\n\n"); len(t) > TextoGuarda && !datosDelDia[origen] {
		d := filepath.Join(dirCliente(c.Cliente), "conversaciones", c.ID)
		os.MkdirAll(d, 0o700)
		nom := fmt.Sprintf("%s_%d.txt", origen, len(c.Archivos)+1)
		if os.WriteFile(filepath.Join(d, nom), []byte(t), 0o600) == nil {
			a := c.agrega(filepath.Join(d, nom), nom, origen)
			res["texto_completo"] = map[string]any{"archivo": a.URL, "tipo": "documento", "n": a.N, "etiqueta": a.Nombre}
			nuevos = append(nuevos, a)
		}
	}
	return
}

// resumenResultado: lo que queda en el historial (texto corto; los archivos con su numero) para que la conversacion siga con contexto
func resumenResultado(res map[string]any) string {
	var limpia func(v any) any
	limpia = func(v any) any {
		switch x := v.(type) {
		case map[string]any:
			if a, ok := x["archivo"].(string); ok {
				n := filepath.Base(a)
				if e, ok := x["etiqueta"].(string); ok {
					n = fmt.Sprintf("#%v %s", x["n"], e)
				}
				if nt, ok := x["nota"].(string); ok && nt != "" {
					n += ", " + nt
				}
				return "[" + fmt.Sprint(x["tipo"]) + ": " + n + "]"
			}
			y := map[string]any{}
			for k, v := range x {
				y[k] = limpia(v)
			}
			return y
		case []any:
			y := make([]any, len(x))
			for i, v := range x {
				y[i] = limpia(v)
			}
			return y
		}
		return v
	}
	b, _ := json.Marshal(limpia(res["respuesta"]))
	t := string(b)
	if len(t) > TextoArchivo {
		t = t[:TextoArchivo] + "..."
	}
	if tc, ok := res["texto_completo"].(map[string]any); ok {
		t += fmt.Sprintf("\n(texto completo en #%v %v)", tc["n"], tc["etiqueta"])
	}
	plan := strings.TrimSpace(fmt.Sprint(res["plan"]))
	if e, ok := res["experto"].(string); ok && (plan == "" || plan == "<nil>") {
		plan = e
	}
	return "[Use expertos: " + strings.ReplaceAll(plan, "\n", "; ") + "]\nResultado: " + t
}

var (
	descs           sync.Map
	describeSubidas = true // las pruebas con trabajadores de imitacion lo apagan (TestMain)
	descHTTP        = &http.Client{Timeout: 10 * time.Minute}
)

func archivoDesc(ruta string) string {
	return filepath.Join(filepath.Dir(ruta), "."+filepath.Base(ruta)+".desc")
}

func descDe(ruta string) string {
	if ruta == "" {
		return ""
	}
	if d, ok := descs.Load(ruta); ok {
		return d.(string)
	}
	b, _ := os.ReadFile(archivoDesc(ruta))
	d := strings.TrimSpace(string(b))
	descs.Store(ruta, d)
	return d
}

func describeSubida(cli string, a *archivoConv) {
	if a.Tipo != "imagen" || !describeSubidas || descDe(a.ruta) != "" {
		return
	}
	ruta := a.ruta
	go func() {
		b, _ := json.Marshal(map[string]any{"id": "desc_" + hashTexto(ruta), "cliente": cli, "experto": "describe", "params": map[string]any{"imagenes": "#0"}, "adjunto": ruta})
		r, err := descHTTP.Post(*trabajador+"/tarea", "application/json", bytes.NewReader(b))
		if err != nil {
			return
		}
		defer r.Body.Close()
		var o struct{ Respuesta []string }
		if json.NewDecoder(r.Body).Decode(&o) != nil || len(o.Respuesta) == 0 || strings.TrimSpace(o.Respuesta[0]) == "" {
			return
		}
		d := strings.TrimSpace(o.Respuesta[0])
		if len(d) > 140 {
			d = d[:140]
		}
		d = strings.ToValidUTF8(d, "")
		os.WriteFile(archivoDesc(ruta), []byte(d), 0o600)
		descs.Store(ruta, d)
	}()
}
