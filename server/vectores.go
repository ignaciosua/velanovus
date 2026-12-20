package main

import (
	"bytes"
	"crypto/sha1"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math"
	"net/http"
	"os"
	"path/filepath"
	"sort"
	"time"
)

const ZMemoria = 2.7

var vecHTTP = &http.Client{Timeout: 5 * time.Second}

var pideVectores = func(textos []string, tipo string) ([][]float32, error) {
	b, _ := json.Marshal(map[string]any{"textos": textos, "tipo": tipo})
	r, err := vecHTTP.Post(*trabajador+"/vectores", "application/json", bytes.NewReader(b))
	if err != nil {
		return nil, err
	}
	defer r.Body.Close()
	var o struct {
		Vectores [][]float32
		Error    string
	}
	if err := json.NewDecoder(r.Body).Decode(&o); err != nil {
		return nil, err
	}
	if o.Error != "" || len(o.Vectores) != len(textos) {
		return nil, fmt.Errorf("vectores: %s (%d de %d)", o.Error, len(o.Vectores), len(textos))
	}
	return o.Vectores, nil
}

func hashTexto(t string) string { h := sha1.Sum([]byte(t)); return hex.EncodeToString(h[:10]) }

func leeVectores(dir string) map[string][]float32 {
	cache := map[string][]float32{}
	if b, err := os.ReadFile(filepath.Join(dir, "vectores.bin")); err == nil {
		for i := 0; i+12 <= len(b); {
			n := int(binary.LittleEndian.Uint16(b[i+10:]))
			if i+12+4*n > len(b) {
				break // registro a medias (corte al escribir): se ignora
			}
			v := make([]float32, n)
			for k := range v {
				v[k] = math.Float32frombits(binary.LittleEndian.Uint32(b[i+12+4*k:]))
			}
			cache[hex.EncodeToString(b[i:i+10])] = v
			i += 12 + 4*n
		}
		return cache
	}
	if b, err := os.ReadFile(filepath.Join(dir, "vectores.json")); err == nil { // formato anterior: se pasa al binario
		json.Unmarshal(b, &cache)
		hs := make([]string, 0, len(cache))
		for h := range cache {
			hs = append(hs, h)
		}
		agregaVectores(dir, hs, cache)
	}
	return cache
}

func agregaVectores(dir string, hs []string, cache map[string][]float32) {
	var buf []byte
	for _, h := range hs {
		k, err := hex.DecodeString(h)
		if err != nil || len(k) != 10 || len(cache[h]) == 0 || len(cache[h]) > 65535 {
			continue
		}
		buf = append(buf, k...)
		buf = binary.LittleEndian.AppendUint16(buf, uint16(len(cache[h])))
		for _, x := range cache[h] {
			buf = binary.LittleEndian.AppendUint32(buf, math.Float32bits(x))
		}
	}
	if len(buf) == 0 {
		return
	}
	os.MkdirAll(dir, 0o755)
	if f, err := os.OpenFile(filepath.Join(dir, "vectores.bin"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644); err == nil {
		f.Write(buf)
		f.Close()
	}
}

// vectoresDe: los de los textos, desde el cache de la carpeta; los que faltan se piden en una sola llamada
func vectoresDe(dir string, textos []string) ([][]float32, error) {
	mu := candado(filepath.Join(dir, "vectores.json"))
	mu.Lock()
	defer mu.Unlock()
	cache := leeVectores(dir)
	var faltan, hs []string
	vistos := map[string]bool{}
	for _, t := range textos {
		if h := hashTexto(t); cache[h] == nil && !vistos[h] {
			faltan = append(faltan, t)
			hs = append(hs, h)
			vistos[h] = true
		}
	}
	if len(faltan) > 0 {
		vs, err := pideVectores(faltan, "pasaje")
		if err != nil {
			return nil, err
		}
		for i, h := range hs {
			cache[h] = vs[i]
		}
		agregaVectores(dir, hs, cache)
	}
	out := make([][]float32, len(textos))
	for i, t := range textos {
		out[i] = cache[hashTexto(t)]
	}
	return out, nil
}

// porSignificado: indices de hasta n textos para la pregunta, del mas al menos parecido; entran los de pico relativo >= ZMemoria o los
// que comparten palabras (palabra[i]). ok = false si no hubo vectores (el que llama sigue por palabras)
func porSignificado(dir, pregunta string, textos []string, palabra []bool, n int) (idx []int, ok bool) {
	return porSignificadoZ(dir, pregunta, textos, palabra, n, ZMemoria)
}

func porSignificadoZ(dir, pregunta string, textos []string, palabra []bool, n int, umbral float64) (idx []int, ok bool) {
	if len(textos) == 0 {
		return nil, false
	}
	vs, err := vectoresDe(dir, textos)
	if err != nil {
		return nil, false
	}
	q, err := pideVectores([]string{pregunta}, "consulta")
	if err != nil {
		return nil, false
	}
	s := make([]float64, len(vs))
	for i, v := range vs {
		for k := range v {
			if k < len(q[0]) {
				s[i] += float64(v[k] * q[0][k])
			}
		}
	}
	z := zetas(s)
	for i := range s {
		if z[i] >= umbral || palabra[i] {
			idx = append(idx, i)
		}
	}
	sort.SliceStable(idx, func(a, b int) bool { return s[idx[a]] > s[idx[b]] })
	if len(idx) > n {
		idx = idx[:n]
	}
	return idx, true
}

func zetas(s []float64) []float64 {
	n := len(s)
	z := make([]float64, n)
	if n < 3 {
		return z
	}
	suma, suma2 := 0.0, 0.0
	for _, x := range s {
		suma += x
		suma2 += x * x
	}
	orden := append([]float64(nil), s...)
	sort.Float64s(orden)
	k := (n - 1) / 2 // mediana de los otros (n-1 valores): o[len(o)/2]
	for i, x := range s {
		m := (suma - x) / float64(n-1)
		v := math.Max((suma2-x*x)/float64(n-1)-m*m, 0)
		d := math.Max(math.Sqrt(v), 0.01)
		r := sort.SearchFloat64s(orden, x) // primera posicion con ese valor: quitarlo ahi deja la misma lista que quitar cualquier copia
		med := orden[k]
		if r <= k {
			med = orden[k+1]
		}
		z[i] = (x - med) / d
	}
	return z
}
