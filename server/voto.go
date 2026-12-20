package main

import (
	"encoding/json"
	"flag"
	"net/http"
	"regexp"
	"strings"
	"sync"
	"time"
)

var votoJS = flag.Int("voto_js", 1, "versiones que se prueban en los pedidos de JavaScript (1: sin votacion; 3 medido: +0.6/20 y 0/10 con el doble de tiempo)")

var (
	reJS        = regexp.MustCompile(`(?i)\b(javascript|java\s?script|js|node(\.?js)?|ecmascript|typescript|ts)\b`)
	reBloqueJS  = regexp.MustCompile("(?s)```(?:javascript|js|jsx|ts|typescript|node)[ \\t]*\\n(.*?)```")
	reLlamaPide = regexp.MustCompile(`\b([A-Za-z_$][A-Za-z0-9_$]{2,})\(`)
	reListaJSON = regexp.MustCompile(`(?s)\[.*\]`)
)

var (
	reFuncionJS = regexp.MustCompile(`(?i)\b(funci[oó]n|function|m[eé]todo|clase|class|script|snippet|helper|utilidad|algoritmo|regex|expresi[oó]n regular)\b`)
	reVisual    = regexp.MustCompile(`(?i)p[aá]gina|html|\bweb\b|sitio|juego|game|simula|anima|canvas|bot[oó]n|button|formulario|interfaz|pantalla|visual|gr[aá]fic|dibuj|app\b|aplicaci[oó]n|calculadora|reloj en pantalla|dom\b|document`)
)

func pideFuncionJS(m string) bool {
	return reJS.MatchString(m) && (reFuncionJS.MatchString(m) || reLlamaPide.MatchString(m)) && !reVisual.MatchString(m) // unicosPor(arreglo) tambien es funcion
}

func pideVotoJS(pedido, resp string) bool {
	return *votoJS > 1 && reJS.MatchString(pedido) && reBloqueJS.MatchString(resp) && !strings.Contains(resp, "```html")
}

// codigoJS: los bloques de JavaScript de una respuesta, juntos
func codigoJS(resp string) string {
	var b []string
	for _, m := range reBloqueJS.FindAllStringSubmatch(resp, -1) {
		b = append(b, m[1])
	}
	return strings.Join(b, "\n\n")
}

func faltanNombres(pedido, codigo string) []string {
	var f []string
	vistos := map[string]bool{}
	for _, m := range reLlamaPide.FindAllStringSubmatch(pedido, -1) {
		n := m[1]
		if vistos[n] {
			continue
		}
		vistos[n] = true
		if !regexp.MustCompile(`(function\*?|class|const|let|var)\s+` + regexp.QuoteMeta(n) + `\b|\b` + regexp.QuoteMeta(n) + `\s*[:=]\s*(async\s+)?(function|\()`).MatchString(codigo) {
			f = append(f, n)
		}
	}
	return f
}

var reDefJS = regexp.MustCompile(`(?:function\*?|class|const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)`)

func conAlias(pedido, resp string) string {
	falta := faltanNombres(pedido, codigoJS(resp))
	if len(falta) == 0 {
		return resp
	}
	defs := reDefJS.FindAllStringSubmatch(codigoJS(resp), -1)
	alias := ""
	for _, n := range falta {
		for _, d := range defs {
			if dif := distancia(strings.ToLower(n), strings.ToLower(d[1])); dif > 0 && dif <= 2 && len(n) >= 5 || dif == 0 && n != d[1] {
				alias += "\nconst " + n + " = " + d[1] + "; // el nombre que pediste"
				break
			}
		}
	}
	ms := reBloqueJS.FindAllStringSubmatchIndex(resp, -1)
	if alias == "" || len(ms) == 0 {
		return resp
	}
	fin := ms[len(ms)-1][3] // fin del codigo del ultimo bloque
	return resp[:fin] + strings.TrimRight(alias, "\n") + "\n" + resp[fin:]
}

const pideLlamadas = "Para probar el codigo que pide el siguiente pedido, escribe SOLO una lista JSON de 8 llamadas como cadenas, variadas y con casos " +
	"borde, en JavaScript, usando los nombres exactos del pedido y SIN resultados esperados. Formato: [\"f(1)\", \"f('a', 2)\"].\n\nPedido: "

// llamadasPrueba: las entradas que el navegador usa para comparar las versiones (maximo 10, cortas)
func llamadasPrueba(texto string) []string {
	var ll []string
	if m := reListaJSON.FindString(texto); m == "" || json.Unmarshal([]byte(m), &ll) != nil {
		return nil
	}
	out := []string{}
	for _, l := range ll {
		if l = strings.TrimSpace(l); l != "" && len(l) <= 300 && len(out) < 10 {
			out = append(out, l)
		}
	}
	return out
}

// votos: las versiones de cada respuesta votada, para que /v1/voto pueda cambiarla (en memoria: si se reinicia la API, se queda la primera)
var votos sync.Map

// versionesJS: la respuesta ya dada mas n-1 versiones nuevas y las llamadas de prueba, pedidas en paralelo (Bonsai atiende 2 a la vez)
func versionesJS(msgs []*mensaje, pedido, primera string, n, maxTok int) (vs []string, llamadas []string) {
	vs = make([]string, n)
	vs[0] = primera
	var wg sync.WaitGroup
	for i := 1; i < n; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			vs[i], _ = completaT(msgs, maxTok, 0.3) // la misma temperatura que la respuesta normal (flujo): lo que se midio
		}(i)
	}
	wg.Add(1)
	go func() {
		defer wg.Done()
		t, _ := completaT([]*mensaje{{Role: "user", Content: pideLlamadas + pedido}}, 600, 0)
		llamadas = llamadasPrueba(t)
	}()
	wg.Wait()
	for i := range vs {
		vs[i] = conAlias(pedido, vs[i])
	}
	return vs, llamadas
}

// votoHTTP: POST /v1/voto {conversacion, mid, indice}: la UI eligio otra version; se guarda esa en lugar de la primera
func votoHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Conversacion, Mid string
		Indice            int
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "json invalido"})
		return
	}
	v, ok := votos.Load(q.Mid)
	vs, _ := v.([]string)
	if !ok || q.Indice < 0 || q.Indice >= len(vs) {
		jsonResp(w, 404, map[string]string{"error": "sin versiones"})
		return
	}
	cli := cliente(r)
	convsMu.Lock()
	c := convs[q.Conversacion]
	convsMu.Unlock()
	if c == nil || c.Cliente != cli {
		jsonResp(w, 404, map[string]string{"error": "no existe la conversacion"})
		return
	}
	registra("votos-"+time.Now().Format("2006-01-02")+".jsonl", map[string]any{"cliente": cli, "conversacion": q.Conversacion, "mid": q.Mid, "indice": q.Indice, "versiones": len(vs)})
	c.mu.Lock()
	defer c.mu.Unlock()
	for _, m := range c.Mensajes {
		if m.uid == q.Mid && m.Role == "assistant" {
			m.Content, m.tokens = vs[q.Indice], tokens(vs[q.Indice])
			c.guarda()
			jsonResp(w, 200, map[string]bool{"ok": true})
			return
		}
	}
	jsonResp(w, 404, map[string]string{"error": "mensaje"})
}
