# Glosario de Velanovus

Cómo se llama cada parte, para que todos hablemos de lo mismo. **La primera columna es el nombre
oficial**: úsalo en la interfaz, los documentos, los cambios y las conversaciones. La segunda es el
nombre en inglés (*English name*). «Dónde» dice qué archivos tocar.

¿Buscas algo rápido? [Nombres que se confunden](#nombres-que-se-confunden) ·
[Cómo pedir un cambio](#cómo-pedir-un-cambio)

## El mapa

```text
 Tú ── interfaz web · app de escritorio · terminal · celular en casa
                     │
             servidor de Velanovus (Go)
              │                    │
              │                    └── trabajador (Python)
              │                          ├── orquestador ── expertos
              │                          └── Skill Caster
              └── servidor del modelo (llama-server) ── modelo de chat
```

El trabajador también usa el modelo de chat, para hacer planes, redactar y resumir.

## Las formas de usarlo

| Nombre | English name | Qué es | Dónde |
|---|---|---|---|
| **Chat** | Chat | Conversar, adjuntar archivos y pedir cosas a los expertos | `server/chat.go`, `server/ui/index.html` |
| **Agente en carpetas** | Folder agent | Trabaja dentro de una carpeta tuya: lee, crea y edita archivos y corre comandos, con permiso. Botón: *Agente en carpetas* / *Agent in folders* | `server/agente*.go`, `server/ui/agente.html`, [agent.md](agent.md) |
| **Interfaz web** | Web interface | Las páginas que abre el navegador | `server/ui/` |
| **App de escritorio** | Desktop app | La misma interfaz en su propia ventana (Electron): `velanovus app` | `scripts/app` |
| **Instalador de doble clic** | Double-click installer | `Velanovus-Setup.cmd` (Windows) y `velanovus-setup.deb` (Ubuntu, Debian, Mint): abren una ventana y corren lo mismo que el comando de instalación | `instalador/`, [installers.md](installers.md) |
| **Terminal** | Terminal | El agente en carpetas en texto: `velanovus` dentro de una carpeta | `scripts/agente`, `expertos/agente_cli.py` |
| **Celular en casa** | Phone at home | Usar el chat desde un aparato emparejado en tu red, por HTTPS. Apagado de fábrica: `velanovus setup --lan` | `server/lan.go` |
| **API compatible** | Compatible API | Para tus programas, con el formato de OpenAI y una llave: `/api/v1` | `server/api_publica.go`, [api.md](api.md) |
| **API de la app** | App's own API | La que usa la interfaz: `/v1`. Puede cambiar entre versiones | `rutas()` en `server/main.go` |

## Dónde corre el chat

| Nombre | English name | Qué es | Dónde |
|---|---|---|---|
| **Modo privado** | Private | El modelo corre en tu computadora. Es el normal | `server/config.go` |
| **Velanovus Web** | Velanovus Web | Lo mismo, pero el chat se procesa en velanovus.com, y lo dice una franja fija. Solo si se elige. Sin archivos ni agente en carpetas | `server/web.go`, [privacy.md](privacy.md) |
| **Sin historial** | Memory-only mode | Nada queda en el disco: `--no-history` | `history` en [configuration.md](configuration.md) |

## Lo que corre por dentro

| Nombre | English name | Qué es | Dónde |
|---|---|---|---|
| **Servidor de Velanovus** | Velanovus server | El programa en Go: sirve la interfaz, guarda las conversaciones y arranca lo demás. Puerto normal: 8090 | `server/` |
| **Servidor del modelo** | Model server | `llama-server`, de llama.cpp: hace funcionar el modelo de chat. Puerto normal: 8098 | [models.md](models.md) |
| **Modelo de chat** | Chat model | El que conversa y razona. El recomendado es Ternary Bonsai 2, en 2B, 4B, 9B o 27B | `model_path`, `expertos/modelos.json` |
| **Modelos opcionales** | Optional models | Los demás: voz, fotos, búsqueda, imágenes… Uno por tarea | `velanovus models`, `expertos/modelos.json` |
| **Trabajador** | Worker | El proceso de Python donde corren los expertos y el Skill Caster | `expertos/trabajador.py` |
| **Orquestador** | Orchestrator | Convierte un pedido en un plan de expertos y lo ejecuta | `expertos/orquesta.py` |
| **Plan** | Plan | Los pasos que escribe el modelo de chat: qué expertos y con qué datos | `planea` y `enruta`, ahí mismo |
| **Experto** | Expert | Una pieza que hace una sola cosa. Hay 52: 12 son **programas** (sin modelo propio, como la calculadora) y 40 usan un modelo, un motor, otro programa o internet | `expertos/expertos.json`, `programas/`, `externos/` |
| **Motor** | Engine | El programa que hace funcionar un tipo de modelo: `llama-server` (texto), `sd-cli` (imágenes), `audiocpp` (música) | `expertos/modelos.json` |
| **Catálogo** | Catalog | Datos ya preparados, no un modelo: sprites, sonidos, modelos 3D, lugares, Wikipedia | `expertos/catalogos/` |

## Skill Caster y las habilidades

Guía completa: [skill-caster.md](skill-caster.md).

| Nombre | English name | Qué es | Dónde |
|---|---|---|---|
| **Habilidad** | Skill | Una guía tuya para el agente: una carpeta con `SKILL.md` | `~/.config/velanovus/skills/`, `.agents/skills/` |
| **Habilidad incluida** | Built-in skill | Una guía corta que viene en Velanovus. Una tuya con el mismo nombre gana, y se pueden apagar | `server/habilidades/`, `server/agente_incluidas.go` |
| **Guía por momento** | Guide at the right moment | Apagada de fábrica. La habilidad incluida que el Skill Caster da a media tarea: cuando algo falla, cuando vuelve a fallar igual o cuando el cambio toca varios archivos | `momentos`, ahí mismo |
| **Skill Caster** | Skill Caster | Elige, entre muchas habilidades, las que sirven para cada pedido, y aprende | `expertos/habilidades.py`, `server/agente_habilidades.go` |
| **Hoja de ruta** | Roadmap | Apagada de fábrica. Los pasos que el Skill Caster prevé antes de empezar un pedido (si una sola habilidad basta, la entrega y no hay pasos): qué hacer, con qué habilidad, qué va antes y cómo se sabe que quedó. Se rehace si algo de lo que se descubre la cambia | `server/agente_hoja.go` |
| **Plano** | Blueprint | En prueba, apagado de fábrica (`"plano": "si"` en `agente.json`, solo en modo auto). Antes de trabajar dice qué se entrega, qué reglas cumple, con qué casos se comprueba y qué falta en la computadora | `server/agente_plano.go` |
| **Caso** | Case | Una comprobación del Plano: qué entra y qué debe salir. Velanovus los corre después de cada cambio, en una copia aislada | `caso` y `corre`, ahí mismo |
| **Búsqueda por palabras** | Search by words | Compara las palabras del pedido con las de la habilidad | `palabras()` |
| **Búsqueda por significado** | Search by meaning | Compara lo que quieren decir, también entre idiomas. Necesita `e5` o `qwen3_emb` | `densa()`, `carga_modelo()` |
| **Índice de habilidades** | Skill index | Lo que guarda para buscar rápido. Se puede borrar: se rehace | `~/.local/share/velanovus/habilidades/` |
| **Afinado** | Tuning | El ajuste que aprende con tus habilidades, y que se queda solo si mejora. No cambia ningún modelo | `afina()` |

## El agente en carpetas por dentro

| Nombre | English name | Qué es | Dónde |
|---|---|---|---|
| **Modos** | Modes | Cuánto decide solo: `planear`, `preguntar`, `editar` y `auto`, que en pantalla se llama *autónomo*. Se elige al agregar la carpeta | `server/agente.go` |
| **Encargo** | Assignment | Un pedido que el agente trabaja hasta terminar, aunque cierres la página | `server/agente_encargo.go` |
| **Revisor** | Checker | Compara el pedido con lo que cambió de verdad antes de decir «listo» | `server/agente_revisor.go` |
| **Revisión de sintaxis** | Syntax check | Al escribir o editar un programa, lo lee sin ejecutarlo y avisa en ese paso si quedó roto | `server/agente_sintaxis.go` |
| **Ver página** | Page check | Abre en un navegador de verdad, sin internet, la página que hizo el agente: errores, consola, texto y una prueba con clics. En el código, la herramienta `pagina` | `server/agente_pagina.go` |
| **Lo pendiente** | Pending questions | En modo autónomo, lo que necesita tu permiso: se junta y se pregunta al final | `server/agente_encargo.go` |
| **Lecciones** | Lessons | Lo que el agente aprendió en una carpeta, con la prueba que lo demuestra. Se ven y borran en *Lo aprendido* | `server/agente_lecciones.go` |
| **Descargas permitidas** | Allowed downloads | Los repositorios de paquetes a los que un comando puede salir sin preguntar, si lo permitiste en esa carpeta | `server/agente_red.go` |
| **Herramienta** | Tool | Cada acción del agente: `leer`, `buscar`, `explorar`, `editar`, `ejecutar`, `experto`, `plan`, `habilidad`… | `server/agente.go`, `agente_http.go`, `agente_explora.go` |
| **Punto de restauración** | Restore point | La copia que guarda antes de cada cambio, para *Deshacer*, *Deshacer todo* y *Rehacer*. Lo que no cabe: `agente_copias.go` | `~/.local/state/velanovus/agente/puntos/` |
| **`AGENTS.md`** | `AGENTS.md` | Las reglas del proyecto, que el agente lee al empezar | en la carpeta del proyecto |
| **Resumen automático** | Compaction | Acorta lo anterior cuando la conversación ya no cabe en el modelo | `server/agente_contexto.go`; en el chat, `memoria_chat.go` |

## Funciones del chat

| Nombre | English name | Qué es | Dónde |
|---|---|---|---|
| **Memoria** | Memory | Datos sobre ti que recuerda entre conversaciones. Apagada hasta que la enciendas | `server/memoria.go` |
| **Notas** | Notes | Lo que tú escribes y guardas. El chat las consulta solo si lo pides | `server/notas.go` |
| **Tareas programadas** | Scheduled tasks | «Cada mañana a las 7…», «cada lunes…», «cada 2 horas…»: lo hace en una conversación nueva, o como encargo si lo pides en el agente en carpetas | `server/programadas.go` |
| **Modo tutor** | Tutor mode | Guía paso a paso sin dar la respuesta de entrada. Es por conversación | `server/tutor.go` |
| **Modo escolar** | School mode | Respuestas para niños y adolescentes, con filtro estricto y sin memoria | `server/escolar.go` |
| **Simulación** | Simulation | Un juego, una página o una animación que corre dentro del chat, aislada | `server/simulacion.go` |
| **Receta de juego** | Game recipe | Las reglas de un juego clásico que se le dan al modelo para que lo haga bien | `server/recetas.go` |
| **Arnés** | Test harness | Prueba en el navegador el código que escribió el modelo y le pide corregirlo si falla | `server/arnes.go`, `server/ui/arnes.js` |
| **Monitos** | Stick figure videos | Videos animados con figuras de palitos | `expertos/monitos/`, `externos/video_monitos.py` |
| **Tus datos** | Your data | Donde descargas o borras todo, creas tu llave y emparejas el celular | `server/privacidad.go` |

## Instalar y mantener

| Nombre | English name | Qué es | Dónde |
|---|---|---|---|
| **Instalador** | Installer | El comando de una línea. Descarga el programa y abre el asistente de instalación | `scripts/get.sh`, `scripts/get.ps1` (Windows) |
| **Orden `velanovus`** | The `velanovus` command | Arrancar, detener, ver el estado, actualizar… | `scripts/velanovus`; en Windows, `expertos/windows.py` |
| **Asistente de instalación** | Setup assistant | Los menús donde eliges modelo y opciones: `velanovus setup` | `expertos/asistente.py`, `scripts/install` |
| **Conjunto** | Preset | Un grupo de opciones ya elegido: `esencial`, `recomendado`, `completo` | `ATAJOS` en `expertos/asistente.py` |
| **Configuración** | Settings | `~/.config/velanovus/local.json`. Los permisos del agente van en `agente.json`, al lado | `server/config.go`, [configuration.md](configuration.md) |
| **Datos** | Data folder | Conversaciones, archivos, memoria y notas: `~/.local/share/velanovus/data/` | `data_dir` |
| **Abliteración** | Abliteration | Avanzado: quitar las negativas de un modelo, con Heretic u OBLITERATUS | `scripts/setup-ablitera`, `scripts/ablitera` |
| **PentAGI** | PentAGI | Avanzado: otro proyecto, para pruebas de seguridad autorizadas. Velanovus solo lo instala | `scripts/setup-pentagi` |

Las órdenes son `velanovus setup`, `start`, `stop`, `status`, `doctor`, `smoke`, `models`, `update` y
`uninstall`. `doctor` revisa la computadora; `smoke` prueba que una instalación conteste. Para quien
desarrolla, `scripts/verify` corre todas las pruebas y `scripts/package` arma una versión.

## Nombres que se confunden

| No es lo mismo | Diferencia |
|---|---|
| **Experto** y **habilidad** | El experto es código que viene con Velanovus y hace el trabajo. La habilidad es texto que tú escribes y le explica al agente cómo hacerlo |
| **Orquestador** y **Skill Caster** | El orquestador elige expertos para el chat. El Skill Caster elige habilidades para el agente en carpetas |
| **Agente en carpetas** y **asistente de instalación** | Uno trabaja en tus archivos. El otro solo son los menús para instalar. No digas «el asistente» a secas |
| **Chat** y **modelo de chat** | El chat es la función. El modelo es el archivo que lo hace pensar, y se puede cambiar |
| **Memoria** y **RAM** | La memoria es lo que Velanovus recuerda de ti. Para la de la computadora, di RAM |
| **Memoria**, **notas**, **habilidades** y **lecciones** | Lo que recuerda de ti; lo que tú apuntas; cómo hacer una tarea, escrito por ti; lo que aprendió solo en una carpeta |
| **Encargo** y **tarea programada** | El encargo es un trabajo del agente en marcha. La tarea programada es a qué hora empieza algo |
| **Afinado** y **entrenar un modelo** | El afinado solo ajusta la búsqueda del Skill Caster |
| **Modelo**, **motor** y **catálogo** | Lo aprendido; el programa que lo hace funcionar; datos para buscar |
| **Receta de juego** y **receta de modelo** | Reglas de un juego; pasos para instalar un modelo en [models.md](models.md) |
| **Velanovus Web** e **interfaz web** | Una procesa el chat en velanovus.com. La otra es la página, que en modo privado también está en tu computadora |

## Nombres que ya no usamos

| No digas | Di |
|---|---|
| Buscador, enrutador o cargador de habilidades | **Skill Caster** |
| Agente de carpetas, agente de archivos | **Agente en carpetas** |
| Configurador, *wizard*, el asistente | **Asistente de instalación** |
| Enrutador, *router* | **Orquestador** |
| Los agentes, para hablar de los expertos | **Expertos** |

En el código quedan nombres internos cortos, como `habilidades` o `trabajador`. No hace falta
cambiarlos: la columna «Dónde» los relaciona con su nombre oficial.

## Cómo pedir un cambio

Di la parte, la pieza y qué pasa. Por ejemplo:

- «En el **Skill Caster**, el **afinado** no se repite cuando agrego habilidades.»
- «En el **chat**, el **orquestador** eligió otro **experto** cuando pedí traducir.»
- «En el **asistente de instalación**, cambia el texto de la opción de voz.»

Cuando agregues una parte nueva, ponle nombre aquí primero, en los dos idiomas.
