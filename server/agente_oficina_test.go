package main

import (
	"archive/zip"
	"bytes"
	"context"
	"fmt"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func zipPrueba(partes ...string) []byte {
	var b bytes.Buffer
	z := zip.NewWriter(&b)
	for i := 0; i < len(partes); i += 2 {
		w, _ := z.Create(partes[i])
		w.Write([]byte(partes[i+1]))
	}
	z.Close()
	return b.Bytes()
}

func contratoPrueba(cuerpo, pie string) []byte {
	return zipPrueba("word/footer1.xml", `<w:ftr xmlns:w="w"><w:p><w:r><w:t>`+pie+`</w:t></w:r></w:p></w:ftr>`,
		"word/document.xml", `<w:document xmlns:w="w"><w:p><w:r><w:t>Arrienda </w:t></w:r><w:r><w:t>`+cuerpo+`</w:t></w:r></w:p></w:document>`,
		"word/styles.xml", `<x><t>no va</t></x>`)
}

func TestTextoOficina(t *testing.T) {
	if s := textoOficina("A.DOCX", contratoPrueba("Ana &amp; Eva", "pie")); s != "[document]\nArrienda Ana & Eva\n[footer1]\npie" {
		t.Errorf("word: %q", s)
	}
	w := zipPrueba("word/document.xml", `<w:document xmlns:w="w"><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Uno</w:t></w:r></w:p><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr></w:p><w:p><w:r><w:t xml:space="preserve">Página </w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> PAGE </w:instrText></w:r></w:p><w:p><w:fldSimple w:instr="NUMPAGES"/><w:pic/></w:p></w:document>`)
	if s := textoOficina("a.docx", w); s != "[document]\n(Heading1) Uno\nPágina {PAGE}\n{NUMPAGES}{imagen}" {
		t.Errorf("word, lo que no es texto: %q", s)
	}
	x := zipPrueba("xl/workbook.xml", `<workbook><sheets><sheet name="Ventas"/></sheets></workbook>`,
		"xl/sharedStrings.xml", `<sst><si><t></t></si><si><r><t>Ca</t></r><r><t>fé</t></r></si></sst>`,
		"xl/worksheets/sheet1.xml", `<worksheet><sheetData><row><c r="A1" t="s"><v>1</v></c><c r="B1"><v>90</v></c><c r="C1"><f>B1*2</f><v>180</v></c><c r="D1" t="inlineStr"><is><t>05/11</t></is></c><c r="E1"/><c r="F1" t="s"><v>99</v></c></row></sheetData></worksheet>`)
	if s := textoOficina("a.xlsx", x); s != "[hoja Ventas]\nA1: \"Café\"\nB1: 90\nC1: =B1*2 → 180\nD1: \"05/11\"\nF1: 99" {
		t.Errorf("excel: %q", s)
	}
	for f, mal := range map[string]bool{"PROMEDIO(B1:D1)": true, "IF(SI(A1),1)": true, "SUM(A1)+AVERAGE(B1)+IF(C1,1)": false, "SUMIFS(A:A,B:B,1)": false} {
		s := textoOficina("a.xlsx", zipPrueba("xl/worksheets/sheet1.xml", `<w><c r="A1"><f>`+f+`</f></c></w>`))
		if strings.Contains(s, "ERROR") != mal {
			t.Errorf("función en español %s: %q", f, s)
		}
	}
	p := zipPrueba("ppt/slides/slide10.xml", `<s><p><t>diez</t></p></s>`, "ppt/slides/slide2.xml", `<s><p><t>dos</t></p></s>`)
	if s := textoOficina("a.pptx", p); s != "[slide2]\ndos\n[slide10]\ndiez" {
		t.Errorf("powerpoint: %q", s)
	}
	if textoOficina("a.docx", []byte("no es un zip")) != "" || textoOficina("a.txt", p) != "" || textoOficina("a.docx", zipPrueba("word/document.xml", "<a><b")) != "" {
		t.Error("lo que no se puede leer va vacío")
	}
}

// El Revisor ve lo que quedó dentro, también lo que nadie tocó: un nombre viejo en el pie de página.
func TestRevisorVeOficina(t *testing.T) {
	e, _ := espacioPrueba(t)
	dir := e.Raiz
	f := filepath.Join(dir, "contrato año.docx")
	os.WriteFile(f, contratoPrueba("Juan", "Firma Juan"), 0o644)
	os.WriteFile(filepath.Join(dir, "roto.xlsx"), []byte("bien\x00"), 0o644)
	p, err := e.Punto("antes")
	if err != nil {
		t.Skip(err)
	}
	os.WriteFile(f, contratoPrueba("María", "Firma Juan"), 0o644)
	os.WriteFile(filepath.Join(dir, "roto.xlsx"), []byte("mal\x00"), 0o644)
	d := e.cambiosDesde(p)
	for _, x := range []string{"Arrienda María", "Firma Juan", "LO QUE DECÍA ANTES:\nArrienda Juan", "roto.xlsx NO SE PUDO ABRIR"} {
		if !strings.Contains(d, x) {
			t.Errorf("falta %q en:\n%s", x, d)
		}
	}
	if s, err := e.leer("contrato año.docx"); err != nil || !strings.Contains(s, "Arrienda María") {
		t.Errorf("leer: %q %v", s, err)
	}
}

// El Revisor razona, con tope; el agente conserva el suyo.
func TestRevisorPiensaConTope(t *testing.T) {
	vistos, fin := modeloFalso(t, dice(`{"completo": true}`), dice("hola"))
	defer fin()
	if ok, _, err := revisaTrabajo(context.Background(), "x", "y", "", "z", nil); !ok || err != nil {
		t.Fatal(ok, err)
	}
	pideAgente(context.Background(), []*mensaje{{Role: "user", Content: "x"}}, nil)
	tokRev := fmt.Sprintf(`"thinking_budget_tokens":%d`, pensarRevisor)
	if v := *vistos; !strings.Contains(v[0], tokRev) || !strings.Contains(v[0], `"enable_thinking":true`) || strings.Contains(v[1], tokRev) {
		t.Errorf("topes: %s\n%s", v[0], v[1])
	}
}

// El Revisor recibe los archivos que se leyeron y no cambiaron, una vez y sin los que ya van en el diff.
func TestRevisorVeLasFuentes(t *testing.T) {
	e, _ := espacioPrueba(t)
	os.WriteFile(filepath.Join(e.Raiz, "junta.txt"), []byte("Mario: el 18"), 0o644)
	p, err := e.Punto("antes")
	if err != nil {
		t.Skip(err)
	}
	os.WriteFile(filepath.Join(e.Raiz, "acta.md"), []byte("Mario, 15"), 0o644)
	var v revisor
	for _, a := range []string{"junta.txt", "junta.txt", "acta.md", "../secreto.txt"} {
		v.vio(llamada2("leer", `{"ruta":"`+a+`"}`), "x")
	}
	e.cambiosDesde(p)
	var c revisor // leído con un comando: también cuenta
	c.vio(llamada2("ejecutar", `{"comando":"cat ./junta.txt junta.txt; python3 -c 'open(\"no-hay.csv\")'"}`), "código de salida 0\nx")
	if f := e.fuentes(p, c.leidos); strings.Count(f, "Mario: el 18") != 1 {
		t.Errorf("leído con cat: %q", f)
	}
	if f := e.fuentes(p, v.leidos); strings.Count(f, "Mario: el 18") != 1 || strings.Contains(f, "acta.md") || strings.Contains(f, "secreto") {
		t.Errorf("fuentes: %q", f)
	}
}

func TestTopePensar(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	datosPrueba(t)
	vistos, fin := modeloFalso(t, llama("leer", map[string]any{"ruta": "a.txt"}), escribe("uno.txt", "1"), llama("leer", map[string]any{"ruta": "no.txt"}),
		llama("leer", map[string]any{"ruta": "uno.txt"}), dice("Listo."), dice(`{"completo": true}`))
	defer fin()
	eventos(t, agenteHTTP, turnoPrueba(carpeta, "aaaaaaaaaaaa"), nil)
	want := []int{pensarCorto, pensarPaso, pensarCorto, pensarPaso, pensarCorto, pensarRevisor} // primero, nada hecho, hecho, falló, ya no, revisor
	for i, w := range want {
		if got := tope((*vistos)[i]); got != w {
			t.Errorf("llamada %d: tope=%d, se espera %d", i, got, w)
		}
	}
}

// Lo que el Revisor exige tiene que salir del pedido.
func TestRevisorCitaElPedido(t *testing.T) {
	pedido := "Limpia clientes.csv y guarda limpio.csv: fechas como AAAA-MM-DD. Dime cuál no se pudo."
	for r, sigue := range map[string]bool{
		`{"completo":false,"pedido":"Dime cuál no se pudo","falta":"no lo dice"}`:                   true,
		`{"completo":false,"pedido":"fechas AAAA-MM-DD","falta":"hay una mal"}`:                     true,
		`{"completo":false,"falta":"formato viejo, sin cita"}`:                                      true,
		`{"completo":false,"pedido":"validar todos los formatos posibles","falta":"no los valida"}`: false,
		`{"completo":false,"pedido":"","falta":"algo"}`:                                             false,
	} {
		_, fin := modeloFalso(t, dice(r), dice(`{"prueba":"x","cierta":true}`))
		ok, falta, err := revisaTrabajo(context.Background(), pedido, "x", "", "y", nil)
		fin()
		if err != nil || ok == sigue || (falta != "") != sigue {
			t.Errorf("%s: ok=%v falta=%q", r, ok, falta)
		}
	}
	// lo que la segunda lectura no confirma no molesta al agente
	_, fin := modeloFalso(t, dice(`{"completo":false,"pedido":"fechas AAAA-MM-DD","falta":"hay una mal"}`), dice(`{"prueba":"","cierta":false}`))
	defer fin()
	if ok, falta, err := revisaTrabajo(context.Background(), pedido, "x", "", "y", nil); !ok || falta != "" || err != nil {
		t.Errorf("sin confirmar: ok=%v falta=%q %v", ok, falta, err)
	}
}

// Si lo que imprimió un comando no cabe en el modelo, se recorta y se sigue: el trabajo no se muere.
func TestSiNoCabeSigue(t *testing.T) {
	carpeta := preparaAgente(t, ModoEditar)
	datosPrueba(t)
	os.WriteFile(filepath.Join(carpeta, "a.txt"), []byte("INICIO"+strings.Repeat("7", 9000)+"FINAL"), 0o644)
	no := `{"error":{"code":400,"message":"request (22882 tokens) exceeds the available context size (16384 tokens), try increasing it"}}`
	vistos, fin := modeloFalso(t, llama("leer", map[string]any{"ruta": "a.txt"}), no, no, dice("Listo."))
	defer fin()
	evs := eventos(t, agenteHTTP, turnoPrueba(carpeta, "aaaaaaaaaaaa"), nil)
	v := *vistos
	if hay(evs, "error", "", nil) || !hay(evs, "texto", "texto", "Listo.") || len(v) != 4 {
		t.Fatalf("se murió: %v", evs)
	}
	if len(v[2]) > len(v[1])-5000 || len(v[3]) > len(v[2])-1500 || !strings.Contains(v[3], "INICIO") || !strings.Contains(v[3], "FINAL") {
		t.Error("cada vez más corto, con el principio y el final")
	}
}

// El programa con el que se hizo el trabajo no es el trabajo, salvo que se haya pedido o sea lo único que hay.
func TestAuxiliares(t *testing.T) {
	e, _ := espacioPrueba(t)
	p, err := e.Punto("antes")
	if err != nil {
		t.Skip(err)
	}
	os.WriteFile(filepath.Join(e.Raiz, "hacer [x] ñ.py"), []byte("AYUDA"), 0o644)
	e.cambiosDesde(p)
	if a := e.auxiliares(p, "haz el resumen"); a != nil {
		t.Errorf("era lo único: %v", a)
	}
	os.WriteFile(filepath.Join(e.Raiz, "resumen.csv"), []byte("RESULTADO"), 0o644)
	e.cambiosDesde(p)
	if a := e.auxiliares(p, "haz un programa que haga el resumen"); a != nil {
		t.Errorf("lo pidió: %v", a)
	}
	a := e.auxiliares(p, "haz el resumen")
	if d := e.cambiosDesde(p, a...); len(a) != 1 || strings.Contains(d, "AYUDA") || !strings.Contains(d, "RESULTADO") {
		t.Errorf("auxiliares %v:\n%s", a, d)
	}
}

// Pelear con su propia prueba también tiene un límite; tocar el trabajo lo reinicia.
func TestRepasaSusPruebas(t *testing.T) {
	v, avisos := revisor{pedido: "arregla a.py"}, 0
	for i := 0; i < 40; i++ {
		r := "_tmp_ataque.py"
		if i == 6 {
			r = "a.py"
		}
		v.vio(llamada2("editar", `{"ruta":"`+r+`"}`), "edité")
		v.vio(llamada2("ejecutar", `{"comando":"python3 _tmp_ataque.py"}`), "código de salida 1\nstruct.error")
		if n := v.repasa(); strings.Contains(n, "solo con tus pruebas") {
			if avisos++; i != 6+pasosEnPruebas-1 {
				t.Errorf("avisó en el paso %d", i)
			}
		}
	}
	if avisos != 1 {
		t.Errorf("avisó %d veces", avisos)
	}
}

// Con el trabajo comprobado, repasar sin cambiar nada tiene un límite; borrar sus propias pruebas no lo reinicia.
func TestRepasa(t *testing.T) {
	var v revisor
	paso := func(h, a, r string) string { v.vio(llamada2(h, a), r); return v.repasa() }
	paso("escribir", `{"ruta":"a.js"}`, "escribí")
	paso("escribir", `{"ruta":"pruebas.js"}`, "escribí")
	if n := paso("ejecutar", `{"comando":"node pruebas.js"}`, "código de salida 0\nok") + paso("borrar", `{"ruta":"pruebas.js"}`, "borré") + paso("borrar", `{"ruta":"__pycache__"}`, "borré"); n != "" || !v.comprobado {
		t.Errorf("muy pronto: %q, comprobado %v", n, v.comprobado)
	}
	if n := paso("listar", `{}`, "a.js"); !strings.Contains(n, "termina") {
		t.Error("no avisó")
	}
	if paso("borrar", `{"ruta":"del-usuario.js"}`, "borré"); v.comprobado || v.repasos != 0 {
		t.Error("borrar otro archivo sí es un cambio")
	}
	for i := 0; i < 6; i++ {
		if paso("ejecutar", `{"comando":"x"}`, "código de salida 0\n") != "" {
			t.Error("se avisa una sola vez")
		}
	}
}
