# Velanovus

[English](README.md) · **Español**

Velanovus es una aplicación de chat privada que funciona por completo en tu propio equipo.
Conversas desde el navegador con un modelo de lenguaje local: nada se envía a internet, no
hay cuentas ni telemetría. La interfaz está en español e inglés.

Es un programa pequeño en Go que sirve la interfaz web en `127.0.0.1` y se comunica con
`llama-server` de [llama.cpp](https://github.com/ggml-org/llama.cpp), que ejecuta el modelo
GGUF que tú elijas.

## Qué hace

Funciona con la instalación de abajo:

- Chat con respuestas en tiempo real, notas, búsqueda, exportar y borrar. En español e inglés.
- Adjunta PDF, Word, Excel, PowerPoint, texto y código; crea archivos Word, PDF, Excel y PowerPoint.
- Expertos exactos: calculadora, unidades, fechas, códigos QR, formatos, comprimir y descomprimir.
- Juegos, simulaciones y páginas web que corren dentro del chat. Para esto conviene un modelo de 27B.
- Un agente en carpetas que trabaja hasta terminar la tarea y la comprueba: archivos, comandos y expertos
  ([docs/agent.md](docs/agent.md), en inglés), con [Skill Caster](docs/skill-caster.md) para elegir entre tus habilidades.
- Tareas programadas: «cada mañana a las 7 …».
- Una API local compatible con OpenAI ([docs/api.md](docs/api.md), en inglés).

Opcional; cada función aparece cuando instalas lo que necesita ([docs/models.md](docs/models.md), en inglés):

- Voz: dictado, transcripción, lectura en voz alta, subtítulos y doblaje.
- Fotos: leer texto, describir, buscar, recortar y ampliar. Dibujar y editar imágenes.
- Videos de monitos. Canciones y videos musicales, con música de [ACE Music](https://acemusic.ai).
- Modelos 3D desde una foto, con [Idol](https://huggingface.co/speridlabs/idol) (GPU NVIDIA).
- Traducción, búsqueda en tus documentos, lugares y Wikipedia, sin internet.
- Memoria entre chats, apagada hasta que la enciendas.
- Clima, tipo de cambio, noticias y búsqueda web. Vienen apagados porque usan internet.
- Modo Guardián ([docs/guardian.md](docs/guardian.md), en inglés): apagado de fábrica; autoprotección local, vigilancia del equipo sin root, escáner personalizado de amplio espectro (+ ClamAV/YARA locales opcionales), cuarentena reversible y modo ALL IN de solo lectura.
- Avanzado: quitar las negativas de un modelo (abliteración) e instalar PentAGI para pruebas de seguridad autorizadas.

Límites: Linux y Windows 10/11 de 64 bits (x86_64), con o sin GPU. En Windows faltan algunas cosas: [docs/windows.md](docs/windows.md) (en inglés). Solo escucha en `127.0.0.1`, salvo que actives el uso
desde el celular en casa (`velanovus setup --lan`). No está hecho para abrirse a internet. [docs/compatibility.md](docs/compatibility.md) (en inglés) dice qué se ha probado.

## Requisitos

- Linux x86_64, un usuario normal (no root), `bash` y `curl`; o Windows 10 (1809) u 11 de 64 bits.
- Memoria y disco: 5 GiB de RAM y 4 GiB libres para solo el chat; unos 18 GiB de disco para el conjunto
  recomendado con el modelo más grande.
- Para compilar desde el código: Git. Si no tienes Go, el asistente de instalación lo descarga y después lo borra.
- Python 3.12–3.14 con `venv` (en Ubuntu 24.04 o posterior: `sudo apt install python3-venv`). La instalación con un comando trae uno propio si no lo hay.
- `ffmpeg` para audio y video. La GPU es opcional.

## Instalar con doble clic

- **Windows 10/11:** descarga [Velanovus-Setup.cmd](https://github.com/ignaciosua/velanovus/releases/latest/download/Velanovus-Setup.cmd) y ábrelo.
- **Ubuntu, Debian, Linux Mint:** descarga [velanovus-setup.deb](https://github.com/ignaciosua/velanovus/releases/latest/download/velanovus-setup.deb), instálalo y abre **Velanovus** en el menú de aplicaciones.

Se abre una ventana que te pregunta qué quieres instalar. Si Windows avisa que no conoce al editor: *Más información*
y *Ejecutar de todas formas*. Qué hace cada archivo: [docs/installers.md](docs/installers.md) (en inglés).

## Instalación rápida: un comando

| Sistema | Abre | Corre |
|---|---|---|
| Linux x86_64 | una terminal | `curl -fsSL https://velanovus.com/install \| bash` |
| Linux sin `curl` | una terminal | `wget -qO- https://velanovus.com/install \| bash` (te dice el comando para agregar `curl`) |
| Windows 10/11 | PowerShell | `irm https://raw.githubusercontent.com/ignaciosua/velanovus/main/scripts/get.ps1 \| iex` |
| macOS | | todavía no funciona |

Descarga la versión más nueva, la comprueba contra su `SHA256SUMS`, la instala para tu usuario en
`~/.local/share/velanovus/app` con un comando `velanovus` en `~/.local/bin`, y abre el asistente
de instalación (sección 2) con menús de flechas; al final abre tu navegador. Sin `sudo`. Si no hay un Python
que sirva, baja uno solo para Velanovus, y agrega `~/.local/bin` al `PATH` en `~/.bashrc`
(`--no-modify-path` para no hacerlo). Las opciones del asistente de instalación van después de
`bash -s --`, por ejemplo `... | bash -s -- --yes --preset recomendado --accept futo`; con
`--no-onboard` solo instala el programa. `velanovus.com/install` solo redirige a [scripts/get.sh](scripts/get.sh) de este repositorio. Si
prefieres leerlo antes: descárgalo, léelo y luego corre `bash get.sh`.

Después: `velanovus status`, `velanovus stop`, `velanovus start`, `velanovus open`,
`velanovus setup` (agregar o quitar cosas), `velanovus update` (la versión más nueva, conserva tu
configuración y modelos) y `velanovus help`. Sigue la forma manual.

## 1. Consigue Velanovus

**Opción A, binario publicado (recomendada).** En la
[página de versiones](https://github.com/ignaciosua/velanovus/releases) descarga
`velanovus-<versión>-linux-amd64.tar.gz` y `SHA256SUMS`, y luego:

```bash
sha256sum -c --ignore-missing SHA256SUMS
tar -xzf velanovus-<versión>-linux-amd64.tar.gz
cd velanovus-<versión>-linux-amd64
```

**Opción B, desde el código fuente.**

```bash
git clone https://github.com/ignaciosua/velanovus.git
cd velanovus
```

## 2. Instálalo

Desde la carpeta de Velanovus:

```bash
./scripts/install
```

Revisa tu computadora, recomienda un modelo de chat, pregunta qué quieres (voz, fotos, imágenes,
música, 3D…) con el peso de cada cosa, muestra las licencias que debes aceptar, descarga todo de su
fuente oficial comprobándolo, y arranca Velanovus. Si se interrumpe, repite el mismo comando y
sigue donde iba. Córrelo después para agregar cosas, o con `--remove` para quitarlas.

- **Privado por defecto**: todo corre en tu computadora y nada sale de ella. La primera pregunta es cómo lo
  quieres usar: *Privado* o *Velanovus Web*. Velanovus Web solo aparece primero si esta computadora no
  alcanza para el modelo más chico (menos de 3 GiB de memoria o de disco) o si la instalación local no
  arranca; también puedes elegirlo. Con él tus mensajes se procesan en velanovus.com (los archivos, el
  agente en carpetas, las notas y el historial se quedan aquí) y una franja lo dice en cada página y en
  `velanovus status`. Sin preguntas: `--web`; volver a privado: `velanovus setup --private`.
  [docs/privacy.md](docs/privacy.md)
- Nunca usa `sudo`, salvo para PentAGI si lo eliges, y solo después de mostrarte los comandos y preguntar.
  Si falta un programa, te da el comando para instalarlo.
- Si otro programa ocupa el puerto normal, elige uno libre y te dice la dirección.
- Sin preguntas, para servidores y agentes de IA: `./scripts/install --yes --preset recomendado --accept futo`.
- Para usar tu propio modelo: `./scripts/install --model /ruta/modelo.gguf`. Para hacer cada paso a
  mano: [docs/models.md](docs/models.md) (en inglés).
- `start` deja Velanovus funcionando en segundo plano y muestra su dirección; cerrar la
  terminal no lo detiene.
- `smoke` envía un mensaje de prueba en español y otro en inglés, comprueba las respuestas y
  borra esas conversaciones de prueba. Debe terminar con `smoke ok`.

Todos los scripts tienen `--help`. El asistente de instalación y la interfaz web están en ambos idiomas; los mensajes de los demás, en inglés.

## 3. Úsalo

Abre **http://127.0.0.1:8090** (la dirección que mostró `start`). Luego:

- La interfaz aparece en el idioma de tu navegador (o en el fijado con `--lang es|en`);
  cámbialo con el selector `ES / EN`.
- Escribe un mensaje y pulsa Enter. *Detener* corta la respuesta al instante.
- Las conversaciones aparecen a la izquierda y se conservan entre reinicios; se borran tras
  30 días sin uso. Con `--no-history` no se guarda nada.
- En *Tus datos* puedes descargar todo o borrarlo.

**Agente en carpetas y app de escritorio.** *Agente en carpetas* (en el menú, o en una terminal solo
`cd ~/mi-proyecto && velanovus`, o `velanovus ~/mi-proyecto`) trabaja dentro de una carpeta: lee, crea y edita archivos y ejecuta
comandos, preguntando antes, y cada cambio se puede deshacer. `velanovus app` (también en el menú
de aplicaciones) abre Velanovus como app de escritorio. Consulta [docs/agent.md](docs/agent.md).

**Skill Caster.** Dale al agente tus propias guías (`SKILL.md`). Con más de 30, Skill Caster elige las
que sirven para cada pedido, entre miles o millones, y aprende en tu computadora cuáles te sirven.
Ver [docs/skill-caster.md](docs/skill-caster.md).

¿Sin navegador, o quieres automatizarlo? Las mismas acciones están disponibles como API HTTP
local con `curl`: consulta [docs/api.md](docs/api.md).

## 4. Cambia la configuración o mueve tus datos

```bash
./scripts/stop
./scripts/setup --reconfigure --lang en      # cualquier opción de setup, p. ej. --listen, --model, --no-history, --internet
./scripts/doctor --configured && ./scripts/start && ./scripts/smoke
```

La configuración está en `~/.config/velanovus/local.json` y las conversaciones en
`~/.local/share/velanovus/data/`. Al cambiar de modelo, revisa su SHA-256, licencia, contexto
y memoria necesaria. Para mover tus datos, detén Velanovus y copia la carpeta de datos
completa, **incluido `install.key`**, con `cp -a`. Detalles en
[docs/configuration.md](docs/configuration.md).

## 5. Actualiza o vuelve a la versión anterior

Cuando hay una versión nueva, la app y el navegador muestran un aviso con *Actualizar*, *Novedades* y
*Más tarde*, y `velanovus status` también lo dice; nada se descarga hasta que tú lo eliges (el aviso
se apaga con `update_check`, consulta [docs/privacy.md](docs/privacy.md)).

Si instalaste con el comando único: *Actualizar* en el aviso, o `velanovus update` (respalda antes como abajo; la versión
anterior se queda en `~/.local/share/velanovus/app`). Si no:

```bash
./scripts/stop
~/.local/share/velanovus/bin/velanovus -version                  # anota la versión actual (Opción B: el commit de git)
cp -a ~/.local/share/velanovus/data ~/velanovus-data-backup       # respalda tus datos
cp -a ~/.config/velanovus/local.json ~/velanovus-local.json.bak  # y tu configuración
# obtén la nueva versión (Opción A: verifica SHA256SUMS y descomprime; Opción B: git pull) y luego:
./scripts/setup --binary ./bin/velanovus      # Opción A; Opción B: ./scripts/setup --build
./scripts/doctor --configured && ./scripts/start && ./scripts/smoke
```

`setup` sin `--reconfigure` conserva tu configuración. En la Opción B la versión es el commit
de git, o `dev` si la carpeta no tiene metadatos de git.

Si algún paso falla, detén Velanovus, reinstala el binario anterior con
`./scripts/setup --binary` (o `--build` en el commit anterior) y restaura la carpeta de datos
y `local.json` desde los respaldos.

## 6. Desinstala

```bash
./scripts/uninstall
```

Detiene Velanovus y elimina el programa y sus registros. **Conserva** tus conversaciones y tu
configuración, y muestra los comandos exactos para borrarlas, y también el modelo. Borra además,
si ya no los necesitas, `~/llama.cpp` (llama-server y su archivo) y los respaldos que hayas
hecho en el paso 5.

## Si algo falla

Ejecuta `./scripts/doctor --configured` y `./scripts/status`, y consulta
[docs/troubleshooting.md](docs/troubleshooting.md). Los registros están en
`~/.local/state/velanovus/` y nunca contienen tus mensajes.

## Más información (en inglés)

- [docs/configuration.md](docs/configuration.md): todas las opciones.
- [docs/models.md](docs/models.md): receta del modelo, mediciones e instalación sin red.
- [docs/privacy.md](docs/privacy.md): qué se guarda, dónde y cómo se borra.
- [docs/api.md](docs/api.md): API HTTP local.
- [docs/agent.md](docs/agent.md): agente en carpetas y app de escritorio.
- [docs/glosario.md](docs/glosario.md): cómo se llama cada parte de Velanovus.
- [docs/skill-caster.md](docs/skill-caster.md): Skill Caster, cómo elige el agente entre muchas habilidades y aprende.
- [AGENTS.md](AGENTS.md): instalación desatendida y verificación completa, para agentes de IA.
- [SECURITY.md](SECURITY.md) · [CONTRIBUTING.md](CONTRIBUTING.md)

## Licencia

Apache License 2.0. Consulta [LICENSE](LICENSE) y [NOTICE](NOTICE).
