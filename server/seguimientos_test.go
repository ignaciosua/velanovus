package main

import "testing"

func TestNoEsEdicionCasosReales(t *testing.T) {
	no := []string{"quien fue peter thiel?", "que es la abstraccion?", "que son los monopolios?", "¿Por qué el cielo es azul?", "Que lenguajes sabes?", "Nada mas?",
		"genera una imagen de un pez", "Crea una pagoda con voxels en 3D", "Arma un espectacular", "crea otro juego donde la rana tenga que saltar troncos del rio",
		"podrias crear una simulacion de un pajaro volando", "Y lo puedes hacer en c?"}
	for _, m := range no {
		if !noEsEdicion(m, false) {
			t.Errorf("se tomaria como edicion: %q", m)
		}
	}
	if !noEsEdicion("Que dice", true) || noEsEdicion("corrige el error que sale en esta captura", true) {
		t.Error("archivo nuevo: sin pedir cambio no es edicion; con cambio si")
	}
	si := []string{"cambia el color de la serpiente a morado", "La nave no se mueve cuando arrastro el dedo en el celular", "sigue mal", "Revisalo, no pusiste al jugador",
		"podrias hacer que el arbol tambien sea en pixel art?", "Pero sabes que? Todos los animales caminan al revés, podrías corregirlo?", "150KVAR en 5 pasos",
		"Dibuja el banco de capacitores automático con las especificaciones anteriores", "esta muy feo ese arbol pon otro", "crea la simulacion porfavor corrigela",
		"Podrias generar imágenes de fondo para los cards con una textura interesante para el menú?", "algo esta mal no se puede jugar", "aver hazlo mas grande",
		"En la imagen de tacos tradiciones pon otra donde solo sean 3 tacos", "Se siguen sin vef", "ahora el horario de los sábados es de 10 a 14", "¿por qué no salta el personaje?"}
	for _, m := range si {
		if noEsEdicion(m, false) {
			t.Errorf("dejaria de ser edicion: %q", m)
		}
	}
}

func TestTemaDeLaPlatica(t *testing.T) {
	platica := []string{"que me puedes decir de alejandro, ya con toda la informacion que te di",
		"Con base en la información que me compartiste, puedo darte un perfil consolidado de **Jesús Alejandro Vázquez Padilla** de Aguascalientes. Jesús Alejandro Vázquez Padilla estudió en la Universidad Politécnica de Aguascalientes."}
	if tema, ok := temaDeLaPlatica("alejandro", platica); !ok || tema != "Jesús Alejandro Vázquez Padilla" {
		t.Fatalf("tema=%q ok=%v", tema, ok)
	}
	if _, ok := temaDeLaPlatica("la revolución mexicana y sus causas", platica); ok {
		t.Fatal("un tema largo propio no se cambia")
	}
	if tema, ok := temaDeLaPlatica("Napoleón", []string{"hablemos del clima"}); ok || tema != "Napoleón" {
		t.Fatal("sin mencion en la platica, el tema queda igual")
	}
	c := &conversacion{Mensajes: []*mensaje{{Role: "user", Content: "hola"}, {Role: "assistant", Content: "Listo.", oculto: true}, {Role: "assistant", Content: "hola de nuevo"}}}
	if r := textosRecientes(c, 8); len(r) != 2 || r[0] != "hola de nuevo" {
		t.Fatal(r)
	}
}
