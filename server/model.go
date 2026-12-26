package main

import (
	"crypto/rand"
	"encoding/hex"
	"fmt"
	"net/url"
	"os"
	"os/exec"
	"path/filepath"
	"runtime"
	"strconv"
	"strings"
	"sync"
	"time"
)

// modelProcess is a llama-server child owned by Velanovus.
type modelProcess struct {
	cmd  *exec.Cmd
	done chan error // receives the exit status once
}

func ephemeralKey() string {
	b := make([]byte, 32)
	if _, err := rand.Read(b); err != nil {
		panic(err)
	}
	return hex.EncodeToString(b)
}

// startModelServer launches llama-server on the loopback port of model_url.
// The API key travels only in the child's environment, never in argv or logs.
func es27B(ruta string) bool {
	n := strings.ToLower(filepath.Base(ruta))
	return strings.Contains(n, "bonsai") && strings.Contains(n, "27b")
}

// cacheRAMMiB elige el tamaño del cache de prompts en RAM: 1024 MiB por defecto; con el 27B híbrido
// (cuyos estados GDN de 25k–35k tokens pesan 3.5–5.5 GiB) aprovecha hasta 6144 MiB si sobra RAM (>=16 GiB libres),
// evitando re-prefills completos de 35–50 s al volver del Revisor.
func cacheRAMMiB(modelPath string) int {
	if es27B(modelPath) {
		if ram := ramDisponibleMiB(); ram >= 16384 {
			return min(max((ram/4/1024)*1024, 1024), 6144)
		}
	}
	return 1024
}

func startModelServer(cfg Config, key, logPath string) (*modelProcess, error) {
	if st, err := os.Stat(cfg.ModelPath); err != nil || st.IsDir() {
		return nil, fmt.Errorf("model_path %s is not a readable file", cfg.ModelPath)
	}
	if _, err := exec.LookPath(cfg.LlamaServer); err != nil { // en Windows el permiso de ejecutar no existe: vale la extensión
		return nil, fmt.Errorf("llama_server %s is not an executable file", cfg.LlamaServer)
	}
	u, _ := url.Parse(cfg.ModelURL)
	args := []string{"--host", "127.0.0.1", "--port", u.Port(), "-m", cfg.ModelPath, "--jinja", "--no-webui",
		"-c", strconv.Itoa(cfg.Context * max(cfg.Parallel, 2)), "-np", strconv.Itoa(cfg.Parallel), "--kv-unified", // shared: see espacioModelo()
		"--cache-ram", strconv.Itoa(cacheRAMMiB(cfg.ModelPath))} // MiB of past prompts kept in RAM; bounded by available RAM
	if strings.Contains(strings.ToLower(filepath.Base(cfg.ModelPath)), "-mtp") {
		// the model drafts 2 tokens ahead and checks them itself: 28.5 -> 47-57 tokens/s with the 27B, same answers
		args = append(args, "--spec-type", "draft-mtp", "--spec-draft-n-max", "2")
	}
	if es27B(cfg.ModelPath) {
		// half the memory per token; found 24 of 24 facts in 54,000 tokens, like uncompressed
		args = append(args, "-ctk", "q8_0", "-ctv", "q8_0")
	}
	if cfg.Threads > 0 {
		args = append(args, "-t", strconv.Itoa(cfg.Threads))
	}
	if cfg.Mmproj != "" { // vision projector: lets the model see attached images
		if st, err := os.Stat(cfg.Mmproj); err != nil || st.IsDir() {
			return nil, fmt.Errorf("mmproj %s is not a readable file", cfg.Mmproj)
		}
		args = append(args, "--mmproj", cfg.Mmproj)
	}
	cmd := exec.Command(cfg.LlamaServer, args...)
	cmd.Env = append(envWithout("LLAMA_API_KEY"), "LLAMA_API_KEY="+key)
	return lanza(cmd, logPath)
}

// lanza starts cmd as a supervised child that writes to a bounded log.
func lanza(cmd *exec.Cmd, logPath string) (*modelProcess, error) {
	if err := os.MkdirAll(filepath.Dir(logPath), 0o700); err != nil {
		return nil, err
	}
	logw, err := openRotating(logPath, 5<<20)
	if err != nil {
		return nil, err
	}
	cmd.Stdout, cmd.Stderr = logw, logw
	atado(cmd)

	p := &modelProcess{cmd: cmd, done: make(chan error, 1)}
	started := make(chan error, 1)
	go func() {
		// Pdeathsig is tied to the creating OS thread: keep it alive for the child's lifetime.
		runtime.LockOSThread()
		if err := cmd.Start(); err != nil {
			started <- err
			return
		}
		started <- nil
		p.done <- cmd.Wait()
		logw.Close()
	}()
	if err := <-started; err != nil {
		logw.Close()
		return nil, fmt.Errorf("starting %s: %w", filepath.Base(cmd.Path), err)
	}
	return p, nil
}

// stop sends SIGTERM and escalates to SIGKILL after the grace period.
func (p *modelProcess) stop(grace time.Duration) {
	pideFin(p.cmd)
	select {
	case <-p.done:
	case <-time.After(grace):
		p.cmd.Process.Kill()
		<-p.done
	}
}

func envWithout(name string) []string {
	var out []string
	for _, kv := range os.Environ() {
		if !strings.HasPrefix(kv, name+"=") {
			out = append(out, kv)
		}
	}
	return out
}

// rotatingFile is an append-only 0600 log that keeps one backup (path.1) past max bytes.
type rotatingFile struct {
	mu   sync.Mutex
	path string
	max  int64
	f    *os.File
	size int64
}

func openRotating(path string, max int64) (*rotatingFile, error) {
	f, err := os.OpenFile(path, os.O_WRONLY|os.O_CREATE|os.O_APPEND, 0o600)
	if err != nil {
		return nil, err
	}
	st, _ := f.Stat()
	return &rotatingFile{path: path, max: max, f: f, size: st.Size()}, nil
}

func (r *rotatingFile) Write(b []byte) (int, error) {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.size+int64(len(b)) > r.max {
		r.f.Close()
		os.Rename(r.path, r.path+".1")
		f, err := os.OpenFile(r.path, os.O_WRONLY|os.O_CREATE|os.O_TRUNC, 0o600)
		if err != nil {
			return 0, err
		}
		r.f, r.size = f, 0
	}
	n, err := r.f.Write(b)
	r.size += int64(n)
	return n, err
}

func (r *rotatingFile) Close() error {
	r.mu.Lock()
	defer r.mu.Unlock()
	return r.f.Close()
}
