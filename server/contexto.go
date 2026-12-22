package main

import (
	"bytes"
	"context"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"time"
)

const (
	contextoMin = 12288
	contextoTop = 65536 // ponytail: Bonsai llega a 262,144; más allá de esto se fija a mano con context
)

var reLibre = regexp.MustCompile(`\(\d+ MiB, (\d+) MiB free\)`)

// memoriaLibre: MiB libres en la primera tarjeta que ve llama-server; sin tarjeta, la mitad de la RAM disponible.
var memoriaLibre = func(llama string) (mib int, tarjeta bool) {
	ctx, fin := context.WithTimeout(context.Background(), 20*time.Second)
	defer fin()
	b, _ := exec.CommandContext(ctx, llama, "--list-devices").CombinedOutput()
	if m := reLibre.FindSubmatch(b); m != nil {
		n, _ := strconv.Atoi(string(m[1]))
		if bytes.Contains(b, []byte("NVIDIA")) { // en Windows, el motor no descuenta lo que usan otros programas
			s, _ := exec.CommandContext(ctx, "nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits").Output()
			n = menosLibre(n, string(s))
		}
		return n, true
	}
	b, _ = os.ReadFile("/proc/meminfo")
	for _, l := range strings.Split(string(b), "\n") {
		if f := strings.Fields(l); len(f) > 1 && f[0] == "MemAvailable:" {
			kb, _ := strconv.Atoi(f[1])
			return kb / 1024 / 2, false
		}
	}
	return 0, false
}

// menosLibre: lo que dice nvidia-smi, si es menos y hay una sola tarjeta (con varias no se sabe cuál usa el motor).
func menosLibre(n int, smi string) int {
	if m, err := strconv.Atoi(strings.TrimSpace(smi)); err == nil && m < n {
		return m
	}
	return n
}

// tarjetaLlena: al arrancar, el modelo no cabía en lo que quedaba libre de la tarjeta; funciona, pero muy lento.
var tarjetaLlena bool

// contextoAuto: tokens por conversación que caben junto al modelo sin dejar a los expertos sin tarjeta.
func contextoAuto(cfg Config) int {
	if !cfg.ManageModelServer { // no se sabe con cuánto lo arrancaron
		return contextoMin
	}
	libre, tarjeta := memoriaLibre(cfg.LlamaServer)
	pesa := func(f string) int {
		if st, err := os.Stat(f); err == nil {
			return int(st.Size() >> 20)
		}
		return 0
	}
	modelo := pesa(cfg.ModelPath)
	libre -= modelo + pesa(cfg.Mmproj) + modelo*45/100 // lo fijo aparte del modelo: 2.8 a 3.2 GB el 27B y 0.7 el 4B (medido, b13520)
	conUso := libre
	libre -= 512
	if tarjeta && cfg.WorkerPython != "" {
		libre -= 2048 // para los expertos
	}
	kib := 160 // KiB por token en un modelo normal; Bonsai solo guarda una de cada cuatro capas
	if n := strings.ToLower(filepath.Base(cfg.ModelPath)); strings.Contains(n, "bonsai") {
		if kib = 32; modelo > 4096 { // el 27B
			kib = 64
		}
	}
	tarjetaLlena = tarjeta && conUso*1024/kib < contextoMin*max(cfg.Parallel, 2)
	cada := max(libre, 0) * 1024 / kib / max(cfg.Parallel, 2)
	return min(max(cada/4096*4096, contextoMin), contextoTop)
}
