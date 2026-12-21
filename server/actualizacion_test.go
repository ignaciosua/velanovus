package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestActualizacion(t *testing.T) {
	for _, c := range []struct {
		a, b string
		si   bool
	}{{"v0.3.0", "v0.3.1", true}, {"v0.3.0", "v0.10.0", true}, {"v0.3.0", "v1.0.0", true}, {"v0.3.0", "v0.3.0", false},
		{"v0.3.1", "v0.3.0", false}, {"dev", "v9.9.9", false}, {"v0.3.0", "", false}, {"v0.3.0", "v0.4", false}} {
		if masNueva(c.a, c.b) != c.si {
			t.Errorf("masNueva(%q, %q) != %v", c.a, c.b, c.si)
		}
	}

	pedidas := 0
	gh := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		pedidas++
		http.Redirect(w, r, "/ignaciosua/velanovus/releases/tag/v0.4.0", http.StatusFound)
	}))
	defer gh.Close()
	t.Setenv("XDG_DATA_HOME", t.TempDir()) // sin get.sh: hay aviso pero no botón
	viejos := []any{releases, version, avisaVersiones, nuevaVer, nuevaAl}
	defer func() {
		releases, version, avisaVersiones, nuevaVer, nuevaAl = viejos[0].(string), viejos[1].(string), viejos[2].(bool), viejos[3].(string), viejos[4].(time.Time)
	}()
	releases, version, avisaVersiones, nuevaVer, nuevaAl = gh.URL+"/releases", "v0.3.0", true, "", time.Time{}

	pide := func() string {
		w := httptest.NewRecorder()
		actualizacionHTTP(w, httptest.NewRequest("GET", "/v1/actualizacion", nil))
		return w.Body.String()
	}
	if b := pide(); !strings.Contains(b, `"hay":true`) || !strings.Contains(b, `"nueva":"v0.4.0"`) || !strings.Contains(b, `"puede":false`) {
		t.Fatalf("aviso: %s", b)
	}
	pide()
	if pedidas != 1 {
		t.Fatalf("preguntó %d veces a GitHub; debía recordar la respuesta", pedidas)
	}
	avisaVersiones = false
	if b := pide(); !strings.Contains(b, `"hay":false`) {
		t.Fatalf("update_check=false debía apagarlo: %s", b)
	}
	w := httptest.NewRecorder()
	actualizacionHTTP(w, httptest.NewRequest("POST", "/v1/actualizacion", nil))
	if w.Code != 400 {
		t.Fatalf("sin get.sh, actualizar debía negarse: %d", w.Code)
	}
}
