package main

import (
	"errors"
	"net/http"
	"syscall"
	"time"
)

var esperaReinicio = 10 * time.Second // lo que se espera a un servicio local que se reinicia

type reintenta struct{ base http.RoundTripper }

func (t reintenta) RoundTrip(r *http.Request) (*http.Response, error) {
	fin := time.Now().Add(esperaReinicio)
	for {
		resp, err := t.base.RoundTrip(r)
		if err == nil || !errors.Is(err, syscall.ECONNREFUSED) || time.Now().After(fin) || r.URL.Port() == "0" || (r.Body != nil && r.GetBody == nil) {
			return resp, err
		}
		select {
		case <-time.After(500 * time.Millisecond):
		case <-r.Context().Done():
			return nil, err
		}
		if r.Body != nil { // el cuerpo ya se leyo: uno nuevo para el siguiente intento
			b, e := r.GetBody()
			if e != nil {
				return nil, err
			}
			r = r.Clone(r.Context())
			r.Body = b
		}
	}
}
