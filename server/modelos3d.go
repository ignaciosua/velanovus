package main

import (
	"encoding/base64"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"log"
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
)

var dirModelos3d = flag.String("modelos3d", catalogo("modelos3d"), "catalogo de modelos 3D (scripts/models get modelos3d); vacio: sin 3D")
var dirMios3d = flag.String("mios3d", datos("modelos3d"), "modelos 3D bajados al usarse y generados aqui; vacio: en la carpeta del catalogo")

func mios3d(partes ...string) string {
	d := *dirMios3d
	if d == "" {
		d = *dirModelos3d
	}
	return filepath.Join(append([]string{d}, partes...)...)
}

type modelo3d struct {
	ID  string    `json:"id"`
	T   string    `json:"t"`
	C   string    `json:"c"`
	K   string    `json:"k"`
	M   []float64 `json:"m"`
	Tri int       `json:"tri"`
	Rig bool      `json:"rig"`
	IK  string    `json:"ik"`
}

var (
	cat3dUna   sync.Once
	cat3d      []modelo3d
	cat3dV     []float32
	cat3dPos   map[string]int
	cat3dErr   error
	reID3d     = regexp.MustCompile(`^[a-z0-9-]{3,80}$`)
	glbMu      sync.Map
	bajaGLB    = func(id string) ([]byte, error) { return descargaGLB("https://polyfork.dev/cdn/" + id + ".glb") } // se cambia en las pruebas
	reLugar3d  = regexp.MustCompile(`(?i)\b(interior|room|hallway|corridor|cave|cavern|grotto|dungeon|chamber|cellar|basement)$`)
	reCuadro3d = regexp.MustCompile(`(?i)\b(painting|paintings|picture|portrait|artwork|canvas art|framed art)$`)
	reTres     = regexp.MustCompile(`(?i)\b3\s?d\b|tridimensional|three\.?js|en tres dimensiones`)
	planea3LLM = func(msg string) (string, error) {
		return completaT([]*mensaje{{Role: "system", Content: "Eres un disenador de juegos y escenas 3D."}, {Role: "user", Content: "Pedido: " + recorta(msg, 600) +
			"\n\nLista los modelos 3D para una escena COMPLETA e integrada: lo principal del pedido y lo que lo rodea en la vida real (personajes, animales, vehiculos, edificios, " +
			"puentes, arboles, plantas, rocas, muebles, objetos; no el suelo, el cielo, el agua ni los caminos; en un interior solo lo que hay DENTRO, no el cuarto, la casa, la cueva ni el edificio). Por ejemplo, para una pagoda: japanese pagoda, wooden arched bridge, stone lantern, " +
			"cherry blossom tree, garden rock, bamboo. Empieza por el protagonista o lo principal. Responde SOLO los nombres en ingles (traduce todas las palabras: un ajolote es axolotl) separados por coma, maximo 8, concretos y con el tipo que se pide " +
			"(japanese pagoda, red sports car, fox, pine tree)."}}, 80, 0.3)
	}
)

func cargaCat3d() error {
	cat3dUna.Do(func() {
		if *dirModelos3d == "" {
			cat3dErr = errors.New("sin catalogo 3D")
			return
		}
		b, err := os.ReadFile(filepath.Join(*dirModelos3d, "catalogo.json"))
		if err == nil {
			err = json.Unmarshal(b, &cat3d)
		}
		if err == nil {
			cat3dV, err = leeF32(filepath.Join(*dirModelos3d, "vectores.f32"), len(cat3d))
		}
		cat3dPos = map[string]int{}
		for i, m := range cat3d {
			cat3dPos[m.ID] = i
		}
		cat3dErr = err
	})
	return cat3dErr
}

func busca3d(nombre string, q []float32) int {
	u, mejor, k := ultima(strings.ToLower(nombre)), float32(-9), 0
	for i, m := range cat3d {
		s := punto(cat3dV[i*dimVec:(i+1)*dimVec], q)
		if ultima(strings.ToLower(m.T)) == u {
			s += 0.1
		}
		if strings.EqualFold(m.T, strings.TrimSpace(nombre)) {
			s += 0.1
		}
		if s > mejor || s == mejor && m.Tri < cat3d[k].Tri {
			mejor, k = s, i
		}
	}
	return k
}

// planeaModelos: la nota con los modelos elegidos ("" si no hay catalogo o no hace falta)
// fondo3d: descargas y creaciones de modelos en segundo plano (las pruebas las esperan antes de restaurar lo simulado)
var fondo3d sync.WaitGroup

func planeaModelos(msg, cli string, gen bool) (string, []string) {
	if cargaCat3d() != nil {
		return "", nil
	}
	t, err := planea3LLM(msg)
	if err != nil {
		t, err = planea3LLM(msg)
	}
	if err != nil {
		log.Printf("planea modelos 3D: Bonsai fallo: %v", err)
		return "", nil
	}
	var nombres []string
	for _, n := range strings.Split(strings.ToLower(t), ",") {
		if n = strings.TrimPrefix(strings.Trim(strings.TrimSpace(n), "\"'.*-\n"), "low poly "); reNombreSprite.MatchString(n) && !reLugar3d.MatchString(n) && len(nombres) < 8 {
			if reCuadro3d.MatchString(n) {
				n = "framed wall art"
			}
			nombres = append(nombres, n)
		}
	}
	if len(nombres) == 0 {
		log.Printf("planea modelos 3D: sin nombres en %s", deTexto(t))
		return "", nil
	}
	vs, err := pideVectores(nombres, "consulta")
	if err != nil || len(vs) != len(nombres) {
		vs, err = pideVectores(nombres, "consulta")
	}
	if err != nil || len(vs) != len(nombres) {
		log.Printf("planea modelos 3D: vectores fallaron (%d de %d): %v", len(vs), len(nombres), err)
		return "", nil
	}
	var b strings.Builder
	b.WriteString("\n[Modelos 3D ya elegidos de la biblioteca: usa modelo(\"id\") con EXACTAMENTE estos ids (devuelve al instante un THREE.Group listo para scene.add; el modelo aparece dentro en cuanto carga). " +
		"Medidas reales en metros; cada modelo esta apoyado en y=0, centrado en x/z y mirando hacia +Z:")
	ids, vistos := []string{}, map[string]bool{}
	ms, faltan, def, nuevos, fuera := make([]modelo3d, len(nombres)), []string{}, []float64{}, 0, map[int]bool{}
	for j, n := range nombres {
		ms[j] = cat3d[busca3d(n, vs[j])]
		if !gen || !faltaEnCatalogo(n, ms[j].T) && len(sinPalabras(n, ms[j].T)) == 0 {
			continue
		}
		if ya := yaGen3d(idGen3d(n)); ya || nuevos < maxGen3d {
			if !ya {
				nuevos++
			}
			faltan, def = append(faltan, n), append(def, ms[j].M[1])
		} else if faltaEnCatalogo(n, ms[j].T) {
			fuera[j] = true
		}
	}
	alto, tip, lote := map[string]float64{}, map[string][]float64{}, []gen3dPedido{}
	if len(faltan) > 0 {
		hs, ts := altos(faltan, def)
		for i, h := range hs {
			alto[faltan[i]], tip[faltan[i]] = h, ts[i]
		}
	}
	nom0, id0, tam0 := "", "", 0.0 // lo principal (planea3LLM empieza por el), su id y su lado mayor
	marca := func(n string, m ...float64) {
		if nom0 == "" {
			nom0, id0, tam0 = n, ids[len(ids)-1], slices.Max(m)
		}
	}
	for j, n := range nombres {
		if h, ok := alto[n]; ok {
			id := idGen3d(n)
			if vistos[id] {
				continue
			}
			vistos[id] = true
			ids = append(ids, id)
			lote = append(lote, gen3dPedido{id, n, h, tip[n]})
			if m := corrigeMedidas(medidasGen3d(id), escala3d(id)); len(m) == 3 {
				fmt.Fprintf(&b, "\n- modelo(%q): %s, %.1f x %.1f x %.1f m (hecho a la medida para este juego)", id, n, m[0], m[1], m[2])
				marca(n, m...)
			} else { // aun no existe: lo ancho se sabe al cargar
				if t := tip[n]; len(t) == 3 {
					marca(n, h, 0.5*t[0], 0.5*t[2]) // compactoGen lo deja en ~la mitad de su largo tipico
				} else {
					marca(n, h)
				}
				fmt.Fprintf(&b, "\n- modelo(%q): %s, %.1f m de alto y de ancho y fondo parecidos (hecho a la medida para este juego; dejale espacio alrededor)", id, n, h)
			}
			continue
		}
		m := ms[j]
		if vistos[m.ID] || fuera[j] {
			continue
		}
		vistos[m.ID] = true
		ids = append(ids, m.ID)
		anim := ""
		if m.C == "character" && m.Rig {
			anim = "; personaje animado: anima(g, \"Walk\"), \"Run\" o \"Idle\""
		}
		mm := corrigeMedidas(m.M, escala3d(m.ID))
		fmt.Fprintf(&b, "\n- modelo(%q): %s, %.1f x %.1f x %.1f m%s", m.ID, m.T, mm[0], mm[1], mm[2], anim)
		marca(n, mm...)
		fondo3d.Add(1)
		go func(id string) { defer fondo3d.Done(); glb3d(id) }(m.ID) // se baja ya, mientras Bonsai escribe
	}
	lanzaGen3d(cli, lote) // todos los nuevos de la escena en una tarea
	if id0 != "" {
		fmt.Fprintf(&b, "\nLo principal es modelo(%q): al crearlo ponle .userData.principal = true (una sola vez; la pagina lo encuadra).", id0)
	}
	if nom0 != "" && tam0 > 0 && tam0 < 3 {
		d := min(12, max(2, 4*tam0))
		fmt.Fprintf(&b, "\nLo principal (%s) mide solo %.1f m: la camara empieza a unos %.0f m de el y mirandolo (a 20 m no se veria); lo demas alrededor, sin taparlo.", nom0, tam0, d)
	}
	b.WriteString("]")
	return b.String(), ids
}

// nota3D: three.js en la pagina (sin imports ni red) y como se usan los modelos
const nota3D = "\n\n[Es 3D: escribe un solo html con three.js. THREE ya existe como variable global (con THREE.OrbitControls) y modelo() tambien: no la definas tu ni cargues archivos (sin GLTFLoader). " +
	"NO uses import, CDN ni URLs. Renderer a pantalla completa (setSize(innerWidth, innerHeight) y resize), cielo de un color con niebla suave, luz HemisphereLight + DirectionalLight con sombras, " +
	"el suelo: en exteriores (campo, bosque, montana, rio, lago, pueblo, templo, castillo, granja, selva, playa) scene.add(terreno({montanas: true, rio: true o false, lago: true o false, mar: true solo en puerto, playa, costa o isla, base: \"pasto\" o \"arena\" o \"nieve\" o \"tierra\", vegetacion: \"bosque\" o \"pradera\" o \"selva\" o \"desierto\" (de America: cactus) o \"sahara\" (Egipto, Sahara, Arabia, Medio Oriente: palmeras, sin cactus) o \"playa\" o \"nieve\" o \"sabana\"})) " +
	"(ya existe: lomas, montanas al fondo, el rio y el lago con agua, y la vegetacion del bioma repartida sola: arboles, arbustos, pasto, flores y rocas; NO agregues otro plano de suelo, tu propia agua ni llenes el paisaje de arboles: pon solo los objetos del pedido; con mar: true el mar queda detras del centro, el agua empieza donde z < mar.z(x): barcos en (x, 0, mar.z(x) - 15), muelles de la orilla hacia el agua); en interiores (dentro de una casa, cuarto, sala, cocina, calabozo, mazmorra, cueva, mina, castillo, templo, museo, tienda, nave) scene.add(cuarto({ancho, largo, alto en metros, piso: \"madera\" o \"piedra\" o \"ladrillo\" o un color \"#rrggbb\", paredes: igual, cueva: true en cuevas, minas y grutas})) (ya existe y trae piso, paredes y techo que se ven desde dentro: NO hagas tus propios planos de pared, techo ni piso), con los muebles y objetos DENTRO (los cuadros, antorchas y repisas pegados a una pared, a su altura), luz de interior (HemisphereLight suave + PointLight en lamparas, antorchas, velas o cristales) y la camara dentro, a 1.6 m de alto; en ciudades y pistas un suelo plano grande (PlaneGeometry) en y=0; en el espacio NADA de suelo ni de estrellas propias (el fondo de estrellas ya lo pone la pagina): los objetos flotan; camara en perspectiva (abajo dice donde va) y un bucle con requestAnimationFrame y THREE.Clock. " +
	"Orden: escena, camara, renderer (con appendChild) y DESPUES OrbitControls(camara, renderer.domElement): usar renderer antes de declararlo truena. " +
	"Encuadra lo principal del pedido para que se vea grande (de un cuarto a la mitad del alto de la pantalla), no un punto a lo lejos. " +
	"Usa los modelos de la lista con modelo(\"id\") y acomodalos en metros a escala real, sin encimarlos; para varios iguales llama modelo() varias veces (por ejemplo 15 a 40 arboles y rocas repartidos con un for). " +
	"Lo que a escala real es muy chico para verse de lejos (monedas, frutas, objetos de mano) agrandalo con scale.setScalar(3 a 8). Los personajes arrancan en Idle; al moverse usa anima(g, \"Walk\") o \"Run\" y al parar \"Idle\". " +
	"Arma UNA escena completa e integrada alrededor de lo principal, como un lugar real y no una fila de objetos: lo principal cerca del centro y lo demas en relacion con el " +
	"(con terreno(): lo principal en el centro, que es plano (radio ~20 m); el rio cruza por delante en z = rio.z(x) y mide rio.ancho m: un puente va en (x, 0, rio.z(x)) girado para cruzarlo; " +
	"los modelos se apoyan solos en el relieve: dales y=0 o su altura sobre el suelo, y altura(x, z) da el suelo si lo necesitas; un camino con textura(\"piedra\") o \"tierra\" que llega a la entrada, " +
	"jardines, rocas y arboles agrupados alrededor); usa TODOS los modelos de la lista. Nada grande entre la camara y lo principal: los vehiculos, puentes y rocas " +
	"van a los lados o detras, no frente a la camara; la camara empieza FUERA de todos los modelos (calcula su posicion con las medidas: mas lejos que la mitad del ancho de lo mas grande, " +
	"nunca dentro de un arbol, una rueda de la fortuna o un edificio). " +
	"Separa los modelos segun sus medidas (al menos la mitad de su ancho entre uno y otro), deja caminos libres y no metas uno dentro de otro; todo apoyado en y=0 salvo lo que vuela. " +
	"Controles con teclado (flechas o WASD) y raton; texto (puntos, instrucciones) en un div chico en una esquina (max 240px de ancho, letra 13px, fondo semitransparente), nunca un panel grande en medio (la pagina los muda a una barra debajo de la escena).]"

var efectos3d = flag.Bool("efectos3d", true, "decirle a Bonsai que en 3D tiene efecto() (particulas) y textura() (api/ui/modelos3d.js)")

const notaEfectos3d = "\n[Solo si el pedido o el lugar lo piden (no pongas nieve ni lluvia de adorno en una escena que no es de invierno o tormenta): para humo, fuego, chispas, lluvia, nieve, polvo, burbujas, magia, explosiones o una fuente usa efecto(\"humo\"|\"fuego\"|\"chispas\"|\"lluvia\"|\"nieve\"|" +
	"\"polvo\"|\"burbujas\"|\"magia\"|\"explosion\"|\"fuente\", {x, y, z}) (ya existe, se agrega solo y se mueve solo: no llames update; lluvia y nieve con {area: 40}; " +
	"no hagas tus propias particulas). Para el suelo, paredes, techos y caminos usa new THREE.MeshStandardMaterial({map: textura(\"pasto\"|\"tierra\"|\"arena\"|" +
	"\"piedra\"|\"ladrillo\"|\"madera\"|\"agua\"|\"nieve\"|\"asfalto\"|\"tejas\", {repite: 20})}) en vez de un color plano (textura ya existe).]"

var reEfecto3d = regexp.MustCompile(`(?i)humo|fuego|fogata|llama|chispa|lluvia|llov|lluev|nieve|nev|niev|polvo|burbuj|magia|brill|explo|fuente|cascada|vapor|niebla|textur|pasto|c[eé]sped|ladrillo|madera|piedra|arena|asfalto|teja|smoke|fire|rain|snow|spark|dust|bubble|magic|fountain|texture`)

func notaEfectos() string {
	if !*efectos3d {
		return ""
	}
	return notaEfectos3d
}

func descargaGLB(url string) ([]byte, error) {
	c := http.Client{Timeout: 30 * time.Second}
	q, _ := http.NewRequest("GET", url, nil)
	q.Header.Set("User-Agent", "Velanovus/1.0 (local game builder; one model on first use, then cached)")
	r, err := c.Do(q)
	if err != nil {
		return nil, err
	}
	defer r.Body.Close()
	if r.StatusCode != 200 {
		return nil, fmt.Errorf("polyfork: %s", r.Status) // 429: se pide otra vez la proxima vez que se use
	}
	b, err := io.ReadAll(io.LimitReader(r.Body, 16<<20))
	if err == nil && (len(b) < 12 || string(b[:4]) != "glTF") {
		err = errors.New("no es un GLB")
	}
	return b, err
}

// glb3d: el GLB de un modelo del catalogo, de la copia local o bajandolo una vez
// glb3d: el GLB con su escala corregida (escala3d.go)
func glb3d(id string) ([]byte, error) {
	b, err := glb3dCrudo(id)
	if err != nil {
		return nil, err
	}
	return escalaGLB(b, escala3d(id)), nil
}

func glb3dCrudo(id string) ([]byte, error) {
	if esGen3d(id) {
		return gen3dGLB(id)
	}
	if cargaCat3d() != nil || !reID3d.MatchString(id) {
		return nil, errors.New("modelo desconocido")
	}
	if _, ok := cat3dPos[id]; !ok {
		return nil, errors.New("modelo desconocido")
	}
	mu, _ := glbMu.LoadOrStore(id, &sync.Mutex{})
	mu.(*sync.Mutex).Lock()
	defer mu.(*sync.Mutex).Unlock()
	f := mios3d("glb", id+".glb")
	if b, err := os.ReadFile(f); err == nil {
		return b, nil
	}
	b, err := bajaGLB(id)
	if err != nil {
		log.Printf("modelo 3D %s: %v", id, err)
		return nil, err
	}
	os.MkdirAll(filepath.Dir(f), 0o755)
	if err := os.WriteFile(f+".tmp", b, 0o644); err == nil {
		os.Rename(f+".tmp", f)
	}
	return b, nil
}

func credito3d(id string) string {
	if esGen3d(id) {
		return credito3dGen(id)
	}
	return cat3d[cat3dPos[id]].T + " by Polyfork (https://polyfork.dev/asset/" + id + "), CC BY 4.0"
}

func modelosHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct{ Ids, Nombres []string }
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<14)).Decode(&q) != nil || len(q.Ids) > 80 || len(q.Nombres) > 40 { // la UI manda tambien textos del codigo que parecen ids; aqui se filtran
		jsonResp(w, 400, map[string]string{"error": "JSON invalido o mas de 80 ids"})
		return
	}
	if cargaCat3d() != nil {
		jsonResp(w, 503, map[string]string{"error": "sin catalogo 3D"})
		return
	}
	out := map[string]map[string]string{}
	for _, id := range q.Ids {
		if _, ok := cat3dPos[id]; !ok && !esGen3d(id) || out[id] != nil {
			continue
		}
		if len(out) >= 24 {
			break
		}
		o := map[string]string{"credito": credito3d(id)}
		if b, err := glb3d(id); err == nil {
			o["glb"] = base64.StdEncoding.EncodeToString(b)
		}
		out[id] = o
	}
	var libres []string
	for _, n := range q.Nombres {
		if n = strings.TrimSpace(n); n != "" && len(n) <= 60 && out[n] == nil && len(libres) < 12 && !slices.Contains(libres, n) {
			if _, ok := cat3dPos[n]; !ok && !esGen3d(n) {
				libres = append(libres, n)
			}
		}
	}
	if len(libres) > 0 && len(out) < 24 {
		legibles := make([]string, len(libres))
		for i, n := range libres {
			legibles[i] = strings.Join(strings.FieldsFunc(n, func(r rune) bool { return r == '_' || r == '-' || r == '.' }), " ")
		}
		if vs, err := pideVectores(legibles, "consulta"); err == nil && len(vs) == len(libres) {
			for i, n := range libres {
				if len(out) >= 24 {
					break
				}
				id := cat3d[busca3d(legibles[i], vs[i])].ID
				o := map[string]string{"credito": credito3d(id), "como": id}
				if b, err := glb3d(id); err == nil {
					o["glb"] = base64.StdEncoding.EncodeToString(b)
				}
				out[n] = o
			}
		}
	}
	b, _ := json.Marshal(out)
	w.Header().Set("Content-Type", "application/json")
	w.Header().Set("X-Tamano", strconv.Itoa(len(b)))
	w.Write(b)
}

var (
	reTerrenoPropio = regexp.MustCompile(`\b(const|let|var)\s+(terreno|terrain)\s*=\s*(terreno|terrain)\s*\(`)
	reModeloPropioF = regexp.MustCompile(`\bfunction\s+modelo\s*\(`)
	reModeloPropioV = regexp.MustCompile(`\b(const|let|var)\s+modelo\s*=`)
	reAgrega3       = regexp.MustCompile(`(?i)agrega|a[nñ]ade|pon(le|er)?\b|mete|incluye|suma|cambia\w* .* por|reemplaza|otr[oa]s? |m[aá]s \w+s\b|add|put|include|replace|another|more \w+s\b`)
	reTHREE         = regexp.MustCompile(`\bTHREE\b`)
	reIdTexto3      = regexp.MustCompile("[\"'`]([a-z0-9]+(?:-[a-z0-9]+){1,8})[\"'`]")
	reModelo3       = regexp.MustCompile("\\bmodelo\\(\\s*[\"'`]([a-z0-9-]{3,80})[\"'`]\\s*\\)")
)

var (
	reTerreno3 = regexp.MustCompile(`\bterr(?:eno|ain)\s*\(\s*(\{[^}]*\})?`)
	reMar3     = regexp.MustCompile(`\b(mar|sea|ocean|oceano)\s*:\s*true|playa|beach`)
	reSeco3    = regexp.MustCompile(`arena|desiert|desert|sahara|sabana|savanna|oasis|egip|egypt|duna|dune`)
	reFrio3    = regexp.MustCompile(`nieve|snow|taiga`)
	reEspacio3 = regexp.MustCompile(`(?i)\bespacio\b|\b(outer )?space\b|galax|nebul|sat[eé]lite|satellite|asteroid|\b[oó]rbitas?\b|\borbits?\b|planeta|planet|sistema solar|solar system|astronaut|cosmo|cosmic`)
	reCuarto3  = regexp.MustCompile(`\bcuarto\s*\(`)
)

const nCielos = 4

func archivoCielo(c, code string) string {
	if k := strings.Count(code, "\n") % nCielos; k > 0 {
		return c + "_" + strconv.Itoa(k)
	}
	return c
}

func cieloDe(code string) string {
	m := reTerreno3.FindStringSubmatch(code)
	if m == nil {
		if !reCuarto3.MatchString(code) && reEspacio3.MatchString(code) {
			return "espacio"
		}
		return ""
	}
	t := strings.ToLower(m[1])
	switch {
	case reMar3.MatchString(t):
		return "tropical"
	case reSeco3.MatchString(t):
		return "seco"
	case reFrio3.MatchString(t):
		return "frio"
	}
	return "templado"
}

var suelosDe = map[string][]string{"templado": {"pasto", "tierra", "roca", "nieve", "playa"}, "seco": {"arena", "playa", "arenisca"}, "frio": {"nieve", "tierra", "roca"},
	"tropical": {"pasto", "tierra", "roca", "playa", "arena", "arenisca"}, "": {"pasto"}}

func suelos3d(cielo string) string {
	m := map[string]map[string]string{}
	for _, n := range suelosDe[cielo] {
		c, e1 := uiFS.ReadFile("ui/suelos/" + n + ".jpg")
		nn, e2 := uiFS.ReadFile("ui/suelos/" + n + "_n.jpg")
		if e1 == nil && e2 == nil {
			m[n] = map[string]string{"c": "data:image/jpeg;base64," + base64.StdEncoding.EncodeToString(c), "n": "data:image/jpeg;base64," + base64.StdEncoding.EncodeToString(nn)}
		}
	}
	if len(m) == 0 {
		return ""
	}
	j, _ := json.Marshal(m)
	return string(j)
}

func preludio3dServidor(code string) string {
	three, _ := uiFS.ReadFile("ui/three3d.js")
	mod, _ := uiFS.ReadFile("ui/modelos3d.js")
	glb, creditos := map[string]string{}, []string{}
	if cargaCat3d() == nil {
		for _, m := range append(reModelo3.FindAllStringSubmatch(code, 24), reIdTexto3.FindAllStringSubmatch(code, 200)...) { // tambien los de listas: modelo(ids[i])
			if len(glb) >= 24 {
				break
			}
			if _, ok := cat3dPos[m[1]]; !ok && !esGen3d(m[1]) || glb[m[1]] != "" {
				continue
			}
			if b, err := glb3d(m[1]); err == nil {
				glb[m[1]] = base64.StdEncoding.EncodeToString(b)
				creditos = append(creditos, credito3d(m[1]))
			}
		}
	}
	c, _ := json.Marshal(creditos)
	cielo := ""
	if c := cieloDe(code); c != "" {
		if b, err := uiFS.ReadFile("ui/cielos/" + archivoCielo(c, code) + ".jpg"); err == nil {
			cielo = "<script>window.CIELO3D=\"data:image/jpeg;base64," + base64.StdEncoding.EncodeToString(b) + "\"</script>"
		}
	}
	if su := suelos3d(cieloDe(code)); su != "" {
		cielo += "<script>window.SUELOS3D=" + su + "</script>"
	}
	ks := make([]string, 0, len(glb))
	for k := range glb {
		ks = append(ks, k)
	}
	sort.Strings(ks)
	partes := []string{"<script>" + strings.ReplaceAll(string(three), "</script", "<\\/script") + "</script><script>window.MODELOS={}</script>"}
	for _, k := range ks {
		q, _ := json.Marshal(k)
		partes = append(partes, "<script>MODELOS["+string(q)+"]=\""+glb[k]+"\"</script>")
	}
	partes = append(partes, cielo, "<script>"+string(mod)+"</script><script>window.CREDITOS3D="+strings.ReplaceAll(string(c), "<", "\\u003c")+"</script>") // modelos3d.js los pone en el boton ⓒ
	total, va := 0, 0
	for _, p := range partes {
		total += len(p)
	}
	var b strings.Builder
	b.WriteString(barraCarga3d)
	for _, p := range partes {
		va += len(p)
		fmt.Fprintf(&b, "%s<script>window.__av&&__av(%.3f)</script>", p, float64(va)/float64(total))
	}
	return b.String()
}

const barraCarga3d = `<div id="__carga" role="progressbar" style="position:fixed;inset:0;z-index:2147483647;display:flex;flex-direction:column;gap:12px;align-items:center;justify-content:center;background:#111;color:#e6e6e6;font:600 16px system-ui,sans-serif">` +
	`<span>Cargando la simulación</span><div style="width:60%;max-width:320px;height:6px;border-radius:3px;background:#333;overflow:hidden"><i style="display:block;height:100%;width:3%;background:#fff;transition:width .2s"></i></div></div>` +
	`<script>(()=>{const c=document.getElementById("__carga"),i=c.querySelector("i");/^es/i.test(navigator.language)||(c.firstChild.textContent="Loading the simulation");` +
	`window.__av=p=>{i.style.width=Math.max(3,p*100)+"%";c.setAttribute("aria-valuenow",Math.round(p*100))};addEventListener("load",()=>setTimeout(()=>c.remove(),300))})()</script>`
