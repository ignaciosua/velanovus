package main

import (
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode/utf8"
)

var memInactiva = flag.Duration("memoria_inactiva", 5*time.Minute, "tiempo sin uso tras el cual una conversacion se anota en la memoria del usuario")

const (
	MemLineas   = 24  // lineas al despertar (~300-600 tokens de 8k)
	MemRecuerda = 3   // notas por mensaje
	NotaMax     = 280 // bytes por nota (como OptMem)
	NotasPorVez = 5
)

var candados sync.Map

func candado(dir string) *sync.Mutex {
	m, _ := candados.LoadOrStore(dir, &sync.Mutex{})
	return m.(*sync.Mutex)
}

type nota struct{ T, Texto string }

type memoria struct {
	dir   string
	notas []nota
	arbol map[string]string
}

func dirMemoria(cli string) string { return filepath.Join(dirCliente(cli), "memoria") }
func memActiva(cli string) bool {
	if _, err := os.Stat(filepath.Join(dirMemoria(cli), "apagada")); err == nil {
		return false
	}
	_, err := os.Stat(filepath.Join(dirMemoria(cli), "encendida"))
	return err == nil || memoriaDeInicio
}

// memoriaDeInicio: con las banderas de desarrollo; en la instalación normal (aplica) la memoria empieza apagada
var memoriaDeInicio = true

// cargaMemoria / cargaDir: con candado(dir) tomado
func cargaMemoria(cli string) *memoria { return cargaDir(dirMemoria(cli)) }
func cargaDir(dir string) *memoria {
	m := &memoria{dir: dir, arbol: map[string]string{}}
	if b, err := os.ReadFile(filepath.Join(m.dir, "LOG.txt")); err == nil {
		for _, l := range strings.Split(strings.TrimSuffix(string(b), "\n"), "\n") {
			t, x, _ := strings.Cut(l, "\t")
			m.notas = append(m.notas, nota{t, x})
		}
		if len(m.notas) == 1 && m.notas[0] == (nota{}) {
			m.notas = nil
		}
	}
	if b, err := os.ReadFile(filepath.Join(m.dir, "arbol.json")); err == nil {
		json.Unmarshal(b, &m.arbol)
	}
	return m
}

func (m *memoria) guardaArbol() {
	for k, v := range m.arbol {
		m.arbol[k] = anonimiza(v)
	}
	b, _ := json.Marshal(m.arbol)
	os.MkdirAll(m.dir, 0o700)
	writeFileAtomic(filepath.Join(m.dir, "arbol.json"), b)
}

func limpiaNota(x string) string {
	x = anonimiza(strings.Join(strings.Fields(x), " ")) // sin datos personales (privacidad.go)
	for len(x) > NotaMax {
		_, n := utf8.DecodeLastRuneInString(x)
		x = x[:len(x)-n]
	}
	return x
}

// anota: agrega las notas (unicas: sin repetir las que ya estan; el chat si repite, cada mensaje es una hoja); devuelve cuantas
func (m *memoria) anota(xs []string, unicas bool) int {
	hay := map[string]bool{}
	for _, n := range m.notas {
		hay[strings.ToLower(n.Texto)] = true
	}
	var b strings.Builder
	k := 0
	for _, x := range xs {
		if x = limpiaNota(x); x == "" || unicas && hay[strings.ToLower(x)] {
			continue
		}
		hay[strings.ToLower(x)] = true
		n := nota{time.Now().Format("2006-01-02"), x}
		m.notas = append(m.notas, n)
		b.WriteString(n.T + "\t" + n.Texto + "\n")
		k++
	}
	if k > 0 {
		os.MkdirAll(m.dir, 0o700)
		f, err := os.OpenFile(filepath.Join(m.dir, "LOG.txt"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600)
		if err != nil {
			log.Print("memoria: ", err)
			return 0
		}
		f.WriteString(b.String())
		f.Close()
	}
	return k
}

// borra: la nota n queda vacia y los resumenes que la contenian se rehacen en la siguiente pasada
func (m *memoria) borra(n int) bool {
	if n < 0 || n >= len(m.notas) || m.notas[n].Texto == "" {
		return false
	}
	m.notas[n] = nota{}
	var b strings.Builder
	for _, x := range m.notas {
		if x.Texto != "" {
			b.WriteString(x.T + "\t" + x.Texto)
		}
		b.WriteString("\n")
	}
	os.MkdirAll(m.dir, 0o700)
	writeFileAtomic(filepath.Join(m.dir, "LOG.txt"), []byte(b.String()))
	for k := range m.arbol {
		var lo, hi int
		fmt.Sscanf(k, "%d-%d", &lo, &hi)
		if lo <= n && n <= hi {
			delete(m.arbol, k)
		}
	}
	m.guardaArbol()
	return true
}

func clave2(lo, hi int) string { return fmt.Sprintf("%d-%d", lo, hi) }

// texto de un nodo: una nota, o el resumen de su bloque ("" si esta vacio); ok = false si el resumen aun no existe
func (m *memoria) texto(lo, hi int) (string, bool) {
	if lo == hi {
		return m.notas[lo].Texto, true
	}
	t, ok := m.arbol[clave2(lo, hi)]
	return t, ok
}

// resume: los bloques completos sin resumen, nivel por nivel (cada uno junta sus dos mitades). Los de un nivel no dependen entre si:
// van en paralelo hasta el menor entre ResumenesALaVez y los lugares configurados de llama-server (paralelo).
const ResumenesALaVez = 8

func (m *memoria) resume(f func(a, b string) (string, error)) error {
	tope := ResumenesALaVez
	if paralelo > 0 && paralelo < tope {
		tope = paralelo
	}
	for t := 2; t <= len(m.notas); t *= 2 {
		var los []int
		for lo := 0; lo+t <= len(m.notas); lo += t {
			if _, ok := m.arbol[clave2(lo, lo+t-1)]; !ok {
				los = append(los, lo)
			}
		}
		res, errs := make([]string, len(los)), make([]error, len(los))
		var wg sync.WaitGroup
		sem := make(chan struct{}, max(1, tope))
		for i, lo := range los {
			a, _ := m.texto(lo, lo+t/2-1)
			b, _ := m.texto(lo+t/2, lo+t-1)
			if a == "" || b == "" { // una mitad vacia (notas borradas): queda la otra
				res[i] = a + b
				continue
			}
			wg.Add(1)
			go func() {
				defer wg.Done()
				sem <- struct{}{}
				defer func() { <-sem }()
				res[i], errs[i] = f(a, b)
				res[i] = limpiaNota(res[i])
			}()
		}
		wg.Wait()
		for i, lo := range los {
			if errs[i] != nil {
				m.guardaArbol()
				return errs[i]
			}
			m.arbol[clave2(lo, lo+t-1)] = res[i]
		}
		if len(los) > 0 {
			m.guardaArbol()
		}
	}
	return nil
}

// despierta: hasta n lineas que cubren toda la memoria; se abren primero los bloques mas recientes
func (m *memoria) despierta(n int) []string {
	type nodo struct{ lo, hi int }
	var cub []nodo
	for lo := 0; lo < len(m.notas); { // bloques alineados maximos: [0,8) [8,12) [12,13)...
		t := 1
		for lo%(t*2) == 0 && lo+t*2 <= len(m.notas) {
			t *= 2
		}
		cub = append(cub, nodo{lo, lo + t - 1})
		lo += t
	}
	abre := func(i int) {
		x, mid := cub[i], (cub[i].lo+cub[i].hi)/2
		cub = append(cub[:i], append([]nodo{{x.lo, mid}, {mid + 1, x.hi}}, cub[i+1:]...)...)
	}
	for i := 0; i < len(cub); { // un bloque sin resumen todavia (no hubo pasada): se abre
		if _, ok := m.texto(cub[i].lo, cub[i].hi); !ok {
			abre(i)
			continue
		}
		i++
	}
	llenos := func() int {
		k := 0
		for _, x := range cub {
			if t, _ := m.texto(x.lo, x.hi); t != "" {
				k++
			}
		}
		return k
	}
	for llenos() < n {
		i := len(cub) - 1
		for i >= 0 && cub[i].lo == cub[i].hi {
			i--
		}
		if i < 0 {
			break
		}
		abre(i)
		if llenos() > n { // abrirlo se pasa: se deja cerrado
			cub[i] = nodo{cub[i].lo, cub[i+1].hi}
			cub = append(cub[:i+1], cub[i+2:]...)
			break
		}
	}
	var r []string
	for _, x := range cub {
		if t, _ := m.texto(x.lo, x.hi); t != "" {
			r = append(r, t)
		}
	}
	if len(r) > n {
		r = r[len(r)-n:] // sin resumenes y con muchas notas: las mas recientes
	}
	return r
}

var rePalabra = regexp.MustCompile(`[\p{L}\p{N}]{5,}`)

// recuerda: notas que comparten palabras (de 5 letras o mas) con el mensaje, las de mas coincidencias; sin las que ya estan en salvo
func (m *memoria) recuerda(msg string, salvo string) []string {
	ps := map[string]bool{}
	for _, p := range rePalabra.FindAllString(strings.ToLower(msg), -1) {
		ps[p] = true
	}
	type c struct {
		n, k int
	}
	var cs []c
	for i, x := range m.notas {
		if x.Texto == "" || strings.Contains(salvo, x.Texto) {
			continue
		}
		k := 0
		t := strings.ToLower(x.Texto)
		for p := range ps {
			if strings.Contains(t, p) {
				k++
			}
		}
		if k > 0 {
			cs = append(cs, c{i, k})
		}
	}
	sort.SliceStable(cs, func(a, b int) bool { return cs[a].k > cs[b].k || cs[a].k == cs[b].k && cs[a].n > cs[b].n })
	var ts []string
	var de []int
	pal := map[int]bool{}
	for _, x := range cs {
		pal[x.n] = true
	}
	for i, x := range m.notas {
		if x.Texto != "" && !strings.Contains(salvo, x.Texto) {
			ts, de = append(ts, x.Texto), append(de, i)
		}
	}
	p := make([]bool, len(de))
	for j, i := range de {
		p[j] = pal[i]
	}
	if idx, ok := porSignificado(m.dir, msg, ts, p, MemRecuerda); ok {
		cs = cs[:0]
		for _, j := range idx {
			cs = append(cs, c{de[j], 1})
		}
	}
	var r []string
	for i := 0; i < len(cs) && i < MemRecuerda; i++ {
		r = append(r, m.notas[cs[i].n].Texto)
	}
	return r
}

var encabezadoMemoria = "Esto es lo que sabes de mi por conversaciones anteriores (son datos MIOS, el usuario; usalos para contestar):"

// textoMemoria: lo que va en el sistema al abrir una conversacion ("" sin memoria o apagada)
func textoMemoria(cli string) string {
	if !memActiva(cli) {
		return ""
	}
	mu := candado(dirMemoria(cli))
	mu.Lock()
	ls := cargaMemoria(cli).despierta(MemLineas)
	mu.Unlock()
	if len(ls) == 0 {
		return ""
	}
	return encabezadoMemoria + "\n- " + strings.Join(ls, "\n- ")
}

func recuerdos(cli, msg, salvo string) string {
	if !memActiva(cli) {
		return ""
	}
	mu := candado(dirMemoria(cli))
	mu.Lock()
	r := cargaMemoria(cli).recuerda(msg, salvo)
	mu.Unlock()
	if len(r) == 0 {
		return ""
	}
	return "\n\n[De tu memoria, por si viene al caso: " + strings.Join(r, " | ") + "]"
}

const pideNotas = "Estos son mensajes de un usuario. Anota solo datos DURADEROS que el usuario AFIRMA sobre si mismo y que convenga recordar en otras " +
	"conversaciones: su nombre, a que se dedica, sus proyectos, personas, mascotas y lugares de su vida, y sus preferencias (idioma, voz, estilo o largo de las respuestas). " +
	"NO anotes lo que pregunta o pide ('El usuario pregunto...', 'El usuario solicito...'), ni la tarea del momento, ni cultura general, ni lo que no dijo. " +
	"Una nota por linea, de menos de 200 caracteres, maximo 5, empezando siempre con 'El usuario' (por ejemplo: 'El usuario se llama Ana.', " +
	"'El usuario trabaja de enfermera en Leon.'). Si no hay nada que valga la pena, responde solo: NADA"

const pideJunta = "Junta estas dos notas sobre el usuario en UNA sola linea de menos de 250 caracteres que empiece con 'El usuario', " +
	"sin perder nombres (tambien el suyo), numeros ni preferencias. Responde solo la linea."

var reVineta = regexp.MustCompile(`^\s*([-*•]|\d+[.)])\s*`)

var reBasura = regexp.MustCompile(`(?i)\b(pregunt|solicit|pidi[oó]|quiere saber|quer[ií]a saber|mostr[oó] inter[eé]s|no (ha |han |se ha )?(proporcion|dio|dado|mencion|compart|indic|revel|especific|dicho)|ningun[ao]? (dato|informaci))`)
var reUsuario = regexp.MustCompile(`(?i)^(el|la) usuari[oa]\b|^usuari[oa]\b`)

func esPregunta(x string) bool {
	x = strings.TrimSpace(x)
	return strings.HasPrefix(x, "¿") || strings.HasSuffix(x, "?")
}

func parseaNotas(r string) []string {
	var xs []string
	for _, l := range strings.Split(r, "\n") {
		l = strings.TrimSpace(reVineta.ReplaceAllString(l, ""))
		if len(l) < 8 || strings.EqualFold(strings.Trim(l, ". "), "nada") || reBasura.MatchString(l) {
			continue
		}
		if !reUsuario.MatchString(l) {
			l = "El usuario: " + l
		}
		if xs = append(xs, l); len(xs) == NotasPorVez {
			break
		}
	}
	return xs
}

func notasDe(ms []*mensaje) []string {
	var b strings.Builder
	var van []*mensaje
	for _, m := range ms {
		if !m.oculto && !m.notado && m.Role == "user" && !esPregunta(m.Content) {
			b.WriteString("- " + recorta(m.Content, 600) + "\n")
			van = append(van, m)
		}
	}
	if b.Len() == 0 {
		return nil
	}
	r, err := completaAux([]*mensaje{{Role: "system", Content: pideNotas}, {Role: "user", Content: b.String()}}, 300)
	if err != nil {
		log.Print("memoria: ", err)
		return nil
	}
	for _, m := range van {
		m.notado = true
	}
	return parseaNotas(r)
}

func anotaUsuario(cli string, ms []*mensaje) {
	if !memActiva(cli) {
		return
	}
	ns := notasDe(ms)
	if len(ns) == 0 {
		return
	}
	mu := candado(dirMemoria(cli))
	mu.Lock()
	defer mu.Unlock()
	m := cargaMemoria(cli)
	m.anota(ns, true)
	if err := m.resume(juntaUsuario); err != nil {
		log.Print("memoria (resumen): ", err)
	}
}

func juntaUsuario(a, b string) (string, error) {
	r, err := completaAux([]*mensaje{{Role: "system", Content: pideJunta}, {Role: "user", Content: a + "\n" + b}}, 120)
	if r = limpiaNota(r); err == nil && !reUsuario.MatchString(r) {
		r = "El usuario: " + r
	}
	return r, err
}

func memorias() {
	for range time.Tick(30 * time.Second) {
		anotaPendientes()
	}
}

func anotaPendientes() {
	if hayEncargoActivo(nil) {
		return // no competir por el modelo mientras hay un encargo del agente en marcha
	}
	convsMu.Lock()
	var ps []*conversacion
	for _, c := range convs {
		if c.Turnos > c.Notado && time.Since(c.usado) > *memInactiva && !strings.HasPrefix(c.Cliente, prefijoAPI) {
			ps = append(ps, c)
		}
	}
	convsMu.Unlock()
	sort.Slice(ps, func(i, j int) bool { return ps[i].usado.After(ps[j].usado) })
	for _, c := range ps {
		if hayEncargoActivo(nil) {
			return
		}
		select {
		case chats <- struct{}{}:
		default:
			return // el chat ocupado tiene prioridad: en la siguiente vuelta
		}
		if c.mu.TryLock() { // esta respondiendo: despues
			if !esEscolar(c.Cliente) {
				anotaUsuario(c.Cliente, c.Mensajes)
			}
			c.Notado = c.Turnos
			c.guarda()
			c.mu.Unlock()
		}
		<-chats
	}
}

// GET /v1/memoria: notas, si esta activa y lo que veria una conversacion nueva. POST {"activa": bool}. DELETE: todo. DELETE /v1/memoria/{n}: una
func memoriaHTTP(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	mu := candado(dirMemoria(cli))
	mu.Lock()
	defer mu.Unlock()
	m := cargaMemoria(cli)
	switch {
	case r.Method == "DELETE" && r.PathValue("n") != "":
		n, err := strconv.Atoi(r.PathValue("n"))
		if err != nil || !m.borra(n) {
			jsonResp(w, 404, map[string]string{"error": "no existe esa nota"})
			return
		}
	case r.Method == "DELETE": // las notas y sus resumenes; si estaba apagada, sigue apagada
		os.Remove(filepath.Join(m.dir, "LOG.txt"))
		os.Remove(filepath.Join(m.dir, "arbol.json"))
		m = cargaMemoria(cli)
	case r.Method == "POST":
		var q struct{ Activa bool }
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<10)).Decode(&q) != nil {
			jsonResp(w, 400, map[string]string{"error": "JSON invalido"})
			return
		}
		os.MkdirAll(m.dir, 0o700)
		pon, quita := "apagada", "encendida"
		if q.Activa {
			pon, quita = quita, pon
		}
		os.Remove(filepath.Join(m.dir, quita))
		os.WriteFile(filepath.Join(m.dir, pon), nil, 0o600)
	}
	type notaJ struct {
		N     int    `json:"n"`
		T     string `json:"t"`
		Texto string `json:"texto"`
	}
	ns := []notaJ{}
	for i, x := range m.notas {
		if x.Texto != "" {
			ns = append(ns, notaJ{i, x.T, x.Texto})
		}
	}
	jsonResp(w, 200, map[string]any{"activa": memActiva(cli), "notas": ns, "despertar": m.despierta(MemLineas)})
	if r.Method != "GET" {
		go refrescaMemoria(cli)
	}
}

// refrescaMemoria: olvidar, borrar o apagar vale tambien para las conversaciones ya abiertas (la memoria se fija al abrir una;
// sin esto, lo olvidado seguia en su prompt). Orden de candados: c.mu y luego el de la memoria, como al anotar y al compactar
func refrescaMemoria(cli string) {
	convsMu.Lock()
	var cs []*conversacion
	for _, c := range convs {
		if c.Cliente == cli {
			cs = append(cs, c)
		}
	}
	convsMu.Unlock()
	for _, c := range cs {
		c.mu.Lock() // c.Memoria se lee con su candado (antes se leia con el de convs: carrera con dos refrescos a la vez)
		if c.Memoria != "" {
			c.Memoria, c.tokMem = textoMemoria(cli), 0
			c.guarda()
		}
		c.mu.Unlock()
	}
}

// recordarAgente: lo que el agente guarda con la herramienta recordar, ya aprobado por la persona
func recordarAgente(cli, x string) (string, error) {
	if !memActiva(cli) {
		return "", errors.New("la memoria está apagada")
	}
	mu := candado(dirMemoria(cli))
	mu.Lock()
	defer mu.Unlock()
	if cargaMemoria(cli).anota([]string{x}, true) == 0 {
		return "ya lo sabía (o la nota quedó vacía)", nil
	}
	go refrescaMemoria(cli)
	return "guardado en la memoria", nil
}
