// Arranque normal: lee local.json, inicia y vigila llama-server y el trabajador de Python, y sirve la interfaz.
// Con las banderas de desarrollo (-escucha, -llm, -trabajador...) no se usa nada de esto: ver main.
package main

import (
	"bytes"
	"context"
	"errors"
	"flag"
	"fmt"
	"io/fs"
	"log"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"runtime"
	"strings"
	"syscall"
	"time"
)

var version = "dev" // set with -ldflags "-X main.version=v0.1.0"

const sinExpertos = "http://127.0.0.1:0" // sin trabajador instalado: el chat funciona, sin herramientas

// banderasDesarrollo: hay alguna bandera del servidor suelto en la línea de órdenes
func banderasDesarrollo(args []string) bool {
	for _, a := range args {
		if n := strings.TrimLeft(a, "-"); n != a {
			n, _, _ = strings.Cut(n, "=")
			if flag.Lookup(n) != nil {
				return true
			}
		}
	}
	return false
}

// arranque devuelve el código de salida del proceso
func arranque(args []string) int {
	fl := flag.NewFlagSet("velanovus", flag.ContinueOnError)
	showVersion := fl.Bool("version", false, "print version and exit")
	cfgPath := fl.String("config", "", "path to local.json (default: $XDG_CONFIG_HOME/velanovus/local.json)")
	checkOnly := fl.Bool("check-config", false, "validate the effective configuration and exit")
	printCfg := fl.Bool("print-config", false, "print the effective configuration (home shortened to ~) and exit")
	values := fl.Bool("config-values", false, "print the effective configuration as key=value lines for scripts and exit")
	write := fl.Bool("write-config", false, "save the config file merged with the given flags (not environment) and exit")
	reconfigure := fl.Bool("reconfigure", false, "with -write-config: allow changing an existing config file")
	overrides := map[string]string{} // every config key is also a flag: model_path -> -model-path
	for _, k := range configKeys() {
		k := k
		name, usage := strings.ReplaceAll(k, "_", "-"), "overrides "+k+" (env VELANOVUS_"+strings.ToUpper(k)+")"
		if isBoolKey(k) {
			fl.BoolFunc(name, usage, func(s string) error { overrides[k] = s; return nil })
		} else {
			fl.Func(name, usage, func(s string) error { overrides[k] = s; return nil })
		}
	}
	if err := fl.Parse(args); err != nil {
		return 2
	}
	falla := func(codigo int, err error) int { fmt.Fprintln(os.Stderr, "velanovus:", err); return codigo }
	if *showVersion {
		fmt.Printf("velanovus %s (%s/%s)\n", version, runtime.GOOS, runtime.GOARCH)
		return 0
	}
	path := *cfgPath
	if path == "" {
		path = defaultConfigPath()
	}
	if *write {
		changed, err := writeConfig(path, overrides, *reconfigure)
		if err != nil {
			return falla(2, err)
		}
		fmt.Printf("config %s: %s\n", map[bool]string{true: "written", false: "unchanged"}[changed], path)
		return 0
	}
	cfg, err := loadConfig(path, *cfgPath != "", overrides)
	if err != nil {
		return falla(2, err)
	}
	rutaConfigAct = path
	rutaAgente = rutaConfAgente(path)
	avisaVersiones = cfg.UpdateCheck
	if webAPI = strings.TrimRight(cfg.WebAPI, "/"); webAPI != "" {
		b, err := os.ReadFile(cfg.WebKeyFile)
		if webLlave = strings.TrimSpace(string(b)); err != nil || webLlave == "" {
			return falla(2, fmt.Errorf("web_key_file %s: no key (run velanovus setup again): %v", cfg.WebKeyFile, err))
		}
	}
	if _, err := cargaAgente(rutaAgente); err != nil {
		return falla(2, err)
	}
	switch {
	case *checkOnly:
		fmt.Println("config ok")
	case *printCfg:
		printConfig(os.Stdout, cfg)
	case *values:
		printValues(os.Stdout, cfg, path)
	default:
		if err := sirve(cfg); err != nil {
			return falla(1, err)
		}
	}
	return 0
}

// aplica pasa la configuración a las banderas del servidor y mueve las carpetas a data_dir
func aplica(cfg Config) {
	guardaTexto, memoriaDeInicio = false, false
	antes := dirBase()
	os.Setenv("VELANOVUS_DATA", cfg.DataDir)
	flag.VisitAll(func(f *flag.Flag) {
		if resto, ok := strings.CutPrefix(f.DefValue, antes+string(filepath.Separator)); ok && !strings.HasPrefix(f.DefValue, catalogo("")+string(filepath.Separator)) { // los catálogos no son datos de la persona
			f.Value.Set(filepath.Join(cfg.DataDir, resto))
		}
	})
	*escucha, *llmURL, *codigoLocal = cfg.Listen, strings.TrimRight(cfg.ModelURL, "/"), cfg.ExecuteCode
	*dirBorrados = defaultStateDir()
	ContextoMax, paralelo = cfg.Context, cfg.Parallel
	if ContextoMax == 0 {
		ContextoMax = contextoMin
	}
	if cfg.Language != "auto" {
		idiomaUI = cfg.Language
	}
	*trabajador, *wikiURL = sinExpertos, ""
}

func sirve(cfg Config) error {
	log.SetFlags(log.LstdFlags | log.LUTC)
	privados()
	sinHistorial = !cfg.History
	if !cfg.History && runtime.GOOS == "windows" {
		return errors.New("history=false is not available on Windows: there is no folder in memory to use")
	}
	if !cfg.History { // nada en el disco: carpeta en memoria (tmpfs) que se borra al salir
		base := os.Getenv("XDG_RUNTIME_DIR")
		if base == "" {
			base = "/dev/shm"
		}
		d, err := os.MkdirTemp(base, "velanovus-")
		if err != nil {
			return fmt.Errorf("history=false needs a folder in memory: %w", err)
		}
		defer os.RemoveAll(d)
		cfg.DataDir = d
	}
	if err := os.MkdirAll(cfg.DataDir, 0o700); err != nil {
		return fmt.Errorf("data_dir: %w", err)
	}
	if err := os.Chmod(cfg.DataDir, 0o700); err != nil {
		return fmt.Errorf("data_dir: %w", err)
	}
	ln, err := net.Listen("tcp", cfg.Listen)
	if err != nil {
		return err
	}
	defer ln.Close()
	if cfg.Context == 0 || cfg.Context == contextoMin { // las instalaciones anteriores guardaron el 12288 de fábrica
		cfg.Context = contextoAuto(cfg)
		log.Printf("context: %d tokens per conversation (automatic)", cfg.Context)
	}
	aplica(cfg)

	ctx, stop := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM, syscall.SIGHUP)
	defer stop()
	claveLLM := os.Getenv("LLAMA_API_KEY") // servidor de modelos ajeno
	var modeloTerminado <-chan error
	if cfg.ManageModelServer {
		claveLLM = ephemeralKey()
		m, err := startModelServer(cfg, claveLLM, filepath.Join(defaultStateDir(), "llama-server.log"))
		if err != nil {
			return err
		}
		fin := make(chan error, 1)
		modeloTerminado = fin
		termina := make(chan struct{})
		go func() {
			select {
			case err := <-m.done:
				fin <- err
			case <-termina:
				m.stop(5 * time.Second)
			}
			fin <- nil
		}()
		defer func() {
			close(termina)
			<-fin
		}()
	}
	claves := map[string]string{hostDe(*llmURL): claveLLM}
	if cfg.WorkerPython != "" {
		alto, err := vigilaTrabajador(cfg, claveLLM, claves)
		if err != nil {
			return err
		}
		defer alto()
	}
	http.DefaultTransport = conClave{http.DefaultTransport, claves}
	cliHTTP.Transport = reintenta{http.DefaultTransport}

	srv := nuevoServidorHTTP(cfg.Listen, rutas())
	errc := make(chan error, 1)
	prepara := make(chan struct{})
	go func() { // el tokenizador es del modelo: se espera a que cargue, sin dejar de contestar /v1/salud
		defer close(prepara)
		for ctx.Err() == nil && !vivo(ctx, *llmURL+"/health") {
			select {
			case <-ctx.Done():
			case <-time.After(300 * time.Millisecond):
			}
		}
		if ctx.Err() == nil {
			mideSistema()
		}
	}()
	os.MkdirAll(*dirAPI, 0o700)
	cargaClave()
	aplicaBorrados()
	cargaConversaciones()
	go limpieza()
	go func() { <-prepara; memorias() }()
	go programadas()
	iniciaGuardian(ctx, cfg.Guardian)
	go func() { <-prepara; retomaEncargos() }()
	go func() { errc <- srv.Serve(ln) }()
	if cfg.LanListen != "" {
		l, err := sirveLAN(cfg.LanListen, errc)
		if err != nil {
			return err
		}
		defer l.Close()
		log.Printf("from your phone at home (paired devices only): %s", strings.Join(lanURLs, " "))
	}
	log.Printf("velanovus %s listening on http://%s (history=%v, managed model=%v, experts=%v)", version, cfg.Listen, cfg.History, cfg.ManageModelServer, cfg.WorkerPython != "")

	var res error
	select {
	case res = <-errc:
	case <-ctx.Done():
	case err := <-modeloTerminado:
		res = fmt.Errorf("model server exited unexpectedly (%v); see llama-server.log", err)
	}
	log.Print("shutting down")
	fin, cancela := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancela()
	srv.Shutdown(fin) // las respuestas en curso tienen 5 s para terminar
	return res
}

func hostDe(u string) string {
	p, err := url.Parse(u)
	if err != nil {
		return ""
	}
	return p.Host
}

// conClave: la clave efímera viaja solo a los dos servicios de este equipo, nunca a otro destino
type conClave struct {
	base   http.RoundTripper
	claves map[string]string
}

func (t conClave) RoundTrip(r *http.Request) (*http.Response, error) {
	if k := t.claves[r.URL.Host]; k != "" && r.URL.Scheme == "http" {
		r = r.Clone(r.Context())
		r.Header.Set("Authorization", "Bearer "+k)
	}
	return t.base.RoundTrip(r)
}

// vigilaTrabajador inicia los expertos en un puerto local libre y los vuelve a iniciar si se caen
func vigilaTrabajador(cfg Config, claveLLM string, claves map[string]string) (alto func(), err error) {
	dir := entorno("VELANOVUS_EXPERTS_DIR", filepath.Join(xdgDir("XDG_DATA_HOME", ".local/share"), "expertos"))
	guion := filepath.Join(dir, "trabajador.py")
	for _, f := range []string{cfg.WorkerPython, guion} {
		if _, err := os.Stat(f); err != nil {
			return nil, fmt.Errorf("experts: %w (run ./scripts/setup again)", err)
		}
	}
	l, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		return nil, err
	}
	host := l.Addr().String()
	l.Close()
	clave := ephemeralKey()
	claves[host] = clave
	*trabajador = "http://" + host
	*wikiURL = *trabajador + "/wiki"
	os.Setenv("VELANOVUS_PYTHON", cfg.WorkerPython)
	*genera3d = *genera3d && cfg.ImageEngine != ""
	os.Setenv("VELANOVUS_WORKER", dir)
	_, puerto, _ := net.SplitHostPort(host)
	codigo, internet := "", ""
	if cfg.ExecuteCode {
		codigo = "1"
	}
	if cfg.Internet {
		internet = "1"
	}
	inicia := func() (*modelProcess, error) {
		cmd := exec.Command(cfg.WorkerPython, guion, "--puerto", puerto)
		cmd.Dir = dir
		cmd.Env = append(envWithout("LLAMA_API_KEY"), "LLAMA_API_KEY="+claveLLM, "VELANOVUS_CLAVE="+clave, "VELANOVUS_LLM="+*llmURL, "VELANOVUS_VISION="+map[bool]string{true: "1"}[cfg.Mmproj != ""],
			"VELANOVUS_DATA="+cfg.DataDir, "VELANOVUS_MODELS="+catalogo(""), "VELANOVUS_CODIGO="+codigo, "VELANOVUS_INTERNET="+internet, "VELANOVUS_SEARCH_URL="+strings.TrimRight(cfg.SearchURL, "/"), "VELANOVUS_FINNHUB_KEY_FILE="+cfg.FinnhubKeyFile, "PYTHONNOUSERSITE=1", "PYTHONDONTWRITEBYTECODE=1", "PYTHONUTF8=1",
			"VELANOVUS_LLAMA_SERVER="+cfg.LlamaServer, "VELANOVUS_TTS_MODEL="+cfg.TTSModel, "VELANOVUS_TTS_MMPROJ="+cfg.TTSMmproj,
			"VELANOVUS_IMAGE_ENGINE="+cfg.ImageEngine, "VELANOVUS_IMAGE_MODEL="+cfg.ImageModel, "VELANOVUS_IMAGE_VAE="+cfg.ImageVAE,
			"VELANOVUS_IMAGE_TEXT_MODEL="+cfg.ImageTextModel, fmt.Sprintf("VELANOVUS_IMAGE_SIZE=%d", cfg.ImageSize), "VELANOVUS_MUSIC_ENGINE="+cfg.MusicEngine)
		return lanza(cmd, filepath.Join(defaultStateDir(), "worker.log"))
	}
	p, err := inicia()
	if err != nil {
		return nil, err
	}
	fin, parado := make(chan struct{}), make(chan struct{})
	go func() {
		defer close(parado)
		for {
			if p != nil {
				select {
				case <-fin:
					p.stop(3 * time.Second)
					return
				case err := <-p.done:
					log.Printf("the experts stopped (%v); starting them again; see worker.log", err)
				}
			}
			select {
			case <-fin:
				return
			case <-time.After(2 * time.Second):
			}
			if p, err = inicia(); err != nil {
				log.Printf("experts: %v", err)
			}
		}
	}()
	return func() { close(fin); <-parado }, nil
}

func vivo(ctx context.Context, u string) bool {
	c, cancela := context.WithTimeout(ctx, 4*time.Second)
	defer cancela()
	q, err := http.NewRequestWithContext(c, "GET", u, nil)
	if err != nil {
		return false
	}
	resp, err := http.DefaultClient.Do(q)
	if err != nil {
		return false
	}
	resp.Body.Close()
	return resp.StatusCode == 200
}

var idiomaUI string // "es" o "en": idioma inicial de la interfaz; vacío: el del navegador

// idiomaJS sirve idioma.js con el idioma configurado; lo que elija la persona en la página sigue mandando
func idiomaJS(ui fs.FS) http.HandlerFunc { return jsConIdioma(ui, "idioma.js") }

// jsConIdioma inyecta el idioma configurado (local.json) en cualquier script que consulte localStorage.idioma.
func jsConIdioma(ui fs.FS, archivo string) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		b, _ := fs.ReadFile(ui, archivo)
		if idiomaUI != "" {
			b = bytes.Replace(b, []byte("localStorage.idioma || ("), []byte("localStorage.idioma || \""+idiomaUI+"\" || ("), 1)
		}
		w.Header().Set("Content-Type", "text/javascript; charset=utf-8")
		w.Write(b)
	}
}
