package main

import (
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/sha256"
	"crypto/subtle"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"fmt"
	"math/big"
	"net"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"
)

// Desde el celular en casa (lan_listen, apagado por defecto). Un segundo puerto, con HTTPS de certificado propio, que solo
// atiende a aparatos emparejados: el celular canjea un código de un solo uso de la computadora y recibe su propia llave
// (revocable), nunca la sesión de la computadora. Lo que llega por aquí se trata como si llegara de internet (publico):
// sin agente en carpetas, sin diagnóstico y con los expertos del sitio público.

type claveLAN struct{}

func desdeLAN(r *http.Request) bool { return r.Context().Value(claveLAN{}) != nil }

type aparato struct {
	ID      string `json:"id"`
	Huella  string `json:"huella"` // sha256 de su llave; la llave solo la tiene el aparato
	Cliente string `json:"cliente"`
	Nombre  string `json:"nombre"`
	Creado  string `json:"creado"`
}

var (
	lanURLs, lanHuella []string // para la página de la computadora: a dónde entrar y la huella del certificado
	muAparatos         sync.Mutex
)

func rutaAparatos() string { return filepath.Join(dirBase(), "lan", "aparatos.json") }

func cargaAparatos() []aparato {
	var as []aparato
	if b, err := os.ReadFile(rutaAparatos()); err == nil {
		json.Unmarshal(b, &as)
	}
	return as
}

func guardaAparatos(as []aparato) error {
	if err := os.MkdirAll(filepath.Dir(rutaAparatos()), 0o700); err != nil {
		return err
	}
	b, _ := json.MarshalIndent(as, "", " ")
	return writeFileAtomic(rutaAparatos(), b)
}

func huellaDe(llave string) string {
	s := sha256.Sum256([]byte(llave))
	return hex.EncodeToString(s[:])
}

// lanGate: antes de conSesion en el puerto de la red local
func lanGate(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		r = r.WithContext(context.WithValue(r.Context(), claveLAN{}, true))
		r.Header.Del("X-Cliente") // la identidad aquí solo sale del aparato emparejado
		if r.URL.Path == "/emparejar" || r.URL.Path == "/v1/lan/empareja" || r.URL.Path == "/favicon.svg" {
			if r.URL.Path == "/v1/lan/empareja" {
				emparejaHTTP(w, r)
			} else {
				h.ServeHTTP(w, r)
			}
			return
		}
		var cli string
		if c, err := r.Cookie("aparato"); err == nil {
			h := []byte(huellaDe(c.Value))
			muAparatos.Lock()
			for _, a := range cargaAparatos() {
				if subtle.ConstantTimeCompare([]byte(a.Huella), h) == 1 {
					cli = a.Cliente
				}
			}
			muAparatos.Unlock()
		}
		if cli == "" {
			if r.Method == "GET" && !strings.HasPrefix(r.URL.Path, "/v1/") {
				http.Redirect(w, r, "/emparejar", http.StatusSeeOther)
				return
			}
			guardianRegistraHTTP(r, 401, "lan_no_emparejado")
			jsonResp(w, 401, map[string]string{"error": "este aparato no está emparejado: abre /emparejar"})
			return
		}
		r.Header.Set("X-Cliente", firma(cli))
		h.ServeHTTP(w, r)
	})
}

// POST /v1/lan/empareja {codigo}: el código de "Usar desde el celular" de la computadora
func emparejaHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct{ Codigo string }
	if r.Method != "POST" || json.NewDecoder(http.MaxBytesReader(w, r.Body, 256)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "codigo invalido"})
		return
	}
	k := normalizaCodigo(q.Codigo)
	codigosMu.Lock()
	c, ok := codigos[k]
	delete(codigos, k) // un solo uso
	codigosMu.Unlock()
	cli := verifica(c.token)
	if !ok || time.Now().After(c.vence) || cli == "" {
		guardianRegistraHTTP(r, 404, "lan_codigo_invalido")
		jsonResp(w, 404, map[string]string{"error": "Código inválido o vencido: pide otro en la computadora"})
		return
	}
	b := make([]byte, 32)
	rand.Read(b)
	llave := hex.EncodeToString(b)
	nombre := r.UserAgent()
	for _, s := range []string{"iPhone", "iPad", "Android", "Linux", "Windows", "Mac"} {
		if strings.Contains(nombre, s) {
			nombre = s
			break
		}
	}
	muAparatos.Lock()
	err := guardaAparatos(append(cargaAparatos(), aparato{ID: nuevoID(), Huella: huellaDe(llave), Cliente: cli, Nombre: corta(nombre, 40), Creado: time.Now().Format("2006-01-02")}))
	muAparatos.Unlock()
	if err != nil {
		jsonResp(w, 500, map[string]string{"error": err.Error()})
		return
	}
	http.SetCookie(w, &http.Cookie{Name: "aparato", Value: llave, Path: "/", HttpOnly: true, Secure: true, SameSite: http.SameSiteStrictMode, Expires: time.Now().Add(400 * 24 * time.Hour)})
	jsonResp(w, 200, map[string]bool{"ok": true})
}

// GET /v1/lan: si está prendido, a dónde entrar, la huella y los aparatos de esta sesión. DELETE /v1/lan/{id}: quita uno.
// Solo desde la computadora: soloLocal, y lo de la red local cuenta como público.
func lanHTTP(w http.ResponseWriter, r *http.Request) {
	cli := cliente(r)
	muAparatos.Lock()
	defer muAparatos.Unlock()
	as := cargaAparatos()
	if r.Method == "DELETE" {
		var quedan []aparato
		for _, a := range as {
			if !(a.ID == r.PathValue("id") && a.Cliente == cli) {
				quedan = append(quedan, a)
			}
		}
		if len(quedan) == len(as) {
			jsonResp(w, 404, map[string]string{"error": "no existe"})
			return
		}
		if err := guardaAparatos(quedan); err != nil {
			jsonResp(w, 500, map[string]string{"error": err.Error()})
			return
		}
		as = quedan
	}
	type vista struct{ ID, Nombre, Creado string }
	mios := []vista{}
	for _, a := range as {
		if a.Cliente == cli {
			mios = append(mios, vista{a.ID, a.Nombre, a.Creado})
		}
	}
	jsonResp(w, 200, map[string]any{"activo": len(lanURLs) > 0, "urls": lanURLs, "huella": strings.Join(lanHuella, ""), "aparatos": mios})
}

// ipsLocales: las de la red de la casa (sin loopback ni las de enlace local)
func ipsLocales() []net.IP {
	var r []net.IP
	as, _ := net.InterfaceAddrs()
	for _, a := range as {
		if n, ok := a.(*net.IPNet); ok && n.IP.IsPrivate() && n.IP.To4() != nil { // ponytail: solo IPv4; las IPv6 temporales cambian solas y rehacían el certificado
			r = append(r, n.IP)
		}
	}
	return r
}

// certLAN: el certificado propio (dirBase()/lan); se rehace si la computadora tiene una IP que no cubre.
// ponytail: autofirmado, el celular avisa la primera vez; la huella en la página de la computadora sirve para comparar
func certLAN() (tls.Certificate, error) {
	dir := filepath.Join(dirBase(), "lan")
	cf, kf := filepath.Join(dir, "cert.pem"), filepath.Join(dir, "key.pem")
	ips := ipsLocales()
	if c, err := tls.LoadX509KeyPair(cf, kf); err == nil {
		if x, err := x509.ParseCertificate(c.Certificate[0]); err == nil && time.Now().Before(x.NotAfter) && cubre(x, ips) {
			return c, nil
		}
	}
	k, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		return tls.Certificate{}, err
	}
	host, _ := os.Hostname()
	sn, _ := rand.Int(rand.Reader, big.NewInt(1<<62))
	t := x509.Certificate{SerialNumber: sn, Subject: pkix.Name{CommonName: "Velanovus en " + host}, NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().AddDate(2, 0, 0),
		KeyUsage: x509.KeyUsageDigitalSignature, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth}, IPAddresses: ips, DNSNames: []string{host, host + ".local"}}
	der, err := x509.CreateCertificate(rand.Reader, &t, &t, &k.PublicKey, k)
	if err != nil {
		return tls.Certificate{}, err
	}
	kb, _ := x509.MarshalECPrivateKey(k)
	os.MkdirAll(dir, 0o700)
	if err := os.WriteFile(kf, pem.EncodeToMemory(&pem.Block{Type: "EC PRIVATE KEY", Bytes: kb}), 0o600); err != nil {
		return tls.Certificate{}, err
	}
	if err := os.WriteFile(cf, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: der}), 0o644); err != nil {
		return tls.Certificate{}, err
	}
	return tls.LoadX509KeyPair(cf, kf)
}

func cubre(x *x509.Certificate, ips []net.IP) bool {
	for _, ip := range ips {
		if x.VerifyHostname(ip.String()) != nil {
			return false
		}
	}
	return true
}

// sirveLAN: el puerto de la red local, en otra goroutine; devuelve el servidor para cerrarlo al salir
func sirveLAN(dir string, errc chan<- error) (*http.Server, error) {
	c, err := certLAN()
	if err != nil {
		return nil, fmt.Errorf("lan_listen: certificate: %w", err)
	}
	ln, err := net.Listen("tcp", dir)
	if err != nil {
		return nil, fmt.Errorf("lan_listen: %w", err)
	}
	s := sha256.Sum256(c.Certificate[0])
	lanHuella = []string{strings.ToUpper(hex.EncodeToString(s[:4]))} // corta, para comparar a ojo con la del celular
	_, puerto, _ := net.SplitHostPort(dir)
	host, _, _ := net.SplitHostPort(dir)
	lanURLs = nil
	for _, ip := range ipsLocales() {
		if host == "0.0.0.0" || host == "" || host == ip.String() {
			lanURLs = append(lanURLs, "https://"+net.JoinHostPort(ip.String(), puerto))
		}
	}
	srv := nuevoServidorHTTP(dir, rutasPara(true))
	srv.TLSConfig = &tls.Config{Certificates: []tls.Certificate{c}, MinVersion: tls.VersionTLS12}
	go func() { errc <- srv.ServeTLS(ln, "", "") }()
	return srv, nil
}

const paginaEmparejar = `<!DOCTYPE html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Velanovus · emparejar</title><style>:root{color-scheme:light dark}body{font:18px system-ui,sans-serif;max-width:28em;margin:3em auto;padding:0 1em}
input,button{font:inherit;padding:.5em}input{width:9em;text-transform:uppercase;letter-spacing:.1em}</style>
<h1>Velanovus</h1><p>En la computadora, abre <b>Tus datos → Usar desde el celular</b> y escribe aquí el código.<br><small>On the computer, open <b>Your data → Use from your phone</b> and type the code here.</small></p>
<form><input id="c" autocomplete="off" autocapitalize="characters" maxlength="12" required> <button>Entrar</button></form><p id="e" role="alert"></p>
<script>document.querySelector("#c").value=decodeURIComponent(location.hash.slice(1));document.querySelector("form").onsubmit=async e=>{e.preventDefault();const r=await fetch("/v1/lan/empareja",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({codigo:document.querySelector("#c").value})}).catch(()=>null);
if(r&&r.ok)location.replace("/");else document.querySelector("#e").textContent=r?(await r.json()).error:"Sin conexión"}</script></html>`

func emparejarHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Content-Type", "text/html; charset=utf-8")
	w.Header().Set("Content-Security-Policy", "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; form-action 'none'; frame-ancestors 'none'")
	fmt.Fprint(w, paginaEmparejar)
}
