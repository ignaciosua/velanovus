package main

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"strings"
	"time"
)

func kitRedesHTTP(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	var q struct {
		Archivo      string `json:"archivo"`
		Titulo       string `json:"titulo"`
		IncluirShort bool   `json:"incluir_short"`
		Idioma       string `json:"idioma"`
	}
	if json.NewDecoder(io.LimitReader(r.Body, 8192)).Decode(&q) != nil || strings.TrimSpace(q.Archivo) == "" {
		jsonResp(w, 400, map[string]string{"error": "falta el video"})
		return
	}
	rutaURL := q.Archivo
	if u, err := url.Parse(rutaURL); err == nil && u.Path != "" {
		rutaURL = u.Path
	}
	prefijo := "/v1/archivos/" + cli + "/"
	if !strings.HasPrefix(rutaURL, prefijo) {
		jsonResp(w, 403, map[string]string{"error": "ese video no está en tu carpeta"})
		return
	}
	rel := strings.TrimPrefix(rutaURL, prefijo)
	if strings.Contains(rel, "..") {
		jsonResp(w, 403, map[string]string{"error": "fuera de tu carpeta"})
		return
	}
	p, ok := dentro(filepath.Join(*dirAPI, cli), rel)
	if !ok {
		jsonResp(w, 403, map[string]string{"error": "fuera de tu carpeta"})
		return
	}
	if tipoArchivo(p) != "video" {
		jsonResp(w, 400, map[string]string{"error": "solo aplica a archivos de video"})
		return
	}
	st, err := os.Stat(p)
	if err != nil {
		jsonResp(w, 404, map[string]string{"error": "el video ya no está disponible"})
		return
	}
	if cuotaClienteMax > 0 && tamanoCarpeta(dirCliente(cli))+st.Size() > cuotaClienteMax {
		jsonResp(w, 413, map[string]string{"error": "límite de espacio alcanzado en tu sesión; borra archivos viejos para generar otro kit"})
		return
	}
	cuerpo, _ := json.Marshal(map[string]any{
		"cliente":       cli,
		"video":         p,
		"titulo":        strings.TrimSpace(q.Titulo),
		"incluir_short": q.IncluirShort,
		"idioma":        q.Idioma,
	})
	ctx, fin := context.WithTimeout(r.Context(), 30*time.Minute)
	defer fin()
	req, err := http.NewRequestWithContext(ctx, "POST", *trabajador+"/kit_redes", bytes.NewReader(cuerpo))
	if err != nil {
		jsonResp(w, 500, map[string]string{"error": "no se pudo preparar el kit"})
		return
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := (&http.Client{Timeout: 30 * time.Minute}).Do(req)
	if err != nil {
		jsonResp(w, 503, map[string]string{"error": "el trabajador no respondió al preparar el kit"})
		return
	}
	defer resp.Body.Close()
	raw, _ := io.ReadAll(io.LimitReader(resp.Body, 2<<20))
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(resp.StatusCode)
	w.Write(raw)
}
