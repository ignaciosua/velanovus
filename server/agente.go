package main

// Agente en carpetas: herramientas de archivos encerradas en las carpetas que la persona permite
// (agente.json, junto a local.json), con modos de permiso y puntos de restauración en un git aparte
// (no toca el .git de la carpeta). Solo local: el servidor siempre escucha en 127.0.0.1.

import (
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
)

// Modos, de menos a más libertad (como los de otros agentes de código). No hay "acceso total" a propósito.
const (
	ModoPlanear   = "planear"   // lee y propone; no cambia nada
	ModoPreguntar = "preguntar" // lee; pregunta antes de cada cambio y de cada comando (por defecto)
	ModoEditar    = "editar"    // lee y cambia archivos; pregunta antes de cada comando
	ModoAuto      = "auto"      // todo dentro de la carpeta; los comandos van en la caja sin red
)

// Respuestas de decide.
const (
	Si       = "si"
	Pregunta = "pregunta"
	No       = "no"
)

// decide: si una acción ("leer", "cambiar" o "comando") se hace, se pregunta o no se permite en un modo.
func decide(modo, accion string) string {
	if accion == "leer" {
		return Si
	}
	switch modo {
	case ModoPreguntar:
		return Pregunta
	case ModoEditar:
		if accion == "cambiar" {
			return Si
		}
		return Pregunta
	case ModoAuto:
		return Si
	}
	return No // planear, o un modo desconocido
}

type Carpeta struct {
	Ruta    string   `json:"ruta"`
	Modo    string   `json:"modo"`
	Siempre []string `json:"siempre,omitempty"` // comandos que se permiten sin preguntar en esta carpeta ("npm test")
	Nunca   []string `json:"nunca,omitempty"`   // comandos que nunca se permiten, en ningún modo ("git push")
	// los comandos pueden bajar dependencias de los repositorios conocidos sin preguntar (agente_red.go)
	Descargas bool `json:"descargas,omitempty"`
	// false: no guarda ni usa lecciones de esta carpeta (agente_lecciones.go)
	Aprender *bool `json:"aprender,omitempty"`
}

type ConfAgente struct {
	Carpetas  []Carpeta `json:"carpetas"`
	Incluidas string    `json:"habilidades,omitempty"`          // las que trae Velanovus: "", "momento" o "no" (agente_incluidas.go)
	Apagadas  []string  `json:"habilidades_apagadas,omitempty"` // de esas, las que no
	Hoja      string    `json:"hoja_de_ruta,omitempty"`         // "si" la enciende (agente_hoja.go)
	Plano     string    `json:"plano,omitempty"`                // "si" lo enciende (agente_plano.go)
}

func rutaConfAgente(configPath string) string {
	return filepath.Join(filepath.Dir(configPath), "agente.json")
}

// cargaAgente lee agente.json; si no existe, el agente está apagado (sin carpetas).
func cargaAgente(path string) (ConfAgente, error) {
	var c ConfAgente
	b, err := os.ReadFile(path)
	if errors.Is(err, fs.ErrNotExist) {
		return c, nil
	}
	if err != nil {
		return c, err
	}
	d := json.NewDecoder(bytes.NewReader(b))
	d.DisallowUnknownFields()
	if err := d.Decode(&c); err != nil {
		return c, fmt.Errorf("%s: %v", path, err)
	}
	for i, k := range c.Carpetas {
		if !filepath.IsAbs(k.Ruta) {
			return c, fmt.Errorf("%s: carpeta %q: la ruta debe ser absoluta", path, k.Ruta)
		}
		if k.Modo == "" {
			c.Carpetas[i].Modo = ModoPreguntar
		} else if decide(k.Modo, "cambiar") == No && k.Modo != ModoPlanear {
			return c, fmt.Errorf("%s: carpeta %q: modo %q desconocido (planear, preguntar, editar o auto)", path, k.Ruta, k.Modo)
		}
		if home, _ := os.UserHomeDir(); esRaiz(filepath.Clean(k.Ruta)) || filepath.Clean(k.Ruta) == filepath.Clean(home) {
			return c, fmt.Errorf("%s: carpeta %q: elige una carpeta concreta, no / ni toda tu carpeta personal", path, k.Ruta)
		}
	}
	return c, nil
}

var errFuera = errors.New("fuera de la carpeta permitida")

var cerrojos sync.Map // ruta real -> *sync.Mutex: una acción a la vez por carpeta (el git de puntos no admite dos)

func (e *Espacio) cerrojo() func() {
	m, _ := cerrojos.LoadOrStore(e.Raiz, &sync.Mutex{})
	m.(*sync.Mutex).Lock()
	return m.(*sync.Mutex).Unlock
}

// Espacio: una carpeta permitida, ya resuelta, con su git de puntos de restauración.
type Espacio struct {
	Raiz           string // ruta real, sin enlaces
	Modo           string
	Siempre, Nunca []string
	Descargas      bool     // los comandos pueden bajar de los repositorios conocidos sin preguntar (agente_red.go)
	soloRepos      bool     // el internet de este paso es solo el de los repositorios conocidos
	protege        []string // rutas de solo lectura para el comando de este paso (agente_copias.go)
	git            string   // --git-dir de los puntos (en el estado de Velanovus, no en la carpeta)
	NoAprende      bool     // "aprender": false en agente.json (agente_lecciones.go)
	ctx            context.Context
	encargo        *encargo         // el trabajo en marcha (agente_encargo.go); lo de abajo es de este turno
	guarda         func([]*mensaje) // deja la conversación en el disco después de cada paso
	pendientes     []pendiente      // lo que necesita permiso, para preguntarlo junto al final
	preguntaYa     bool
	primerPunto    string // cómo estaba todo antes del primer cambio: «Deshacer todo»
	plan, cliente  string
	temporal       string // el /tmp de sus comandos mientras dura el trabajo (agente_comandos.go)
	salidasGuard   int    // contador de salidas largas guardadas en temporal (/tmp/salida-N.log)
	Incluidas      string
	Apagadas       []string
	Hoja           string
	hoja           *hojaRuta // la de este turno (agente_hoja.go)
	Plano          string
	plano          *plano          // el de este turno (agente_plano.go)
	habs           []habilidad     // las de este turno (agente_habilidades.go)
	habsDadas      map[string]bool // habilidades ya entregadas completas al inicio del turno
	habTotal       int             // si hay más de maxHabilidades: cuántas; habs son las que vienen al caso
	habPedido      string          // y con qué pedido se buscaron
}

func abreEspacio(c Carpeta, estado string) (*Espacio, error) {
	r, err := filepath.EvalSymlinks(c.Ruta)
	if err != nil {
		return nil, err
	}
	if st, err := os.Stat(r); err != nil || !st.IsDir() {
		return nil, fmt.Errorf("%s no es una carpeta", c.Ruta)
	}
	h := sha256.Sum256([]byte(r))
	return &Espacio{Raiz: r, Modo: c.Modo, Siempre: c.Siempre, Nunca: c.Nunca, Descargas: c.Descargas, NoAprende: c.Aprender != nil && !*c.Aprender, git: filepath.Join(estado, "agente", "puntos", hex.EncodeToString(h[:8])+".git")}, nil
}

// ruta: la ruta real de p (relativa a la carpeta o absoluta) si queda dentro; los enlaces se resuelven
// antes de comparar, también los de las carpetas de arriba de un archivo que todavía no existe.
// ponytail: se comprueba y luego se usa (no hay os.Root en Go 1.22); las acciones del agente van de una
// en una, así que nadie cambia un enlace entre las dos. Con Go >= 1.24, os.Root lo cierra del todo.
func (e *Espacio) ruta(p string) (string, error) {
	if p == "" {
		p = "."
	}
	if !filepath.IsAbs(p) {
		p = filepath.Join(e.Raiz, p)
	}
	real, resto := filepath.Clean(p), ""
	for {
		r, err := filepath.EvalSymlinks(real)
		if err == nil {
			real = filepath.Join(r, resto)
			break
		}
		if !errors.Is(err, fs.ErrNotExist) || esRaiz(real) {
			return "", err
		}
		resto, real = filepath.Join(filepath.Base(real), resto), filepath.Dir(real)
	}
	if r, err := filepath.Rel(e.Raiz, real); err != nil || !filepath.IsLocal(r) { // IsLocal: tampoco CON, NUL ni a.txt:flujo en Windows
		return "", fmt.Errorf("%s: %w", p, errFuera)
	}
	return real, nil
}

// esRaiz: / o C:\
func esRaiz(p string) bool { return filepath.Dir(p) == p }

func (e *Espacio) rel(p string) string { // con / en todos los sistemas: así la ven el modelo y git
	r, _ := filepath.Rel(e.Raiz, p)
	return filepath.ToSlash(r)
}

// paraCambiar: como ruta, pero nunca la carpeta misma ni dentro de un .git (el historial de la persona).
func (e *Espacio) paraCambiar(p string) (string, error) {
	r, err := e.ruta(p)
	if err != nil {
		return "", err
	}
	if r == e.Raiz {
		return "", errors.New("no se puede cambiar la carpeta completa")
	}
	for _, x := range strings.Split(e.rel(r), "/") {
		if strings.EqualFold(strings.TrimRight(x, ". "), ".git") { // Windows abre el mismo con .GIT o «.git.»
			return "", errors.New("los archivos de .git no se tocan: usa los comandos de git")
		}
	}
	return r, nil
}

const (
	maxLee        = 256 << 10 // tope interno (fuentes/oficina/AGENTS)
	maxLeeRango   = 4 << 20   // tope para leer por rangos de líneas archivos grandes
	maxLeePaso    = 24000     // tope por llamada de la herramienta leer (evita inflar el contexto de golpe)
	maxLineasPaso = 400       // líneas por defecto de la herramienta leer
	maxBusca      = 200       // coincidencias
	maxLista      = 500       // entradas
	maxPunto      = 50 << 20  // archivos más grandes no entran a los puntos de restauración
	lineaCorta    = 200
)

// Herramientas: nombre -> acción para decide. Las que no son "leer" guardan antes un punto de restauración
// (también los comandos: lo que cambien dentro de la carpeta se puede deshacer).
var herramientas = map[string]string{"listar": "leer", "leer": "leer", "buscar": "leer", "explorar": "leer", "escribir": "cambiar", "editar": "cambiar", "mover": "cambiar", "borrar": "cambiar", "ejecutar": "comando",
	"habilidad": "leer", "buscar_habilidad": "leer", "recordar": "memoria", "plan": "leer", "avanza": "leer", "objeta": "leer", "pagina": "leer", "experto": "cambiar"}

func texto(a map[string]any, k string) string { s, _ := a[k].(string); return s }

func entero(a map[string]any, k string) int {
	switch v := a[k].(type) {
	case float64:
		return int(v)
	case int:
		return v
	case string:
		var n int
		fmt.Sscan(strings.TrimSpace(v), &n)
		return n
	}
	return 0
}

// usa ejecuta una herramienta ya permitida y devuelve el texto para el modelo y, si cambió algo,
// el punto de restauración de antes del cambio (para "deshacer").
func (e *Espacio) usa(h string, a map[string]any) (res, punto string, err error) {
	defer e.cerrojo()()
	accion, ok := herramientas[h]
	if !ok {
		return "", "", fmt.Errorf("herramienta desconocida: %s", h)
	}
	if accion != "leer" {
		if _, err := exec.LookPath("git"); err != nil {
			return "", "", errors.New(sinGitAviso)
		}
		if punto, err = e.Punto("antes de " + h + " " + texto(a, "ruta") + texto(a, "de") + texto(a, "comando")); err != nil {
			return "", "", fmt.Errorf("no pude guardar el punto de restauración, no cambié nada: %v", err)
		}
	}
	switch h {
	case "listar":
		res, err = e.listar(texto(a, "ruta"))
	case "leer":
		res, err = e.leerRango(texto(a, "ruta"), entero(a, "desde"), entero(a, "hasta"))
	case "habilidad":
		res, err = e.cargaHabilidad(texto(a, "nombre"))
	case "buscar_habilidad":
		res, err = e.buscaHabilidad(texto(a, "consulta"))
	case "buscar":
		res, err = e.buscar(texto(a, "patron"), texto(a, "ruta"))
	case "escribir":
		res, err = e.escribir(texto(a, "ruta"), texto(a, "contenido"))
	case "editar":
		res, err = e.editar(texto(a, "ruta"), texto(a, "busca"), texto(a, "reemplaza"))
	case "mover":
		res, err = e.mover(texto(a, "de"), texto(a, "a"))
	case "borrar":
		res, err = e.borrar(texto(a, "ruta"))
	case "pagina":
		res, err = e.pagina(texto(a, "ruta"), texto(a, "prueba"), texto(a, "al_recargar"))
	case "experto":
		res, err = e.experto(e.cliente, texto(a, "pedido"), strings.Split(texto(a, "archivos"), ","), a["red"] == true)
	case "ejecutar":
		red, _ := a["red"].(bool)
		res, err = e.ejecutar(texto(a, "comando"), red)
	}
	if err == nil && (h == "escribir" || h == "editar") {
		if mal := e.sintaxis(texto(a, "ruta")); mal != "" {
			res += "\nOJO: el archivo quedó con un error de sintaxis. Corrígelo antes de seguir:\n" + mal
		}
	}
	return res, punto, err
}

func (e *Espacio) listar(p string) (string, error) {
	r, err := e.ruta(p)
	if err != nil {
		return "", err
	}
	es, err := os.ReadDir(r)
	if err != nil {
		return "", err
	}
	var b strings.Builder
	n := 0
	for _, x := range es {
		if x.Name() == ".git" {
			continue
		}
		if n++; n > maxLista {
			fmt.Fprintf(&b, "… y %d más\n", len(es)-maxLista)
			break
		}
		if x.IsDir() {
			fmt.Fprintf(&b, "%s/\n", x.Name())
		} else if i, err := x.Info(); err == nil {
			fmt.Fprintf(&b, "%s  %d bytes\n", x.Name(), i.Size())
		}
	}
	if n == 0 {
		return "(vacía)", nil
	}
	return b.String(), nil
}

func binario(b []byte) bool { return bytes.IndexByte(b[:min(len(b), 8000)], 0) >= 0 }

func (e *Espacio) leer(p string) (string, error) {
	r, err := e.ruta(p)
	if err != nil {
		return "", err
	}
	f, err := os.Open(r)
	if err != nil {
		return "", err
	}
	defer f.Close()
	st, _ := f.Stat()
	if st.IsDir() {
		return "", fmt.Errorf("%s es una carpeta: usa listar", p)
	}
	if esOficina(p) && st.Size() <= maxOficina {
		if todo, err := io.ReadAll(f); err == nil {
			if t := textoOficina(p, todo); t != "" {
				return "(texto de " + filepath.Base(p) + "; para cambiarlo usa un programa, no editar ni escribir)\n" + corta(t, maxLee), nil
			}
		}
		f.Seek(0, io.SeekStart)
	}
	b := make([]byte, min(st.Size(), maxLee))
	n, _ := f.Read(b)
	b = b[:n]
	if binario(b) {
		return fmt.Sprintf("(archivo binario de %d bytes)", st.Size()), nil
	}
	guardianRevisaTexto("agente", r, string(b))
	if st.Size() > maxLee {
		return string(b) + fmt.Sprintf("\n… (cortado: el archivo tiene %d bytes)", st.Size()), nil
	}
	return string(b), nil
}

// leerRango lee un archivo acotado por líneas y bytes al ingresar (evita meter 80k tokens en un paso y romper el KV cache después).
// Archivos cortos sin rango se devuelven tal cual, para facilitar copiar texto exacto en editar.
func (e *Espacio) leerRango(p string, desde, hasta int) (string, error) {
	if desde <= 0 && hasta <= 0 {
		t, err := e.leer(p)
		if err != nil {
			return "", err
		}
		ls := strings.Split(t, "\n")
		if len(t) <= maxLeePaso && len(ls) <= maxLineasPaso {
			return t, nil
		}
		return recortaLineas(p, ls, 1, min(maxLineasPaso, len(ls)), len(t), false), nil
	}
	r, err := e.ruta(p)
	if err != nil {
		return "", err
	}
	f, err := os.Open(r)
	if err != nil {
		return "", err
	}
	defer f.Close()
	st, _ := f.Stat()
	if st.IsDir() {
		return "", fmt.Errorf("%s es una carpeta: usa listar", p)
	}
	var t string
	if esOficina(p) && st.Size() <= maxOficina {
		t, err = e.leer(p)
		if err != nil {
			return "", err
		}
	} else {
		b := make([]byte, min(st.Size(), maxLeeRango))
		n, _ := f.Read(b)
		b = b[:n]
		if binario(b) {
			return fmt.Sprintf("(archivo binario de %d bytes)", st.Size()), nil
		}
		t = string(b)
	}
	ls := strings.Split(t, "\n")
	if desde <= 0 {
		desde = 1
	}
	if desde > len(ls) {
		return fmt.Sprintf("(el archivo %s tiene %d líneas; desde=%d queda fuera de rango)", p, len(ls), desde), nil
	}
	if hasta <= 0 {
		hasta = min(desde+maxLineasPaso-1, len(ls))
	} else {
		hasta = min(max(hasta, desde), len(ls))
	}
	return recortaLineas(p, ls, desde, hasta, int(st.Size()), true), nil
}

func recortaLineas(p string, ls []string, desde, hasta, totalBytes int, conCabecera bool) string {
	var b strings.Builder
	fin := desde - 1
	for i := desde - 1; i < hasta; i++ {
		linea := ls[i]
		if b.Len() > 0 && b.Len()+1+len(linea) > maxLeePaso {
			break
		}
		if b.Len() > 0 {
			b.WriteByte('\n')
		}
		if len(linea) > maxLeePaso {
			b.WriteString(strings.ToValidUTF8(linea[:maxLeePaso], ""))
			fin = i + 1
			break
		}
		b.WriteString(linea)
		fin = i + 1
	}
	cuerpo := b.String()
	if conCabecera {
		cuerpo = fmt.Sprintf("(líneas %d–%d de %d de %s)\n%s", desde, fin, len(ls), p, cuerpo)
	}
	if fin < len(ls) {
		sig := min(fin+maxLineasPaso, len(ls))
		cuerpo += fmt.Sprintf("\n… (mostradas líneas %d–%d de %d, %d bytes; usa leer con desde=%d y hasta=%d, o buscar)", desde, fin, len(ls), totalBytes, fin+1, sig)
	}
	return cuerpo
}

func (e *Espacio) buscar(patron, p string) (string, error) {
	re, err := regexp.Compile(patron)
	if err != nil {
		return "", fmt.Errorf("patrón inválido: %v", err)
	}
	r, err := e.ruta(p)
	if err != nil {
		return "", err
	}
	var out []string
	err = filepath.WalkDir(r, func(f string, d fs.DirEntry, err error) error {
		if err != nil || len(out) >= maxBusca {
			return filepath.SkipDir
		}
		if d.IsDir() {
			if f != r && (strings.HasPrefix(d.Name(), ".") || d.Name() == "node_modules") {
				return filepath.SkipDir
			}
			return nil
		}
		if i, err := d.Info(); err != nil || !i.Mode().IsRegular() || i.Size() > 2<<20 {
			return nil
		}
		b, err := os.ReadFile(f)
		if err != nil || binario(b) {
			return nil
		}
		for i, l := range strings.Split(string(b), "\n") {
			if re.MatchString(l) {
				if len(l) > lineaCorta {
					l = l[:lineaCorta] + "…"
				}
				if out = append(out, fmt.Sprintf("%s:%d: %s", e.rel(f), i+1, l)); len(out) >= maxBusca {
					break
				}
			}
		}
		return nil
	})
	if len(out) == 0 {
		return "(sin coincidencias)", nil
	}
	return strings.Join(out, "\n"), nil
}

// creaDirs crea las carpetas que falten con permisos normales (0755): el servidor corre con umask 077 y las
// carpetas del proyecto de la persona no deben quedar privadas.
func creaDirs(d string) error {
	if _, err := os.Stat(d); err == nil {
		return nil
	}
	if err := creaDirs(filepath.Dir(d)); err != nil {
		return err
	}
	if err := os.Mkdir(d, 0o755); err != nil && !errors.Is(err, fs.ErrExist) {
		return err
	}
	return os.Chmod(d, 0o755)
}

func escribeAtomico(r string, b []byte) error {
	modo := os.FileMode(0o644)
	if st, err := os.Stat(r); err == nil {
		modo = st.Mode().Perm()
	}
	if err := creaDirs(filepath.Dir(r)); err != nil {
		return err
	}
	t, err := os.CreateTemp(filepath.Dir(r), ".velanovus-*")
	if err != nil {
		return err
	}
	defer os.Remove(t.Name())
	if _, err := t.Write(b); err != nil {
		t.Close()
		return err
	}
	if err := t.Close(); err != nil {
		return err
	}
	if err := os.Chmod(t.Name(), modo); err != nil {
		return err
	}
	return os.Rename(t.Name(), r)
}

func (e *Espacio) escribir(p, contenido string) (string, error) {
	r, err := e.paraCambiar(p)
	if err != nil {
		return "", err
	}
	if st, err := os.Stat(r); err == nil && st.IsDir() {
		return "", fmt.Errorf("%s es una carpeta", p)
	}
	if err := escribeAtomico(r, []byte(contenido)); err != nil {
		return "", err
	}
	return fmt.Sprintf("escribí %s (%d bytes)", e.rel(r), len(contenido)), nil
}

func (e *Espacio) editar(p, busca, reemplaza string) (string, error) {
	r, err := e.paraCambiar(p)
	if err != nil {
		return "", err
	}
	b, err := os.ReadFile(r)
	if err != nil {
		return "", err
	}
	switch n := strings.Count(string(b), busca); {
	case busca == "":
		return "", errors.New("busca está vacío: copia exacto el texto que quieres cambiar")
	case busca == reemplaza:
		return "", errors.New("busca y reemplaza son iguales, así que no cambié nada: pon en reemplaza el texto ya corregido")
	case n == 0:
		return "", fmt.Errorf("no encontré ese texto en %s: léelo otra vez y copia el texto exacto", p)
	case n > 1:
		return "", fmt.Errorf("ese texto aparece %d veces en %s: incluye más renglones para que sea único", n, p)
	}
	if err := escribeAtomico(r, []byte(strings.Replace(string(b), busca, reemplaza, 1))); err != nil {
		return "", err
	}
	return "edité " + e.rel(r), nil
}

func (e *Espacio) mover(de, a string) (string, error) {
	rd, err := e.paraCambiar(de)
	if err != nil {
		return "", err
	}
	ra, err := e.paraCambiar(a)
	if err != nil {
		return "", err
	}
	if _, err := os.Lstat(ra); err == nil {
		return "", fmt.Errorf("%s ya existe", a)
	}
	if err := creaDirs(filepath.Dir(ra)); err != nil {
		return "", err
	}
	if err := os.Rename(rd, ra); err != nil {
		return "", err
	}
	return fmt.Sprintf("moví %s a %s", e.rel(rd), e.rel(ra)), nil
}

func (e *Espacio) borrar(p string) (string, error) {
	r, err := e.paraCambiar(p)
	if err != nil {
		return "", err
	}
	if _, err := os.Lstat(r); err != nil {
		return "", err
	}
	if err := os.RemoveAll(r); err != nil {
		return "", err
	}
	return "borré " + e.rel(r), nil
}

// --- Puntos de restauración: un git propio de Velanovus con la carpeta como árbol de trabajo ---

func (e *Espacio) g(args ...string) (string, error) {
	c := exec.Command("git", append([]string{"--git-dir=" + e.git, "--work-tree=" + e.Raiz, "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false",
		"-c", "user.name=Velanovus", "-c", "user.email=velanovus@localhost", "-c", "core.autocrlf=false", "-c", "core.quotepath=false"}, args...)...)
	c.Env = append(os.Environ(), "GIT_CONFIG_GLOBAL=/dev/null", "GIT_CONFIG_NOSYSTEM=1", "LC_ALL=C")
	var out, errb bytes.Buffer
	c.Stdout, c.Stderr = &out, &errb
	if err := c.Run(); err != nil {
		return "", fmt.Errorf("git %s: %v: %s", args[0], err, strings.TrimSpace(errb.String()))
	}
	return strings.TrimSpace(out.String()), nil
}

// Punto guarda cómo está la carpeta (qué entra y qué no: agente_copias.go) y devuelve su id.
func (e *Espacio) Punto(mensaje string) (string, error) {
	if _, err := os.Stat(e.git); err != nil {
		if err := os.MkdirAll(filepath.Dir(e.git), 0o700); err != nil {
			return "", err
		}
		if _, err := e.g("init", "-q"); err != nil {
			return "", err
		}
	}
	sin, guarda := e.revisaCopias() // ponytail: recorre la carpeta en cada punto; con carpetas enormes, usar git status --porcelain
	var fuera strings.Builder
	for _, r := range sin {
		fuera.WriteString("/" + escapaIgnora(r) + "\n")
	}
	if err := os.WriteFile(filepath.Join(e.git, "info", "exclude"), []byte(fuera.String()), 0o600); err != nil {
		return "", err
	}
	if _, err := e.g("add", "-A"); err != nil {
		return "", err
	}
	if len(guarda) > 0 { // lo ignorado que cabe: por un archivo, que la lista puede ser larga
		if err := e.conRutas(guarda, "add", "-f"); err != nil {
			return "", err
		}
	}
	if len(sin) > 0 { // lo que antes cabía y ya no: que deje de seguirse, sin tocar el archivo
		if err := e.conRutas(sin, "rm", "-r", "-q", "--cached", "--ignore-unmatch"); err != nil {
			return "", err
		}
	}
	head, _ := e.g("rev-parse", "-q", "--verify", "HEAD")
	if _, err := e.g("diff", "--cached", "--quiet"); err == nil && head != "" {
		return head, nil // nada cambió desde el último punto
	}
	if _, err := e.g("commit", "-q", "--allow-empty", "-m", mensaje); err != nil {
		return "", err
	}
	return e.g("rev-parse", "HEAD")
}

// escapaIgnora: una ruta literal para un archivo de exclusiones de git.
func escapaIgnora(r string) string {
	return regexp.MustCompile(`([\\*?\[\]! #])`).ReplaceAllString(r, `\$1`)
}

func (e *Espacio) conRutas(rutas []string, args ...string) error {
	f := filepath.Join(e.git, "velanovus-rutas")
	if err := os.WriteFile(f, []byte(strings.Join(rutas, "\x00")), 0o600); err != nil {
		return err
	}
	defer os.Remove(f)
	_, err := e.g(append([]string{"--literal-pathspecs"}, append(args, "--pathspec-from-file="+f, "--pathspec-file-nul")...)...)
	return err
}

// Vuelve deja la carpeta como en el punto id: restaura lo cambiado y lo borrado, y quita lo creado después
// (lo que no entra a los puntos no se toca). Antes guarda cómo estaba, para rehacer.
func (e *Espacio) Vuelve(id string) (antes string, err error) {
	defer e.cerrojo()()
	if _, err := e.g("cat-file", "-e", id+"^{commit}"); err != nil {
		return "", fmt.Errorf("no existe ese punto de restauración")
	}
	if antes, err = e.Punto("antes de volver a " + id[:min(len(id), 12)]); err != nil {
		return "", err
	}
	// Lo ignorado que ese punto no tenía (de antes de que se guardara, o creado después) se queda: deshacer no lo borra.
	s, err := e.g("ls-files", "-z", "-c", "-i", "--exclude-per-directory=.gitignore")
	if err != nil {
		return "", err
	}
	if guarda := strings.Split(strings.Trim(s, "\x00"), "\x00"); guarda[0] != "" {
		if s, err := e.g("ls-tree", "-r", "-z", "--name-only", id); err != nil {
			return "", err
		} else {
			tenia := strings.Split(s, "\x00")
			var deja []string
			for _, r := range guarda {
				if !tocaRuta(tenia, r) {
					deja = append(deja, r)
				}
			}
			if len(deja) > 0 {
				if err := e.conRutas(deja, "rm", "-r", "-q", "--cached", "--ignore-unmatch"); err != nil {
					return "", err
				}
			}
		}
	}
	if _, err := e.g("read-tree", "-u", "--reset", id); err != nil {
		return "", err
	}
	_, err = e.g("commit", "-q", "--allow-empty", "-m", "volví a "+id[:min(len(id), 12)])
	return antes, err
}

// Puntos: los últimos puntos, del más nuevo al más viejo: "id unix mensaje".
func (e *Espacio) Puntos(n int) ([]string, error) {
	if _, err := os.Stat(e.git); err != nil {
		return nil, nil
	}
	s, err := e.g("log", fmt.Sprintf("-%d", n), "--format=%H %ct %s")
	if err != nil || s == "" {
		return nil, err
	}
	return strings.Split(s, "\n"), nil
}
