package main

import (
	"encoding/base64"
	"encoding/json"
	"errors"
	"flag"
	"net/http"
	"os"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
)

var (
	dirSonidos    = flag.String("sonidos", catalogo("sonidos"), "biblioteca de efectos de sonido (scripts/models get sonidos); vacio: juegos sin sonido")
	sonidosJuegos = flag.Bool("sonidos_juegos", true, "pedir efectos de sonido (sonido()) al crear juegos")
)

type efecto struct {
	ID string   `json:"id"`
	N  string   `json:"n"` // nombre
	C  string   `json:"c"` // categoria
	T  []string `json:"t"` // etiquetas
	D  float64  `json:"d"` // segundos
	L  bool     `json:"l"` // se puede repetir sin corte
	O  []string `json:"o"` // como suena segun AST
}

var (
	sonBib struct {
		una   sync.Once
		e     []efecto
		v     []float32
		ve    []float32 // el nombre traducido al espanol (vectores_es.f32, opcional): en espanol e5 fallaba contra el ingles
		porID map[string]int
		err   error
	}
	sonCache sync.Map
)

func cargaSonidos() error {
	sonBib.una.Do(func() {
		if *dirSonidos == "" {
			sonBib.err = errors.New("sin biblioteca")
			return
		}
		b, err := os.ReadFile(filepath.Join(*dirSonidos, "sonidos.json"))
		if err == nil {
			err = json.Unmarshal(b, &sonBib.e)
		}
		if err == nil {
			sonBib.v, err = leeF32(filepath.Join(*dirSonidos, "vectores.f32"), len(sonBib.e))
		}
		if err == nil {
			if _, e := os.Stat(filepath.Join(*dirSonidos, "vectores_es.f32")); e == nil {
				sonBib.ve, err = leeF32(filepath.Join(*dirSonidos, "vectores_es.f32"), len(sonBib.e))
			}
		}
		if err != nil {
			sonBib.err = err
			return
		}
		sonBib.porID = map[string]int{}
		for i, e := range sonBib.e {
			sonBib.porID[e.ID] = i
		}
	})
	return sonBib.err
}

var aliasSonidos = []struct {
	re *regexp.Regexp
	id string
}{
	{regexp.MustCompile(`(lose|lost|losing|lose a|lost a) (a )?life|life lost|(pierde|perder|perdi[oó]) (una )?vida`), "arcade-kill-confirm-padded-bass-punch"},
	{regexp.MustCompile(`game ?over|you lose|\blos(e|ing|t)\b|\bdefeat|\b(die|dies|died|death|dead)\b|perd(er|iste|io|i)\b|fin del juego|derrota|\bmuer(e|te|to)\b|morir`), "energy-shield-collapse"}, // baja de 2.7 kHz a 170 Hz en 0.7 s
	{regexp.MustCompile(`level ?(complete|clear|cleared|done|won)|\bwin\b|\bwins\b|\bwon\b|victory|you win|success|\bgan(ar|aste|o|a)\b|victoria|nivel (completado|superado)|[eé]xito`), "quest-completed-chime"},
	{regexp.MustCompile(`level ?up|sub(e|ir) de nivel`), "rune-puzzle-solved"},
	{regexp.MustCompile(`power ?up|extra life|bonus|upgrade|vida extra|potenciador|mejora`), "power-core-spool-up"},
	{regexp.MustCompile(`\bjump|\bhop\b|\bleap|\bsalt(o|ar|a)\b|brinc(o|ar|a)`), "inventory-item-lift"}, // 0.15 s, sube (AST: Boing)
	{regexp.MustCompile(`\bland(ing|s|ed)?\b|aterriz`), "concrete-short-hop-landing"},
	{regexp.MustCompile(`\bgem|crystal|diamond|\bstar\b|\bpearl|\bgema|cristal|diamante|estrella|perla`), "crystal-pickup-tick"},
	{regexp.MustCompile(`\bcoin|pick ?up|collect|\bscore|\bpoints?\b|\bcatch|\bmoneda|recog|junta|\bpunto|atrap`), "coin-pickup-chime"},
	{regexp.MustCompile(`\beat|\bbite|munch|chomp|gulp|\bcom(er|e|ida)\b|mord`), "phone-notification-pop"},
	{regexp.MustCompile(`laser|l[aá]ser|blaster|\bzap\b`), "pulse-laser-burst"},
	{regexp.MustCompile(`\bshoot|\bshot\b|fire (a )?(bullet|shot|missile)|bullet|\bdispar|\bbala`), "ion-blaster-shot"},
	{regexp.MustCompile(`\bpop\b|\bburst|balloon|revent|globo`), "arcade-cracker-pop"},
	{regexp.MustCompile(`explo|\bboom\b|\bblast|\bbomb`), "flash-blast-in-a-narrow-hall"},
	{regexp.MustCompile(`\bkill|stomp|enemy (hit|defeated|dies)|aplast|elimin`), "arcade-kill-confirm-dry-ceramic-stamp"},
	{regexp.MustCompile(`\bbounce|\bpaddle|\bball\b|rebot|pelota|raqueta`), "table-tennis-ball-table-bounce"},
	{regexp.MustCompile(`\bpunch|\bkick|patada|pu[nñ]etazo|\bhurt|damage|\bouch|player hit|\bhit\b|\bgolpe|\bda[nñ]o|herid|choc|collision|colisi`), "arcade-kill-confirm-padded-bass-punch"},
	{regexp.MustCompile(`\bsword|\bslash|\bswing|espada|cortar`), "melee-swing"},
	{regexp.MustCompile(`\bheal|curar|cura\b`), "healing-spell-bloom"},
	{regexp.MustCompile(`teleport|telet?ransport`), "blink-teleport"},
	{regexp.MustCompile(`\bmagic|\bspell|hechizo|magia`), "frost-spell-cast"},
	{regexp.MustCompile(`\bwrong|\berror|incorrect|\bfail|equivoc`), "console-error-buzz"},
	{regexp.MustCompile(`\bcorrect|right answer|\bding\b|correct[oa]|acierto|acertar`), "craft-item-complete"},
	{regexp.MustCompile(`checkpoint|\bsave\b|guardar|punto de control`), "checkpoint-save-cue"},
	{regexp.MustCompile(`\bstart|\bready\b|\bbegin|\bgo!?$|empez|comenz|inicio|listo`), "quest-accepted-chime"},
	{regexp.MustCompile(`\bclick|\bbutton|\btap\b|\bselect|\bmenu|\bclic|bot[oó]n|selecci|toque\b`), "menu-confirm-pluck"},
	{regexp.MustCompile(`countdown|cuenta regresiva`), "countdown-beeps"},
	{regexp.MustCompile(`\btick|\btimer|reloj|\btic\b`), "slider-detent-tick"},
	{regexp.MustCompile(`alarm|warning|alert|alarma|alerta|peligro`), "radar-warning-beep"},
	{regexp.MustCompile(`heartbeat|low health|latido|poca vida`), "low-health-heartbeat-loop"},
	{regexp.MustCompile(`whoosh|swoosh|\bdash|\bswipe|desliz|zumb`), "glass-edge-panel-reveal"},
	{regexp.MustCompile(`\bmeow|maull|\bmiau`), "cat-meow"},
	{regexp.MustCompile(`\bbark|ladr|\bguau`), "dog-double-bark"},
}

func aliasDe(n string) int {
	n = strings.ToLower(n)
	for _, a := range aliasSonidos {
		if a.re.MatchString(n) {
			if i, ok := sonBib.porID[a.id]; ok {
				return i
			}
			return -1
		}
	}
	return -1
}

// reLargoSonido: lo que si dura (lluvia, motor, viento, ambiente): ahi no se prefieren los cortos
var reLargoSonido = regexp.MustCompile(`(?i)\bloop|ambien|rain|wind|engine|motor|storm|ocean|waves|river|crowd|traffic|fire\b|crackl|lluvia|viento|tormenta|mar\b|olas|r[ií]o|fuego|multitud|tr[aá]fico|bosque|forest|night|noche|music|m[uú]sica`)

// eligeSonido: e5 (coseno, el mejor entre el texto en ingles y el nombre en espanol) + un poco a los cortos si el nombre no pide algo que dure (los eventos de juego son de menos de 2 s)
func eligeSonido(n string, q []float32) int {
	largo, mejor, k := reLargoSonido.MatchString(n), float32(-9), 0
	for i, e := range sonBib.e {
		s := punto(sonBib.v[i*dimVec:(i+1)*dimVec], q)
		if sonBib.ve != nil {
			s = max(s, punto(sonBib.ve[i*dimVec:(i+1)*dimVec], q))
		}
		if !largo && e.D <= 2 {
			s += 0.02
		}
		if !largo && e.L {
			s -= 0.03
		}
		if s > mejor {
			mejor, k = s, i
		}
	}
	return k
}

func buscaSonidos(nombres []string) (map[string]int, error) {
	if err := cargaSonidos(); err != nil {
		return nil, err
	}
	out, faltan := map[string]int{}, []string{}
	for _, n := range nombres {
		if n = recorta(strings.TrimSpace(n), 80); n == "" {
			continue
		}
		if i, ok := sonCache.Load(strings.ToLower(n)); ok {
			out[n] = i.(int)
		} else if i := aliasDe(n); i >= 0 {
			sonCache.Store(strings.ToLower(n), i)
			out[n] = i
		} else {
			faltan = append(faltan, n)
		}
	}
	if len(faltan) > 0 {
		vs, err := pideVectores(faltan, "consulta")
		if err != nil || len(vs) != len(faltan) {
			return out, errors.New("sin vectores")
		}
		for j, n := range faltan {
			i := eligeSonido(n, vs[j])
			sonCache.Store(strings.ToLower(n), i)
			out[n] = i
		}
	}
	return out, nil
}

type sonidoPagina struct {
	ID  string `json:"id"`
	MP3 string `json:"mp3"` // base64
}

func sonidosPagina(nombres []string) (map[string]sonidoPagina, error) {
	is, err := buscaSonidos(nombres)
	out := map[string]sonidoPagina{}
	for n, i := range is {
		b, e := os.ReadFile(filepath.Join(*dirSonidos, "mp3", sonBib.e[i].ID+".mp3"))
		if e == nil && len(b) <= 256<<10 {
			out[n] = sonidoPagina{sonBib.e[i].ID, base64.StdEncoding.EncodeToString(b)}
		}
	}
	return out, err
}

const maxSonidosPagina = 12

func sonidosHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct{ Nombres []string }
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<13)).Decode(&q) != nil || len(q.Nombres) > maxSonidosPagina {
		jsonResp(w, 400, map[string]string{"error": "JSON invalido o mas de 12 nombres"})
		return
	}
	out, err := sonidosPagina(q.Nombres)
	if err != nil && len(out) == 0 {
		jsonResp(w, 503, map[string]string{"error": err.Error()})
		return
	}
	jsonResp(w, 200, out)
}

// los nombres literales de sonido("...") en el codigo, como reSpriteLit
var reSonidoLit = regexp.MustCompile("\\bsonido\\(\\s*(?:\"([^\"\\n]{1,80})\"|'([^'\\n]{1,80})'|`([^`\\n]{1,80})`)")

func nombresSonidos(code string) []string {
	ns, vistos := []string{}, map[string]bool{}
	for _, m := range reSonidoLit.FindAllStringSubmatch(code, -1) {
		if n := m[1] + m[2] + m[3]; !vistos[n] && len(ns) < maxSonidosPagina {
			ns, vistos[n] = append(ns, n), true
		}
	}
	return ns
}

const notaSonidos = "\n[Efectos de sonido: la pagina YA trae la funcion sonido(nombre) con efectos reales de una biblioteca; no la definas ni uses AudioContext, " +
	"new Audio ni osciladores. Llamala UNA vez en el momento de cada evento (nunca en cada cuadro), con un nombre corto en ingles como texto literal: " +
	"sonido(\"coin pickup\") al juntar algo, sonido(\"jump\") al saltar, sonido(\"hit\") al recibir dano, sonido(\"explosion\"), sonido(\"laser shot\"), " +
	"sonido(\"game over\") al perder, sonido(\"level complete\") al ganar, sonido(\"click\") en botones. De 3 a 6 sonidos distintos. " +
	"El navegador no deja sonar nada antes del primer toque o tecla: no esperes ni avises por eso.]"

var reSinSonido = regexp.MustCompile(`(?i)sin (sonido|audio|ruido)|silencio|mudo|\b(no|without) (sound|audio)|\bmute\b|\bsilent\b`)
var reSonidoPedido = regexp.MustCompile(`(?i)sonido|efectos? de audio|\bruido|\bsound|\bsfx\b|audio`)

func notaSonidosPara(msg string, edita bool, base string) string {
	if !*sonidosJuegos || cargaSonidos() != nil || reSinSonido.MatchString(msg) {
		return ""
	}
	if !edita && reJuego.MatchString(msg) && pideHTML(msg) {
		return notaSonidos
	}
	if edita && (reSonidoPedido.MatchString(msg) || strings.Contains(base, "sonido(")) {
		return notaSonidos
	}
	return ""
}
