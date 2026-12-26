package main

import (
	"bytes"
	"context"
	"errors"
	"flag"
	"io/fs"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

// abs: una ruta absoluta del sistema donde corre la prueba
func abs(p string) string {
	if runtime.GOOS == "windows" {
		return "C:" + p
	}
	return p
}

func TestConfigValidation(t *testing.T) {
	dir := t.TempDir()
	write := func(s string) string {
		p := filepath.Join(dir, "local.json")
		os.WriteFile(p, []byte(s), 0o600)
		return p
	}
	base := `"schema_version":1,"manage_model_server":false,"data_dir":"` + abs("/tmp/x") + `"`
	for _, extra := range []string{"", `,"history":false`, `,"worker_python":"` + abs("/p") + `","execute_code":true`, `,"worker_python":"` + abs("/p") + `","internet":true,"search_url":"http://127.0.0.1:8888","finnhub_key_file":"` + abs("/k") + `"`} {
		if _, err := loadConfig(write(`{`+base+extra+`}`), true, nil); err != nil {
			t.Fatalf("valid config rejected: %v", err)
		}
	}
	for name, body := range map[string]string{
		"unknown key":      `{"typo":1}`,
		"public listen":    `{"listen":"0.0.0.0:8090"}`,
		"remote model":     `{"model_url":"http://10.0.0.5:8098"}`,
		"same port":        `{"model_url":"http://127.0.0.1:8090"}`,
		"bad language":     `{"language":"fr"}`,
		"small context":    `{` + base + `,"context":4096}`,
		"relative data":    `{"data_dir":"data"}`,
		"trailing data":    `{} {}`,
		"bad parallel":     `{"parallel":0}`,
		"code, no worker":  `{` + base + `,"execute_code":true}`,
		"net, no worker":   `{` + base + `,"internet":true}`,
		"search, no net":   `{` + base + `,"search_url":"http://127.0.0.1:8888"}`,
		"search, bad":      `{` + base + `,"worker_python":"` + abs("/p") + `","internet":true,"search_url":"file:///etc/passwd"}`,
		"managed no model": `{"manage_model_server":true,"data_dir":"` + abs("/tmp/x") + `"}`,
		"newline in path":  `{` + base + `,"model_path":"/a\nb"}`,
	} {
		if _, err := loadConfig(write(body), true, nil); err == nil {
			t.Errorf("%s: accepted", name)
		}
	}
	if _, err := loadConfig(filepath.Join(dir, "missing.json"), true, nil); err == nil {
		t.Error("explicit missing config accepted")
	}
}

func TestConfigPrecedence(t *testing.T) {
	p := filepath.Join(t.TempDir(), "local.json")
	os.WriteFile(p, []byte(`{"manage_model_server":false,"language":"es","listen":"127.0.0.1:9001","data_dir":"`+abs("/tmp/x")+`"}`), 0o600)
	t.Setenv("VELANOVUS_LANGUAGE", "en")
	t.Setenv("VELANOVUS_LISTEN", "127.0.0.1:9002")
	cfg, err := loadConfig(p, true, map[string]string{"listen": "127.0.0.1:9003"})
	if err != nil {
		t.Fatal(err)
	}
	if cfg.Language != "en" || cfg.Listen != "127.0.0.1:9003" || cfg.ManageModelServer {
		t.Fatalf("precedence wrong: %+v", cfg)
	}
	t.Setenv("VELANOVUS_CONTEXT", "lots")
	if _, err := loadConfig(p, true, nil); err == nil || !strings.Contains(err.Error(), "context") {
		t.Fatalf("bad env value not reported: %v", err)
	}
}

func TestWriteConfigIsIdempotentAndSafe(t *testing.T) {
	p := filepath.Join(t.TempDir(), "sub", "local.json")
	flags := map[string]string{"model_path": abs("/m.gguf"), "llama_server": abs("/bin/llama-server"), "language": "es", "data_dir": abs("/tmp/d")}
	if changed, err := writeConfig(p, flags, false); err != nil || !changed {
		t.Fatalf("first write: changed=%v err=%v", changed, err)
	}
	if st, _ := os.Stat(p); runtime.GOOS != "windows" && st.Mode().Perm() != 0o600 {
		t.Fatalf("perms %v", st.Mode().Perm())
	}
	if changed, err := writeConfig(p, flags, false); err != nil || changed {
		t.Fatalf("same flags: changed=%v err=%v", changed, err)
	}
	flags["language"] = "en"
	_, err := writeConfig(p, flags, false)
	var need errNeedsReconfigure
	if !errors.As(err, &need) || len(need) != 1 || need[0] != "language" {
		t.Fatalf("changed flags without --reconfigure: %v", err)
	}
	if changed, err := writeConfig(p, flags, true); err != nil || !changed {
		t.Fatalf("reconfigure: changed=%v err=%v", changed, err)
	}
	t.Setenv("VELANOVUS_LISTEN", "127.0.0.1:9999") // env must never be persisted
	writeConfig(p, map[string]string{"threads": "2"}, true)
	cfg, _, _ := readConfigFile(p)
	if cfg.Language != "en" || cfg.Threads != 2 || cfg.Listen != "127.0.0.1:8090" {
		t.Fatalf("saved config: %+v", cfg)
	}
	var out bytes.Buffer
	printValues(&out, cfg.resolved(), p)
	if !strings.Contains(out.String(), "listen=127.0.0.1:8090\n") || !strings.Contains(out.String(), "config_path="+p+"\n") {
		t.Fatalf("config values: %s", out.String())
	}
}

func TestRotatingLog(t *testing.T) {
	p := filepath.Join(t.TempDir(), "x.log")
	r, err := openRotating(p, 10)
	if err != nil {
		t.Fatal(err)
	}
	r.Write([]byte("123456"))
	r.Write([]byte("abcdef")) // exceeds 10 -> rotate
	r.Close()
	cur, _ := os.ReadFile(p)
	old, _ := os.ReadFile(p + ".1")
	if string(cur) != "abcdef" || string(old) != "123456" {
		t.Fatalf("cur=%q old=%q", cur, old)
	}
}

// Las llaves de local.json y las banderas de desarrollo no pueden llamarse igual: así se sabe qué modo se pidió
func TestModosDeArranque(t *testing.T) {
	for _, k := range append(configKeys(), "config", "version", "check-config", "print-config", "config-values", "write-config", "reconfigure") {
		if n := strings.ReplaceAll(k, "_", "-"); flag.Lookup(n) != nil {
			t.Errorf("-%s existe en los dos modos", n)
		}
	}
	if !banderasDesarrollo([]string{"-escucha", "127.0.0.1:1"}) || !banderasDesarrollo([]string{"--llm=x"}) || banderasDesarrollo([]string{"-config", "/x", "-listen=y"}) || banderasDesarrollo(nil) {
		t.Error("modo mal elegido")
	}
}

// data_dir mueve todas las carpetas del servidor
func TestAplicaMueveCarpetas(t *testing.T) {
	antes := map[string]string{}
	flag.VisitAll(func(f *flag.Flag) { antes[f.Name] = f.Value.String() })
	defer func() { guardaTexto, memoriaDeInicio = true, true }()
	ctxMax, borr, dirEnv := ContextoMax, *dirBorrados, os.Getenv("VELANOVUS_DATA")
	defer func() {
		for n, v := range antes {
			flag.Set(n, v)
		}
		ContextoMax, *dirBorrados, idiomaUI = ctxMax, borr, ""
		os.Setenv("VELANOVUS_DATA", dirEnv)
	}()
	viejo, d := dirBase(), t.TempDir()
	c := defaultConfig()
	c.DataDir, c.Language = d, "en"
	aplica(c)
	registra("turnos-x.jsonl", map[string]any{"mensaje": "hola"})
	if _, err := os.Stat(filepath.Join(*dirReg, "turnos-x.jsonl")); err == nil || strings.Contains(deTexto("hola"), "hola") {
		t.Error("la instalación normal no guarda el texto de los mensajes en registros")
	}
	pon := func(activa string) bool {
		r := httptest.NewRequest("POST", "/v1/memoria", strings.NewReader(`{"activa":`+activa+`}`))
		memoriaHTTP(httptest.NewRecorder(), r.WithContext(context.WithValue(r.Context(), claveCtx{}, "m1")))
		return memActiva("m1")
	}
	if memActiva("m1") || !pon("true") || pon("false") {
		t.Error("la memoria empieza apagada y se enciende y apaga a mano")
	}
	flag.VisitAll(func(f *flag.Flag) {
		if strings.HasPrefix(f.DefValue, catalogo("")+string(filepath.Separator)) && f.Value.String() != antes[f.Name] {
			t.Errorf("-%s: el catálogo no se mueve con data_dir: %s", f.Name, f.Value)
		}
		if strings.HasPrefix(f.DefValue, viejo+string(filepath.Separator)) && !strings.HasPrefix(f.DefValue, catalogo("")+string(filepath.Separator)) && !strings.HasPrefix(f.Value.String(), d+string(filepath.Separator)) {
			t.Errorf("-%s se quedo en %s", f.Name, f.Value)
		}
	})
	if *dirAPI != filepath.Join(d, "clientes") || ContextoMax != 12288 || *trabajador != sinExpertos {
		t.Errorf("configuracion mal aplicada: %s %d %s", *dirAPI, ContextoMax, *trabajador)
	}
	ui, _ := fs.Sub(uiFS, "ui")
	for _, f := range []string{"idioma.js", "agente.js", "aviso-version.js", "modo-web.js"} {
		w := httptest.NewRecorder()
		jsConIdioma(ui, f)(w, httptest.NewRequest("GET", "/"+f, nil))
		if !strings.Contains(w.Body.String(), `localStorage.idioma || "en" || (`) {
			t.Errorf("%s: el idioma configurado no llega a la interfaz", f)
		}
	}
}

// La clave efímera solo va a los servicios locales, y sin expertos el modelo no recibe la herramienta
func TestClaveSoloLocal(t *testing.T) {
	vio := ""
	s := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) { vio = r.Header.Get("Authorization") }))
	defer s.Close()
	for host, quiere := range map[string]string{hostDe(s.URL): "Bearer k", "127.0.0.1:1": ""} {
		vio = "?"
		c := http.Client{Transport: conClave{http.DefaultTransport, map[string]string{host: "k"}}}
		if _, err := c.Get(s.URL); err != nil || vio != quiere {
			t.Errorf("%s: %v %q", host, err, vio)
		}
	}
}

func TestSinExpertosSinHerramienta(t *testing.T) {
	cuerpo := ""
	l := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var b bytes.Buffer
		b.ReadFrom(r.Body)
		cuerpo = b.String()
		w.Write([]byte("data: {\"choices\":[{\"delta\":{\"content\":\"hola\"}}]}\n\ndata: [DONE]\n\n"))
	}))
	defer l.Close()
	defer func(a, b string) { *llmURL, *trabajador = a, b }(*llmURL, *trabajador)
	*llmURL = l.URL
	for _, tr := range []string{sinExpertos, "http://127.0.0.1:8"} {
		*trabajador = tr
		toks := make(chan string, 10)
		flujo(context.Background(), []*mensaje{{Role: "system", Content: "x"}, {Role: "user", Content: "cuanto es 15% de 840"}}, 50, true, "", toks, false)
		if con := strings.Contains(cuerpo, `"tools"`); con != (tr != sinExpertos) {
			t.Errorf("%s: herramienta ofrecida = %v", tr, con)
		}
	}
}
