// Endpoints HTTP del modo voz (transcripcion WAV, sintesis habla y conversion a MP3; extraido de api/main.go).
package main

import (
	"encoding/json"
	"fmt"
	"io"
	"math"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"time"
)

var vozMax int64 = 8 << 20 // ~4 min de WAV 16 kHz mono 16 bits: una frase hablada sobra

// llamaExperto: un experto directo en el trabajador (sin enrutar), con el adjunto como #0
func llamaExperto(cli, exp string, params map[string]any, adjunto string) (any, error) {
	enTrab <- struct{}{}
	defer func() { <-enTrab }()
	q := map[string]any{"id": nuevoID(), "cliente": cli, "experto": exp, "params": params}
	if adjunto != "" {
		q["adjunto"] = adjunto
	}
	var r map[string]any
	if err := postJSON(*trabajador+"/tarea", q, &r); err != nil {
		return nil, err
	}
	if e, ok := r["error"]; ok {
		return nil, fmt.Errorf("%v", e)
	}
	if m, ok := r["respuesta"].(map[string]any); ok && m["error"] != nil {
		return nil, fmt.Errorf("%v", m["error"])
	}
	return r["respuesta"], nil
}

func voz(w http.ResponseWriter, r *http.Request) {
	cli, t0 := cliente(r), time.Now()
	d := filepath.Join(dirCliente(cli), "voz")
	os.MkdirAll(d, 0o755)
	ruta := filepath.Join(d, nuevoID()+".wav")
	f, err := os.Create(ruta)
	if err != nil {
		jsonResp(w, 500, map[string]string{"error": err.Error()})
		return
	}
	n, _ := io.Copy(f, io.LimitReader(r.Body, vozMax+1))
	f.Close()
	defer os.Remove(ruta) // la voz no se guarda: solo su texto queda en la conversacion
	if n > vozMax || n < 1000 {
		jsonResp(w, 413, map[string]string{"error": "audio vacio o de mas de 4 min"})
		return
	}
	res, err := llamaExperto(cli, "futo", map[string]any{"audios": "#0", "puntua": true}, ruta)
	if err != nil {
		registra("errores.jsonl", map[string]any{"origen": "voz", "cliente": cli, "bytes": n, "error": err.Error()})
		jsonResp(w, 502, map[string]string{"error": paraUsuario(err.Error())})
		return
	}
	texto := ""
	if l, ok := res.([]any); ok && len(l) > 0 {
		texto, _ = l[0].(string)
	}
	texto = strings.TrimSpace(texto)
	out := map[string]any{"texto": texto, "ms": time.Since(t0).Milliseconds()}
	modo := recorta(r.URL.Query().Get("modo"), 10)
	reg := map[string]any{"cliente": cli, "modo": modo, "seg": float64(n-44) / 32000, "nivel": nivelWav(ruta), "ms": out["ms"]}
	if r.URL.Query().Get("activacion") != "" {
		act, resto, d := activacion(texto)
		out["activa"], out["resto"] = act, resto
		reg["activa"], reg["distancia"] = act, d
		if act || d <= 4 { // con la palabra (se envia de todos modos) o casi: las primeras 6 palabras, para ajustar la tolerancia
			reg["inicio"] = primeras(texto, 6)
		}
	} else if modo != "dicta" {
		reg["texto"] = texto // modo conversacion: es el mensaje que se envia
	}
	if modo != "dicta" { // el dictado re-transcribe cada 0.5 s: no se registra
		registra("voz-"+time.Now().Format("2006-01-02")+".jsonl", reg)
	}
	jsonResp(w, 200, out)
}

func aMP3(cli, url string) string {
	pre := "/v1/archivos/" + cli + "/"
	wav, ok := dentro(filepath.Join(*dirAPI, cli), strings.TrimPrefix(url, pre))
	if !ok || !strings.HasPrefix(url, pre) || !strings.HasSuffix(wav, ".wav") {
		return url
	}
	mp3 := strings.TrimSuffix(wav, ".wav") + ".mp3"
	if exec.Command("ffmpeg", "-nostdin", "-v", "error", "-y", "-i", wav, "-c:a", "libmp3lame", "-b:a", "48k", "-ac", "1", mp3).Run() != nil {
		return url
	}
	os.Remove(wav)
	return strings.TrimSuffix(url, ".wav") + ".mp3"
}

// nivelWav: volumen RMS (0-1) de un WAV de 16 bits mono, para el registro de voz (¿frase de voz o ruido de fondo?)
func nivelWav(ruta string) float64 {
	b, err := os.ReadFile(ruta)
	if err != nil || len(b) < 46 {
		return 0
	}
	var q float64
	n := (len(b) - 44) / 2
	for i := 0; i < n; i++ {
		v := float64(int16(uint16(b[44+2*i])|uint16(b[45+2*i])<<8)) / 32768
		q += v * v
	}
	return math.Round(math.Sqrt(q/float64(n))*1e4) / 1e4
}

func primeras(s string, n int) string {
	p := strings.Fields(s)
	return strings.Join(p[:min(n, len(p))], " ")
}

func hablaHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Texto, Voz string
		Velocidad  float64
	}
	if json.NewDecoder(io.LimitReader(r.Body, 1<<16)).Decode(&q) != nil || strings.TrimSpace(q.Texto) == "" {
		jsonResp(w, 400, map[string]string{"error": "falta texto"})
		return
	}
	if q.Voz != "hombre" {
		q.Voz = "mujer"
	}
	if q.Velocidad == 0 {
		q.Velocidad = 1
	}
	q.Velocidad = min(max(q.Velocidad, 0.5), 2)
	t0 := time.Now()
	res, err := llamaExperto(cliente(r), "habla", map[string]any{"textos": []string{recorta(q.Texto, 4000)}, "voz": q.Voz, "velocidad": q.Velocidad, "pausas": true}, "") // pausas de persona (externos/habla.py)
	if err != nil {
		registra("errores.jsonl", map[string]any{"origen": "habla", "cliente": cliente(r), "texto": recorta(q.Texto, 300), "error": err.Error()})
		jsonResp(w, 502, map[string]string{"error": paraUsuario(err.Error())})
		return
	}
	if l, ok := res.([]any); ok && len(l) > 0 {
		if m, ok := l[0].(map[string]any); ok && m["archivo"] != nil {
			jsonResp(w, 200, map[string]any{"url": aMP3(cliente(r), fmt.Sprint(m["archivo"])), "ms": time.Since(t0).Milliseconds()})
			return
		}
	}
	jsonResp(w, 502, map[string]string{"error": "sin audio"})
}
