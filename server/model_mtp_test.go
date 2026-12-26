package main

import (
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
)

// The draft options go only with a model file that has the draft head.
func TestModelMTP(t *testing.T) {
	if runtime.GOOS == "windows" {
		t.Skip("shell script")
	}
	d := t.TempDir()
	srv := filepath.Join(d, "llama-server")
	os.WriteFile(srv, []byte("#!/bin/sh\necho \"$@\"\n"), 0o755)
	for name, want := range map[string]bool{"Ternary-Bonsai-2.5-27B-Q2_0-mtp.gguf": true, "Ternary-Bonsai-2.5-27B-Q2_0.gguf": false} {
		m, log := filepath.Join(d, name), filepath.Join(d, name+".log")
		os.WriteFile(m, []byte("x"), 0o600)
		p, err := startModelServer(Config{ModelPath: m, LlamaServer: srv, ModelURL: "http://127.0.0.1:1", Parallel: 1}, "k", log)
		if err != nil {
			t.Fatal(err)
		}
		<-p.done
		if b, _ := os.ReadFile(log); strings.Contains(string(b), "--spec-type draft-mtp --spec-draft-n-max 2") != want {
			t.Errorf("%s: %s", name, b)
		}
	}
}
