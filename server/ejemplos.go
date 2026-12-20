package main

import (
	"embed"
	"encoding/json"
	"math/rand/v2"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"time"
)

//go:embed ejemplos
var ejemplosFS embed.FS

type ejemplo struct {
	Pedido, PedidoEN string // lo que "pidio" la persona (ES / EN)
	Respuesta        string // archivo con la respuesta del asistente (juego: markdown con el ```html```)
	Imagen, Plan     string // o un archivo generado (imagen, video) y el plan que lo hizo
	Experto, Nota    string // quien lo hizo (vacio: genera_imagen) y lo que ve Bonsai del archivo (vacio: 912x1152 px)
}

const jt = "; que se juegue arrastrando el dedo o tocando la pantalla en el celular y con las flechas o el mouse en la compu, con puntos y vidas, y que al perder se reinicie tocando la pantalla"
const jt2 = "; con personajes grandes que se vean bien y el marcador de puntos y vidas arriba; que empiece cuando toques la pantalla o presiones una tecla, se juegue arrastrando el dedo en el celular y con las flechas o el mouse en la compu, y que al perder se reinicie tocando la pantalla"
const jtEN = "; with big characters; it starts when you tap or press a key, plays by dragging on a phone and with the arrows or the mouse on a computer, with points and lives, and tap to restart after losing"

func img(es, en, archivo string) ejemplo { // el plan es el que corrio de verdad (descripcion tal cual, 4:5)
	return ejemplo{Pedido: "genera una imagen de " + es, PedidoEN: "generate an image of " + en, Imagen: "ejemplos/" + archivo,
		Plan: "#1=genera_imagen(descripciones=[\"" + es + "\"],formato=\"4:5\")\nresponde(#1)\n"}
}

var ejemplosPortada = map[string][]ejemplo{
	"juego": {
		{Pedido: "haz un juego de pixel art donde un gato atrapa peces que caen del cielo, con puntos y vidas; que se juegue arrastrando el dedo en el celular y con las flechas en la compu, y que al perder se reinicie tocando la pantalla",
			PedidoEN: "make a pixel art game where a cat catches fish falling from the sky" + jtEN, Respuesta: "ejemplos/juego_gato.md"},
		{Pedido: "haz un juego de pixel art donde una canasta atrapa frutas que caen y esquiva bombas" + jt, PedidoEN: "make a pixel art game where a basket catches falling fruit and dodges bombs" + jtEN, Respuesta: "ejemplos/juego_frutas.md"},
		{Pedido: "crea un juego de pixel art donde una nave esquiva asteroides y junta estrellas, con puntos y vidas; que se controle arrastrando el dedo en el celular o con el mouse, y que se reinicie tocando al perder",
			PedidoEN: "make a pixel art game where a spaceship dodges asteroids and collects stars" + jtEN, Respuesta: "ejemplos/juego_nave.md"},
		{Pedido: "haz un juego de pixel art donde un buzo junta perlas en el mar y esquiva tiburones" + jt2, PedidoEN: "make a pixel art game where a diver collects pearls in the sea and dodges sharks" + jtEN, Respuesta: "ejemplos/juego_buzo.md"},
		{Pedido: "haz un juego de pixel art donde una tortuga en la playa junta fresas y esquiva cangrejos" + jt2, PedidoEN: "make a pixel art game where a turtle on the beach collects strawberries and dodges crabs" + jtEN, Respuesta: "ejemplos/juego_tortuga.md"},
	},
	"monitos": {{Pedido: "haz un video de monitos del tío que manda audios de cinco minutos", PedidoEN: "make a stick figure video about the uncle who sends five-minute voice notes",
		Imagen: "ejemplos/monitos_tio_audios.mp4", Experto: "video_monitos", Nota: "video de 55 s, 720x1280",
		Plan: "#1=video_monitos(historia=\"el tío que manda audios de cinco minutos\")\nresponde(#1)\n"}},
	"imagen": {
		img("un gato naranja con traje espacial y casco de astronauta flotando junto a la Luna, ilustración colorida y detallada", "an orange cat in a space suit and helmet floating next to the Moon, colorful detailed illustration", "gato_astronauta.jpg"),
		img("un jaguar alebrije de colores brillantes con patrones geométricos pintados, volando sobre un pueblo mexicano con papel picado, ilustración detallada", "a brightly colored alebrije jaguar with painted geometric patterns flying over a Mexican town with papel picado, detailed illustration", "jaguar_alebrije.jpg"),
		img("una casa en un árbol en un bosque mágico de noche con luciérnagas y faroles, estilo acuarela", "a treehouse in a magical forest at night with fireflies and lanterns, watercolor style", "casa_del_arbol.jpg"),
		img("un robot amigable regando plantas en un jardín en una azotea al atardecer, ilustración 3D estilo película animada", "a friendly robot watering plants in a rooftop garden at sunset, 3D animated movie style", "robot_jardinero.jpg"),
		img("una ballena enorme flotando entre las nubes sobre una ciudad al atardecer, ilustración de fantasía", "a huge whale floating among the clouds above a city at sunset, fantasy illustration", "ballena_en_las_nubes.jpg"),
	},
}

func ejemploHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		ID, Idioma string
		N          *int // para las pruebas: uno en particular; si no, al azar
	}
	json.NewDecoder(http.MaxBytesReader(w, r.Body, 512)).Decode(&q)
	es := ejemplosPortada[q.ID]
	k := rand.IntN(max(1, len(es)))
	if q.N != nil {
		k = *q.N
	}
	if k < 0 || k >= len(es) {
		jsonResp(w, 404, map[string]string{"error": "no hay ese ejemplo"})
		return
	}
	cli := cliente(r)
	c, err := conEjemplo(cli, es[k], q.Idioma == "en")
	if err != nil {
		jsonResp(w, 500, map[string]string{"error": "no se pudo abrir el ejemplo"})
		return
	}
	convsMu.Lock()
	convs[c.ID] = c
	convsMu.Unlock()
	c.guarda()
	jsonResp(w, 200, map[string]string{"conversacion": c.ID})
}

func conEjemplo(cli string, e ejemplo, en bool) (*conversacion, error) {
	ped := e.Pedido
	if en {
		ped = e.PedidoEN
	}
	c := &conversacion{ID: nuevoID(), Cliente: cli, Turnos: 1, Titulo: recorta(ped, 60), usado: time.Now(), Memoria: textoMemoria(cli)}
	if en {
		c.Idioma = "en"
	}
	c.Mensajes = append(c.Mensajes, &mensaje{Role: "user", Content: ped})
	if e.Respuesta != "" {
		b, err := ejemplosFS.ReadFile(e.Respuesta)
		if err != nil {
			return nil, err
		}
		c.Mensajes = append(c.Mensajes, &mensaje{Role: "assistant", Content: string(b), uid: nuevoMid()})
		return c, nil
	}
	b, err := ejemplosFS.ReadFile(e.Imagen)
	if err != nil {
		return nil, err
	}
	nom := filepath.Base(e.Imagen)
	ruta := filepath.Join(dirCliente(cli), map[bool]string{true: "imagenes", false: "videos"}[e.Experto == ""], nuevoID()+"_"+nom)
	if err := os.MkdirAll(filepath.Dir(ruta), 0o755); err != nil {
		return nil, err
	}
	if err := os.WriteFile(ruta, b, 0o644); err != nil {
		return nil, err
	}
	exp, nota, carpeta := e.Experto, e.Nota, "imagenes"
	if exp == "" {
		exp, nota = "genera_imagen", "912x1152 px"
	} else {
		carpeta = "videos"
	}
	a := c.agrega(ruta, nom, exp)
	id := "t" + nuevoID()
	args, _ := json.Marshal(map[string]any{"peticion": ped, "archivos": nil})
	vista, _ := json.Marshal(map[string]any{"plan": e.Plan, "respuesta": []any{map[string]any{"archivo": a.URL, "etiqueta": a.Nombre, "n": a.N, "nombre": carpeta + "/" + nom, "tipo": "archivo"}}})
	c.Mensajes = append(c.Mensajes,
		&mensaje{Role: "assistant", ToolCalls: []any{map[string]any{"id": id, "type": "function", "function": map[string]any{"name": "usar_expertos", "arguments": string(args)}}}},
		&mensaje{Role: "tool", ToolCallID: id, Content: "[Use expertos: " + strings.ReplaceAll(strings.TrimSpace(e.Plan), "\n", "; ") + "]\nResultado: [\"[archivo: #1 " + a.Nombre + ", " + nota + "]\"]", vista: vista, uid: nuevoMid()},
		&mensaje{Role: "assistant", Content: "Listo.", oculto: true})
	return c, nil
}
