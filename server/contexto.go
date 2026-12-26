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
	// 27B: hasta 65,536 por conversación (131,072 compartidos con -np 2 --kv-unified) cuando sobra VRAM;
	// con expertos activos se mantiene espacio para ellos y contextoBien27 asegura al menos 32k para programar.
	contextoTop27  = 65536
	contextoBien27 = 32768
)

var reLibre = regexp.MustCompile(`\(\d+ MiB, (\d+) MiB free\)`)

// ramDisponibleMiB lee MemAvailable en MiB en Linux (0 si no se puede leer).
var ramDisponibleMiB = func() int {
	b, err := os.ReadFile("/proc/meminfo")
	if err != nil {
		return 0
	}
	for _, l := range strings.Split(string(b), "\n") {
		if f := strings.Fields(l); len(f) > 1 && f[0] == "MemAvailable:" {
			kb, _ := strconv.Atoi(f[1])
			return kb / 1024
		}
	}
	return 0
}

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
	if m := ramDisponibleMiB(); m > 0 {
		return m / 2, false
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
	fijo := modelo * 45 / 100 // 0.7 GB el 4B (medido, b13520)
	if es27B(cfg.ModelPath) {
		fijo = 1100 // 0.2 GB al cargar y 0.85 después de leer 54,000 tokens
	}
	libre -= modelo + pesa(cfg.Mmproj) + fijo
	conUso := libre
	libre -= 512
	sinExp := libre
	if tarjeta && cfg.WorkerPython != "" {
		libre -= 2048 // para los expertos
	}
	kib := 160 // KiB por token en un modelo normal; Bonsai solo guarda una de cada cuatro capas
	if n := strings.ToLower(filepath.Base(cfg.ModelPath)); strings.Contains(n, "bonsai") {
		if kib = 32; es27B(cfg.ModelPath) { // 64 sin comprimir; así, 34 medidos (model.go)
			kib = 36
		}
	}
	tarjetaLlena = tarjeta && conUso*1024/kib < contextoMin*max(cfg.Parallel, 2)
	caben := func(mib int) int { return max(mib, 0) * 1024 / kib / max(cfg.Parallel, 2) }
	cada, tope := caben(libre), contextoTop
	if es27B(cfg.ModelPath) {
		// con otros programas en la tarjeta, primero lo que el agente necesita para programar; los expertos se turnan
		// con lo que quede y, si no caben, bajan a la RAM (orquesta.py)
		cada, tope = max(cada, min(caben(sinExp), contextoBien27)), contextoTop27
	}
	return min(max(cada/4096*4096, contextoMin), tope)
}
