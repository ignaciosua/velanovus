package main

import "testing"

func TestEstaPagina(t *testing.T) {
	if !preguntaEstaPagina("Que hace esta página?") || !preguntaEstaPagina("what is this website?") || preguntaEstaPagina("haz esta página más bonita") || preguntaEstaPagina("que es una pagina web") {
		t.Fatal("preguntaEstaPagina")
	}
}

func TestPideHTML(t *testing.T) { // simulaciones/juegos/graficas: sin herramienta (Bonsai las mandaba a genera_imagen)
	for m, quiere := range map[string]bool{
		"crea una simulacion de un globo aerostatico": true, "creala en html": true, "haz un juego de la viborita": true, "construye un minijuego estilo Mario": true,
		"haz una gráfica de barras con ventas 3, 7 y 5": true, "hazme una página para mi taquería": true,
		"Crea un sitio web para un restaurante de mariscos": true, "hazme un sitioweb de mi negocio": true, "quiero una página de internet para mi tienda": true, "haz el sitio de una pizzería": true, "crea un portafolio para una fotógrafa": true, "haz un blog de viajes": true, "crea una tienda en línea de tenis": true,
		"genera una imagen de un juego de futbol": false, "haz una grafica con los datos de este excel": false, "dibuja un globo": false,
		"dame las noticias de hoy": false, "que onda": false, "cuanto es 15 por 23": false,
		"haz un video de monitos de un jardinero que riega las plantas con su regadera": false, "make a stick figure animation about a girl who travels to the moon": false,
		"haz un juego del ahorcado con su monito": true,
		"Que hace esta página?":                   false, "para qué sirve este sitio": false, "what does this website do?": false, "haz esta página más bonita": true,
	} {
		if pideHTML(m) != quiere {
			t.Errorf("pideHTML(%q) = %v, quiero %v", m, !quiere, quiere)
		}
	}
}

func TestCorreccionDeSimulacionConTokensLargos(t *testing.T) { // la correccion de una simulacion no se corta a 1024 tokens
	c := &conversacion{Mensajes: []*mensaje{{Role: "user", Content: "haz una granja"}, {Role: "assistant", Content: "Aqui va:\n```html\n<html></html>\n```"}}}
	if !c.ultimaConCodigo() {
		t.Error("tras una simulacion")
	}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: "y ahora?"}, &mensaje{Role: "assistant", Content: "Hola"})
	if c.ultimaConCodigo() {
		t.Error("la ultima respuesta ya no es codigo")
	}
}
