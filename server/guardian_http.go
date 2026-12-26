// Rutas HTTP locales de Velanovus Guardián (siempre protegidas por rutaDelAgente:
// soloLocal + mismaPagina; jamás expuestas por LAN ni proxy público).
package main

import (
	"encoding/json"
	"net/http"
)

func guardianEstadoHTTP(w http.ResponseWriter, r *http.Request) {
	guardianMu.Lock()
	st := cargaEstadoGuardianLocked()
	guardianMu.Unlock()
	jsonResp(w, 200, map[string]any{
		"modo":             st.Modo,
		"ultimo_escaneo":   st.UltimoEscaneo,
		"alertas":          st.Alertas,
		"abiertas":         cuentaAlertasAbiertas(st.Alertas),
		"cuarentena":       st.Cuarentena,
		"allowlist":        st.Allowlist,
		"motores":          detectaMotoresGuardian(),
		"hunt_activo":      guardianHuntEnCurso(),
		"ultimo_hunt":      st.UltimoHunt,
		"baseline_creado":  st.Baseline.Creado,
		"web":              webAPI != "",
		"solo_computadora": true,
	})
}

func guardianModoHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Modo string `json:"modo"`
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "petición inválida"})
		return
	}
	if err := guardianConfiguraModo(q.Modo, true); err != nil {
		jsonResp(w, 400, map[string]string{"error": err.Error()})
		return
	}
	guardianEstadoHTTP(w, r)
}

func guardianEscaneoHTTP(w http.ResponseWriter, r *http.Request) {
	if !guardianActivo() {
		jsonResp(w, 409, map[string]string{"error": "el Guardián está apagado: actívalo primero en modo Velanovus o Sistema"})
		return
	}
	nuevas := guardianEscaneoRapido(r.Context())
	guardianMu.Lock()
	st := cargaEstadoGuardianLocked()
	guardianMu.Unlock()
	jsonResp(w, 200, map[string]any{
		"ok":       true,
		"nuevas":   len(nuevas),
		"alertas":  st.Alertas,
		"abiertas": cuentaAlertasAbiertas(st.Alertas),
	})
}

func guardianHuntHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Confirmado bool   `json:"confirmado"`
		AnalizarIA bool   `json:"analizar_ia"`
		Idioma     string `json:"idioma"`
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&q) != nil {
		jsonResp(w, 400, map[string]string{"error": "petición inválida"})
		return
	}
	if !q.Confirmado {
		jsonResp(w, 400, map[string]string{"error": "el modo ALL IN requiere permiso explícito del usuario (confirmado: true)"})
		return
	}
	if guardianHuntEnCurso() {
		jsonResp(w, 409, map[string]string{"error": "ya hay una caza profunda ALL IN en curso"})
		return
	}
	s := nuevoSSE(w)
	_, err := guardianEjecutaHunt(r.Context(), q.AnalizarIA, q.Idioma, func(ev string, dato any) {
		s.evento(ev, dato)
	})
	if err != nil {
		s.evento("error", map[string]string{"error": err.Error()})
	}
}

func guardianHuntDetenerHTTP(w http.ResponseWriter, r *http.Request) {
	jsonResp(w, 200, map[string]bool{"detenido": guardianDetieneHunt()})
}

func guardianAccionHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		AlertaID string `json:"alerta_id"`
		Accion   string `json:"accion"`
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&q) != nil || q.AlertaID == "" || q.Accion == "" {
		jsonResp(w, 400, map[string]string{"error": "falta alerta_id o accion"})
		return
	}
	msg, err := guardianEjecutaAccion(cliente(r), q.AlertaID, q.Accion)
	if err != nil {
		jsonResp(w, 400, map[string]string{"error": err.Error()})
		return
	}
	guardianMu.Lock()
	st := cargaEstadoGuardianLocked()
	guardianMu.Unlock()
	jsonResp(w, 200, map[string]any{
		"ok":         true,
		"mensaje":    msg,
		"alertas":    st.Alertas,
		"abiertas":   cuentaAlertasAbiertas(st.Alertas),
		"cuarentena": st.Cuarentena,
		"allowlist":  st.Allowlist,
	})
}

func guardianRestauraHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		ID string `json:"id"`
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&q) != nil || q.ID == "" {
		jsonResp(w, 400, map[string]string{"error": "falta el id de cuarentena"})
		return
	}
	item, err := guardianRestauraCuarentena(q.ID)
	if err != nil {
		jsonResp(w, 400, map[string]string{"error": err.Error()})
		return
	}
	jsonResp(w, 200, map[string]any{"ok": true, "restaurado": item.RutaOriginal})
}

func guardianAllowlistHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		Firma string `json:"firma"`
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&q) != nil || q.Firma == "" {
		jsonResp(w, 400, map[string]string{"error": "falta la firma"})
		return
	}
	guardianMu.Lock()
	st := cargaEstadoGuardianLocked()
	quedan := make([]string, 0, len(st.Allowlist))
	for _, f := range st.Allowlist {
		if f != q.Firma {
			quedan = append(quedan, f)
		}
	}
	st.Allowlist = quedan
	err := guardaEstadoGuardianLocked(st)
	guardianMu.Unlock()
	if err != nil {
		jsonResp(w, 500, map[string]string{"error": err.Error()})
		return
	}
	jsonResp(w, 200, map[string]any{"ok": true, "allowlist": quedan})
}

func guardianAnalizaHTTP(w http.ResponseWriter, r *http.Request) {
	var q struct {
		AlertaID string `json:"alerta_id"`
		Idioma   string `json:"idioma"`
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&q) != nil || q.AlertaID == "" {
		jsonResp(w, 400, map[string]string{"error": "falta alerta_id"})
		return
	}
	analisis, err := guardianAnalizaIA(q.AlertaID, q.Idioma)
	if err != nil {
		jsonResp(w, 503, map[string]string{"error": err.Error()})
		return
	}
	jsonResp(w, 200, map[string]any{"ok": true, "analisis_ia": analisis})
}
