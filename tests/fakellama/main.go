// Command fakellama emulates the parts of llama-server that Velanovus uses,
// so browser tests run without a model. Behaviour depends on the last user message:
//
//	contains "SLOW"    -> streams one token per 200 ms until the client disconnects
//	contains "LOADING" -> HTTP 503 (model loading)
//	tools are offered and the message has a "%"  -> a call to usar_expertos
//	the message says "full graphics card" -> llama-server's out-of-memory error
//	the agent's tools are offered (not streaming) -> a call to write hola.txt; after its result, "Listo: creé hola.txt."
//	the agent's checker asks                     -> {"completo": true}
//	not streaming, asked for a plan of experts   -> a plan with the calculator
//	anything else      -> reasoning_content (must be hidden) + "Echo: <message>"
package main

import (
	"encoding/binary"
	"encoding/json"
	"flag"
	"fmt"
	"log"
	"net/http"
	"os"
	"strings"
	"time"
)

// It also accepts llama-server's flags, so scripts can manage it like the real one,
// and requires "Authorization: Bearer $LLAMA_API_KEY" when that variable is set.
func main() {
	addr := flag.String("addr", "", "listen address (overrides --host/--port)")
	host := flag.String("host", "127.0.0.1", "")
	port := flag.String("port", "18098", "")
	ver := flag.Bool("version", false, "")
	flag.String("m", "", "model path (ignored)")
	flag.String("mmproj", "", "projector (ignored)")
	flag.String("c", "", "context (ignored)")
	flag.String("np", "", "parallel (ignored)")
	flag.String("t", "", "threads (ignored)")
	flag.String("cache-ram", "", "prompt cache (ignored)")
	flag.Bool("jinja", false, "(ignored)")
	devs := flag.Bool("list-devices", false, "")
	flag.Bool("kv-unified", false, "(ignored)")
	flag.Bool("no-webui", false, "(ignored)")
	flag.Parse()
	if *devs {
		fmt.Println("Available devices:")
		return
	}
	if *ver {
		fmt.Println("version: 0 (fakellama)")
		return
	}
	if *addr == "" {
		*addr = *host + ":" + *port
	}
	key := os.Getenv("LLAMA_API_KEY")
	auth := func(h http.HandlerFunc) http.HandlerFunc {
		return func(w http.ResponseWriter, r *http.Request) {
			if key != "" && r.Header.Get("Authorization") != "Bearer "+key {
				http.Error(w, `{"error":{"code":401,"message":"Invalid API Key"}}`, 401)
				return
			}
			h(w, r)
		}
	}
	http.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { fmt.Fprint(w, `{"status":"ok"}`) })
	http.HandleFunc("GET /props", auth(func(w http.ResponseWriter, r *http.Request) {
		fmt.Fprint(w, `{"modalities":{"vision":true}}`) // like llama-server with --mmproj
	}))
	http.HandleFunc("POST /tts", auth(func(w http.ResponseWriter, r *http.Request) { // like llama-server with a voice model
		wav := make([]byte, 44+2*8000) // one second of silence, 8 kHz mono
		copy(wav, "RIFF\x00\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x40\x1f\x00\x00\x80\x3e\x00\x00\x02\x00\x10\x00data")
		binary.LittleEndian.PutUint32(wav[4:], uint32(len(wav)-8))
		binary.LittleEndian.PutUint32(wav[40:], uint32(len(wav)-44))
		w.Write(wav)
	}))
	http.HandleFunc("POST /tokenize", auth(func(w http.ResponseWriter, r *http.Request) {
		var q struct{ Content string }
		json.NewDecoder(r.Body).Decode(&q)
		json.NewEncoder(w).Encode(map[string]any{"tokens": make([]int, len(q.Content)/4)})
	}))
	http.HandleFunc("POST /v1/chat/completions", auth(chat))
	log.Fatal(http.ListenAndServe(*addr, nil))
}

func chat(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Messages []struct {
			Role    string
			Content json.RawMessage // a string, or text and image_url parts
		}
		Tools  []any
		Stream bool
	}
	if err := json.NewDecoder(r.Body).Decode(&req); err != nil || len(req.Messages) == 0 {
		http.Error(w, "bad request", 400)
		return
	}
	if strings.Contains(string(req.Messages[len(req.Messages)-1].Content), "full graphics card") { // like llama-server when the memory runs out
		w.WriteHeader(500)
		fmt.Fprint(w, `{"error":{"code":500,"message":"decode() failed: vk::Device::allocateMemory: ErrorOutOfDeviceMemory","type":"server_error"}}`)
		return
	}
	if t, _ := json.Marshal(req.Tools); strings.Contains(string(t), `"escribir"`) { // the agent in folders
		if !req.Stream {
			msg := map[string]any{"role": "assistant", "content": "Listo: creé hola.txt."}
			if req.Messages[len(req.Messages)-1].Role != "tool" {
				msg = map[string]any{"role": "assistant", "content": "", "tool_calls": []any{map[string]any{"id": "a1", "type": "function",
					"function": map[string]string{"name": "escribir", "arguments": `{"ruta":"hola.txt","contenido":"hola desde el agente\n"}`}}}}
			}
			w.Header().Set("Content-Type", "application/json")
			json.NewEncoder(w).Encode(map[string]any{"choices": []any{map[string]any{"message": msg}}})
			return
		}
		w.Header().Set("Content-Type", "text/event-stream")
		delta := map[string]any{"content": "Listo: creé hola.txt."}
		if req.Messages[len(req.Messages)-1].Role != "tool" {
			delta = map[string]any{"tool_calls": []any{map[string]any{"index": 0, "id": "a1", "type": "function",
				"function": map[string]string{"name": "escribir", "arguments": `{"ruta":"hola.txt","contenido":"hola desde el agente\n"}`}}}}
		}
		b, _ := json.Marshal(map[string]any{"choices": []any{map[string]any{"delta": delta}}})
		fmt.Fprintf(w, "data: %s\n\ndata: [DONE]\n\n", b)
		return
	}
	var last string
	if raw := req.Messages[len(req.Messages)-1].Content; json.Unmarshal(raw, &last) != nil {
		var parts []struct{ Type, Text string }
		json.Unmarshal(raw, &parts)
		for _, p := range parts {
			if p.Type == "image_url" {
				last += "[image] "
			} else {
				last += p.Text + " "
			}
		}
	}
	if first := string(req.Messages[0].Content); strings.Contains(first, "Revisas el trabajo de otro") { // the agent's checker
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{"choices": []any{map[string]any{"message": map[string]any{"role": "assistant", "content": `{"completo": true}`}}}})
		return
	}
	if strings.Contains(last, "LOADING") {
		http.Error(w, `{"error":{"code":503,"message":"Loading model"}}`, 503)
		return
	}
	w.Header().Set("Content-Type", "text/event-stream")
	send := func(s string) {
		b, _ := json.Marshal(map[string]any{"choices": []any{map[string]any{"delta": map[string]string{"content": s}}}})
		fmt.Fprintf(w, "data: %s\n\n", b)
		w.(http.Flusher).Flush()
	}
	call := []any{map[string]any{"index": 0, "id": "c1", "type": "function", "function": map[string]string{"name": "usar_expertos", "arguments": `{"peticion":"calcula 15% de 840"}`}}}
	useTool := len(req.Tools) > 0 && strings.Contains(last, "%")
	if !req.Stream {
		msg := map[string]any{"role": "assistant", "content": "Echo: " + last}
		if strings.Contains(last, "peticion -> plan") {
			msg["content"] = "#1=calcula(expresiones=[\"15% de 840\"])\nresponde(#1)"
		} else if useTool {
			msg["tool_calls"] = call
		}
		w.Header().Set("Content-Type", "application/json")
		json.NewEncoder(w).Encode(map[string]any{"choices": []any{map[string]any{"message": msg}}})
		return
	}
	if useTool {
		b, _ := json.Marshal(map[string]any{"choices": []any{map[string]any{"delta": map[string]any{"tool_calls": call}}}})
		fmt.Fprintf(w, "data: %s\n\ndata: [DONE]\n\n", b)
		return
	}
	if strings.Contains(last, "SLOW") {
		for i := 1; ; i++ {
			send(fmt.Sprintf("%d ", i))
			select {
			case <-r.Context().Done():
				return
			case <-time.After(200 * time.Millisecond):
			}
		}
	}
	fmt.Fprint(w, "data: {\"choices\":[{\"delta\":{\"reasoning_content\":\"hidden reasoning\"}}]}\n\n") // like llama-server --jinja
	for _, word := range strings.SplitAfter("Echo: "+last, " ") {
		send(word)
		time.Sleep(10 * time.Millisecond)
	}
	fmt.Fprint(w, "data: [DONE]\n\n")
}
