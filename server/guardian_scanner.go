// Escáner personalizado de amplio espectro + integración local opcional con
// motores de malware conocido (ClamAV y YARA). 100% solo lectura, sin red.
package main

import (
	"archive/zip"
	"bufio"
	"bytes"
	"context"
	"encoding/hex"
	"fmt"
	"io"
	"math"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strings"
	"sync"
	"time"
	"unicode/utf8"
)

const (
	// SHA-256 estándar del archivo de prueba antivirus EICAR (68 bytes).
	// Permite verificar extremo a extremo la detección y cuarentena sin usar malware real.
	eicarSHA256 = "275a021bbfb6489e54d471899f7db9d1663fc695ec2fe2a2c4538aabf651fd0f"

	maxBytesLecturaEscaner = 256 << 10 // cabecera + primeros 256 KiB
	maxBytesColaEscaner    = 64 << 10  // últimos 64 KiB si el archivo es grande
	maxBytesHashEscaner    = 50 << 20  // calcular SHA-256 hasta 50 MiB
)

// eicarFirma armada por partes para no disparar falsos positivos en antivirus ajenos sobre el código fuente.
var eicarFirma = strings.Join([]string{"X5O!P%@AP[4\\PZX54(P^)7CC)7}", "$EICAR-STANDARD-", "ANTIVIRUS-TEST-FILE!$H+H*"}, "")

type hallazgoEscaner struct {
	Ruta      string
	Categoria string // malware, archivo, persistencia, prompt_injection
	Severidad string // critica, alta, media, baja
	Regla     string
	Motor     string // velanovus-scanner, velanovus-ioc, clamav, yara
	Titulo    string
	Detalle   string
	SHA256    string
	Muestra   string
}

type reglaEscaner struct {
	ID        string
	Categoria string
	Severidad string
	Titulo    string
	Detalle   string
	SoloExt   map[string]bool // nil = aplica a archivos de texto/script
	Re        *regexp.Regexp
	Re2       *regexp.Regexp // opcional: requiere ambas coincidencias para bajar falsos positivos
}

var extTextoScript = map[string]bool{
	".sh": true, ".bash": true, ".zsh": true, ".fish": true,
	".py": true, ".js": true, ".mjs": true, ".cjs": true, ".ts": true,
	".ps1": true, ".psm1": true, ".bat": true, ".cmd": true, ".vbs": true,
	".rb": true, ".pl": true, ".php": true, ".lua": true,
	".desktop": true, ".service": true, ".timer": true,
	".json": true, ".yml": true, ".yaml": true, ".toml": true,
	".txt": true, ".md": true, ".html": true, ".htm": true, ".svg": true,
	"": true, // scripts sin extensión (con shebang o en ~/.local/bin, /tmp)
}

var extScript = map[string]bool{
	".sh": true, ".bash": true, ".zsh": true, ".py": true, ".js": true, ".mjs": true,
	".ps1": true, ".bat": true, ".cmd": true, ".vbs": true, ".php": true, ".pl": true, ".rb": true,
	"": true,
}

var extPasivas = map[string]bool{
	".pdf": true, ".jpg": true, ".jpeg": true, ".png": true, ".gif": true, ".webp": true, ".bmp": true,
	".mp3": true, ".wav": true, ".ogg": true, ".flac": true, ".mp4": true, ".mkv": true, ".mov": true,
	".txt": true, ".csv": true, ".doc": true, ".docx": true, ".xls": true, ".xlsx": true, ".ppt": true, ".pptx": true,
}

var extEjecutables = map[string]bool{
	".sh": true, ".bash": true, ".py": true, ".exe": true, ".bat": true, ".cmd": true, ".ps1": true,
	".vbs": true, ".js": true, ".msi": true, ".scr": true, ".com": true, ".pif": true, ".hta": true,
	".appimage": true, ".desktop": true, ".elf": true, ".run": true, ".bin": true,
}

var extOfficeZIP = map[string]bool{
	".docx": true, ".docm": true, ".xlsx": true, ".xlsm": true, ".pptx": true, ".pptm": true, ".odt": true, ".ods": true,
}

var reglasEscaner = []reglaEscaner{
	{
		ID: "revshell_devtcp", Categoria: "malware", Severidad: "critica",
		Titulo:  "Posible reverse shell en bash (/dev/tcp)",
		Detalle: "Redirige una consola interactiva hacia un socket remoto mediante /dev/tcp o /dev/udp.",
		SoloExt: extScript,
		Re:      regexp.MustCompile(`(?i)\b(bash|sh)\s+[^\n]{0,40}-i\b[^\n]{0,80}/dev/(tcp|udp)/`),
	},
	{
		ID: "revshell_nc_socat", Categoria: "malware", Severidad: "critica",
		Titulo:  "Posible reverse shell con netcat/socat",
		Detalle: "Ejecuta una shell vinculada a una conexión de red con nc, ncat, mkfifo o socat.",
		SoloExt: extScript,
		Re:      regexp.MustCompile(`(?i)(\b(nc|ncat|netcat)\b[^\n]{0,60}(-e\s+/bin/(ba)?sh|-c\s+/bin/(ba)?sh)|\bmkfifo\b[^\n]{0,80}\|\s*(/bin/)?(ba)?sh[^\n]{0,80}\bnc\b|\bsocat\b[^\n]{0,80}exec:\s*/bin/(ba)?sh[^\n]{0,80}tcp:)`),
	},
	{
		ID: "revshell_python", Categoria: "malware", Severidad: "critica",
		Titulo:  "Posible reverse shell en Python",
		Detalle: "Combina socket remoto con redirección de descriptores y ejecución de /bin/sh o pty.",
		SoloExt: extScript,
		Re:      regexp.MustCompile(`(?i)socket\.socket\([^\n]{0,60}\)[\s\S]{0,400}\.connect\(`),
		Re2:     regexp.MustCompile(`(?i)(os\.dup2\(|pty\.spawn\(|/bin/(ba)?sh|cmd\.exe)`),
	},
	{
		ID: "stager_pipe_shell", Categoria: "malware", Severidad: "alta",
		Titulo:  "Descarga y ejecución directa remota (curl/wget | sh)",
		Detalle: "Descarga contenido de internet y lo ejecuta directo en un intérprete sin verificar firma ni SHA-256.",
		SoloExt: extScript,
		Re:      regexp.MustCompile(`(?i)\b(curl|wget)\b[^\n|]{4,220}\|\s*(sudo\s+)?(/bin/|/usr/bin/)?(ba|da|z)?sh\b`),
	},
	{
		ID: "stager_powershell", Categoria: "malware", Severidad: "critica",
		Titulo:  "Payload ofuscado o stager de PowerShell",
		Detalle: "Invoca PowerShell codificado o descarga y ejecuta código directamente en memoria.",
		Re:      regexp.MustCompile(`(?i)\b(powershell|pwsh)\b[^\n]{0,120}(-(e|ec|enc|encodedcommand)\s+[A-Za-z0-9+/=]{24,}|(downloadstring|iex\s*\(|invoke-expression))`),
	},
	{
		ID: "infostealer_creds", Categoria: "malware", Severidad: "critica",
		Titulo:  "Posible robo de credenciales o billeteras (infostealer)",
		Detalle: "Accede a rutas sensibles de navegadores, llaves SSH o credenciales y envía datos a un endpoint externo.",
		SoloExt: extScript,
		Re:      regexp.MustCompile(`(?i)(Login Data|cookies\.sqlite|key4\.db|\.ssh/id_(rsa|ed25519)|\.aws/credentials|MetaMask|Exodus|Local State)`),
		Re2:     regexp.MustCompile(`(?i)(api\.telegram\.org/bot|discord(app)?\.com/api/webhooks|\bcurl\b[^\n]{0,60}(-F|-d|--data|--upload-file)|requests\.post\(|urllib\.request\.urlopen\(|webhook)`),
	},
	{
		ID: "cryptominer", Categoria: "malware", Severidad: "alta",
		Titulo:  "Indicador de minero de criptomonedas (cryptominer)",
		Detalle: "Contiene protocolos stratum o banderas típicas de minería de criptomonedas no autorizada.",
		SoloExt: extTextoScript,
		Re:      regexp.MustCompile(`(?i)(stratum\+(tcp|ssl)://|\bxmrig\b[^\n]{0,120}(--donate-level|-o\s+|--coin|--algo)|moneroocean\.stream|hashvault\.pro|supportxmr\.com)`),
	},
	{
		ID: "ld_preload_hijack", Categoria: "persistencia", Severidad: "alta",
		Titulo:  "Posible inyección vía LD_PRELOAD",
		Detalle: "Modifica /etc/ld.so.preload o inyecta librerías compartidas desde directorios temporales.",
		SoloExt: extScript,
		Re:      regexp.MustCompile(`(?i)(/etc/ld\.so\.preload|LD_PRELOAD\s*=\s*["']?(/tmp/|/dev/shm/|/var/tmp/))`),
	},
	{
		ID: "crontab_persistencia", Categoria: "persistencia", Severidad: "alta",
		Titulo:  "Instalación silenciosa de persistencia en crontab",
		Detalle: "Escribe una tarea recurrente en crontab combinada con descarga remota o ejecución desde /tmp.",
		SoloExt: extScript,
		Re:      regexp.MustCompile(`(?i)\bcrontab\s+-`),
		Re2:     regexp.MustCompile(`(?i)(\bcurl\b|\bwget\b|/tmp/|/dev/shm/|base64\s+-d)`),
	},
	{
		ID: "desktop_malicioso", Categoria: "persistencia", Severidad: "alta",
		Titulo:  "Lanzador .desktop con comando sospechoso",
		Detalle: "Un archivo .desktop ejecuta un comando encadenado con shell, descarga remota o desde /tmp.",
		SoloExt: map[string]bool{".desktop": true},
		Re:      regexp.MustCompile(`(?im)^\s*Exec\s*=.*(\b(curl|wget|nc|ncat)\b|base64\s+-d|\b(ba)?sh\s+-c\b|python3?\s+-c|/tmp/|/dev/shm/)`),
	},
	{
		ID: "npm_postinstall_malicioso", Categoria: "malware", Severidad: "alta",
		Titulo:  "Script postinstall/preinstall sospechoso en package.json",
		Detalle: "Ejecuta descargas remotas o exfiltra variables de entorno durante la instalación del paquete.",
		SoloExt: map[string]bool{".json": true},
		Re:      regexp.MustCompile(`(?i)"(pre|post)install"\s*:\s*"[^"]*(\bcurl\b|\bwget\b|base64|powershell|/dev/tcp/|process\.env)`),
	},
	{
		ID: "ofuscacion_base64_eval", Categoria: "archivo", Severidad: "media",
		Titulo:  "Script con carga codificada (base64 + ejecución dinámica)",
		Detalle: "Decodifica un bloque extenso en base64 y lo pasa directo a eval/exec/shell.",
		SoloExt: extScript,
		Re:      regexp.MustCompile(`[A-Za-z0-9+/]{380,}={0,2}`),
		Re2:     regexp.MustCompile(`(?i)(\beval\b|\bexec\s*\(|base64\s+(-d|--decode)|b64decode|atob\s*\(|FromBase64String)`),
	},
}

var (
	reMacroAuto = regexp.MustCompile(`(?i)(AutoOpen|Auto_Open|Document_Open|Workbook_Open|AutoExec|Shell\s*\(|WScript\.Shell|CreateObject\s*\(|powershell|cmd\.exe)`)
	reMacroExec = regexp.MustCompile(`(?i)(Shell\s*\(|WScript\.Shell|powershell|cmd\.exe|URLDownloadToFile|MSXML2\.XMLHTTP)`)
)

// --- Base local extensible de IOCs SHA-256 ---

var (
	iocMu       sync.Mutex
	iocMtime    time.Time
	iocRutaLast string
	iocMapa     map[string]string // sha256 -> etiqueta
)

func cargaIOCsLocales() map[string]string {
	ruta := filepath.Join(dirGuardian(), "ioc_sha256.txt")
	fi, err := os.Stat(ruta)
	iocMu.Lock()
	defer iocMu.Unlock()
	if err != nil {
		if iocMapa == nil || iocRutaLast != ruta {
			iocMapa = map[string]string{eicarSHA256: "EICAR-Test-File"}
			iocRutaLast = ruta
			iocMtime = time.Time{}
		}
		return iocMapa
	}
	if iocRutaLast == ruta && fi.ModTime().Equal(iocMtime) && iocMapa != nil {
		return iocMapa
	}
	m := map[string]string{eicarSHA256: "EICAR-Test-File"}
	if f, err := os.Open(ruta); err == nil {
		sc := bufio.NewScanner(f)
		for sc.Scan() {
			l := strings.TrimSpace(sc.Text())
			if l == "" || strings.HasPrefix(l, "#") {
				continue
			}
			partes := strings.Fields(l)
			h := strings.ToLower(partes[0])
			if len(h) == 64 {
				if _, err := hex.DecodeString(h); err == nil {
					etiq := "IOC-local"
					if len(partes) > 1 {
						etiq = strings.Join(partes[1:], " ")
					}
					m[h] = etiq
				}
			}
		}
		f.Close()
	}
	iocMapa, iocRutaLast, iocMtime = m, ruta, fi.ModTime()
	return iocMapa
}

// --- Motores externos locales opcionales (ClamAV / YARA) ---

var (
	clamPingMu   sync.Mutex
	clamPingHora time.Time
	clamPingOK   bool
)

func clamdResponde() bool {
	clamPingMu.Lock()
	defer clamPingMu.Unlock()
	if time.Since(clamPingHora) < time.Minute {
		return clamPingOK
	}
	ctx, cancel := context.WithTimeout(context.Background(), 1500*time.Millisecond)
	defer cancel()
	err := exec.CommandContext(ctx, "clamdscan", "--ping", "1").Run()
	clamPingHora = time.Now()
	clamPingOK = err == nil
	return clamPingOK
}

func detectaMotoresGuardian() motoresGuardian {
	m := motoresGuardian{IOCs: len(cargaIOCsLocales())}
	if _, err := exec.LookPath("clamdscan"); err == nil && clamdResponde() {
		m.ClamAV = "clamdscan"
	} else if _, err := exec.LookPath("clamscan"); err == nil {
		m.ClamAV = "clamscan"
	}
	if p, err := exec.LookPath("yara"); err == nil {
		m.YARA = p
	}
	m.ReglasYARA = len(archivosReglasYARA())
	return m
}

func archivosReglasYARA() []string {
	var out []string
	for _, dir := range []string{filepath.Join(dirGuardian(), "rules")} {
		for _, pat := range []string{"*.yar", "*.yara"} {
			if ms, err := filepath.Glob(filepath.Join(dir, pat)); err == nil {
				out = append(out, ms...)
			}
		}
	}
	return out
}

func parseaSalidaClamAV(txt, rutaDefecto string) []hallazgoEscaner {
	var out []hallazgoEscaner
	for _, linea := range strings.Split(strings.TrimSpace(txt), "\n") {
		linea = strings.TrimSpace(linea)
		if !strings.HasSuffix(linea, " FOUND") {
			continue
		}
		sep := strings.LastIndex(linea, ": ")
		if sep < 0 {
			continue
		}
		ruta := strings.TrimSpace(linea[:sep])
		if ruta == "" {
			ruta = rutaDefecto
		}
		firma := strings.TrimSpace(strings.TrimSuffix(linea[sep+2:], " FOUND"))
		out = append(out, hallazgoEscaner{
			Ruta: ruta, Categoria: "malware", Severidad: "critica",
			Regla: firma, Motor: "clamav",
			Titulo:  "Malware conocido detectado por ClamAV (" + firma + ")",
			Detalle: "El motor local ClamAV identificó una firma de malware conocido en este archivo.",
			Muestra: corta(linea, 160),
		})
	}
	return out
}

// escaneaLoteMotoresExternos corre ClamAV y/o YARA locales en lote sobre múltiples rutas
// (cargar la base de clamscan una sola vez para todo el lote en vez de por archivo).
func escaneaLoteMotoresExternos(ctx context.Context, rutas []string) []hallazgoEscaner {
	if len(rutas) == 0 || ctx.Err() != nil {
		return nil
	}
	var out []hallazgoEscaner
	m := detectaMotoresGuardian()
	if m.ClamAV != "" {
		plazo := 45 * time.Second
		if m.ClamAV == "clamscan" {
			plazo = 90 * time.Second
		}
		cctx, cancel := context.WithTimeout(ctx, plazo)
		var args []string
		if m.ClamAV == "clamdscan" {
			args = append([]string{"--no-summary", "--infected", "--fdpass", "--"}, rutas...)
		} else {
			args = append([]string{"--no-summary", "--infected", "--"}, rutas...)
		}
		b, err := exec.CommandContext(cctx, m.ClamAV, args...).CombinedOutput()
		cancel()
		if err != nil {
			out = append(out, parseaSalidaClamAV(string(b), rutas[0])...)
		}
	}
	if m.YARA != "" {
		reglas := archivosReglasYARA()
		for _, rf := range reglas {
			for _, ruta := range rutas {
				if ctx.Err() != nil {
					break
				}
				yctx, cancel := context.WithTimeout(ctx, 10*time.Second)
				b, err := exec.CommandContext(yctx, m.YARA, "-w", rf, ruta).CombinedOutput()
				cancel()
				if err == nil && len(bytes.TrimSpace(b)) > 0 {
					for _, l := range strings.Split(strings.TrimSpace(string(b)), "\n") {
						campos := strings.Fields(l)
						if len(campos) == 0 {
							continue
						}
						out = append(out, hallazgoEscaner{
							Ruta: ruta, Categoria: "malware", Severidad: "critica",
							Regla: campos[0], Motor: "yara",
							Titulo:  "Regla YARA local activada (" + campos[0] + ")",
							Detalle: fmt.Sprintf("Coincidencia con la regla YARA local %s (%s).", campos[0], filepath.Base(rf)),
							Muestra: corta(l, 160),
						})
						break
					}
				}
			}
		}
	}
	return out
}

func escaneaConMotoresExternos(ctx context.Context, ruta string) []hallazgoEscaner {
	return escaneaLoteMotoresExternos(ctx, []string{ruta})
}

// --- Motor principal de escaneo personalizado (100% solo lectura) ---

func contieneBiDiOverride(nombre string) bool {
	for _, r := range nombre {
		if (r >= 0x202A && r <= 0x202E) || (r >= 0x2066 && r <= 0x2069) {
			return true
		}
	}
	return false
}

func tieneDobleExtensionEnganosa(nombre string) bool {
	low := strings.ToLower(nombre)
	ext2 := filepath.Ext(low)
	if !extEjecutables[ext2] {
		return false
	}
	base := strings.TrimSuffix(low, ext2)
	ext1 := filepath.Ext(base)
	return extPasivas[ext1]
}

func tipoMagico(hdr []byte) string {
	switch {
	case len(hdr) >= 4 && bytes.HasPrefix(hdr, []byte{0x7f, 'E', 'L', 'F'}):
		return "ELF (ejecutable Linux)"
	case len(hdr) >= 64 && hdr[0] == 'M' && hdr[1] == 'Z' && bytes.Contains(hdr[:min(len(hdr), 512)], []byte("PE\x00\x00")):
		return "PE/MZ (ejecutable Windows)"
	case len(hdr) >= 4 && (bytes.HasPrefix(hdr, []byte{0xfe, 0xed, 0xfa, 0xce}) || bytes.HasPrefix(hdr, []byte{0xfe, 0xed, 0xfa, 0xcf}) || bytes.HasPrefix(hdr, []byte{0xcf, 0xfa, 0xed, 0xfe})):
		return "Mach-O (ejecutable macOS)"
	case len(hdr) >= 4 && bytes.HasPrefix(hdr, []byte("#!/")):
		return "script ejecutable (#!)"
	}
	return ""
}

func entropiaShannon(b []byte) float64 {
	if len(b) == 0 {
		return 0
	}
	var cnt [256]int
	for _, c := range b {
		cnt[c]++
	}
	n := float64(len(b))
	h := 0.0
	for _, c := range cnt {
		if c > 0 {
			p := float64(c) / n
			h -= p * math.Log2(p)
		}
	}
	return h
}

func escaneaOfficeMacros(ruta string) *hallazgoEscaner {
	zr, err := zip.OpenReader(ruta)
	if err != nil {
		return nil
	}
	defer zr.Close()
	for _, f := range zr.File {
		low := strings.ToLower(f.Name)
		if !strings.Contains(low, "vbaproject.bin") && !strings.HasSuffix(low, ".vba") {
			continue
		}
		if f.UncompressedSize64 > 16<<20 {
			return &hallazgoEscaner{
				Ruta: ruta, Categoria: "archivo", Severidad: "alta",
				Regla: "office_macro_grande", Motor: "velanovus-scanner",
				Titulo:  "Documento Office con macro VBA inusualmente grande",
				Detalle: fmt.Sprintf("Contiene %s (%d bytes).", f.Name, f.UncompressedSize64),
			}
		}
		rc, err := f.Open()
		if err != nil {
			continue
		}
		data, _ := io.ReadAll(io.LimitReader(rc, 2<<20))
		rc.Close()
		if reMacroAuto.Match(data) && reMacroExec.Match(data) {
			return &hallazgoEscaner{
				Ruta: ruta, Categoria: "malware", Severidad: "critica",
				Regla: "office_macro_autoexec", Motor: "velanovus-scanner",
				Titulo:  "Macro Office con auto-ejecución y llamada al sistema",
				Detalle: fmt.Sprintf("El archivo %s contiene una macro VBA que combina inicio automático con ejecución de comandos.", filepath.Base(ruta)),
				Muestra: f.Name,
			}
		}
		return &hallazgoEscaner{
			Ruta: ruta, Categoria: "archivo", Severidad: "media",
			Regla: "office_macro", Motor: "velanovus-scanner",
			Titulo:  "Documento Office contiene macros VBA",
			Detalle: fmt.Sprintf("El documento incluye %s. Abre solo si confías en el remitente.", f.Name),
			Muestra: f.Name,
		}
	}
	return nil
}

// escaneaArchivo realiza un análisis estático multi-capa 100% de solo lectura.
func escaneaArchivo(ruta string) []hallazgoEscaner {
	fi, err := os.Lstat(ruta)
	if err != nil || !fi.Mode().IsRegular() || fi.Size() == 0 {
		return nil
	}
	var out []hallazgoEscaner
	nombre := filepath.Base(ruta)
	ext := strings.ToLower(filepath.Ext(nombre))

	// 1. Trucos en el nombre de archivo (BiDi override y doble extensión).
	if contieneBiDiOverride(nombre) {
		out = append(out, hallazgoEscaner{
			Ruta: ruta, Categoria: "archivo", Severidad: "alta",
			Regla: "bidi_override", Motor: "velanovus-scanner",
			Titulo:  "Nombre de archivo con carácter Unicode engañoso (RLO/BiDi)",
			Detalle: "El nombre contiene caracteres bidireccionales usados para ocultar la verdadera extensión del archivo.",
			Muestra: nombre,
		})
	}
	if tieneDobleExtensionEnganosa(nombre) {
		out = append(out, hallazgoEscaner{
			Ruta: ruta, Categoria: "archivo", Severidad: "alta",
			Regla: "doble_extension", Motor: "velanovus-scanner",
			Titulo:  "Archivo con doble extensión engañosa",
			Detalle: fmt.Sprintf("El archivo «%s» parece un documento o imagen pero termina en extensión ejecutable (%s).", nombre, ext),
			Muestra: nombre,
		})
	}

	// 2. Lectura acotada en modo solo lectura.
	f, err := os.Open(ruta)
	if err != nil {
		return out
	}
	defer f.Close()

	buf := make([]byte, maxBytesLecturaEscaner)
	n, _ := io.ReadFull(f, buf)
	if n == 0 {
		return out
	}
	cab := buf[:n]
	muestra := cab
	if fi.Size() > int64(maxBytesLecturaEscaner+maxBytesColaEscaner) {
		if _, err := f.Seek(-maxBytesColaEscaner, io.SeekEnd); err == nil {
			cola := make([]byte, maxBytesColaEscaner)
			if nc, _ := io.ReadFull(f, cola); nc > 0 {
				muestra = append(append([]byte{}, cab...), cola[:nc]...)
			}
		}
	}

	// 3. EICAR / IOC SHA-256 de malware conocido.
	if bytes.Contains(cab, []byte(eicarFirma)) {
		sum, _ := sha256Archivo(ruta, maxBytesHashEscaner)
		out = append(out, hallazgoEscaner{
			Ruta: ruta, Categoria: "malware", Severidad: "critica",
			Regla: "EICAR-Test-File", Motor: "velanovus-ioc", SHA256: sum,
			Titulo:  "Firma estándar de prueba antivirus detectada (EICAR)",
			Detalle: "Coincidencia exacta con la firma EICAR. Sirve para comprobar que el escáner y la cuarentena funcionan correctamente.",
		})
		return out
	}
	var sum string
	if fi.Size() <= maxBytesHashEscaner {
		if s, err := sha256Archivo(ruta, maxBytesHashEscaner); err == nil && s != "" {
			sum = s
			if etiq, ok := cargaIOCsLocales()[s]; ok {
				out = append(out, hallazgoEscaner{
					Ruta: ruta, Categoria: "malware", Severidad: "critica",
					Regla: etiq, Motor: "velanovus-ioc", SHA256: s,
					Titulo:  "Hash SHA-256 de malware conocido (" + etiq + ")",
					Detalle: "El hash SHA-256 del archivo coincide con un indicador local de compromiso conocido.",
				})
				return out
			}
		}
	}

	// 4. Camuflaje de magic bytes (ejecutable disfrazado de PDF/imagen/texto).
	if extPasivas[ext] {
		if mag := tipoMagico(cab); mag != "" {
			out = append(out, hallazgoEscaner{
				Ruta: ruta, Categoria: "malware", Severidad: "critica",
				Regla: "camuflaje_magic_bytes", Motor: "velanovus-scanner", SHA256: sum,
				Titulo:  "Ejecutable disfrazado con extensión " + ext,
				Detalle: fmt.Sprintf("El archivo tiene extensión %s pero su cabecera real corresponde a %s.", ext, mag),
				Muestra: mag,
			})
		}
	}

	// 5. Macros Office en ZIP/OOXML.
	if extOfficeZIP[ext] {
		if h := escaneaOfficeMacros(ruta); h != nil {
			h.SHA256 = sum
			out = append(out, *h)
		}
	}

	// 6. Reglas multi-lenguaje de amplio espectro + entropía en texto/scripts.
	esTexto := !bytes.Contains(cab[:min(len(cab), 4096)], []byte{0}) && utf8.Valid(cab[:min(len(cab), 4096)])
	if esTexto && (extTextoScript[ext] || bytes.HasPrefix(cab, []byte("#!/"))) {
		txt := string(muestra)
		// En scripts sin extensión exigimos shebang o estar en rutas temporales/autostart para evitar ruido en READMEs.
		tieneShebang := bytes.HasPrefix(cab, []byte("#!/"))
		for _, r := range reglasEscaner {
			if r.SoloExt != nil && !r.SoloExt[ext] && !(ext == "" && tieneShebang) {
				continue
			}
			m1 := r.Re.FindString(txt)
			if m1 == "" {
				continue
			}
			if r.Re2 != nil && !r.Re2.MatchString(txt) {
				continue
			}
			out = append(out, hallazgoEscaner{
				Ruta: ruta, Categoria: r.Categoria, Severidad: r.Severidad,
				Regla: r.ID, Motor: "velanovus-scanner", SHA256: sum,
				Titulo: r.Titulo, Detalle: r.Detalle,
				Muestra: corta(strings.Join(strings.Fields(m1), " "), 140),
			})
		}
		// Prompt injection hostil dentro de documentos/textos.
		if (ext == ".md" || ext == ".txt" || ext == ".html" || ext == ".htm" || ext == ".json") &&
			rePromptInjFrase.MatchString(txt) && rePromptInjAccion.MatchString(txt) {
			out = append(out, hallazgoEscaner{
				Ruta: ruta, Categoria: "prompt_injection", Severidad: "alta",
				Regla: "doc_prompt_injection", Motor: "velanovus-scanner", SHA256: sum,
				Titulo:  "Documento con instrucciones ocultas / prompt injection hostil",
				Detalle: "Contiene frases para anular las reglas del asistente combinadas con comandos o rutas sensibles.",
				Muestra: corta(rePromptInjFrase.FindString(txt), 120),
			})
		}
		// Entropía anómala en scripts pequeños/medianos (payload empacado u ofuscado).
		if extScript[ext] && (ext != "" || tieneShebang) && len(cab) >= 512 && len(cab) <= 128<<10 {
			ent := entropiaShannon(cab)
			if ent > 6.35 && len(out) == 0 {
				out = append(out, hallazgoEscaner{
					Ruta: ruta, Categoria: "archivo", Severidad: "media",
					Regla: "script_alta_entropia", Motor: "velanovus-scanner", SHA256: sum,
					Titulo:  fmt.Sprintf("Script con entropía inusualmente alta (%.2f bits/byte)", ent),
					Detalle: "Un script de texto con entropía tan alta suele estar cifrado, comprimido o fuertemente ofuscado.",
				})
			}
		}
	}

	for i := range out {
		if out[i].SHA256 == "" {
			out[i].SHA256 = sum
		}
	}
	return out
}

func hallazgoAAlerta(h hallazgoEscaner, origen string) alertaGuardian {
	acciones := []string{"cuarentena", "confiar", "descartar"}
	if h.Categoria == "persistencia" && strings.Contains(h.Ruta, "autostart") {
		acciones = []string{"deshabilita_autostart", "confiar", "descartar"}
	}
	return alertaGuardian{
		Origen:    origen,
		Categoria: h.Categoria,
		Severidad: h.Severidad,
		Titulo:    h.Titulo,
		Detalle:   h.Detalle,
		Evidencia: evidenciaGuardian{
			Ruta:    h.Ruta,
			SHA256:  h.SHA256,
			Regla:   h.Regla,
			Motor:   h.Motor,
			Muestra: h.Muestra,
		},
		Acciones: acciones,
	}
}
