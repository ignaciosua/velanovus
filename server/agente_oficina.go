package main

// Word, Excel y PowerPoint son zips con XML: aquí se saca su texto para que el agente los lea y el Revisor vea qué
// quedó (el diff solo dice que cambió un binario). Incluye encabezados, pies de página, tablas y notas.

import (
	"archive/zip"
	"bytes"
	"encoding/xml"
	"fmt"
	"io"
	"path"
	"regexp"
	"sort"
	"strconv"
	"strings"
)

const (
	maxParteOficina  = 8 << 20 // de un XML ya descomprimido
	maxPartesOficina = 300
	maxOficina       = 40 << 20 // del archivo
)

var rePartesOficina = map[string]*regexp.Regexp{
	".docx": regexp.MustCompile(`^word/(document|header\d*|footer\d*|footnotes|endnotes|comments)\.xml$`),
	".pptx": regexp.MustCompile(`^ppt/(slides/slide|notesSlides/notesSlide)\d+\.xml$`),
	".xlsx": regexp.MustCompile(`^xl/worksheets/sheet\d+\.xml$`),
}

// los nombres en español de las funciones más usadas: Excel los muestra así, pero en el archivo dan #¿NOMBRE?
var reFuncionLocal = regexp.MustCompile(`(?i)\b(PROMEDIO|SI|SUMA|SUMAR\.SI(\.CONJUNTO)?|CONTAR(\.SI(\.CONJUNTO)?)?|CONTARA|SI\.ERROR|BUSCARV|BUSCARX|REDONDEAR|HOY|FECHA|CONCATENAR|INDICE|COINCIDIR|MÁX|MÍN|Y|O)\(`)

var reNumeros = regexp.MustCompile(`\d+`)

func esOficina(nombre string) bool { return rePartesOficina[strings.ToLower(path.Ext(nombre))] != nil }

// textoOficina: una línea por párrafo o por celda, con el nombre de cada parte. "" si no se puede leer.
func textoOficina(nombre string, b []byte) string {
	ext := strings.ToLower(path.Ext(nombre))
	z, err := zip.NewReader(bytes.NewReader(b), int64(len(b)))
	if err != nil || rePartesOficina[ext] == nil {
		return ""
	}
	var partes []*zip.File
	var compartidos []string
	hojas, graficas := []string{}, 0
	for _, f := range z.File {
		switch {
		case rePartesOficina[ext].MatchString(f.Name) && len(partes) < maxPartesOficina:
			partes = append(partes, f)
		case ext == ".xlsx" && f.Name == "xl/sharedStrings.xml":
			compartidos = bloquesXML(f, "si", "t")
		case ext == ".xlsx" && strings.HasPrefix(f.Name, "xl/charts/chart"):
			graficas++
		case ext == ".xlsx" && f.Name == "xl/workbook.xml":
			hojas = nombresHojas(f)
		}
	}
	numero := func(s string) int { n, _ := strconv.Atoi(reNumeros.FindString(path.Base(s))); return n }
	sort.SliceStable(partes, func(i, j int) bool { // el documento primero; las hojas y diapositivas, en su orden
		a, c := path.Dir(partes[i].Name)+reNumeros.ReplaceAllString(path.Base(partes[i].Name), ""), path.Dir(partes[j].Name)+reNumeros.ReplaceAllString(path.Base(partes[j].Name), "")
		if a != c {
			if ext == ".pptx" {
				return a > c
			}
			return a < c
		}
		return numero(partes[i].Name) < numero(partes[j].Name)
	})
	var r strings.Builder
	for i, f := range partes {
		titulo := strings.TrimSuffix(path.Base(f.Name), ".xml")
		var ls []string
		if ext == ".xlsx" {
			if i < len(hojas) { // ponytail: por orden, no por la relación interna; puede cambiar el nombre si reordenaron hojas
				titulo = "hoja " + hojas[i]
			}
			ls = celdasXML(f, compartidos)
		} else {
			ls = bloquesXML(f, "p", "t")
		}
		if len(ls) > 0 {
			fmt.Fprintf(&r, "[%s]\n%s\n", titulo, strings.Join(ls, "\n"))
		}
	}
	if graficas > 0 {
		fmt.Fprintf(&r, "[gráficas: %d]", graficas)
	}
	return strings.TrimSpace(r.String())
}

func lectorXML(f *zip.File) (*xml.Decoder, io.Closer) {
	r, err := f.Open()
	if err != nil {
		return nil, nil
	}
	return xml.NewDecoder(io.LimitReader(r, maxParteOficina)), r
}

// bloquesXML junta el texto de los <texto> que hay dentro de cada <bloque>: Word y PowerPoint parten una frase en pedazos.
// Lo que se ve y no es texto va marcado: (estilo) del párrafo, {campo} como el número de página, {imagen} y {gráfica}.
// Sin eso, el Revisor mandó rehacer un número de página que sí estaba.
func bloquesXML(f *zip.File, bloque, texto string) (r []string) {
	d, c := lectorXML(f)
	if d == nil {
		return nil
	}
	defer c.Close()
	var b strings.Builder
	dentro, campo, estilo := false, false, ""
	for {
		t, err := d.Token()
		if err != nil {
			return r
		}
		switch x := t.(type) {
		case xml.StartElement:
			dentro = x.Name.Local == texto
			switch campo = x.Name.Local == "instrText"; x.Name.Local {
			case "tab", "br":
				b.WriteString(" ")
			case "pic":
				b.WriteString("{imagen}")
			case "chart":
				b.WriteString("{gráfica}")
			case "fldSimple":
				fmt.Fprintf(&b, "{%s}", strings.TrimSpace(atributo(x, "instr")))
			case "pStyle":
				estilo = atributo(x, "val")
			case "numPr":
				if estilo == "" {
					estilo = "lista"
				}
			}
		case xml.CharData:
			if s := strings.TrimSpace(string(x)); campo && s != "" {
				b.WriteString("{" + s + "}")
			}
			if dentro {
				b.Write(x)
			}
		case xml.EndElement:
			dentro, campo = false, false
			if x.Name.Local == bloque {
				if s := strings.TrimSpace(b.String()); s != "" || bloque == "si" { // los textos de Excel van por posición
					if estilo != "" {
						s = "(" + estilo + ") " + s
					}
					r = append(r, s)
				}
				b.Reset()
				estilo = ""
			}
		}
	}
}

func atributo(x xml.StartElement, nombre string) string {
	for _, a := range x.Attr {
		if a.Name.Local == nombre {
			return a.Value
		}
	}
	return ""
}

func nombresHojas(f *zip.File) (r []string) {
	d, c := lectorXML(f)
	if d == nil {
		return nil
	}
	defer c.Close()
	for {
		t, err := d.Token()
		if err != nil {
			return r
		}
		if x, ok := t.(xml.StartElement); ok && x.Name.Local == "sheet" {
			r = append(r, atributo(x, "name"))
		}
	}
}

func celdasXML(f *zip.File, compartidos []string) (r []string) {
	d, c := lectorXML(f)
	if d == nil {
		return nil
	}
	defer c.Close()
	for {
		t, err := d.Token()
		if err != nil {
			return r
		}
		x, ok := t.(xml.StartElement)
		if !ok || x.Name.Local != "c" {
			continue
		}
		var k struct {
			R  string `xml:"r,attr"`
			T  string `xml:"t,attr"`
			F  string `xml:"f"`
			V  string `xml:"v"`
			Is struct {
				T string `xml:"t"`
			} `xml:"is"`
		}
		if d.DecodeElement(&k, &x) != nil {
			return r
		}
		v := k.V
		if n, err := strconv.Atoi(k.V); k.T == "s" && err == nil && n >= 0 && n < len(compartidos) {
			v = strconv.Quote(compartidos[n])
		} else if k.T == "inlineStr" {
			v = strconv.Quote(k.Is.T)
		} else if k.T == "str" {
			v = strconv.Quote(k.V)
		}
		if m := reFuncionLocal.FindString(k.F); m != "" {
			k.F += "  ← ERROR: " + strings.TrimRight(m, "(") + " no funciona dentro del archivo; los nombres de función van en inglés"
		}
		switch {
		case k.F != "" && v != "":
			v = "=" + k.F + " → " + v
		case k.F != "":
			v = "=" + k.F
		}
		if v != "" {
			r = append(r, k.R+": "+v)
		}
	}
}
