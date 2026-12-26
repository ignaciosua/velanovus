package main

// Página: abre un HTML de la carpeta en el navegador instalado y devuelve lo que un programador vería: los errores, la
// consola, el texto y el resultado de una prueba que corre dentro. Sin esto, el agente hacía páginas a ciegas o
// fabricaba un navegador de mentiras con node (11 de los 15 minutos de una página que ya estaba bien).
// Va en la caja de los comandos: sin internet, con la carpeta de solo lectura y un perfil vacío que se borra.
// ponytail: solo páginas en archivo; para las que necesitan su servidor habría que arrancarlo en la misma caja.

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

const segPagina = 30

// los programas de verdad, no sus lanzadores; los de snap no abren dentro de la caja
var navegadores = []string{"/opt/google/chrome/chrome", "/opt/microsoft/msedge/msedge", "/opt/brave.com/brave/brave", "/usr/lib/chromium/chromium", "/usr/lib64/chromium-browser/chromium-browser"}

func navegador() string {
	if comandos() {
		for _, n := range navegadores {
			if _, err := os.Stat(n); err == nil {
				return n
			}
		}
	}
	return ""
}

// charla habla con el navegador por dos tuberías (Chrome DevTools Protocol): un pedido a la vez, y de paso anota lo que
// la página va diciendo.
type charla struct {
	w      *os.File
	r      *bufio.Reader
	sesion string
	n      int
	cargo  bool
	fallas int
	notas  []string
}

type avisoPagina struct {
	ID     int
	Method string
	Result json.RawMessage
	Error  *struct{ Message string }
	Params struct {
		Type             string
		Args             []valorPagina
		ExceptionDetails *fallaPagina
		Entry            struct{ Level, Text, URL string }
	}
}

type valorPagina struct {
	Value       any
	Description string
}

type fallaPagina struct {
	Text       string
	LineNumber int
	Exception  valorPagina
}

func (f *fallaPagina) texto() string {
	if f.Exception.Description != "" {
		return f.Exception.Description
	}
	if f.Exception.Value != nil {
		return fmt.Sprintf("%s %v", f.Text, f.Exception.Value)
	}
	return f.Text
}

func (c *charla) nota(s string) {
	if len(c.notas) < 60 {
		c.notas = append(c.notas, corta(s, 600))
	}
}

func (c *charla) manda(metodo string, params map[string]any) error {
	c.n++
	m := map[string]any{"id": c.n, "method": metodo, "params": params}
	if c.sesion != "" {
		m["sessionId"] = c.sesion
	}
	b, _ := json.Marshal(m)
	_, err := c.w.Write(append(b, 0))
	return err
}

// oye el siguiente aviso.
func (c *charla) oye() (a avisoPagina, err error) {
	b, err := c.r.ReadBytes(0)
	if err != nil {
		return a, err
	}
	json.Unmarshal(bytes.TrimSuffix(b, []byte{0}), &a)
	switch p := a.Params; a.Method {
	case "Page.loadEventFired":
		c.cargo = true
	case "Page.javascriptDialogOpening": // un alert no debe dejar todo esperando
		err = c.manda("Page.handleJavaScriptDialog", map[string]any{"accept": true})
	case "Runtime.exceptionThrown":
		if p.ExceptionDetails != nil {
			c.fallas++
			c.nota(fmt.Sprintf("ERROR (renglón %d): %s", p.ExceptionDetails.LineNumber+1, p.ExceptionDetails.texto()))
		}
	case "Runtime.consoleAPICalled":
		xs := []string{}
		for _, v := range p.Args {
			if s, ok := v.Value.(string); ok {
				xs = append(xs, s)
			} else if v.Description != "" {
				xs = append(xs, v.Description)
			} else {
				b, _ := json.Marshal(v.Value)
				xs = append(xs, string(b))
			}
		}
		c.nota("consola (" + p.Type + "): " + strings.Join(xs, " "))
	case "Log.entryAdded":
		c.nota(strings.TrimSpace("navegador (" + p.Entry.Level + "): " + p.Entry.Text + " " + p.Entry.URL))
	}
	return a, err
}

func (c *charla) pide(metodo string, params map[string]any, r any) error {
	if err := c.manda(metodo, params); err != nil {
		return err
	}
	id := c.n
	for {
		a, err := c.oye()
		if err != nil {
			return err
		}
		if a.ID == id {
			if a.Error != nil {
				return errors.New(a.Error.Message)
			}
			if r != nil {
				return json.Unmarshal(a.Result, r)
			}
			return nil
		}
	}
}

// corre JavaScript dentro de la página; con await y return. falla es el error que lanzó, si lo hubo.
func (c *charla) corre(js string) (valor any, falla string, err error) {
	var r struct {
		Result           valorPagina
		ExceptionDetails *fallaPagina
	}
	err = c.pide("Runtime.evaluate", map[string]any{"expression": "(async () => {" + js + "\n})()", "awaitPromise": true, "returnByValue": true, "userGesture": true}, &r)
	if r.ExceptionDetails != nil {
		falla = r.ExceptionDetails.texto()
	}
	return r.Result.Value, falla, err
}

func (c *charla) carga(metodo string, params map[string]any) error {
	c.cargo = false
	err := c.pide(metodo, params, nil)
	for err == nil && !c.cargo {
		_, err = c.oye()
	}
	if err == nil {
		_, _, err = c.corre("await new Promise(r => setTimeout(r, 300))") // lo que la página hace justo al abrir
	}
	return err
}

// deArchivo: la prueba puede estar en un .js de la carpeta. Cada vez que fallaba una, el agente la escribía entera otra vez.
func (e *Espacio) deArchivo(js string) (string, error) {
	if js = strings.TrimSpace(js); !strings.HasSuffix(js, ".js") || strings.ContainsAny(js, "\n;(){}=\"'") {
		return js, nil
	}
	r, err := e.ruta(js)
	if err != nil {
		return "", err
	}
	b, err := os.ReadFile(r)
	return string(b), err
}

func (e *Espacio) pagina(p, prueba, alRecargar string) (string, error) {
	for _, js := range []*string{&prueba, &alRecargar} {
		s, err := e.deArchivo(*js)
		if err != nil {
			return "", err
		}
		*js = s
	}
	nav := navegador()
	if nav == "" {
		return "", errors.New("no hay un navegador que se pueda usar aquí (Chrome, Edge, Brave o Chromium, sin snap)")
	}
	r, err := e.ruta(p)
	if err != nil {
		return "", err
	}
	if x := strings.ToLower(filepath.Ext(r)); x != ".html" && x != ".htm" && x != ".svg" {
		return "", errors.New("solo abre páginas .html de la carpeta")
	}
	if _, err := os.Stat(r); err != nil {
		return "", err
	}
	base := e.ctx
	if base == nil {
		base = context.Background()
	}
	ctx, fin := context.WithTimeout(base, segPagina*time.Second)
	defer fin()
	suLee, w, err := os.Pipe()
	if err != nil {
		return "", err
	}
	defer w.Close()
	lee, suEscribe, err := os.Pipe()
	if err != nil {
		suLee.Close()
		return "", err
	}
	defer lee.Close()
	limpio := *e // con un /tmp vacío cada vez: ni perfil ni localStorage de antes
	limpio.temporal = ""
	args := append(limpio.caja(false), "--ro-bind", e.Raiz, e.Raiz, nav, "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage", "--no-first-run",
		"--disable-extensions", "--disable-background-networking", "--user-data-dir=/tmp/navegador", "--window-size=1280,900", "--remote-debugging-pipe", "about:blank")
	cmd := exec.CommandContext(ctx, "bwrap", args...)
	cmd.Env = []string{"LANG=C.UTF-8"}
	cmd.ExtraFiles = []*os.File{suLee, suEscribe} // 3 y 4: así los espera
	var ruido bytes.Buffer
	cmd.Stderr = &ruido
	cmd.WaitDelay = 2 * time.Second
	enGrupo(cmd)
	err = cmd.Start()
	suLee.Close()
	suEscribe.Close()
	if err != nil {
		return "", err
	}
	defer cmd.Wait()
	defer fin()
	c := &charla{w: w, r: bufio.NewReader(lee)}
	mal := func(err error) (string, error) {
		if base.Err() != nil {
			return "", errors.New("detenido")
		}
		if ctx.Err() != nil {
			return "", fmt.Errorf("la página no respondió en %d s: ¿un ciclo sin fin, o una prueba que espera algo que no pasa?\n%s", segPagina, strings.Join(c.notas, "\n"))
		}
		return "", fmt.Errorf("el navegador no abrió: %v %s", err, cola(ruido.String(), 300))
	}
	var t struct{ TargetID, SessionID string }
	if err := c.pide("Target.createTarget", map[string]any{"url": "about:blank"}, &t); err != nil {
		return mal(err)
	}
	if err := c.pide("Target.attachToTarget", map[string]any{"targetId": t.TargetID, "flatten": true}, &t); err != nil {
		return mal(err)
	}
	c.sesion = t.SessionID
	for _, m := range []string{"Page.enable", "Runtime.enable", "Log.enable"} {
		if err := c.pide(m, map[string]any{}, nil); err != nil {
			return mal(err)
		}
	}
	if err := c.carga("Page.navigate", map[string]any{"url": (&url.URL{Scheme: "file", Path: r}).String()}); err != nil {
		return mal(err)
	}
	var b strings.Builder
	prueba, alRecargar = strings.TrimSpace(prueba), strings.TrimSpace(alRecargar)
	corre := func(nombre, js string) error {
		if js == "" {
			return nil
		}
		v, falla, err := c.corre(js)
		if err != nil {
			return err
		}
		if falla != "" {
			c.fallas++
			fmt.Fprintf(&b, "%s FALLÓ: %s\n", nombre, corta(falla, 1500))
		} else {
			x, _ := json.Marshal(v)
			fmt.Fprintf(&b, "%s terminó; devolvió: %s\n", nombre, corta(string(x), 4000))
		}
		return nil
	}
	if err := corre("La prueba", prueba); err != nil {
		return mal(err)
	}
	if alRecargar != "" {
		if err := c.carga("Page.reload", map[string]any{}); err != nil {
			return mal(err)
		}
		if err := corre("La prueba al recargar", alRecargar); err != nil {
			return mal(err)
		}
	}
	v, _, err := c.corre("return document.title + '\\n' + (document.body ? document.body.innerText : '')")
	if err != nil {
		return mal(err)
	}
	cod := 0
	if c.fallas > 0 {
		cod = 1
	}
	if len(c.notas) == 0 {
		c.notas = []string{"(sin errores ni mensajes)"}
	}
	return fmt.Sprintf("código de salida %d\n%s%s\n\nTEXTO QUE SE VE (el título primero):\n%s", cod, b.String(), strings.Join(c.notas, "\n"), corta(fmt.Sprint(v), 3000)), nil
}
