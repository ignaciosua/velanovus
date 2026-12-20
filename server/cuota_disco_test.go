package main

import (
	"bytes"
	"fmt"
	"mime/multipart"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func adjuntosPrueba(t *testing.T, tamanos ...int) *http.Request {
	t.Helper()
	var b bytes.Buffer
	form := multipart.NewWriter(&b)
	for i, n := range tamanos {
		f, err := form.CreateFormFile("archivo", fmt.Sprintf("foto%d.png", i))
		if err != nil {
			t.Fatal(err)
		}
		if _, err = f.Write(make([]byte, n)); err != nil {
			t.Fatal(err)
		}
	}
	if err := form.Close(); err != nil {
		t.Fatal(err)
	}
	r := httptest.NewRequest("POST", "/v1/chat", &b)
	r.Header.Set("Content-Type", form.FormDataContentType())
	if err := r.ParseMultipartForm(1 << 20); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { r.MultipartForm.RemoveAll() })
	return r
}

func topesPrueba(t *testing.T, cli, global int64) {
	dir, c, g := *dirAPI, cuotaClienteMax, cuotaGlobalMax
	t.Cleanup(func() {
		*dirAPI, cuotaClienteMax, cuotaGlobalMax = dir, c, g
		invalidaCacheDisco()
	})
	*dirAPI, cuotaClienteMax, cuotaGlobalMax = t.TempDir(), cli, global
	invalidaCacheDisco()
}

func TestAdjuntosRevierteLoteYLiberacion(t *testing.T) {
	for _, fallo := range []string{"copia truncada", "renombrado"} {
		t.Run(fallo, func(t *testing.T) {
			topesPrueba(t, 10, 10)
			r := adjuntosPrueba(t, 4, 5)
			dir := filepath.Join(dirCliente("ana"), "entrada")
			obstaculo := filepath.Join(dir, "lote_1_foto1.png")
			if fallo == "copia truncada" {
				r.MultipartForm.File["archivo"][1].Size++
			} else if err := os.MkdirAll(obstaculo, 0o755); err != nil {
				t.Fatal(err)
			}
			if sb, code, err := guardaAdjuntos(r, "ana", "lote"); err == nil || code != 500 || len(sb) != 0 {
				t.Fatalf("el lote incompleto se tomó por válido, código %d, error %v, subidas %v", code, err, sb)
			}
			if fallo == "renombrado" {
				if err := os.Remove(obstaculo); err != nil {
					t.Fatal(err)
				}
			}
			if fs, err := os.ReadDir(dir); err != nil || len(fs) != 0 {
				t.Fatalf("quedaron restos del lote %v, %v", fs, err)
			}
			if sb, _, err := guardaAdjuntos(adjuntosPrueba(t, 10), "ana", "siguiente"); err != nil || len(sb) != 1 {
				t.Fatalf("no se liberó la cuota %v", err)
			}
		})
	}
}

func TestAdjuntosSimultaneos(t *testing.T) {
	for _, tc := range []struct {
		otro   string
		codigo int
	}{{"ana", 413}, {"luis", 507}} {
		t.Run(tc.otro, func(t *testing.T) {
			topesPrueba(t, 100, 100)
			inicio, fin := make(chan struct{}), make(chan int, 2)
			for i, cli := range []string{"ana", tc.otro} {
				r := adjuntosPrueba(t, 60)
				go func() {
					<-inicio
					_, codigo, _ := guardaAdjuntos(r, cli, fmt.Sprint(i))
					fin <- codigo
				}()
			}
			close(inicio)
			a, b := <-fin, <-fin
			if !((a == 0 && b == tc.codigo) || (a == tc.codigo && b == 0)) || tamanoCarpeta(*dirAPI) != 60 {
				t.Fatalf("esperaba una subida y un rechazo %d, obtuve %d y %d", tc.codigo, a, b)
			}
		})
	}
}

func TestAdjuntosReservaIncluyeSoloUnaVezLosBytesEnCurso(t *testing.T) {
	topesPrueba(t, 100, 100)
	tmp, _, err := reservaAdjuntos("ana", 60)
	if err != nil {
		t.Fatal(err)
	}
	defer terminaAdjuntos(tmp, nil)
	if err := os.WriteFile(filepath.Join(tmp, "parcial"), make([]byte, 35), 0o600); err != nil {
		t.Fatal(err)
	}
	if _, code, err := guardaAdjuntos(adjuntosPrueba(t, 41), "ana", "no"); code != 413 || err == nil {
		t.Fatalf("se ignoraron los bytes pendientes de copiar, código %d", code)
	}
	if _, code, err := guardaAdjuntos(adjuntosPrueba(t, 41), "luis", "no"); code != 507 || err == nil {
		t.Fatalf("se ignoró la reserva global, código %d", code)
	}
	if _, code, err := guardaAdjuntos(adjuntosPrueba(t, 40), "ana", "si"); code != 0 || err != nil {
		t.Fatalf("se contaron dos veces los bytes en curso, código %d, %v", code, err)
	}
}

func TestChatErrorAlCopiarAdjunto(t *testing.T) {
	topesPrueba(t, 100, 100)
	r := adjuntosPrueba(t, 4, 5)
	r.MultipartForm.File["archivo"][1].Size++
	r.Header.Set("X-Cliente", "ana")
	w := httptest.NewRecorder()
	conSesion(http.HandlerFunc(chat)).ServeHTTP(w, r)
	if w.Code != 500 || strings.Contains(w.Body.String(), *dirAPI) || tamanoCarpeta(*dirAPI) != 0 {
		t.Fatalf("esperaba error sin rutas ni copias parciales, recibí %d %s", w.Code, w.Body)
	}
}

func TestChatAdjuntoRechazadoPorCuotaAcumulada(t *testing.T) {
	anterior, limite := *dirAPI, cuotaClienteMax
	defer func() {
		*dirAPI, cuotaClienteMax = anterior, limite
		invalidaCacheDisco()
	}()
	*dirAPI, cuotaClienteMax = t.TempDir(), 12
	dir := filepath.Join(dirCliente("prueba_cuota"), "entrada")
	if err := os.MkdirAll(dir, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(dir, "anterior.png"), make([]byte, 10), 0o600); err != nil {
		t.Fatal(err)
	}
	w := chatConFoto(t, "prueba_cuota", []byte("PNG"))
	if w.Code != 413 || !strings.Contains(w.Body.String(), "tu carpeta alcanzó el límite") || tamanoCarpeta(dir) != 10 {
		t.Fatalf("esperaba 413 sin otro archivo, recibí %d %s", w.Code, w.Body)
	}
}

func TestCuotaDiscoClienteYGlobal(t *testing.T) {
	dirOrig := *dirAPI
	cliMaxOrig, globMaxOrig := cuotaClienteMax, cuotaGlobalMax
	t.Cleanup(func() {
		*dirAPI = dirOrig
		cuotaClienteMax, cuotaGlobalMax = cliMaxOrig, globMaxOrig
		invalidaCacheDisco()
	})

	tmp := t.TempDir()
	*dirAPI = tmp
	cuotaClienteMax = 1000
	cuotaGlobalMax = 1500
	invalidaCacheDisco()

	d1 := filepath.Join(dirCliente("ana"), "entrada")
	os.MkdirAll(d1, 0o755)
	os.WriteFile(filepath.Join(d1, "a.bin"), make([]byte, 800), 0o644)

	if code, err := verificaCuotaDisco("ana", 150); err != nil || code != 0 {
		t.Fatalf("debia caber en cuota de cliente: code=%d err=%v", code, err)
	}
	if code, err := verificaCuotaDisco("ana", 250); err == nil || code != 413 {
		t.Fatalf("debia rechazar por cuota de cliente (413): code=%d err=%v", code, err)
	}

	// Otro cliente cumple su cuota (700 <= 1000) pero supera la global (800 + 800 > 1500)
	invalidaCacheDisco()
	if code, err := verificaCuotaDisco("luis", 800); err == nil || code != 507 {
		t.Fatalf("debia rechazar por cuota global (507): code=%d err=%v", code, err)
	}
}

func TestPodaDiscoGlobalRespetaRefsYPregenera(t *testing.T) {
	tmp := t.TempDir()
	ent := filepath.Join(tmp, "ana", "entrada")
	pre := filepath.Join(tmp, "pregenera3d")
	os.MkdirAll(ent, 0o755)
	os.MkdirAll(pre, 0o755)

	viejo := filepath.Join(ent, "viejo.bin")
	activo := filepath.Join(ent, "activo.bin")
	nuevo := filepath.Join(ent, "nuevo.bin")
	glb := filepath.Join(pre, "gato.glb")

	for _, f := range []string{viejo, activo, nuevo, glb} {
		os.WriteFile(f, make([]byte, 400), 0o644)
	}
	hace2h := time.Now().Add(-2 * time.Hour)
	hace1h := time.Now().Add(-1 * time.Hour)
	os.Chtimes(viejo, hace2h, hace2h)
	os.Chtimes(activo, hace2h, hace2h)
	os.Chtimes(nuevo, hace1h, hace1h)

	refsMu.Lock()
	refs[activo] = "conv1"
	refsMu.Unlock()
	t.Cleanup(func() {
		refsMu.Lock()
		delete(refs, activo)
		refsMu.Unlock()
	})

	lib := podaDiscoGlobal(tmp, 1000)
	if lib != 800 {
		t.Fatalf("esperaba 800 B liberados, obtuve %d", lib)
	}
	if _, err := os.Stat(viejo); !os.IsNotExist(err) {
		t.Fatalf("viejo debia haberse borrado")
	}
	if _, err := os.Stat(activo); err != nil {
		t.Fatalf("activo en refs no debia borrarse: %v", err)
	}
	if _, err := os.Stat(glb); err != nil {
		t.Fatalf("pregenera3d no debia borrarse: %v", err)
	}
}
