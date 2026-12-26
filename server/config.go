package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"net/url"
	"os"
	"path/filepath"
	"reflect"
	"strconv"
	"strings"
)

// Config mirrors config/local.example.json. Unknown keys are rejected.
type Config struct {
	SchemaVersion     int    `json:"schema_version"`
	Language          string `json:"language"`
	Listen            string `json:"listen"`
	ModelURL          string `json:"model_url"`
	ManageModelServer bool   `json:"manage_model_server"`
	ModelPath         string `json:"model_path"`
	LlamaServer       string `json:"llama_server"`
	Context           int    `json:"context"`
	Threads           int    `json:"threads"`
	Parallel          int    `json:"parallel"`
	StartupTimeoutSec int    `json:"startup_timeout_sec"`
	DataDir           string `json:"data_dir"`
	History           bool   `json:"history"`
	WorkerPython      string `json:"worker_python"`
	Mmproj            string `json:"mmproj"`
	TTSModel          string `json:"tts_model"`
	TTSMmproj         string `json:"tts_mmproj"`
	ImageEngine       string `json:"image_engine"`
	ImageModel        string `json:"image_model"`
	ImageVAE          string `json:"image_vae"`
	ImageTextModel    string `json:"image_text_model"`
	ImageSize         int    `json:"image_size"`
	MusicEngine       string `json:"music_engine"`
	ExecuteCode       bool   `json:"execute_code"`
	Internet          bool   `json:"internet"`
	SearchURL         string `json:"search_url"`
	FinnhubKeyFile    string `json:"finnhub_key_file"`
	UpdateCheck       bool   `json:"update_check"` // twice a day, ask GitHub for the newest release (actualizacion.go)
	WebAPI            string `json:"web_api"`      // "" = private (default); else the chat goes to Velanovus Web's public API (web.go)
	WebKeyFile        string `json:"web_key_file"` // the vn-… key for web_api
	LanListen         string `json:"lan_listen"`   // "" = off (default); "0.0.0.0:8091" = paired phones at home, over HTTPS (lan.go)
	Guardian          string `json:"guardian"`     // "off" (default), "velanovus" (self-protection) or "system" (user-level watchdog)
}

func defaultConfig() Config {
	return Config{
		SchemaVersion:     1,
		Language:          "auto",
		Listen:            "127.0.0.1:8090",
		ModelURL:          "http://127.0.0.1:8098",
		ManageModelServer: true,
		Context:           0, // automatic: contexto.go
		Parallel:          2,
		StartupTimeoutSec: 120,
		History:           true,
		UpdateCheck:       true,
		Guardian:          "off",
	}
}

// xdgDir returns $env or ~/fallback, joined with "velanovus".
func xdgDir(env, fallback string) string {
	base := os.Getenv(env)
	if !filepath.IsAbs(base) {
		home, _ := os.UserHomeDir()
		base = filepath.Join(home, fallback)
	}
	return filepath.Join(base, "velanovus")
}

func defaultConfigPath() string {
	return filepath.Join(xdgDir("XDG_CONFIG_HOME", ".config"), "local.json")
}
func defaultDataDir() string { return filepath.Join(xdgDir("XDG_DATA_HOME", ".local/share"), "data") }

func defaultStateDir() string { return xdgDir("XDG_STATE_HOME", ".local/state") }

// configKeys lists the JSON keys of Config in declaration order.
func configKeys() []string {
	t := reflect.TypeOf(Config{})
	keys := make([]string, t.NumField())
	for i := range keys {
		keys[i] = t.Field(i).Tag.Get("json")
	}
	return keys
}

func isBoolKey(key string) bool {
	t := reflect.TypeOf(Config{})
	for i := 0; i < t.NumField(); i++ {
		if t.Field(i).Tag.Get("json") == key {
			return t.Field(i).Type.Kind() == reflect.Bool
		}
	}
	return false
}

// set assigns a string value to the field whose JSON key is key.
func (c *Config) set(key, val string) error {
	v := reflect.ValueOf(c).Elem()
	for i := 0; i < v.NumField(); i++ {
		if v.Type().Field(i).Tag.Get("json") != key {
			continue
		}
		switch f := v.Field(i); f.Kind() {
		case reflect.String:
			f.SetString(val)
		case reflect.Int:
			n, err := strconv.Atoi(val)
			if err != nil {
				return fmt.Errorf("%s: %q is not a whole number", key, val)
			}
			f.SetInt(int64(n))
		case reflect.Bool:
			b, err := strconv.ParseBool(val)
			if err != nil {
				return fmt.Errorf("%s: %q is not true or false", key, val)
			}
			f.SetBool(b)
		}
		return nil
	}
	return fmt.Errorf("unknown setting %q", key)
}

func (c *Config) apply(values map[string]string) error {
	for _, k := range configKeys() { // fixed order: deterministic errors
		if v, ok := values[k]; ok {
			if err := c.set(k, v); err != nil {
				return err
			}
		}
	}
	return nil
}

// envValues collects VELANOVUS_<KEY> variables (e.g. VELANOVUS_LISTEN).
func envValues() map[string]string {
	out := map[string]string{}
	for _, k := range configKeys() {
		if v, ok := os.LookupEnv("VELANOVUS_" + strings.ToUpper(k)); ok {
			out[k] = v
		}
	}
	return out
}

// readConfigFile decodes path over the defaults; exists is false if it is missing.
func readConfigFile(path string) (cfg Config, exists bool, err error) {
	cfg = defaultConfig()
	raw, err := os.ReadFile(path)
	if errors.Is(err, os.ErrNotExist) {
		return cfg, false, nil
	}
	if err != nil {
		return cfg, false, err
	}
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.DisallowUnknownFields()
	if err := dec.Decode(&cfg); err != nil {
		return cfg, true, fmt.Errorf("%s: %w", path, err)
	}
	if _, err := dec.Token(); err != io.EOF {
		return cfg, true, fmt.Errorf("%s: unexpected data after the JSON object", path)
	}
	return cfg, true, nil
}

func (c Config) resolved() Config {
	if c.DataDir == "" {
		c.DataDir = defaultDataDir()
	}
	if c.Guardian == "" {
		c.Guardian = "off"
	}
	return c
}

// loadConfig: CLI flags > VELANOVUS_* > local.json > defaults.
func loadConfig(path string, explicit bool, flags map[string]string) (Config, error) {
	cfg, exists, err := readConfigFile(path)
	if err != nil {
		return cfg, err
	}
	if !exists && explicit {
		return cfg, fmt.Errorf("%s: config file not found (run ./scripts/setup)", path)
	}
	if err := cfg.apply(envValues()); err != nil {
		return cfg, fmt.Errorf("environment: %w", err)
	}
	if err := cfg.apply(flags); err != nil {
		return cfg, err
	}
	cfg = cfg.resolved()
	return cfg, cfg.validate()
}

// errNeedsReconfigure means writeConfig would change an existing file.
type errNeedsReconfigure []string

func (e errNeedsReconfigure) Error() string {
	return "existing config differs in: " + strings.Join(e, ", ") + " (pass --reconfigure to overwrite)"
}

// writeConfig stores file + flags (never environment) at path, 0600.
// It refuses to change an existing file unless reconfigure is set.
func writeConfig(path string, flags map[string]string, reconfigure bool) (changed bool, err error) {
	old, exists, err := readConfigFile(path)
	if err != nil {
		return false, err
	}
	next := old
	if err := next.apply(flags); err != nil {
		return false, err
	}
	if err := next.resolved().validate(); err != nil {
		return false, err
	}
	if exists && next == old {
		return false, nil
	}
	if exists && !reconfigure {
		var diff []string
		a, b := reflect.ValueOf(old), reflect.ValueOf(next)
		for i, k := range configKeys() {
			if a.Field(i).Interface() != b.Field(i).Interface() {
				diff = append(diff, k)
			}
		}
		return false, errNeedsReconfigure(diff)
	}
	raw, _ := json.MarshalIndent(next, "", "  ")
	if err := os.MkdirAll(filepath.Dir(path), 0o700); err != nil {
		return false, err
	}
	return true, writeFileAtomic(path, append(raw, '\n'))
}

// printConfig shows the effective config with the home directory shortened to ~.
func printConfig(w io.Writer, c Config) {
	raw, _ := json.MarshalIndent(c, "", "  ")
	if home, err := os.UserHomeDir(); err == nil && !esRaiz(home) {
		h, _ := json.Marshal(home + string(filepath.Separator)) // en JSON, con \\ en Windows
		raw = bytes.ReplaceAll(raw, h[:len(h)-1], []byte(`"~/`))
	}
	fmt.Fprintf(w, "%s\n", raw)
}

// printValues emits key=value lines for scripts (read with IFS='=', never eval'd).
func printValues(w io.Writer, c Config, configPath string) {
	v := reflect.ValueOf(c)
	for i, k := range configKeys() {
		fmt.Fprintf(w, "%s=%v\n", k, v.Field(i).Interface())
	}
	fmt.Fprintf(w, "state_dir=%s\nconfig_path=%s\n", defaultStateDir(), configPath)
}

func loopbackPort(hostport string) (int, error) {
	host, port, err := net.SplitHostPort(hostport)
	if err != nil {
		return 0, err
	}
	if host != "127.0.0.1" && host != "localhost" {
		return 0, fmt.Errorf("host %q is not loopback (use 127.0.0.1)", host)
	}
	p, err := strconv.Atoi(port)
	if err != nil || p < 1 || p > 65535 {
		return 0, fmt.Errorf("invalid port %q", port)
	}
	return p, nil
}

func (c Config) validate() error {
	bad := func(field, why string) error { return fmt.Errorf("config %s: %s", field, why) }
	if c.SchemaVersion != 1 {
		return bad("schema_version", "only 1 is supported")
	}
	if c.Language != "auto" && c.Language != "es" && c.Language != "en" {
		return bad("language", `must be "auto", "es" or "en"`)
	}
	if c.Guardian != "" && c.Guardian != "off" && c.Guardian != "velanovus" && c.Guardian != "system" {
		return bad("guardian", `must be "off", "velanovus" or "system"`)
	}
	host, _, _ := net.SplitHostPort(c.Listen)
	if host != "127.0.0.1" {
		return bad("listen", "must be 127.0.0.1:<port>")
	}
	lp, err := loopbackPort(c.Listen)
	if err != nil {
		return bad("listen", err.Error())
	}
	u, err := url.Parse(c.ModelURL)
	if err != nil || u.Scheme != "http" || u.Path != "" && u.Path != "/" {
		return bad("model_url", "must look like http://127.0.0.1:<port>")
	}
	mp, err := loopbackPort(u.Host)
	if err != nil {
		return bad("model_url", err.Error())
	}
	if mp == lp {
		return bad("model_url", "port must differ from listen")
	}
	if c.LanListen != "" {
		h, p, err := net.SplitHostPort(c.LanListen)
		ip, n := net.ParseIP(h), 0
		fmt.Sscan(p, &n)
		if err != nil || ip == nil || !ip.IsUnspecified() && !ip.IsPrivate() || n < 1 || n > 65535 || n == lp || n == mp {
			return bad("lan_listen", `must be "" (off) or 0.0.0.0:<port> (or a home network IP), with its own port`)
		}
	}
	if c.Context != 0 && (c.Context < 8192 || c.Context > 1<<20) {
		return bad("context", "must be 0 (automatic) or between 8192 and 1048576 (tokens per conversation)")
	}
	if c.Threads < 0 || c.Threads > 1024 {
		return bad("threads", "must be between 0 (auto) and 1024")
	}
	if c.Parallel < 1 || c.Parallel > 64 {
		return bad("parallel", "must be between 1 and 64")
	}
	if c.StartupTimeoutSec < 10 {
		return bad("startup_timeout_sec", "must be at least 10")
	}
	if !filepath.IsAbs(c.DataDir) {
		return bad("data_dir", "must be an absolute path")
	}
	for _, p := range []string{c.ModelPath, c.LlamaServer, c.Mmproj, c.TTSModel, c.TTSMmproj} {
		if p != "" && !filepath.IsAbs(p) {
			return bad("model_path/llama_server/mmproj/tts_model/tts_mmproj", "must be absolute paths")
		}
	}
	if c.WorkerPython != "" && !filepath.IsAbs(c.WorkerPython) {
		return bad("worker_python", "must be an absolute path (./scripts/setup sets it)")
	}
	if c.ExecuteCode && c.WorkerPython == "" {
		return bad("execute_code", "needs the Python experts (worker_python)")
	}
	if c.Internet && c.WorkerPython == "" {
		return bad("internet", "needs the Python experts (worker_python)")
	}
	if (c.SearchURL != "" || c.FinnhubKeyFile != "") && !c.Internet {
		return bad("search_url/finnhub_key_file", "need internet: true")
	}
	if u, err := url.Parse(c.SearchURL); c.SearchURL != "" && (err != nil || (u.Scheme != "http" && u.Scheme != "https") || u.Host == "" || u.User != nil) {
		return bad("search_url", "must be the http(s) address of a SearXNG server, without a password in it")
	}
	if c.FinnhubKeyFile != "" && !filepath.IsAbs(c.FinnhubKeyFile) {
		return bad("finnhub_key_file", "must be an absolute path")
	}
	if (c.TTSModel == "") != (c.TTSMmproj == "") {
		return bad("tts_model/tts_mmproj", "go together (docs/models.md)")
	}
	if c.TTSModel != "" && c.LlamaServer == "" {
		return bad("tts_model", "needs llama_server")
	}
	imageFiles := 0
	for _, p := range []string{c.ImageEngine, c.ImageModel, c.ImageVAE, c.ImageTextModel} {
		if p == "" {
			continue
		}
		if !filepath.IsAbs(p) {
			return bad("image_engine/image_model/image_vae/image_text_model", "must be absolute paths")
		}
		imageFiles++
	}
	if imageFiles != 0 && imageFiles != 4 {
		return bad("image_engine/image_model/image_vae/image_text_model", "go together (docs/models.md)")
	}
	if c.MusicEngine != "" && !filepath.IsAbs(c.MusicEngine) {
		return bad("music_engine", "must be an absolute path")
	}
	if c.ImageSize != 0 && (c.ImageSize < 256 || c.ImageSize > 1536) {
		return bad("image_size", "must be 0 (automatic) or between 256 and 1536")
	}
	if c.WebAPI != "" {
		u, err := url.Parse(c.WebAPI)
		local := err == nil && u.Scheme == "http" && (u.Hostname() == "127.0.0.1" || u.Hostname() == "localhost") // tests
		if err != nil || !(u.Scheme == "https" || local) || u.Host == "" || u.User != nil {
			return bad("web_api", "must be an https address, like https://velanovus.com/api/v1")
		}
		if !filepath.IsAbs(c.WebKeyFile) {
			return bad("web_key_file", "must be an absolute path when web_api is set")
		}
		if c.ManageModelServer {
			return bad("web_api", "goes with manage_model_server: false (the chat model runs on Velanovus Web)")
		}
	}
	if c.ManageModelServer && (c.ModelPath == "" || c.LlamaServer == "") {
		return bad("model_path/llama_server", "are required when manage_model_server is true (./scripts/setup --model ... --llama-server ...)")
	}
	v := reflect.ValueOf(c)
	for i, k := range configKeys() {
		if s, ok := v.Field(i).Interface().(string); ok && strings.ContainsAny(s, "\n\r\x00") {
			return bad(k, "must not contain line breaks")
		}
	}
	return nil
}

// writeFileAtomic writes via temp file (0600) + fsync + rename.
func writeFileAtomic(path string, data []byte) error {
	f, err := os.CreateTemp(filepath.Dir(path), ".tmp-*")
	if err != nil {
		return err
	}
	defer os.Remove(f.Name()) // no-op after a successful rename
	if _, err = f.Write(data); err == nil {
		err = f.Sync()
	}
	if cerr := f.Close(); err == nil {
		err = cerr
	}
	if err != nil {
		return err
	}
	return os.Rename(f.Name(), path)
}
