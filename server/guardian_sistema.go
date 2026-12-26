// Sensores deterministas de autoprotección de Velanovus y vigilancia local del
// sistema a nivel usuario (sin root, solo lectura, estrictamente esta computadora).
package main

import (
	"bufio"
	"context"
	"crypto/sha256"
	"encoding/hex"
	"fmt"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"runtime"
	"sort"
	"strconv"
	"strings"
	"time"
)

func archivosCriticosVelanovus() []string {
	var out []string
	for _, p := range []string{
		rutaConfigAct,
		rutaAgente,
		filepath.Join(*dirAPI, ".clave"),
		rutaAparatos(),
	} {
		if p != "" {
			if _, err := os.Stat(p); err == nil {
				out = append(out, p)
			}
		}
	}
	return out
}

func fotoVelanovus() map[string]string {
	m := map[string]string{}
	for _, p := range archivosCriticosVelanovus() {
		if sum, err := sha256Archivo(p, 10<<20); err == nil && sum != "" {
			m[p] = sum
		}
	}
	return m
}

func rutasPersistenciaUsuario() []string {
	home, err := os.UserHomeDir()
	if err != nil || home == "" {
		return nil
	}
	var out []string
	if runtime.GOOS == "windows" {
		if appdata := os.Getenv("APPDATA"); appdata != "" {
			startup := filepath.Join(appdata, "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
			if es, err := os.ReadDir(startup); err == nil {
				for _, e := range es {
					if !e.IsDir() {
						out = append(out, filepath.Join(startup, e.Name()))
					}
				}
			}
		}
		return out
	}
	for _, fijo := range []string{
		filepath.Join(home, ".bashrc"),
		filepath.Join(home, ".zshrc"),
		filepath.Join(home, ".profile"),
		filepath.Join(home, ".bash_profile"),
		filepath.Join(home, ".ssh", "authorized_keys"),
	} {
		if _, err := os.Stat(fijo); err == nil {
			out = append(out, fijo)
		}
	}
	for _, dir := range []string{
		filepath.Join(home, ".config", "autostart"),
		filepath.Join(home, ".config", "systemd", "user"),
	} {
		es, err := os.ReadDir(dir)
		if err != nil {
			continue
		}
		for _, e := range es {
			if e.IsDir() {
				continue
			}
			ext := strings.ToLower(filepath.Ext(e.Name()))
			if ext == ".desktop" || ext == ".service" || ext == ".timer" || ext == ".sh" {
				out = append(out, filepath.Join(dir, e.Name()))
			}
		}
	}
	return out
}

func crontabUsuario() string {
	if runtime.GOOS == "windows" {
		return ""
	}
	if _, err := exec.LookPath("crontab"); err != nil {
		return ""
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "crontab", "-l").Output()
	if err != nil {
		return ""
	}
	return string(out)
}

func registroRunWindows() string {
	if runtime.GOOS != "windows" {
		return ""
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "reg", "query", `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`).Output()
	if err != nil {
		return ""
	}
	return string(out)
}

func fotoPersistencia() map[string]string {
	m := map[string]string{}
	for _, p := range rutasPersistenciaUsuario() {
		if sum, err := sha256Archivo(p, 2<<20); err == nil && sum != "" {
			m["file:"+p] = sum
		}
	}
	if c := strings.TrimSpace(crontabUsuario()); c != "" {
		h := sha256.Sum256([]byte(c))
		m["crontab"] = hex.EncodeToString(h[:])
	}
	if w := strings.TrimSpace(registroRunWindows()); w != "" {
		h := sha256.Sum256([]byte(w))
		m["hkcu_run"] = hex.EncodeToString(h[:])
	}
	return m
}

// puertosExpuestosLocales lee los sockets TCP en estado LISTEN vinculados a
// 0.0.0.0 o :: (expuestos fuera de loopback) directamente desde /proc/net/tcp*.
func puertosExpuestosLocales() map[string]bool {
	out := map[string]bool{}
	if runtime.GOOS != "linux" {
		return out
	}
	leeProcNet := func(path, proto string, v6 bool) {
		f, err := os.Open(path)
		if err != nil {
			return
		}
		defer f.Close()
		sc := bufio.NewScanner(f)
		first := true
		for sc.Scan() {
			if first {
				first = false
				continue
			}
			fs := strings.Fields(sc.Text())
			if len(fs) < 4 || fs[3] != "0A" { // 0A = TCP_LISTEN
				continue
			}
			addrHex, portHex, ok := strings.Cut(fs[1], ":")
			if !ok {
				continue
			}
			port, err := strconv.ParseInt(portHex, 16, 32)
			if err != nil || port <= 0 {
				continue
			}
			expuesto := false
			if !v6 {
				// 00000000 = 0.0.0.0; loopback es XX00007F (little-endian)
				expuesto = addrHex == "00000000" || (!strings.HasSuffix(strings.ToUpper(addrHex), "7F"))
			} else {
				// :: = todo ceros; ::1 termina en 01000000; ::ffff:127.x.x.x termina en 7F (little-endian en /proc/net/tcp6)
				up := strings.ToUpper(addrHex)
				esLoopV6 := up == "00000000000000000000000001000000" ||
					(len(up) == 32 && strings.HasPrefix(up, "0000000000000000FFFF0000") && strings.HasSuffix(up, "7F"))
				expuesto = !esLoopV6
			}
			if expuesto {
				out[fmt.Sprintf("%s:%d", proto, port)] = true
			}
		}
	}
	leeProcNet("/proc/net/tcp", "tcp", false)
	leeProcNet("/proc/net/tcp6", "tcp6", true)
	return out
}

func fotoDescargas() map[string]int64 {
	m := map[string]int64{}
	home, err := os.UserHomeDir()
	if err != nil || home == "" {
		return m
	}
	for _, sub := range []string{"Downloads", "Descargas"} {
		d := filepath.Join(home, sub)
		es, err := os.ReadDir(d)
		if err != nil {
			continue
		}
		for _, e := range es {
			if e.IsDir() {
				continue
			}
			p := filepath.Join(d, e.Name())
			if fi, err := e.Info(); err == nil {
				m[p] = fi.ModTime().Unix()
			}
		}
	}
	return m
}

func guardianTomaBaseline(modo string) {
	b := baselineGuardian{
		Creado:        time.Now().UTC().Format(time.RFC3339),
		Velanovus:     fotoVelanovus(),
		Persistencia:  map[string]string{},
		Puertos:       map[string]bool{},
		DescargasVist: map[string]int64{},
	}
	if modo == GuardianSystem {
		b.Persistencia = fotoPersistencia()
		b.Puertos = puertosExpuestosLocales()
		b.DescargasVist = fotoDescargas()
	}
	guardianMu.Lock()
	st := cargaEstadoGuardianLocked()
	st.Baseline = b
	_ = guardaEstadoGuardianLocked(st)
	guardianMu.Unlock()
}

// --- Revisiones deterministas ---

func guardianRevisaVelanovus() []alertaGuardian {
	var hallazgos []alertaGuardian
	guardianMu.Lock()
	st := cargaEstadoGuardianLocked()
	baseVel := map[string]string{}
	for k, v := range st.Baseline.Velanovus {
		baseVel[k] = v
	}
	guardianMu.Unlock()

	for _, p := range archivosCriticosVelanovus() {
		fi, err := os.Stat(p)
		if err != nil {
			continue
		}
		if guardianPermisosInseguros(fi.Mode()) {
			a := alertaGuardian{
				Firma:     "perms:" + p,
				Origen:    "velanovus",
				Categoria: "permisos",
				Severidad: "alta",
				Titulo:    "Permisos demasiado abiertos en archivo privado de Velanovus",
				Detalle:   fmt.Sprintf("%s tiene permisos %04o (debería ser 0600, solo tu usuario).", filepath.Base(p), fi.Mode().Perm()),
				Evidencia: evidenciaGuardian{Ruta: p, Regla: "permisos_0600", Muestra: fmt.Sprintf("%04o", fi.Mode().Perm())},
				Acciones:  []string{"repara_permisos", "confiar", "descartar"},
			}
			if reg, ok := guardianAgregaAlerta(a); ok {
				hallazgos = append(hallazgos, reg)
			}
		}
		if prev, existe := baseVel[p]; existe {
			if act, err := sha256Archivo(p, 10<<20); err == nil && act != "" && act != prev {
				// local.json cambia legítimamente al togglear guardian; se avisa solo si cambió .clave, aparatos.json o agente.json.
				if p == rutaConfigAct {
					continue
				}
				sev := "media"
				if strings.HasSuffix(p, ".clave") || strings.HasSuffix(p, "aparatos.json") {
					sev = "alta"
				}
				acciones := []string{"actualiza_baseline", "confiar", "descartar"}
				if strings.HasSuffix(p, "aparatos.json") {
					acciones = []string{"revoca_lan", "actualiza_baseline", "descartar"}
				}
				a := alertaGuardian{
					Firma:     "integridad:" + p + ":" + act[:12],
					Origen:    "velanovus",
					Categoria: "integridad",
					Severidad: sev,
					Titulo:    "Cambio detectado en archivo crítico de Velanovus (" + filepath.Base(p) + ")",
					Detalle:   fmt.Sprintf("El archivo %s cambió respecto a la línea base guardada. Si no hiciste este cambio desde Velanovus, revísalo.", p),
					Evidencia: evidenciaGuardian{Ruta: p, SHA256: act, Regla: "integridad_velanovus"},
					Acciones:  acciones,
				}
				if reg, ok := guardianAgregaAlerta(a); ok {
					hallazgos = append(hallazgos, reg)
				}
			}
		}
	}
	return hallazgos
}

var (
	reCmdlineMaliciosa = regexp.MustCompile(`(?i)(/dev/(tcp|udp)/|\b(nc|ncat)\b[^\n]{0,40}-e\s+/bin/(ba)?sh|stratum\+(tcp|ssl)://|\bxmrig\b|\b(curl|wget)\b[^\n|]{3,180}\|\s*(/bin/)?(ba|da|z)?sh\b|LD_PRELOAD=/tmp/)`)
	reMinerNombre      = regexp.MustCompile(`(?i)(xmrig|lolminer|t-rex|nbminer|gminer|phoenixminer|ethminer|cpuminer|kdevtmpfsi|kinsing)`)
)

func inspeccionaProcesosUsuario() []alertaGuardian {
	if runtime.GOOS != "linux" {
		return nil
	}
	miUID := os.Getuid()
	miPID := os.Getpid()
	es, err := os.ReadDir("/proc")
	if err != nil {
		return nil
	}
	var out []alertaGuardian
	for _, e := range es {
		if !e.IsDir() {
			continue
		}
		pid, err := strconv.Atoi(e.Name())
		if err != nil || pid <= 1 || pid == miPID {
			continue
		}
		// Solo procesos propios del usuario actual (sin root ni procesos ajenos).
		if !procEsDeUID(pid, miUID) {
			continue
		}
		exe, _ := os.Readlink(fmt.Sprintf("/proc/%d/exe", pid))
		rawCmd, _ := os.ReadFile(fmt.Sprintf("/proc/%d/cmdline", pid))
		cmdline := strings.TrimSpace(strings.ReplaceAll(string(rawCmd), "\x00", " "))
		base := filepath.Base(strings.TrimSuffix(exe, " (deleted)"))

		if strings.HasPrefix(exe, "/tmp/") || strings.HasPrefix(exe, "/dev/shm/") || strings.HasPrefix(exe, "/var/tmp/") {
			// Ignorar ejecutables de pruebas go test efímeros propios de go-build.
			if strings.Contains(exe, "/go-build") && strings.HasSuffix(exe, ".test") {
				continue
			}
			out = append(out, alertaGuardian{
				Firma:     fmt.Sprintf("proc_tmp:%s", exe),
				Origen:    "sistema",
				Categoria: "proceso",
				Severidad: "alta",
				Titulo:    "Proceso ejecutándose desde carpeta temporal (" + base + ")",
				Detalle:   fmt.Sprintf("El PID %d corre desde %s. El software normal rara vez se ejecuta desde /tmp o /dev/shm.", pid, exe),
				Evidencia: evidenciaGuardian{PID: pid, Proceso: base, Ruta: strings.TrimSuffix(exe, " (deleted)"), Regla: "proc_desde_tmp", Muestra: corta(cmdline, 160)},
				Acciones:  []string{"pausa_proceso", "detiene_proceso", "confiar", "descartar"},
			})
			continue
		}
		if strings.HasSuffix(exe, " (deleted)") && (strings.HasPrefix(exe, "/home/") || strings.HasPrefix(exe, "/tmp/") || strings.HasPrefix(exe, "/dev/shm/")) {
			out = append(out, alertaGuardian{
				Firma:     fmt.Sprintf("proc_deleted:%s", exe),
				Origen:    "sistema",
				Categoria: "proceso",
				Severidad: "media",
				Titulo:    "Proceso ejecutándose con binario borrado del disco (" + base + ")",
				Detalle:   fmt.Sprintf("El PID %d mantiene en memoria el binario %s que ya no existe en disco (puede ocurrir tras actualizar una app o en malware sin archivo).", pid, exe),
				Evidencia: evidenciaGuardian{PID: pid, Proceso: base, Regla: "proc_binario_borrado", Muestra: corta(cmdline, 160)},
				Acciones:  []string{"pausa_proceso", "confiar", "descartar"},
			})
		}
		if cmdline != "" && (reCmdlineMaliciosa.MatchString(cmdline) || reMinerNombre.MatchString(base)) {
			out = append(out, alertaGuardian{
				Firma:     fmt.Sprintf("proc_cmd:%s:%s", base, corta(cmdline, 60)),
				Origen:    "sistema",
				Categoria: "proceso",
				Severidad: "critica",
				Titulo:    "Proceso con línea de comando de alto riesgo (" + base + ")",
				Detalle:   fmt.Sprintf("El PID %d coincide con un patrón de reverse shell, descarga remota directa o minero.", pid),
				Evidencia: evidenciaGuardian{PID: pid, Proceso: base, Ruta: exe, Regla: "proc_cmdline_sospechosa", Muestra: corta(cmdline, 180)},
				Acciones:  []string{"pausa_proceso", "detiene_proceso", "confiar", "descartar"},
			})
		}
	}
	return out
}

func procEsDeUID(pid, uid int) bool {
	b, err := os.ReadFile(fmt.Sprintf("/proc/%d/status", pid))
	if err != nil {
		return false
	}
	for _, l := range strings.Split(string(b), "\n") {
		if strings.HasPrefix(l, "Uid:") {
			fs := strings.Fields(l)
			if len(fs) >= 2 {
				u, err := strconv.Atoi(fs[1])
				return err == nil && u == uid
			}
		}
	}
	return false
}

func inspeccionaGPUReposo() []alertaGuardian {
	if len(chats) > 0 || encargoActivoAhora() {
		return nil
	}
	if _, err := exec.LookPath("nvidia-smi"); err != nil {
		return nil
	}
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()
	out, err := exec.CommandContext(ctx, "nvidia-smi", "--query-compute-apps=pid,process_name,used_memory", "--format=csv,noheader,nounits").Output()
	if err != nil {
		return nil
	}
	var alertas []alertaGuardian
	for _, l := range strings.Split(strings.TrimSpace(string(out)), "\n") {
		if l == "" {
			continue
		}
		ps := strings.Split(l, ",")
		if len(ps) < 3 {
			continue
		}
		pid, _ := strconv.Atoi(strings.TrimSpace(ps[0]))
		nombre := strings.TrimSpace(ps[1])
		mem, _ := strconv.Atoi(strings.TrimSpace(ps[2]))
		base := filepath.Base(nombre)
		if reMinerNombre.MatchString(nombre) || strings.HasPrefix(nombre, "/tmp/") || strings.HasPrefix(nombre, "/dev/shm/") {
			alertas = append(alertas, alertaGuardian{
				Firma:     fmt.Sprintf("gpu_anomala:%s", nombre),
				Origen:    "sistema",
				Categoria: "gpu",
				Severidad: "alta",
				Titulo:    fmt.Sprintf("Uso sospechoso de GPU (%s · %d MiB)", base, mem),
				Detalle:   fmt.Sprintf("El proceso %d (%s) está usando %d MiB de GPU desde una ruta o nombre típico de minería no autorizada.", pid, nombre, mem),
				Evidencia: evidenciaGuardian{PID: pid, Proceso: base, Ruta: nombre, Regla: "gpu_miner"},
				Acciones:  []string{"pausa_proceso", "detiene_proceso", "confiar", "descartar"},
			})
		}
	}
	return alertas
}

func encargoActivoAhora() bool {
	ocupado := false
	encargos.Range(func(_, v any) bool {
		if x, ok := v.(*encargo); ok {
			x.mu.Lock()
			fin := x.fin
			x.mu.Unlock()
			if !fin {
				ocupado = true
				return false
			}
		}
		return true
	})
	return ocupado
}

func inspeccionaPuertosNuevos(baseline map[string]bool) []alertaGuardian {
	actuales := puertosExpuestosLocales()
	var puertos []string
	for p := range actuales {
		if !baseline[p] {
			puertos = append(puertos, p)
		}
	}
	sort.Strings(puertos)
	// Ignorar el puerto LAN propio de Velanovus si está activo.
	lanPuerto := ""
	if len(lanURLs) > 0 {
		if _, p, err := net.SplitHostPort(strings.TrimPrefix(lanURLs[0], "https://")); err == nil {
			lanPuerto = p
		}
	}
	var out []alertaGuardian
	for _, k := range puertos {
		if lanPuerto != "" && strings.HasSuffix(k, ":"+lanPuerto) {
			continue
		}
		out = append(out, alertaGuardian{
			Firma:     "puerto:" + k,
			Origen:    "sistema",
			Categoria: "puerto",
			Severidad: "media",
			Titulo:    "Nuevo puerto escuchando en la red local (" + k + ")",
			Detalle:   fmt.Sprintf("Apareció el socket %s abierto en 0.0.0.0/:: (visible fuera de 127.0.0.1) que no estaba en la línea base.", k),
			Evidencia: evidenciaGuardian{Puerto: k, Regla: "nuevo_puerto_expuesto"},
			Acciones:  []string{"actualiza_baseline", "confiar", "descartar"},
		})
	}
	return out
}

func inspeccionaPersistenciaDelta(baseline map[string]string) []alertaGuardian {
	actual := fotoPersistencia()
	var out []alertaGuardian
	for k, sum := range actual {
		prev, existia := baseline[k]
		if existia && prev == sum {
			continue
		}
		accion := "modificó"
		if !existia {
			accion = "agregó"
		}
		ruta := strings.TrimPrefix(k, "file:")
		acciones := []string{"actualiza_baseline", "confiar", "descartar"}
		if strings.HasPrefix(k, "file:") && (strings.Contains(ruta, "autostart") || strings.Contains(ruta, "systemd/user") || strings.Contains(ruta, "Startup")) {
			acciones = []string{"deshabilita_autostart", "actualiza_baseline", "confiar", "descartar"}
		}
		sev := "media"
		extra := ""
		if strings.HasPrefix(k, "file:") {
			hs := escaneaArchivo(ruta)
			if len(hs) > 0 {
				sev = hs[0].Severidad
				extra = " Además el escáner detectó: " + hs[0].Titulo + "."
			}
		} else if k == "crontab" {
			if c := crontabUsuario(); reCmdlineMaliciosa.MatchString(c) {
				sev = "critica"
				extra = " El crontab contiene un patrón de descarga remota directa o shell reversa."
			}
		}
		ev := evidenciaGuardian{SHA256: sum, Regla: "cambio_persistencia"}
		if strings.HasPrefix(k, "file:") {
			ev.Ruta = ruta
		}
		out = append(out, alertaGuardian{
			Firma:     "persist:" + k + ":" + sum[:12],
			Origen:    "sistema",
			Categoria: "persistencia",
			Severidad: sev,
			Titulo:    fmt.Sprintf("Se %s una entrada de inicio automático (%s)", accion, filepath.Base(ruta)),
			Detalle:   fmt.Sprintf("Cambio respecto a la línea base en %s.%s", ruta, extra),
			Evidencia: ev,
			Acciones:  acciones,
		})
	}
	return out
}

func inspeccionaDescargasNuevas(ctx context.Context, vistas map[string]int64) ([]alertaGuardian, map[string]int64) {
	actual := fotoDescargas()
	var out []alertaGuardian
	for ruta, mt := range actual {
		if ctx.Err() != nil {
			break
		}
		if prev, ok := vistas[ruta]; ok && prev == mt {
			continue
		}
		for _, h := range escaneaArchivo(ruta) {
			out = append(out, hallazgoAAlerta(h, "escaner"))
		}
		for _, h := range escaneaConMotoresExternos(ctx, ruta) {
			out = append(out, hallazgoAAlerta(h, "escaner"))
		}
	}
	return out, actual
}

func guardianRevisaSistema(ctx context.Context) []alertaGuardian {
	guardianMu.Lock()
	st := cargaEstadoGuardianLocked()
	basePers := map[string]string{}
	for k, v := range st.Baseline.Persistencia {
		basePers[k] = v
	}
	basePuertos := map[string]bool{}
	for k, v := range st.Baseline.Puertos {
		basePuertos[k] = v
	}
	baseDesc := map[string]int64{}
	for k, v := range st.Baseline.DescargasVist {
		baseDesc[k] = v
	}
	guardianMu.Unlock()

	var candidatos []alertaGuardian
	candidatos = append(candidatos, inspeccionaPersistenciaDelta(basePers)...)
	candidatos = append(candidatos, inspeccionaProcesosUsuario()...)
	candidatos = append(candidatos, inspeccionaPuertosNuevos(basePuertos)...)
	candidatos = append(candidatos, inspeccionaGPUReposo()...)
	descAlertas, nuevasDesc := inspeccionaDescargasNuevas(ctx, baseDesc)
	candidatos = append(candidatos, descAlertas...)

	guardianMu.Lock()
	st = cargaEstadoGuardianLocked()
	st.Baseline.DescargasVist = nuevasDesc
	_ = guardaEstadoGuardianLocked(st)
	guardianMu.Unlock()

	var registradas []alertaGuardian
	for _, a := range candidatos {
		if reg, ok := guardianAgregaAlerta(a); ok {
			registradas = append(registradas, reg)
		}
	}
	return registradas
}

// guardianEscaneoRapido corre una pasada rápida (solo lectura) acorde al modo activo.
func guardianEscaneoRapido(ctx context.Context) []alertaGuardian {
	var nuevas []alertaGuardian
	nuevas = append(nuevas, guardianRevisaVelanovus()...)
	if guardianModoActual() == GuardianSystem {
		nuevas = append(nuevas, guardianRevisaSistema(ctx)...)
	}
	guardianMu.Lock()
	st := cargaEstadoGuardianLocked()
	st.UltimoEscaneo = time.Now().UTC().Format(time.RFC3339)
	_ = guardaEstadoGuardianLocked(st)
	guardianMu.Unlock()
	return nuevas
}
