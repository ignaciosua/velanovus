package main

import (
	"strings"
	"testing"
	"time"
)

func TestNotaHora(t *testing.T) {
	t0 := time.Date(2026, 11, 20, 15, 4, 0, 0, time.UTC)
	if n := notaHora("America/Mexico_City", "es", t0); !strings.Contains(n, "viernes 20 de noviembre de 2026, 09:04") {
		t.Error(n)
	}
	if n := notaHora("Europe/Madrid", "es", t0); !strings.Contains(n, "16:04, Europe/Madrid, UTC+01:00") {
		t.Error(n)
	}
	if n := notaHora("", "en", t0); !strings.Contains(n, "Friday, November 20, 2026, 9:04 AM, America/Mexico_City, UTC-06:00") {
		t.Error(n)
	}
	if n := notaHora("../../etc/passwd", "es", t0); !strings.Contains(n, "America/Mexico_City, UTC-06:00") { // zona invalida: la de Mexico
		t.Error(n)
	}
}
