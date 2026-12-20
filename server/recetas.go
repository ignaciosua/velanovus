package main

import (
	"flag"
	"regexp"
)

var usaRecetas = flag.Bool("recetas", true, "reglas esenciales de los juegos clasicos con el pedido (t_recetas.py)")

type receta struct {
	re     *regexp.Regexp
	nombre string
	reglas string
}

var recetas = []receta{
	{regexp.MustCompile(`(?i)\bw?h?w?h?[au]c?k+[\s-]*(a|the)?[\s-]*moles?\b|golpea\w*\s+(al?|los|a\s+los)\s+topos?|aplasta\w*\s+(al?\s+|los\s+)?topos?|\btopos?\b.*\b(golpe|martill|aplast)|\b(golpe|martill|aplast)\w*\b.*\btopos?\b`),
		"whack-a-mole (golpea al topo)",
		"una cuadricula de 3x3 hoyos fijos; un topo a la vez (luego 2) SALE de un hoyo al azar, se queda quieto 0.6 a 1.2 s y se ESCONDE (los topos no caminan entre hoyos); " +
			"clic o toque sobre el topo mientras esta afuera = +1 punto y se esconde con un efecto de golpe; clic en un hoyo vacio no da puntos; el acierto se mide con la caja del topo " +
			"(distancia o rectangulo con tolerancia, nunca igualdad exacta de coordenadas); reloj de 30 s visible; se acelera con el tiempo; al terminar, puntuacion final y boton de jugar otra vez; " +
			"sprite del topo: burrowing mole"},
	{regexp.MustCompile(`(?i)\bsnake\b|v[ií]bor(it)?a|\bserpiente\b|gusanito`),
		"la viborita (snake)",
		"cuadricula; la vibora avanza sola una casilla por paso en la direccion actual; flechas o WASD (y deslizar en celular) cambian la direccion, sin poder darse la vuelta directo; " +
			"al comer la fruta crece un segmento, suma un punto y aparece otra fruta en una casilla libre; chocar con la pared o consigo misma = fin; puntuacion visible y boton o tecla para reiniciar"},
	{regexp.MustCompile(`(?i)\bpong\b|ping[\s-]?pong|tenis de mesa`),
		"pong",
		"dos paletas verticales en los lados y una pelota; la pelota rebota arriba y abajo y en las paletas (el angulo depende de donde pega); si pasa una paleta, punto para el otro y la pelota sale del centro; " +
			"jugador izquierdo con W/S, derecho con flechas (o contra la computadora que sigue la pelota con velocidad limitada); marcador arriba; gana el primero a 7"},
	{regexp.MustCompile(`(?i)\btetris\b|bloques que caen|piezas que caen`),
		"tetris",
		"tablero de 10x20; piezas de 4 bloques (I, O, T, S, Z, J, L) caen solas un paso por intervalo; flechas izquierda/derecha mueven, arriba gira, abajo baja rapido, espacio la suelta; " +
			"la pieza se fija al tocar fondo o bloques; las filas completas se borran y suman puntos; muestra la siguiente pieza; se acelera por nivel; fin cuando una pieza nueva no cabe"},
	{regexp.MustCompile(`(?i)breakout|arkanoid|rompe\s*ladrillos|ladrillos.*(pelota|paleta)|(pelota|paleta).*ladrillos`),
		"breakout (rompe ladrillos)",
		"filas de ladrillos arriba, una paleta abajo que se mueve con flechas o el raton, y una pelota que rebota en paredes, paleta y ladrillos; cada ladrillo golpeado desaparece y suma puntos; " +
			"si la pelota cae abajo se pierde una vida (3 vidas); la pelota arranca pegada a la paleta hasta tocar espacio o clic; al romper todos, nivel siguiente"},
	{regexp.MustCompile(`(?i)flappy|p[aá]jaro.*(tubo|tuber)|(tubo|tuber).*p[aá]jaro`),
		"flappy (pajaro entre tubos)",
		"el pajaro cae por gravedad y espacio, clic o toque le da un impulso hacia arriba; pares de tubos con un hueco a altura al azar avanzan de derecha a izquierda; " +
			"pasar un par = +1 punto; tocar un tubo, el suelo o el techo = fin; antes del primer toque el pajaro flota esperando (no cae solo al arrancar); reiniciar con un toque"},
	{regexp.MustCompile(`(?i)memorama|memoria.*cartas|cartas.*memoria|parejas|memory (game|cards)|concentration game`),
		"memorama (parejas)",
		"cartas boca abajo en cuadricula (por ejemplo 4x4 = 8 parejas) barajadas al azar; clic voltea una carta, luego otra; si son iguales se quedan descubiertas, si no se voltean de nuevo tras ~0.8 s; " +
			"no se pueden voltear mas de 2 a la vez; cuenta los intentos y el tiempo; al descubrir todas, mensaje de victoria y boton de jugar otra vez"},
	{regexp.MustCompile(`(?i)busca\s*minas|minesweeper`),
		"buscaminas",
		"cuadricula (por ejemplo 9x9 con 10 minas al azar); clic descubre una casilla: si es mina pierdes y se muestran todas; si no, muestra cuantas minas tiene alrededor y si es 0 descubre en cadena a sus vecinas; " +
			"clic derecho (o toque largo) pone o quita una bandera; la primera casilla nunca es mina; ganas al descubrir todas las que no son mina; contador de minas y reloj"},
	{regexp.MustCompile(`(?i)space\s*invaders|invasores|naves? alien\w*.*(disparo|dispara)`),
		"invasores del espacio",
		"filas de naves enemigas que se mueven juntas de lado a lado y bajan un escalon al tocar el borde; el jugador se mueve abajo con flechas y dispara hacia arriba con espacio (un disparo a la vez); " +
			"los enemigos disparan al azar hacia abajo; cada enemigo destruido suma puntos; 3 vidas; si los enemigos llegan abajo, fin; al acabar con todos, oleada nueva mas rapida"},
	{regexp.MustCompile(`(?i)asteroid|naves? que dispara\w* a (los )?(asteroides|meteoritos)`),
		"asteroides",
		"una nave en el centro que gira con izquierda/derecha, acelera con arriba (con inercia) y dispara con espacio; asteroides que flotan en linea recta; los bordes dan la vuelta a la pantalla; " +
			"un asteroide grande al recibir un disparo se parte en 2 medianos, y estos en 2 chicos; chocar con uno quita una vida (3); puntos por asteroide; oleada nueva al limpiar la pantalla"},
	{regexp.MustCompile(`(?i)\bgato\b.*(computadora|jugador|x|o\b)|tres en (raya|linea|l[ií]nea)|tic[\s-]?tac[\s-]?toe|\bel gato\b$|juego (del|de) gato`),
		"gato (tres en raya)",
		"tablero de 3x3; X y O se turnan; clic en una casilla vacia pone la marca del turno; gana quien hace 3 en linea (fila, columna o diagonal) y se resalta la linea; empate si se llena; " +
			"contra la computadora: gana si puede, bloquea si debe, si no elige el centro o una esquina; marcador de partidas y boton de jugar otra vez"},
	{regexp.MustCompile(`(?i)pac[\s-]?man|come\s*cocos|laberinto.*fantasmas|fantasmas.*laberinto`),
		"laberinto con puntos y fantasmas",
		"laberinto en cuadricula con puntos en los pasillos; el jugador avanza casilla por casilla con flechas sin atravesar paredes; comer cada punto suma; 4 fantasmas recorren el laberinto y uno persigue al jugador; " +
			"tocar un fantasma quita una vida (3); pildoras grandes en las esquinas vuelven a los fantasmas comestibles unos segundos; al comer todos los puntos se gana el nivel"},
	{regexp.MustCompile(`(?i)frogger|rana.*(cruza|calle|carretera|rio|r[ií]o)|cruza\w* la (calle|carretera)`),
		"cruzar la calle (rana)",
		"el jugador empieza abajo y avanza una casilla por tecla (flechas); carriles de autos que se mueven a distintas velocidades y sentidos; un rio con troncos que lo llevan (en el agua sin tronco muere); " +
			"llegar arriba suma puntos y regresa abajo; tocar un auto o caer al agua quita una vida (3); temporizador por cruce"},
	{regexp.MustCompile(`(?i)dinosaurio.*(salta|cactus)|cactus.*dinosaurio|endless runner|corredor infinito`),
		"corredor que salta obstaculos",
		"el personaje corre en su lugar sobre el suelo y el escenario avanza hacia la izquierda; espacio, flecha arriba o toque = salto con gravedad (solo desde el suelo); " +
			"obstaculos a distancias al azar; la velocidad sube poco a poco; la puntuacion sube con la distancia; chocar = fin y reiniciar con espacio o toque; arranca esperando el primer toque"},
	{regexp.MustCompile(`(?i)\b2048\b`),
		"2048",
		"tablero 4x4; las flechas deslizan todas las fichas hacia ese lado; dos fichas iguales que chocan se juntan en una del doble (una sola union por ficha por movimiento) y suman a la puntuacion; " +
			"tras cada movimiento que cambia algo aparece un 2 (a veces 4) en una casilla vacia; fin cuando no hay movimientos; victoria al llegar a 2048"},
	{regexp.MustCompile(`(?i)ahorcado|hangman`),
		"ahorcado",
		"una palabra secreta al azar de una lista; se muestran guiones por letra; el jugador elige letras (teclado o botones); si esta, se descubren todas sus apariciones; si no, se dibuja una parte mas del monito (6 errores = fin); " +
			"letras usadas deshabilitadas; al adivinar la palabra, victoria; boton de jugar otra vez"},
	{regexp.MustCompile(`(?i)sim[oó]n dice|simon says|juego de simon|secuencia de colores`),
		"simon (secuencia de colores)",
		"4 botones de colores; la computadora muestra una secuencia iluminandolos uno por uno (con sonido); el jugador la repite con clics; si acierta, la secuencia crece un color; si se equivoca, fin; mostrar el nivel"},
	{regexp.MustCompile(`(?i)conecta\s*(4|cuatro)|connect\s*(4|four)|cuatro en (raya|linea|l[ií]nea)`),
		"conecta 4",
		"tablero de 7 columnas x 6 filas vertical; clic en una columna deja caer la ficha del turno hasta la casilla libre mas baja (con animacion); se turnan 2 colores; gana quien junta 4 en linea (horizontal, vertical o diagonal); empate si se llena"},
	{regexp.MustCompile(`(?i)piedra,? papel (o|y) tijeras?|rock,? paper,? scissors`),
		"piedra, papel o tijera",
		"el jugador elige con 3 botones; la computadora elige al azar; se muestran las dos elecciones y quien gana (piedra gana a tijera, tijera a papel, papel a piedra; iguales = empate); marcador acumulado"},
	{regexp.MustCompile(`(?i)juego de la vida|game of life|conway`),
		"el juego de la vida de Conway",
		"cuadricula de celulas vivas o muertas; arranca con un patron al azar (no vacio); cada paso: una viva con 2 o 3 vecinas vivas sigue viva, una muerta con exactamente 3 nace, las demas mueren; todas se calculan a la vez con una copia; " +
			"botones de pausa, paso, borrar y al azar; clic en una celda la cambia; contador de generaciones"},
}

func recetaDe(msg string) *receta {
	for i := range recetas {
		if recetas[i].re.MatchString(msg) {
			return &recetas[i]
		}
	}
	return nil
}

func recetaJuego(msg string) string {
	if r := recetaDe(msg); r != nil && *usaRecetas {
		return "\n\n[Es el clasico " + r.nombre + ". Respeta sus reglas esenciales: " + r.reglas + ".]"
	}
	return ""
}
