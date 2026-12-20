package main

import (
	"flag"
	"regexp"
	"slices"
	"strings"
	"sync"
)

var usaVistas = flag.Bool("vistas", true, "acomodo segun la vista (t_vista.py, t_recetas.py); false: lateral salvo «top down», como antes")

var (
	reLateral     = regexp.MustCompile(`(?i)plataforma|platformer|side.?scroll|de lado|vista lateral|lateral|\bmario\b|salta\w*|jump|runner|corredor`)
	reArribaJuego = regexp.MustCompile(`(?i)siembr|sembr|cosech|riega|regar|huerto|cultiv|calabozo|mazmorra|dungeon|explor|recorr|\bplant\w*|harvest|crops?\b|rpg`)
	reJuegoVista  = regexp.MustCompile(`(?i)juego|game`)
	reArcade      = regexp.MustCompile(`(?i)tablero|cuadr[ií]cula|puzzle|rompecabezas|cartas|\bboard\b|\bgrid\b|espacio|\bspace\b|\bnaves?\b|asteroid|arcade`)
	reIso         = regexp.MustCompile(`(?i)isom[eé]tric|isometric|2\.5\s?d|city.?builder|constru\w* (una |tu |mi )?(ciudad|aldea|pueblo|base|imperio)|build (a |your )?(city|town|village|base)|sim ?city|tycoon|magnate`)
	reDiagrama    = regexp.MustCompile(`(?i)p[eé]ndulo|pendulum|proyectil|projectile|tiro parab|[oó]rbita|orbit|planeta|planet|sistema solar|solar system|gravedad|gravity|part[ií]culas|particle|onda|wave|fractal|campo (el[eé]ctrico|magn)|electric field|resorte|spring|colisi[oó]n|collision|el[aá]stic|fluido|fluid|difusi[oó]n|diffusion|mol[eé]cula|molecule|[aá]tomo|atom|circuito|circuit|aut[oó]mata|boids|bandada|flock|caos|chaos|lorenz|f[ií]sica|physics|gr[aá]fic|chart|graph|ecuaci|equation|vector|funci[oó]n|curva|histograma|estad[ií]stic|probabilid|movimiento (arm|parab|circ)`)
	reEcosistema  = regexp.MustCompile(`(?i)ecosistema|ecosystem|depredador|predator|presa|prey|tr[aá]fico|traffic|hormig|ants?\b|epidemia|contagio|infecci|evacuaci|multitud|crowd|incendio forestal|forest fire`)
	rePrimera     = regexp.MustCompile(`(?i)primera persona|first.?person|\bfps\b|recorrido virtual|virtual tour|desde (los ojos|adentro)|dentro de (la|el|una|un) (casa|museo|laberinto|nave|cueva)|caminar por (dentro|la casa|el museo)`)
	reCenital     = regexp.MustCompile(`(?i)estrategia|strategy|\brts\b|tower defen|defensa de torres|vista (a[eé]rea|cenital|de p[aá]jaro)|top.?down|desde arriba|bird.?s.?eye|constru\w* (una |tu )?(ciudad|base)|city.?builder`)
	reOrbital     = regexp.MustCompile(`(?i)simulaci[oó]n|simulation|escena|scene|maqueta|diorama|modelo de|exhib|visualiza|sistema solar|solar system|mol[eé]cula|molecule|[aá]tomo|atom|planeta|planet|galaxia|galaxy|animaci[oó]n|animation`)
	reLateral3    = regexp.MustCompile(`(?i)plataforma|platformer|side.?scroll|de lado|vista lateral|2\.5\s?d`)
	reJugador     = regexp.MustCompile(`(?i)juego|game|jugador|player|controla|maneja|conduce|drive|carrera|race|recoge|junta|dispara|shoot|escapa|esquiva`)
	vistaFija     = map[string]string{"flappy (pajaro entre tubos)": "lateral", "corredor que salta obstaculos": "lateral", "cruzar la calle (rana)": "arriba"} // las demas recetas: arcade
	vistas        sync.Map
	vistaLLMfn    = func(msg string) string { // se cambia en las pruebas
		t, err := completaT([]*mensaje{{Role: "user", Content: "Pedido de un juego o simulacion 2D: " + recorta(msg, 400) +
			"\n\n¿Que vista tiene? Piensa en como se mueve el jugador o que se muestra. Responde UNA palabra:\n" +
			"arriba: top-down, un mapa visto desde arriba; el jugador camina o maneja en 4 direcciones (sembrar y cosechar, explorar, recorrer un parque o una ciudad, juntar animales, carreras en una pista, laberintos), o un ecosistema o trafico visto desde arriba.\n" +
			"lateral: de lado, con piso abajo y gravedad; el jugador corre y salta (plataformas, trepar, esquivar), o una escena vista de frente sin jugador (una granja, una playa, un bosque).\n" +
			"arcade: tablero, cartas, fichas o pantalla fija sin piso (juegos de mesa, puzzles, billar, pinball, naves en el espacio).\n" +
			"isometrica: vista diagonal en rombos (construir y administrar una ciudad, granja o base).\n" +
			"diagrama: simulacion de fisica, matematicas o ciencia con ejes, etiquetas y controles (pendulo, orbitas, particulas, ondas, graficas)."}}, 4, 0)
		if err != nil {
			return ""
		}
		return t
	}
	vista3LLMfn = func(msg string) string { // se cambia en las pruebas
		t, err := completaT([]*mensaje{{Role: "user", Content: "Pedido de un juego o simulacion 3D: " + recorta(msg, 400) +
			"\n\n¿Donde va la camara? Responde UNA palabra:\n" +
			"tercera: detras y arriba de un jugador o vehiculo que se controla (aventura, carreras, explorar, juntar cosas).\n" +
			"primera: en los ojos del jugador (recorrer una casa, un museo o un laberinto por dentro).\n" +
			"orbital: gira alrededor de una escena que se mira, sin jugador (simulaciones, maquetas, un bosque, una ciudad, el sistema solar, moleculas).\n" +
			"cenital: alta e inclinada mirando hacia abajo (estrategia, defensa de torres, construir y administrar una ciudad).\n" +
			"lateral: de lado, el jugador corre y salta entre plataformas."}}, 4, 0)
		if err != nil {
			return ""
		}
		return t
	}
)

func vistaJuego(msg string) string {
	v := vistaSinLLM(msg)
	if v == "" && reTres.MatchString(msg) {
		v = de(strings.ToLower(vista3LLMfn(msg)), map[string]string{"primera": "primera", "first": "primera", "orbital": "orbital", "cenital": "cenital", "lateral": "lateral3d"}, "tercera")
	} else if v == "" {
		v = de(strings.ToLower(vistaLLMfn(msg)), map[string]string{"arriba": "arriba", "top": "arriba", "arcade": "arcade", "isom": "isometrica", "diagrama": "diagrama"}, "lateral") // lateral: como antes de que hubiera vistas
	}
	vistas.Store(msg, v)
	return v
}

// de: la primera clave que aparece en la respuesta de Bonsai; si ninguna, la de siempre
func de(t string, m map[string]string, si string) string {
	for _, k := range []string{"primera", "first", "orbital", "cenital", "lateral", "arriba", "top", "arcade", "isom", "diagrama"} {
		if v, ok := m[k]; ok && strings.Contains(t, k) {
			return v
		}
	}
	return si
}

// vistaSinLLM: lo que dice el mensaje o la receta del clasico ("" si no queda claro)
func vistaSinLLM(msg string) string {
	if reTres.MatchString(msg) {
		switch {
		case rePrimera.MatchString(msg):
			return "primera"
		case reCenital.MatchString(msg):
			return "cenital"
		case reLateral3.MatchString(msg):
			return "lateral3d"
		case reOrbital.MatchString(msg) && !reJugador.MatchString(msg):
			return "orbital"
		case reJugador.MatchString(msg):
			return "tercera"
		}
		return ""
	}
	if reArriba.MatchString(msg) {
		return "arriba"
	}
	if r := recetaDe(msg); r != nil {
		if v := vistaFija[r.nombre]; v != "" {
			return v
		}
		return "arcade"
	}
	if reIso.MatchString(msg) {
		return "isometrica"
	}
	if reEcosistema.MatchString(msg) {
		return "arriba"
	}
	if reDiagrama.MatchString(msg) && !reJuegoVista.MatchString(msg) {
		return "diagrama"
	}
	if reArribaJuego.MatchString(msg) && reJuegoVista.MatchString(msg) {
		return "arriba"
	}
	if reLateral.MatchString(msg) {
		return "lateral"
	}
	if reArcade.MatchString(msg) {
		return "arcade"
	}
	return ""
}

// vistaDe: la que se decidio al crear (correcciones); sin registro, solo por el texto
func vistaDe(msg string) string {
	if v, ok := vistas.Load(msg); ok {
		return v.(string)
	}
	if v := vistaSinLLM(msg); v != "" {
		return v
	}
	if reTres.MatchString(msg) {
		return "tercera"
	}
	return "lateral"
}

// es3D: vistas de three.js
func es3D(v string) bool {
	return v == "tercera" || v == "primera" || v == "orbital" || v == "cenital" || v == "lateral3d"
}

// notaAcomodoArcade: tablero o pantalla fija; nada de piso, cielo ni decorado de escena
const notaAcomodoArcade = "\n[Acomodo de pantalla de juego fija (tablero, cuadricula o arcade), SIN piso, cielo ni gravedad salvo que el juego los tenga: " +
	"(1) Fondo de un color liso u oscuro (o estrellas si es el espacio); nada de pasto, arboles ni nubes de adorno. " +
	"(2) El area de juego (tablero, cuadricula o arena) centrada y llenando del 70 al 90 % del lienzo, con celdas iguales; cada pieza o sprite cabe en su celda con un pequeno margen. " +
	"(3) Puntos, tiempo y vidas en una franja arriba, fuera del area de juego. " +
	"(4) Tamano: las piezas y personajes de 0.8 a 1 celda (o de 0.06*H a 0.12*H si no hay celdas); nunca menos de 24 px.]"

const notaAcomodoIso = "\n[Acomodo en vista isometrica: " +
	"(1) Mapa de baldosas en rombo 2:1 (TW = 64, TH = 32) que llena el lienzo; de cuadricula a pantalla: px = (x - y) * TW/2 + origenX, py = (x + y) * TH/2 + origenY, con el mapa centrado. " +
	"(2) Pinta las baldosas y luego los objetos en orden de (x + y), de atras hacia adelante, para que lo de enfrente tape a lo de atras. " +
	"(3) Cada sprite apoyado con su base en el centro de su rombo (y = py + TH/2 - alto), de 1 a 1.5 TW de ancho; edificios mas grandes ocupan 2x2 baldosas. " +
	"(4) Sin cielo ni piso horizontal; el clic del raton se convierte de vuelta a la baldosa con la formula inversa. El mundo arranca con algo construido.]"

const notaAcomodoDiagrama = "\n[Es una simulacion o diagrama, no una escena: " +
	"(1) Fondo liso (claro u oscuro), sin piso, cielo, pasto ni decorado. " +
	"(2) Escala clara (pixeles por metro o por unidad) y dt real limitado a 0.05 s; la fisica con las formulas correctas. " +
	"(3) Ejes o regla con unidades, etiquetas en cada cosa y un panel con los valores que cambian (tiempo, velocidad, energia, posicion). " +
	"(4) Controles: pausa, reiniciar y deslizadores para los parametros principales; arranca ya en movimiento. " +
	"(5) Dibuja con formas (arc, lineas, flechas para vectores) y estelas si hay trayectorias; sprites solo si el pedido nombra objetos. " +
	"(6) Lo que se estudia siempre a la vista: si sube o se aleja mucho, la escala (pixeles por metro) o la vista lo siguen; nunca sale del lienzo.]"

// notas3D: donde va la camara y como se mueve
var notas3D = map[string]string{
	"tercera": "\n[Camara en tercera persona: de 6 a 10 m detras y de 3 a 5 m arriba del jugador o vehiculo, siguiendolo suave (lerp) y mirando un poco adelante de el. " +
		"Flechas o WASD: avanzar y retroceder en la direccion a la que mira y girar; el modelo gira hacia donde camina y usa anima(g, \"Walk\") al moverse. Sin OrbitControls.]",
	"primera": "\n[Camara en primera persona: a 1.6 m del suelo en la posicion del jugador (sin modelo del jugador). Arrastrar el raton gira la vista (yaw y pitch limitado) y WASD o flechas caminan; " +
		"choques simples con las paredes y los modelos (por distancia o cajas). Una mira en el centro de la pantalla.]",
	"orbital": "\n[Camara orbital: OrbitControls con target en el centro de la escena, a una distancia que muestra todo (1.5 veces el radio de la escena), un poco desde arriba, " +
		"con autoRotate lento hasta que el usuario la toque y limites de zoom. Sin jugador; si es una simulacion, un panel con los valores y botones de pausa y reinicio.]",
	"cenital": "\n[Camara cenital: alta (de 20 a 40 m) mirando hacia abajo inclinada de 45 a 60 grados. Flechas, WASD o arrastrar la desplazan sobre el mapa y la rueda hace zoom; " +
		"el clic elige una casilla del suelo con Raycaster. La escena en una cuadricula de casillas de 2 a 4 m.]",
	"lateral3d": "\n[Vista lateral en 3D: camara de lado mirando hacia -Z que sigue al jugador en X; el jugador se mueve en X, salta en Y con gravedad y todo vive en z = 0 (plataformas incluidas). " +
		"Flechas o A/D para moverse y espacio o W para saltar.]",
}

// notaVista: las reglas de acomodo o de camara de cada vista
func notaVista(v string) string {
	switch v {
	case "arriba":
		return notaAcomodoArriba
	case "arcade":
		return notaAcomodoArcade
	case "isometrica":
		return notaAcomodoIso
	case "diagrama":
		return notaAcomodoDiagrama
	}
	if n, ok := notas3D[v]; ok {
		return n
	}
	return notaAcomodo
}

// acomodoSegun: como pedir que se arregle el acomodo en cada vista (correcciones, simulacion.go)
func acomodoSegun(v string) string {
	switch v {
	case "arriba":
		return "es vista desde arriba (top-down): sin piso, cielo ni gravedad; el mapa lleno de baldosas y nada encimado que no vaya uno sobre otro"
	case "arcade":
		return "es una pantalla de juego fija (tablero o arcade): sin piso, cielo ni decorado de escena; el area de juego centrada y cada pieza en su celda"
	case "isometrica":
		return "es vista isometrica: cada objeto apoyado en el centro de su rombo y pintado en orden de (x + y), sin encimar objetos de baldosas distintas"
	case "diagrama":
		return "es una simulacion o diagrama: sin piso ni decorado; lo que se mueve dentro del area visible, con etiquetas que no se encimen"
	}
	if es3D(v) {
		return "es 3D: separa los modelos segun sus medidas en metros (al menos la mitad de su ancho entre uno y otro), todos apoyados en y=0 salvo lo que vuela, " +
			"ninguno dentro de otro, y la camara viendo la escena"
	}
	return "lo que va en el suelo con su base en la y del piso, nada encimado salvo lo que va sobre otro (fruta en el arbol), 15 sprites o menos"
}

const notaUsa3D = "\n\n[Tu respuesta anterior a este mensaje salio en 2D (canvas con getContext('2d')) y el pedido es 3D. Escribela de nuevo, completa en un solo bloque html, " +
	"en 3D con three.js (THREE.Scene, THREE.PerspectiveCamera, THREE.WebGLRenderer) y modelo(): nada de getContext('2d').]"

const notaUsaModelos = "\n\n[Tu respuesta anterior a este mensaje dibujo todo con figuras (BoxGeometry, SphereGeometry...) e ignoro los modelos 3D elegidos. Escribela de nuevo, completa en un solo bloque html, " +
	"poniendo cada objeto, vehiculo, persona y animal del pedido con modelo(\"id\") de la lista de abajo (scene.add(modelo(\"id\")) con su posicion y escala); figuras solo para lo que no esta en la lista.]"

const notaConserva3D = "\n[Es una escena 3D con three.js: conserva THREE, el renderer WebGL y los modelo() que ya usa; nunca la cambies a canvas 2D (getContext('2d')).]"

func a3D(msg, base string) bool {
	return reTres.MatchString(msg) && base != "" && !reTHREE.MatchString(base)
}

func conTema3D(msg string, ms []*mensaje) string {
	if !reTres.MatchString(msg) || len(strings.Fields(reTres.ReplaceAllString(msg, ""))) > 4 {
		return msg
	}
	for i := len(ms) - 1; i >= 0; i-- {
		if ms[i].Role == "user" && ms[i].Content != msg {
			return recorta(ms[i].Content, 300) + ". " + msg
		}
	}
	return msg
}

func sinModelos3D(t string, ids []string) bool {
	return !reTHREE.MatchString(t) || len(ids) > 0 && !slices.ContainsFunc(ids, func(id string) bool { return strings.Contains(t, id) })
}
