package main

import (
	"context"
	"encoding/json"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestVideo3d(t *testing.T) {
	d := t.TempDir()
	*dirAPI = d
	var pagina string
	viejo := grabaVideo
	defer func() { grabaVideo = viejo }()
	grabaVideo = func(_ context.Context, p, s string) error {
		b, _ := os.ReadFile(p)
		pagina = string(b)
		return os.WriteFile(s, []byte("mp4"), 0o644)
	}
	esc := "```html\n<html><head></head><body><script>const s = new THREE.Scene(); scene.add(modelo(\"fox-base\"))</script></body></html>\n```"
	c := &conversacion{ID: "cv", Cliente: "u1", Mensajes: []*mensaje{{Role: "user", Content: "haz un bosque 3d"}, {Role: "assistant", Content: esc, uid: "m1"},
		{Role: "assistant", Content: "```html\n<canvas></canvas><script>ctx.fillRect(0,0,1,1)</script>\n```", uid: "m2"}}}
	convsMu.Lock()
	convs["cv"] = c
	convsMu.Unlock()
	defer func() { convsMu.Lock(); delete(convs, "cv"); convsMu.Unlock() }()

	if w := pideComo("u2", "POST", "/v1/video3d", `{"conversacion":"cv","mid":"m1"}`, video3dHTTP, nil); w.Code != 404 {
		t.Fatalf("lo ajeno no se graba: %d", w.Code)
	}
	if w := pideComo("u1", "POST", "/v1/video3d", `{"conversacion":"cv","mid":"m2"}`, video3dHTTP, nil); w.Code != 400 {
		t.Fatalf("una pagina 2D no es escena 3D: %d", w.Code)
	}
	w := pideComo("u1", "POST", "/v1/video3d", `{"conversacion":"cv","mid":"m1"}`, video3dHTTP, nil)
	var r struct{ Archivo, Nombre string }
	json.Unmarshal(w.Body.Bytes(), &r)
	if w.Code != 200 || !strings.HasPrefix(r.Archivo, "/v1/archivos/u1/videos/") || !strings.HasSuffix(r.Archivo, ".mp4") || len(c.archivos()) != 1 {
		t.Fatalf("video: %d %s", w.Code, w.Body)
	}
	if !strings.Contains(pagina, "window.modelo") && !strings.Contains(pagina, "MODELOS") {
		t.Fatal("la pagina grabada lleva el preludio 3D")
	}
	if hs, _ := filepath.Glob(filepath.Join(d, "u1", "videos", "*.html")); len(hs) != 0 {
		t.Fatalf("la pagina temporal se borra: %v", hs)
	}
}
