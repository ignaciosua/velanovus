package main

import (
	"bytes"
	"encoding/binary"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"log"
	"math"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
	"unicode"
)

var dirSprites = flag.String("sprites", catalogo("sprites"), "biblioteca de sprites (scripts/models get sprites); vacio: sin sprites")

type sprite struct {
	S string   `json:"s"` // tema
	C string   `json:"c"` // descripcion
	P []string `json:"p"` // paleta propia
	X string   `json:"x"` // 256 indices en base64 (0 = transparente)
}

type biblioteca struct {
	sp      []sprite
	v       []float32 // [len(sp)][384]
	temas   []string
	tv      []float32 // [len(temas)][384]
	porTema map[string][]int
}

var (
	bib       *biblioteca
	bibErr    error
	bibUna    sync.Once
	spCache   sync.Map
	reSprites = regexp.MustCompile(`(?i)p[ií]xel|sprite|8[ -]?bits?|16[ -]?bits?|retro|arcade|videojuego|juego (2d|de plataformas|de naves|de rol)|\b2d\b`)
)

const dimVec = 384

var acomodo = flag.Bool("acomodo", true, "reglas de acomodo al crear escenas y juegos con sprites (t_acomodo.py)")

const notaAcomodo = "\n[Acomodo, para que se vea natural: " +
	"(1) Lo que vive en el suelo (personajes, animales, arboles, casas, rocas, plantas, cactus) va APOYADO: la parte de abajo del dibujo en la y de arriba del piso " +
	"o de su plataforma (y = pisoY - alto). Calcula pisoY una vez y usalo para todos. " +
	"(2) No encimes sprites entre si: entre dos del mismo tipo deja al menos la mitad de su ancho, y varia un poco la separacion y el tamano para que no queden en fila perfecta. " +
	"Solo va encima lo que esta sobre o dentro de otro: frutas dentro de la copa del arbol, un objeto en la mano, una ventana en la casa. " +
	"(3) El cielo arriba (nubes, sol, aves) y lo que flota (monedas, plataformas) a una altura que el jugador alcance saltando. " +
	"(4) Cantidad: de 1 a 5 de cada tipo y no mas de 15 sprites en pantalla a la vez; en un juego, los enemigos y monedas aparecen poco a poco, no todos juntos. " +
	"(5) Tamano en proporcion al lienzo (H = alto): personajes y animales de 0.10*H a 0.16*H, arboles, casas y castillos de 0.25*H a 0.45*H, monedas, frutas y objetos " +
	"chicos de 0.05*H a 0.07*H; nunca menos de 32 px. Reparte las x de cada grupo a lo ancho de la escena, no en una fila pegada.]"

var reArriba = regexp.MustCompile(`(?i)top.?down|desde arriba|vista (de |a[eé]rea|cenital)|cenital|overhead|bird.?s.?eye`)

const notaAcomodoArriba = "\n[Acomodo en vista desde arriba (top-down), para que se vea natural: " +
	"(1) El mundo es un mapa de baldosas de TILE = 40 a 48 px que llena todo el lienzo: pasto con 2 o 3 tonos repartidos al azar (calculados UNA vez, no cada cuadro), " +
	"caminos de tierra, agua y surcos dibujados con fillRect. No hay piso, cielo ni gravedad. " +
	"(2) El mundo arranca LLENO desde el primer cuadro: lo que la escena trata ya esta puesto (cultivos en hileras o parcelas con plantas en distintas etapas, " +
	"arboles y cercas en los bordes, una casa o granero, 2 a 4 animales o personas); de 15 a 35 sprites en pantalla, puestos con arreglos y ciclos for (una lista de posiciones), nunca una variable por sprite. " +
	"(3) Tamano en baldosas: personajes y animales de 1 a 1.5 TILE, plantas y objetos de 0.7 a 1 TILE, arboles de 1.5 a 2.5 TILE, casas de 3 a 4 TILE; nunca menos de 32 px. " +
	"(4) Dibuja en orden de la y de la base (de arriba hacia abajo) para que lo de enfrente tape a lo de atras; no encimes cosas que no van una sobre otra " +
	"y deja caminos libres para que el personaje se mueva. Las casas, el agua y las cercas bloquean el paso. " +
	"(5) Lee el mapa siempre con limites (mapa[fila]?.[col]) y usa nombres distintos para cosas distintas (las teclas apretadas no se llaman igual que las llaves del juego).]"

const notaSprites = "\n\n[Biblioteca de sprites: la funcion sprite() YA EXISTE en la pagina (la pone el sistema con los dibujos reales): NO la definas ni la " +
	"simules, solo llamala. Para pixel art o juegos 2D usa sprite(\"nombre en ingles\"), que devuelve un canvas de 16x16 con un " +
	"dibujo de pixel art de una biblioteca de 1.4 millones (personajes, monstruos, animales, plantas, objetos, armas, comida, bloques, edificios, vehiculos). " +
	"Nombres cortos en INGLES y como texto literal: sprite(\"knight\"), sprite(\"red dragon\"), sprite(\"pine tree\"), sprite(\"gold coin\"). " +
	"Dibujalo escalado y sin suavizar: ctx.imageSmoothingEnabled = false; ctx.drawImage(sprite(\"knight\"), x, y, 64, 64). El fondo y el suelo dibujalos tu con colores.]"

func leeF32(ruta string, n int) ([]float32, error) {
	b, err := os.ReadFile(ruta)
	if err != nil {
		return nil, err
	}
	if len(b) != n*dimVec*4 {
		return nil, errors.New(ruta + ": tamano distinto al esperado")
	}
	v := make([]float32, n*dimVec)
	for i := range v {
		v[i] = math.Float32frombits(binary.LittleEndian.Uint32(b[i*4:]))
	}
	return v, nil
}

func cargaBiblioteca(dir string) (*biblioteca, error) {
	b := &biblioteca{porTema: map[string][]int{}}
	leeJSON := func(n string, dst any) error {
		f, err := os.ReadFile(filepath.Join(dir, n))
		if err != nil {
			return err
		}
		return json.Unmarshal(f, dst)
	}
	if err := leeJSON("sprites.json", &b.sp); err != nil {
		return nil, err
	}
	if err := leeJSON("temas.json", &b.temas); err != nil {
		return nil, err
	}
	var err error
	if b.v, err = leeF32(filepath.Join(dir, "vectores.f32"), len(b.sp)); err != nil {
		return nil, err
	}
	if b.tv, err = leeF32(filepath.Join(dir, "temas.f32"), len(b.temas)); err != nil {
		return nil, err
	}
	for i, s := range b.sp {
		b.porTema[s.S] = append(b.porTema[s.S], i)
	}
	return b, nil
}

func punto(a []float32, b []float32) (s float32) {
	for i := range a {
		s += a[i] * b[i]
	}
	return
}

func ultima(t string) string {
	f := strings.Fields(t)
	if len(f) == 0 {
		return ""
	}
	return f[len(f)-1]
}

func (b *biblioteca) busca(nombre string, q []float32) int {
	n, u := strings.ToLower(strings.TrimSpace(nombre)), ultima(strings.ToLower(nombre))
	mejor, k := float32(-9), 0
	for i, t := range b.temas {
		s := punto(b.tv[i*dimVec:(i+1)*dimVec], q)
		if ultima(t) == u {
			s += 0.1
		}
		if t == n {
			s += 0.1
		}
		if s > mejor {
			mejor, k = s, i
		}
	}
	ids, mejor, r := b.porTema[b.temas[k]], float32(-9), 0
	for _, i := range ids {
		if s := punto(b.v[i*dimVec:(i+1)*dimVec], q); s > mejor {
			mejor, r = s, i
		}
	}
	return r
}

func spritesHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct{ Nombres []string }
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16)).Decode(&q) != nil || len(q.Nombres) > 40 {
		jsonResp(w, 400, map[string]string{"error": "JSON invalido o mas de 40 nombres"})
		return
	}
	out, err := buscaSprites(q.Nombres)
	if err != nil {
		jsonResp(w, 503, map[string]string{"error": err.Error()})
		return
	}
	jsonResp(w, 200, out)
}

func buscaSprites(nombres []string) (map[string]sprite, error) {
	if cargaBib() != nil {
		return nil, errors.New("sin biblioteca de sprites: " + bibErr.Error())
	}
	out, faltan := map[string]sprite{}, []string{}
	for _, n := range nombres {
		if n = recorta(strings.TrimSpace(n), 80); n == "" {
			continue
		}
		if i, ok := spCache.Load(strings.ToLower(n)); ok {
			out[n] = bib.sp[i.(int)]
		} else {
			faltan = append(faltan, n)
		}
	}
	if len(faltan) > 0 {
		vs, err := pideVectores(faltan, "consulta")
		if err != nil || len(vs) != len(faltan) {
			return nil, errors.New("sin vectores")
		}
		for j, n := range faltan {
			i := bib.busca(n, vs[j])
			spCache.Store(strings.ToLower(n), i)
			out[n] = bib.sp[i]
		}
	}
	return out, nil
}

var (
	reSinSprites = regexp.MustCompile(`(?i)\bsin (pixel|sprites?|pixeles|dibujos)|\b(realista|3d|vectorial|minimalista|solo (formas|figuras|colores))\b|\b(without|no) (pixel|sprites?)|\b(realistic|vector|minimalist|only shapes)\b`)
	reJuego      = regexp.MustCompile(`(?i)j(ue|eu|ie)g(o|uito|ito)s?\b|\b(mini|video)?(game|gmae|gaem)s?\b|platformer`)
	reNoAplica   = regexp.MustCompile(`(?i)gr[aá]fic|calculadora|reloj|formulario|p[aá]gina|landing|sitio web|tabla|dashboard|tablero de|cron[oó]metro|temporizador|fractal|ordenamiento|algoritmo|chart|graph|calculator|clock|\bforms?\b|web ?page|website|\btables?\b|stopwatch|timer|\bsort|algorithm`)
)

const notaSpritesSi = "\n\n[Biblioteca de sprites: la pagina YA trae la funcion sprite(nombre); no la definas ni la imites. Cada personaje, animal, vehiculo, planta, objeto o " +
	"edificio de la escena (un globo, una vaca, un pez, un perro, un cohete...) dibujalo con sprite(\"nombre corto en ingles\"), no con figuras: devuelve una" +
	" imagen de pixel art lista. Ejemplo:\nconst globo = sprite(\"hot air balloon\");\nctx.imageSmoothingEnabled = false;\nctx.drawImage(globo, x, y, 96, 96);\nN" +
	"unca escribas pixeles ni matrices de colores a mano. El cielo, el fondo y el suelo dibujalos con colores. Si es una grafica, formas o fisica abstracta" +
	" (un pendulo), no uses sprites.]"

const notaJuegoPixel = "\n[Es un juego: todo en estilo pixel art. Jugador, enemigos, monedas, bloques y objetos con sprite(); fondo (y suelo, si el juego lo tiene) con colores planos; " +
	"texto (puntos, vidas) con font monospace en negritas; sin degradados ni sombras.]"

// notaDeSprites: la nota que va con este mensaje ("" si no aplica)
func notaDeSprites(c *conversacion, msg string) string {
	if reSinSprites.MatchString(msg) || notaPieza(msg) != "" {
		return ""
	}
	if reJuego.MatchString(msg) && pideHTML(msg) {
		return notaSpritesSi + notaJuegoPixel
	}
	if quiereSprites(c, msg) {
		return notaSprites
	}
	if pideHTML(msg) && !reNoAplica.MatchString(msg) {
		return notaSpritesSi
	}
	return ""
}

func quiereSprites(c *conversacion, msg string) bool {
	if reSprites.MatchString(msg) {
		return true
	}
	for i := len(c.Mensajes) - 2; i >= 0 && i >= len(c.Mensajes)-4; i-- {
		if c.Mensajes[i].Role == "assistant" && strings.Contains(c.Mensajes[i].Content, "sprite(") {
			return true
		}
	}
	return false
}

var planeaLLM = func(msg string) (string, error) {
	return completaT([]*mensaje{{Role: "system", Content: "Eres un disenador de juegos 2D."}, {Role: "user", Content: "Pedido: " + recorta(msg, 600) +
		"\n\nLista los sprites de pixel art que necesita (personajes, enemigos, animales, objetos, vehiculos, plantas, edificios; no fondos, cielo ni suelo). " +
		"Empieza por el protagonista o el jugador. Si es fisica abstracta, una grafica o solo formas (un pendulo, ondas, fractales) responde: ninguno. Si no, responde SOLO los nombres en ingles separados por coma, maximo 8: genericos y que describan el dibujo (plumber with red cap, brown mushroom enemy, gold coin), nunca nombres propios ni de marcas."}}, 80, 0.3)
}

var reNombresPlan = regexp.MustCompile(`(?i)[a-z]{3}|ninguno|none`)

var reNombreSprite = regexp.MustCompile(`^[a-z][a-z0-9 \-]{1,40}$`)

func planeaSprites(msg string) (string, []string) {
	t, err := planeaLLM(msg)
	if err != nil || !reNombresPlan.MatchString(t) {
		log.Printf("plan de sprites: otra vez (%v, %s)", err, deTexto(t))
		t, err = planeaLLM(msg)
	}
	if err != nil || cargaBib() != nil {
		log.Printf("plan de sprites: sin plan (%v, biblioteca: %v)", err, bibErr)
		return "", nil
	}
	nombres, vistos := []string{}, map[string]bool{}
	for _, n := range strings.FieldsFunc(strings.ToLower(t), func(r rune) bool { return r == ',' || r == '\n' }) {
		if n = strings.Trim(strings.TrimSpace(n), `"'.*-`); reNombreSprite.MatchString(n) && !vistos[n] && n != "ninguno" && n != "none" && len(nombres) < 8 {
			nombres = append(nombres, n)
			vistos[n] = true
		}
	}
	if len(nombres) == 0 {
		if v := strings.Trim(strings.ToLower(strings.TrimSpace(t)), `"'.`); v != "none" && v != "ninguno" {
			log.Printf("plan de sprites: respuesta sin nombres: %s", deTexto(t))
		}
		return "", nil
	}
	vs, err := pideVectores(nombres, "consulta")
	if err != nil || len(vs) != len(nombres) {
		return "", nil
	}
	var b strings.Builder
	b.WriteString("\n[Sprites ya elegidos y confirmados en la biblioteca: dibuja cada uno con sprite() y EXACTAMENTE este nombre, nunca con fillRect ni arc. sprite(\"nombre\") devuelve un canvas ya dibujado: pasalo directo a ctx.drawImage (no es una URL: sin new Image ni src):")
	for j, n := range nombres {
		i := bib.busca(n, vs[j])
		spCache.Store(n, i) // el navegador pedira el mismo nombre: sale de la cache y es el mismo dibujo
		fmt.Fprintf(&b, "\n- sprite(%q): %s", n, recorta(bib.sp[i].C, 60))
	}
	b.WriteString("]")
	return b.String(), nombres
}

var planJuego = flag.Bool("plan", false, "plan del juego antes del codigo")
var planCiclo = flag.Bool("plan_ciclo", false, "plan del juego solo al reescribir una respuesta ciclada")

var planeaJuegoLLM = func(msg, sprites, reglas string) (string, error) {
	return completaT([]*mensaje{{Role: "system", Content: "Eres un disenador de juegos 2D: planeas antes de programar."}, {Role: "user", Content: "Pedido: " + recorta(msg, 600) +
		"\nSprites ya elegidos: " + sprites + reglas +
		"\n\nEscribe SOLO el plan, sin codigo, en este formato y en maximo 16 lineas cortas:\n" +
		"VISTA: lateral o desde arriba\nLIENZO: ancho x alto px; PISO: y donde empieza (lateral) o BALDOSA: px (desde arriba)\n" +
		"ENTIDADES: una linea por grupo: nombre del arreglo (ingles, plural: coins, slimes) | sprite | cuantas | donde (regla del for o posiciones) | tamano px\n" +
		"ESTADO: las demas variables, cada una una sola vez, nombres cortos en ingles y DISTINTOS a los arreglos de ENTIDADES (el contador de monedas es coinCount, no coins)\nCONTROLES: teclas y que hacen\n" +
		"CICLO: que pasa en cada cuadro, en 1 a 3 lineas\nFIN: como se gana o se pierde, o 'no termina' si es una escena"}}, 450, 0.3)
}

func planeaJuego(msg string, nombres []string, reglas string) string {
	t, err := planeaJuegoLLM(msg, strings.Join(nombres, ", "), reglas)
	if t = strings.TrimSpace(strings.ReplaceAll(t, "```", "")); err != nil || len(t) < 80 || !strings.Contains(strings.ToUpper(t), "ENTIDADES") {
		log.Printf("plan del juego: sin plan (%v, %s)", err, deTexto(t))
		return ""
	}
	log.Printf("plan del juego: %s", deTexto(t))
	return "\n[Plan del juego: siguelo al escribir el codigo. Cada grupo de varias entidades es UN arreglo llenado con un for, nunca una variable por entidad; " +
		"declara cada variable del ESTADO una sola vez.\n" + recorta(t, 2500) + "]"
}

func cargaBib() error {
	bibUna.Do(func() {
		if *dirSprites != "" {
			bib, bibErr = cargaBiblioteca(*dirSprites)
		} else {
			bibErr = errors.New("sin biblioteca")
		}
	})
	return bibErr
}

var nomSprites sync.Map

const clienteSprites = "sistema_sprites"

func nombresSpritesHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Nombres []string
		Idioma  string
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<16)).Decode(&q) != nil || len(q.Nombres) > 40 {
		jsonResp(w, 400, map[string]string{"error": "JSON invalido o mas de 40 nombres"})
		return
	}
	out, faltan := map[string]string{}, []string{}
	for _, n := range q.Nombres {
		if n = recorta(strings.TrimSpace(n), 80); n == "" {
			continue
		}
		if q.Idioma != "es" {
			out[n] = n
		} else if t, ok := nomSprites.Load(strings.ToLower(n)); ok {
			out[n] = t.(string)
		} else {
			faltan = append(faltan, n)
		}
	}
	if len(faltan) > 0 {
		b, _ := json.Marshal(map[string]any{"id": "sp" + nuevoMid(), "cliente": clienteSprites, "experto": "traduce", "params": map[string]any{"textos": faltan, "a": "es", "de": "en"}})
		var res struct{ Respuesta []string }
		if resp, err := cliHTTP.Post(*trabajador+"/tarea", "application/json", bytes.NewReader(b)); err == nil {
			json.NewDecoder(resp.Body).Decode(&res)
			resp.Body.Close()
		}
		for i, n := range faltan {
			t := n // sin trabajador: el nombre en ingles (mejor que nada)
			if i < len(res.Respuesta) && strings.TrimSpace(res.Respuesta[i]) != "" {
				t = strings.TrimSpace(res.Respuesta[i])
				if rs := []rune(t); len(rs) > 1 && unicode.IsUpper(rs[0]) && !unicode.IsUpper(rs[1]) {
					t = string(unicode.ToLower(rs[0])) + string(rs[1:])
				}
				nomSprites.Store(strings.ToLower(n), t)
			}
			out[n] = t
		}
	}
	jsonResp(w, 200, out)
}
