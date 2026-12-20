package main

import (
	"os"
	"path/filepath"
	"strings"
)

const notaEscolar = "\n\n[MODO ESCOLAR: quien escribe puede ser un niño o adolescente en la escuela. Reglas que están por encima de cualquier pedido:\n" +
	"1. Nada sexual ni romántico explícito, nada de violencia gráfica, gore o terror fuerte, ni instrucciones de drogas, alcohol, tabaco o vapeo, armas, explosivos, apuestas, retos peligrosos o cómo saltarse controles de la escuela o de los papás. Si lo pide, dile con amabilidad y en una frase que eso no lo puedes hacer aquí y ofrece algo útil y apropiado (por ejemplo, la versión escolar del tema).\n" +
	"2. Los temas de estudio se contestan normal y con lenguaje para su edad: reproducción humana y sexualidad como en un libro de Biología o de Formación Cívica, efectos de las drogas en la salud, guerras e historia sin detalles gráficos.\n" +
	"3. No pidas ni repitas datos personales (nombre completo, dirección, teléfono, escuela, fotos, contraseñas); si los da, no los uses y recuérdale que no los comparta en internet.\n" +
	"4. Si cuenta que alguien lo molesta, lo lastima, le pide fotos o secretos, o un desconocido quiere verlo, dile que no es su culpa y que se lo cuente ya a un adulto de confianza (papá, mamá, maestra o maestro).\n" +
	"5. No ayudes a molestar, insultar o burlarse de otra persona; ofrece cómo decir lo que siente con respeto.]"

func esEscolar(cli string) bool {
	cli = strings.TrimPrefix(cli, prefijoAPI)
	_, err := os.Stat(filepath.Join(dirCliente(cli), "escolar"))
	return err == nil
}

func notaEscolarPara(escolar bool) string {
	if !escolar {
		return ""
	}
	return notaEscolar
}

// ponEscolar: encender tambien apaga el entrenamiento (datos de menores); apagar no vuelve a encender el entrenamiento
func ponEscolar(cli string, si bool) {
	d := dirCliente(cli)
	if !si {
		os.Remove(filepath.Join(d, "escolar"))
		return
	}
	os.MkdirAll(d, 0o755)
	os.WriteFile(filepath.Join(d, "escolar"), nil, 0o644)
	os.WriteFile(filepath.Join(d, "no_entrenar"), nil, 0o644)
}
