package main

import (
	"context"
	"encoding/json"
	"io"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"sync"
	"time"
)

var (
	videoMu    sync.Mutex
	grabaVideo = func(ctx context.Context, pagina, salida string) error {
		return exec.CommandContext(ctx, entorno("VELANOVUS_PYTHON", "python3"), filepath.Join(entorno("VELANOVUS_WORKER", "worker"), "graba3d.py"), pagina, salida, "10").Run()
	}
)

func video3dHTTP(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	var q struct{ Conversacion, Mid string }
	if json.NewDecoder(io.LimitReader(r.Body, 4096)).Decode(&q) != nil || q.Mid == "" {
		jsonResp(w, 400, map[string]string{"error": "falta el mensaje"})
		return
	}
	convsMu.Lock()
	c := convs[q.Conversacion]
	convsMu.Unlock()
	if c == nil || c.Cliente != cli {
		jsonResp(w, 404, map[string]string{"error": "no existe"})
		return
	}
	c.mu.Lock()
	f, _, ok := c.armaFicha(q.Mid)
	c.mu.Unlock()
	var code, lang string
	if ok {
		_, _, code, lang = simDe(f.Texto)
	}
	if !reTHREE.MatchString(code) {
		jsonResp(w, 400, map[string]string{"error": "no hay escena 3D"})
		return
	}
	d := filepath.Join(dirCliente(cli), "videos")
	os.MkdirAll(d, 0o755)
	base := filepath.Join(d, "escena3d_"+nuevoMid())
	if err := os.WriteFile(base+".html", []byte(paginaSim(code, lang)), 0o644); err != nil {
		jsonResp(w, 500, map[string]string{"error": "no se pudo preparar"})
		return
	}
	defer os.Remove(base + ".html")
	videoMu.Lock() // ponytail: cola de un candado; si hay muchas a la vez, las ultimas esperan (el limite por IP las acota)
	ctx, fin := context.WithTimeout(r.Context(), 4*time.Minute)
	err := grabaVideo(ctx, base+".html", base+".mp4")
	fin()
	videoMu.Unlock()
	if _, e := os.Stat(base + ".mp4"); err != nil || e != nil {
		jsonResp(w, 503, map[string]string{"error": "no se pudo grabar el video"})
		return
	}
	a := c.agrega(base+".mp4", "escena3d.mp4", "video3d")
	jsonResp(w, 200, map[string]any{"archivo": a.URL, "nombre": a.Nombre, "n": a.N})
}
