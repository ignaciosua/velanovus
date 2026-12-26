# Changelog

## v0.10.0

- **Velanovus Guardian (opt-in local watchdog, custom broad-spectrum scanner, and read-only ALL IN deep hunt):**
  - Off by default (`"guardian": "off"` in `local.json`); toggleable from the installer (`velanovus setup`), the
    **Guardián** panel in the UI, the chat (*"activa el guardián"* / *"turn on guardian"*), or CLI (`velanovus guardian`).
  - **`velanovus` profile (self-protection):** monitors `0600` permissions and integrity of private Velanovus files,
    spikes of rejected HTTP/CSRF/DNS-rebinding/LAN requests, uploaded files, and hostile prompt-injection patterns.
  - **`system` profile (user-level watchdog, no root):** captures a clean initial baseline and watches user autostart,
    `systemd --user`, `crontab`, shell profiles, `~/.ssh/authorized_keys`, processes running from `/tmp` or `/dev/shm`
    or deleted binaries, newly exposed non-loopback local ports, idle GPU miner anomalies, and new files in Downloads.
  - **Custom broad-spectrum Go scanner + optional local ClamAV/YARA:** detects EICAR and local SHA-256 IOCs, BiDi/RLO
    and double-extension spoofing, magic-byte mismatches (ELF/PE/Mach-O/shebang disguised as documents/images),
    reverse shells, download-and-execute stagers, infostealers, cryptominers, malicious `.desktop`/`postinstall`
    hooks, high-entropy obfuscated scripts, Office VBA auto-exec macros, and hostile prompt injection, plus local
    ClamAV/YARA integration (`velanovus guardian engines`) with zero cloud uploads.
  - **Read-only ALL IN deep hunt:** requires explicit user confirmation, inspects strictly this computer in 100%
    read-only mode (never modifies files or touches external networks), streams progress/findings live, correlates
    signals, optionally generates an anti-prompt-injection AI triage summary, and presents reversible user-confirmed
    actions (reversible `0000` quarantine with 1-click restore, permission repair, process pause/stop, allowlist). /
    **Velanovus Guardián (vigilante local activable, escáner personalizado de amplio espectro y modo ALL IN de solo
    lectura):** apagado de fábrica (`"guardian": "off"`), activable/desactivable desde el asistente (`velanovus setup`),
    el panel **Guardián**, el chat o la CLI (`velanovus guardian`). Incluye autoprotección de Velanovus, vigilancia del
    equipo a nivel usuario sin root, escáner nativo multi-capa + soporte opcional local de ClamAV/YARA/IOCs y modo
    **ALL IN** de caza profunda 100% solo lectura y estrictamente local con confirmación explícita y acciones reversibles.

## v0.9.0

- **Longer, faster folder agent (up to 64k tokens with the 27B):** large files can be read by line range (`leer` with
  `desde`/`hasta`), long command outputs keep a temporary log file so the agent can inspect them without crowding its
  memory, and `explorar` runs a read-only subagent in an isolated context. Auxiliary calls (checker, skill picker,
  summaries) no longer crowd out the active prompt cache, and the 27B scales `--cache-ram` with free RAM (up to 6 GiB)
  so long jobs resume without re-reading the whole conversation. / **Agente en carpetas más rápido y con más memoria
  (hasta 64k tokens con el 27B):** los archivos largos se leen por rango de líneas (`leer` con `desde`/`hasta`), las
  salidas largas de comandos guardan el log completo en `/tmp` para consultarlas sin saturar el contexto, y `explorar`
  lanza un subagente de solo lectura en contexto aislado. Las llamadas auxiliares ya no desplazan la caché activa del
  agente, y el 27B ajusta `--cache-ram` según la RAM libre (hasta 6 GiB) para retomar trabajos largos sin releer toda la
  conversación.
- **Bounded reasoning and stricter checker:** reasoning and checker outputs are capped to cut multi-minute doubt or
  repetition loops, duplicate skill loads are avoided, missing requested output filenames are caught deterministically
  before the checker runs, and the checker no longer flags honest reports of unavailable tools or normal cleanup of
  dirty inputs. / **Razonamiento acotado y revisor más certero:** se acotan el razonamiento y las respuestas del revisor
  para cortar bucles de duda o repetición, ya no se cargan habilidades repetidas, los archivos pedidos que falten se
  detectan de forma determinista antes de revisar, y el revisor ya no marca como falta avisar con honestidad que falta
  una herramienta ni limpiar datos sucios.
- **Language setting honored everywhere (`es` / `en` / `auto`):** the language chosen interactively in
  `./scripts/install` is saved to `local.json`, and it now applies across the folder agent page (`/agente.html`),
  update/status banners, and the terminal agent (`velanovus agente`). `config/local.example.json` now sets `context` to
  `0` (automatic). / **El idioma elegido aplica en toda la app (`es` / `en` / `auto`):** el idioma elegido en
  `./scripts/install` ahora se guarda en `local.json` y aplica también en el agente en carpetas (`/agente.html`), los
  avisos de versión/estado y la terminal (`velanovus agente`). `config/local.example.json` ahora deja `context` en `0`
  (automático).
- **Security hardening:** enforced same-origin (`Sec-Fetch-Site` / `Origin`) checks across all state-changing `/v1/*`
  routes and local scheduled-task/LAN endpoints (closing cross-port localhost CSRF), switched LAN device-token checks
  to constant-time comparison, validated worker task IDs and bounded POST body sizes, hardened `.zip` engine extraction
  against path traversal/symlinks, strengthened IPv4-mapped IPv6/CGNAT SSRF checks, and tightened private user data and
  optional PentAGI `.env` file permissions to `0600`/`0700`. / **Endurecimiento de seguridad:** se exige mismo origen
  (`Sec-Fetch-Site` / `Origin`) en todas las rutas mutadoras `/v1/*` y en tareas programadas/LAN locales (cerrando CSRF
  entre puertos de localhost), se compara el token de dispositivos LAN en tiempo constante, se validan los IDs de tarea
  y límites de cuerpo del trabajador Python, se endurece la extracción `.zip` de motores contra path traversal/symlinks,
  se refuerza el filtro SSRF para IPv6 mapeado/CGNAT y se ajustan a `0600`/`0700` los permisos de archivos privados y
  del `.env` opcional de PentAGI.
- **The 27B writes almost twice as fast** (28.5 to about 50 tokens per second on an RTX 4060 Ti), with a new model file.
  If you already have the 27B, run `velanovus setup` and choose it again (7.4 GiB). / **El 27B escribe casi al doble de
  velocidad**, con un archivo nuevo del modelo. Si ya lo tienes, corre `velanovus setup` y vuelve a elegirlo.
- **The folder agent sees its own mistakes sooner**: tests that print a failure no longer count as passed because the
  command ended well, a change that changes nothing is reported, long outputs keep their first failure, and after
  summarizing a long job the skill and the current file are handed over again as they are. / **El agente en carpetas nota
  antes sus errores**: una prueba que imprime una falla ya no cuenta como buena porque el comando terminó bien, se avisa
  si un cambio no cambió nada, las salidas largas conservan la primera falla, y al resumir un trabajo largo se le vuelven
  a dar la habilidad y el archivo tal como están.
- **Roadmap** for the folder agent, off by default: Skill Caster plans the steps and their skills before starting, and
  changes the plan when it learns something. `"hoja_de_ruta": "si"` in `agente.json`
  ([docs/skill-caster.md](docs/skill-caster.md)). / **Hoja de ruta** para el agente en carpetas, apagada de fábrica: el
  Skill Caster prevé los pasos y sus habilidades antes de empezar, y los cambia si descubre algo.
- The agent makes and changes Word, Excel and PowerPoint files with the experts' libraries (Linux), reads them, and has
  a skill for each: `word`, `excel`, `presentacion`. Two more: `pdf` and `acta`, for the minutes of a meeting. / El agente crea y cambia archivos de Word, Excel y PowerPoint con
  las bibliotecas de los expertos (Linux), los lee, y tiene una habilidad para cada uno. Otras dos: `pdf`, y `acta` para las juntas.
- The checker also reads the files the work came from, quotes your request for anything it asks for, and no longer makes
  the agent change files you did not ask to change. / El revisor también lee los archivos de donde salió el trabajo, cita
  tu pedido en lo que exige, y ya no hace que el agente cambie archivos que no pediste cambiar.
- If what a command prints does not fit in the model, the agent shortens it and goes on instead of stopping with an
  error. / Si lo que imprime un comando no cabe en el modelo, el agente lo recorta y sigue, en lugar de detenerse.
- The checker sees what is inside those files, with headers and footers, and no longer spends minutes going around work
  that was already right. / El revisor ve lo que hay dentro de esos archivos, con encabezados y pies de página, y ya no
  gasta minutos dándole vueltas a un trabajo que ya estaba bien.
- The checker sends the work back once at most, and only when a second reading agrees with the complaint; at the end it
  only looks at whether that was fixed. / El revisor devuelve el trabajo una vez como mucho, y solo si una segunda
  lectura confirma la queja; al final solo mira si eso quedó arreglado.
- After writing or editing Python, JavaScript, HTML, JSON, shell, Go, Ruby or PHP, the agent is told at once if the file
  has a syntax error. The program is not run. / Al escribir o editar esos archivos, el agente se entera en el momento si
  quedaron con un error de sintaxis. El programa no se ejecuta.
- The agent opens the pages it makes in the installed browser, without internet, and tests them with clicks (Linux). / El
  agente abre las páginas que hace en el navegador instalado, sin internet, y las prueba con clics (Linux).
- New skills `servicio`, for web services, `pagina-web`, for pages, `c-y-cpp`, and `mas-rapido`, for slow code, with tests
  ready to use. / Habilidades nuevas `servicio`, para servicios web, `pagina-web`, para páginas, `c-y-cpp`, y
  `mas-rapido`, para lo que tarda mucho, con pruebas listas para usar.
- **Skill Caster hands over the right skill before the work starts**, instead of waiting for the model to open it: 46 of
  48 test requests got the expected one first, in about a second each. / **El Skill Caster entrega la habilidad adecuada
  antes de empezar**, en vez de esperar a que el modelo la abra: acertó en 46 de 48 pedidos de prueba, en cerca de un
  segundo cada uno.
- What a command leaves in `/tmp` is still there for the next one, until the assignment ends. / Lo que un comando deja en
  `/tmp` sigue ahí para el siguiente, hasta que termina el encargo.
- New skill `codigo-seguro`, for closing security holes. / Habilidad nueva `codigo-seguro`, para cerrar huecos de
  seguridad.
- When a file is too long for one answer, the agent writes it in parts; before, the whole assignment stopped with an
  error. / Si un archivo no cabe en una respuesta, el agente lo escribe en partes; antes, todo el encargo se detenía con
  un error.
- **The folder agent remembers about four times more with the 27B.** It used to summarize its work after some 7,500
  tokens; now after some 28,000. The 27B's memory is stored in half the space, and what is set aside for reasoning
  depends on how long the conversation is. / **El agente en carpetas recuerda unas cuatro veces más con el 27B.** Antes
  resumía su trabajo al pasar de unos 7,500 tokens; ahora, de unos 28,000. La memoria del 27B ocupa la mitad, y lo que se
  aparta para razonar depende de qué tan larga va la conversación.

## v0.8.1

- **Install with a double click:** `Velanovus-Setup.cmd` for Windows and `velanovus-setup.deb` for Ubuntu, Debian and Mint
  open a window where you choose what to install ([docs/installers.md](docs/installers.md)). / **Instalar con doble
  clic:** se abre una ventana donde eliges qué instalar.
- The Velanovus icon goes on with an installation that did not finish. / El ícono de Velanovus continúa una instalación
  que quedó a medias.

## v0.8.0

- **Built-in skills.** Seven short guides for the folder agent, adapted from community projects. The model loads one
  when it needs it; Skill Caster can also give them by itself, off by default. / **Habilidades incluidas.** Siete
  guías cortas para el agente, que carga cuando las necesita; el Skill Caster también puede darlas solo, apagado de
  fábrica.
- The agent and its checker are told which files use what was changed and were left untouched, before finishing. / Al
  agente y a su revisor se les dice, antes de terminar, qué archivos sin tocar usan lo que cambió.
- If the graphics card runs out of memory, the chat and the agent say so instead of an empty answer or a "500". / Si la
  tarjeta de video se queda sin memoria, el chat y el agente lo dicen, en lugar de una respuesta vacía o un «500».
- Updating leaves your PATH and shortcuts as you had them. / Actualizar deja tu PATH y tus accesos directos como los tenías.
- The check at the end of the installation answers without reasoning, so a slow computer finishes it. / La comprobación al
  final de la instalación contesta sin razonar, para que una computadora lenta la termine.
- If other programs left no room for the model in the graphics card, Velanovus says that answers will be slow. / Si otros
  programas no dejaron lugar para el modelo en la tarjeta de video, Velanovus avisa que irá lento.
- The agent in the terminal says when it lost the connection, instead of showing a Python error. / El agente en la
  terminal avisa si se perdió la conexión, en lugar de mostrar un error de Python.
- The checker no longer leaves work as unchecked when it ran out of room to think, and it knows what you did not
  approve. / El revisor ya no deja trabajos sin revisar por falta de espacio, y sabe qué no aprobaste.
- Reloading the page at the instant the folder agent finishes no longer hides its answer. / Recargar la página justo
  cuando el agente termina ya no esconde su respuesta.
- Windows: the agent's conversation is saved even if the page is reading it at that moment. / En Windows, la
  conversación del agente se guarda aunque la página la esté leyendo en ese momento.
- The setup menu has short names in a column and explains the option you are on. / El menú de instalación tiene
  nombres cortos en columna y explica la opción donde estás.
- **Longer conversations.** The context is now chosen from the memory that is free, from 12,288 to 65,536 tokens
  per conversation (before, always 12,288). Set `context` to fix it. / **Conversaciones más largas.** El contexto se
  elige según la memoria libre, de 12,288 a 65,536 tokens por conversación (antes, siempre 12,288).
- **Bonsai reasons before answering, by default**, with the settings its authors recommend for each mode and
  size (`server/muestreo.go`). Answers take longer; the *Reason* button turns it off for the chat and stays as
  you left it. Voice, summaries and the experts reason too. If reasoning runs out of room, it answers directly instead of leaving the answer empty. /
  **Bonsai razona antes de contestar, de fábrica**, con los ajustes que recomiendan sus autores. Tarda más; el
  botón *Razonar* lo apaga y se queda como lo dejes. También razonan la voz,
  los resúmenes y los expertos.
- **The folder agent finishes on its own.** An assignment keeps going if you close the page and, in autonomous
  mode, after a restart. It stops when it is stuck instead of after 20 steps, checks the result against your
  request before saying it is done, and asks everything that needs your permission together at the end. / **El
  agente en carpetas termina solo.** Sigue aunque cierres la página, comprueba el resultado y junta sus
  preguntas al final.
- One question when you add a folder: how much it decides on its own. The mode is remembered. / Una sola
  pregunta al agregar una carpeta: cuánto decide solo.
- **Safer undo.** Small ignored files such as `.env` are now saved; before, deleting one could not be undone.
  What cannot be restored (`.git`, very large files) asks first in every mode, and commands that run without
  asking see it as read-only. *Undo everything* reverts the whole request. / **Deshacer más seguro:** ahora
  también guarda archivos ignorados como `.env`, y lo que no se pueda recuperar siempre se pregunta.
- The agent can use the installed experts, download packages from known repositories if you allow it in that
  folder, and learn from work that was checked. You can see and delete what it learned. / El agente usa los
  expertos, baja paquetes si lo permites y aprende de lo que comprobó.
- Scheduled tasks: every Monday, weekdays, every 2 hours… and assignments of the folder agent. / Tareas
  programadas por día de la semana o cada tantas horas, y encargos del agente.
- Skill Caster finds English skills better when you ask in Spanish: it searches with the request translated
  by the chat model. / Skill Caster encuentra mejor habilidades en inglés cuando pides en español.
- The model server keeps at most 1 GB of past prompts in RAM; before, up to 8 GB. / El servidor del modelo guarda
  como mucho 1 GB de pedidos anteriores en la RAM; antes, hasta 8.
- *Delete all my data* also deletes the folder agent's conversations. / *Borrar todos mis datos* también borra
  las conversaciones del agente en carpetas.

## v0.7.0

- **Velanovus runs on Windows 10 and 11.** One command in PowerShell installs it, with the same menus:
  chat, folder agent and, still experimental, the experts. What is missing there: [docs/windows.md](docs/windows.md).
  / **Velanovus funciona en Windows 10 y 11.** Se instala con un comando en PowerShell y los mismos menús.
  Los expertos ahí todavía son experimentales.
- The folder explorer no longer erases the path you are typing when the first folder arrives late. / El
  explorador de carpetas ya no borra la ruta que estás escribiendo.
- On a processor without SSE4.2 the setup assistant installs the chat and the folder agent instead of
  failing. / En un procesador muy antiguo se instala el chat y el agente en carpetas, en vez de fallar.
- The setup assistant shows the total size, says what each option adds to what you already checked
  (shared models count once), and separates the final size from the temporary space. The menu also
  works in short terminals. / El asistente de instalación muestra la suma total, cuánto agrega de
  verdad cada opción y el espacio temporal. El menú ya funciona en terminales bajas.

## v0.6.1

- The way the agent chooses among many skills is now called **Skill Caster** everywhere, with its own
  guide: [docs/skill-caster.md](docs/skill-caster.md). / Se llama Skill Caster y tiene su propia guía.
- A glossary with the name of every part, in Spanish and English: [docs/glosario.md](docs/glosario.md).
  README, security and compatibility pages brought up to date. / Un glosario con el nombre de cada parte.
- The setup assistant explains what the Skill Caster option is for and who needs it. / El asistente de
  instalación explica para qué sirve la opción del Skill Caster.
- `velanovus version` says which version is installed. / `velanovus version` dice qué versión tienes.

## v0.6.0

- Many skills: with more than 30, the agent picks the ones that match your request and can search for
  others, among thousands or millions. It learns by itself from your skills and from the ones you use,
  on your computer, and keeps what it learned only if it improves. Optional model: `./scripts/models
  get qwen3_emb`. / El agente elige entre miles de habilidades y aprende solo cuáles te sirven.

## v0.5.0

- The folder agent keeps its conversations: reloading the page brings them back, *New conversation*
  lists the recent ones, and `velanovus -c` continues the last one in the terminal. / El agente guarda
  sus conversaciones y se pueden retomar.
- The agent reads the folder's `AGENTS.md` and follows it. / El agente lee `AGENTS.md`.
- The agent uses your memory when it is on, and offers to remember things you tell it (always asking
  first). The terminal keeps its memory between runs: `/memoria`. / El agente usa tu memoria y pide
  permiso para recordar.
- From your phone at home: `velanovus setup --lan` (off by default) listens on your home network over
  HTTPS; pair the phone with a code from *Your data → Use from your phone*. Each device gets its own
  key that you can remove; the folder agent stays on the computer. / Desde el celular en casa, con
  código y HTTPS.
- Scheduled tasks: write «cada mañana a las 7 resume las noticias» (or «every evening at 9 …») in the
  chat and Velanovus does it every day at that time, in a new conversation, with a desktop notification.
  *Scheduled* lists and deletes them. / Tareas programadas desde el chat.
- Skills: `SKILL.md` folders (the Agent Skills format) in `~/.config/velanovus/skills/` or the project's
  `.agents/skills/`; the agent loads one when the task needs it. / Habilidades en formato SKILL.md.
- Long tasks no longer stop when the model's memory fills: old command outputs are shortened and the
  earlier part is summarized, with a note. / Las tareas largas se resumen en vez de llenar la memoria.

## v0.4.1

- `velanovus` alone in a terminal opens the folder agent in the current folder, like other coding agents;
  `velanovus FOLDER` for another one. It starts Velanovus if it is stopped, and explains instead of failing
  in `/` or the home folder. Without a terminal, `velanovus` still prints the help. / `velanovus` en una
  carpeta abre el agente ahí.

## v0.4.0

- **Velanovus Web, only if you choose it.** The installer first asks how you want to use Velanovus:
  *Private* (default, nothing leaves the computer) or *Velanovus Web* (the chat runs on velanovus.com
  through its public API). Web is offered first only when the computer cannot run the smallest model or
  the private install does not start. Files are not sent, the folder agent stays private-only, and a
  banner in every page, `velanovus status` and `doctor` say that messages leave. `--web` / `--private`.
  / **Velanovus Web, solo si lo eliges**: privado por defecto; la nube solo se ofrece si no alcanza o si falla.
- **PentAGI without installing Docker yourself**: the installer sets up Docker in rootless mode for
  your user only (`scripts/setup-docker`, pinned official binaries), so PentAGI's container has your
  rights instead of root's; it picks free ports if 8443/5432/9187/9443 are taken, and `--remove pentagi`
  deletes that Docker too. / PentAGI con Docker sin root, instalado por el asistente.
- When a system package is missing (ffmpeg, bubblewrap, uidmap…), the installer offers to run the
  package manager with `sudo`, which asks for the password itself; Velanovus never sees or stores it.
  / Si falta un paquete, el asistente ofrece instalarlo con sudo.
- Fixed: Heretic (and OBLITERATUS's helper commands) did not run when the data folder path has spaces:
  pip's launchers still pointed at the temporary `.new` folder. Running `./scripts/setup-ablitera` again
  repairs an existing install without downloading anything. / Arreglado: Heretic no corría con espacios en la ruta.
- `scripts/ablitera` can be run again over a run that failed before writing the model, instead of asking
  you to delete the output folder. / Se puede repetir una abliteración que falló al inicio.
- Light and dark theme follow the system everywhere; 🌗 on the agent page too. / Tema claro y oscuro automático.
- Agent answers show **bold** and `code`; the update card no longer covers the chat box. / Negritas y código en el agente.

## v0.3.1

- `get.sh` and the new-version notice read `VELANOVUS_RELEASES` the same way (the releases page,
  with `/latest` and `/download/VERSION/`), so updates can be tested from another releases page. Tested
  end to end: the notice in the browser and in `velanovus status`, *Update*, and the page reloading on
  the new version. / `get.sh` y el aviso de versión entienden igual `VELANOVUS_RELEASES`; probado
  el botón *Actualizar* de punta a punta.

## v0.3.0

Folder agent and desktop app. / Agente en carpetas y app de escritorio.

- *Agent in folders*: works inside one folder per session; reads, creates, edits, moves and
  deletes files and runs commands. Four modes (plan, ask, edit, auto), every change asks first in
  ask mode and shows its diff, and every change can be undone (restore points in Velanovus's own
  git, never in the project's). Commands run in bubblewrap without internet unless approved;
  always/never rules per folder. / Trabaja en una carpeta por sesión, pregunta con el diff y
  todo se puede deshacer; los comandos corren en una caja sin internet.
- Folders are opened from the agent page (folder explorer, or the system picker in the desktop
  app) or with `velanovus agente FOLDER` in the terminal, and removed from the page.
  / Las carpetas se abren desde la página o la terminal y se quitan desde la página.
- `velanovus app`: Velanovus as a native desktop app (Electron v45.8.2, downloaded the first time
  and checked by SHA-256), also in the applications menu. / Velanovus como app de escritorio.
- `velanovus open` starts Velanovus if needed; the installable web app says "Velanovus is not
  running" instead of "no connection" on this computer and reloads by itself.
- `velanovus doctor` checks git, bubblewrap and the desktop app's AppArmor rule.
- New-version notice in the desktop app (also a system notification), the browser and
  `velanovus status`: *Update* when you choose (one-command installs update and restart by
  themselves), *What's new*, *Later*. Asks GitHub at most twice a day; `update_check: false` turns it
  off. / Aviso de versión nueva en la app, el navegador y `velanovus status`; actualizas cuando
  quieras.

## v0.2.2

Clearer one-command install. / Instalación con un comando más clara.

- The assistant gives the install command of the distribution (apt, dnf, pacman or zypper) when a
  program is missing. / El asistente da el comando de la distribución cuando falta un programa.
- `get.sh` says clearly that macOS and Windows are not supported yet, and if `curl`,
  `tar` or `sha256sum` are missing it gives the install command of the distribution (apt, dnf,
  pacman or zypper). It can be started with `wget` too. / Dice que macOS y Windows todavía no funcionan, y
  si falta `curl` da el comando de la distribución; también se puede empezar con `wget`.

## v0.2.1

Easier one-command install, now `curl -fsSL https://velanovus.com/install | bash` (it redirects to
`scripts/get.sh` here). / Instalación con un comando más fácil, ahora desde velanovus.com/install.

- If the computer has no Python 3.12–3.14 with `venv`, `get.sh` downloads one only for Velanovus
  (python-build-standalone, pinned by SHA-256): nothing to install first. / Si no hay un Python que
  sirva, `get.sh` baja uno solo para Velanovus: no hay que instalar nada antes.
- `get.sh` adds `~/.local/bin` to `PATH` in `~/.bashrc` (and `~/.zshrc`), once; `--no-modify-path`
  skips it. Until a new terminal, the assistant shows the commands with their full path.
  / Agrega `~/.local/bin` al `PATH`; mientras tanto el asistente da los comandos con su ruta completa.
- The assistant opens the browser at the end, and `get.sh` speaks Spanish or English like the
  assistant. / El asistente abre el navegador al final, y `get.sh` habla español o inglés.

## v0.2.0

- One-command install: `curl -fsSL https://raw.githubusercontent.com/ignaciosua/velanovus/main/scripts/get.sh | bash`
  downloads the newest release, checks its SHA256SUMS, installs it for your user and opens the
  assistant. / Instalación con un comando: baja la versión más nueva, la comprueba, la instala para
  tu usuario y abre el asistente.
- A `velanovus` command: `setup`, `start`, `stop`, `status`, `open`, `doctor`, `smoke`, `models`,
  `update` and `uninstall`. / Un comando `velanovus` con esas órdenes.
- The assistant uses arrow-key menus in a terminal (space to toggle, `e`/`r`/`c` for the presets)
  and shows the disk needed as you choose; without a terminal it asks line by line as before.
  / El asistente usa menús con flechas y muestra el disco que hace falta mientras eliges.
- The assistant opens with the Velanovus logo drawn in the terminal (plain text if the terminal is
  small or not UTF-8). / El asistente abre con el logo de Velanovus dibujado en la terminal.
- Downloads show a bar with GiB and speed. / Las descargas muestran una barra con GiB y velocidad.

## v0.1.1

Fixes found by a clean install of v0.1.0. / Arreglos encontrados al instalar la v0.1.0 desde cero.

- `scripts/install` found no usable GPU when `/sbin` is not in `PATH` (it looked for `ldconfig`
  only there); it now also checks `/sbin/ldconfig`. / El asistente no veía la GPU si `/sbin` no
  está en el `PATH`; ahora también busca `/sbin/ldconfig`.
- With the 2B chat model, `scripts/install` ended with "installed, but it did not start well"
  because the 2B rarely calls the experts and `smoke` demanded an exact calculation. It now warns
  that the experts often fail with 2B and skips that check (`VELANOVUS_SMOKE_EXPERTS=0`). / Con el
  modelo 2B el asistente terminaba con error porque el 2B casi nunca llama a los expertos; ahora
  avisa y no exige ese cálculo.

## v0.1.0

First public release. / Primera versión pública.

- Guided installation (`scripts/install`), in Spanish and English: recommends a model for your computer,
  asks what you want and downloads it from its official sources. / Instalación guiada, en español e
  inglés: recomienda un modelo para tu computadora, pregunta qué quieres y lo baja de sus fuentes oficiales.
- Local chat in the browser with streaming answers and a Stop button, backed by your own
  `llama-server` and GGUF model. Spanish and English interface.
  / Chat local en el navegador con respuestas en streaming y botón Detener, usando tu propio
  `llama-server` y modelo GGUF. Interfaz en español e inglés.
- Answers formatted as Markdown (lists, code, tables, links) without running HTML from the model.
  / Respuestas con formato Markdown (listas, código, tablas, enlaces) sin ejecutar HTML del modelo.
- Notes: save answers or write your own; search, pin and edit them; *Use my notes* lets the
  model answer from them and say which note it used. / Notas: guarda respuestas o escribe las
  tuyas; búscalas, fíjalas y edítalas; *Usar mis notas* deja que el modelo responda con ellas.
- Search conversations by title or content; light, dark or automatic theme.
  / Buscar conversaciones por título o contenido; tema claro, oscuro o automático.
- *Reason* button: the next message is answered after thinking (models with reasoning support).
  / Botón *Razonar*: el siguiente mensaje se contesta pensando antes (modelos con razonamiento).
- Program experts the model calls as tools: calculator, units, dates, exact sum, average,
  sort, Collatz; a rules router offers only the ones that fit each message.
  / Expertos de programa que el modelo usa como herramientas: calculadora, unidades, fechas,
  suma exacta, promedio, ordenar, Collatz; un enrutador por reglas ofrece solo los que aplican.
- Attach text files (📎 or drag and drop); they stay with the conversation. / Adjunta
  archivos de texto (📎 o arrastrándolos); se quedan con la conversación.
- Python experts, installed by `setup` with packages pinned by SHA-256: read and create Word, PDF,
  Excel and PowerPoint; QR codes, formulas and file formats. / Expertos en Python, instalados por
  `setup` con paquetes fijados por SHA-256: leen y crean Word, PDF, Excel y PowerPoint; códigos QR,
  fórmulas y formatos de archivo.
- Games, simulations and web pages that run inside the chat, in a sandbox without network.
  / Juegos, simulaciones y páginas web que corren dentro del chat, aislados y sin red.
- Local API compatible with OpenAI, with your own key. / API local compatible con OpenAI, con tu
  propia llave.
- Images for vision models (`setup --mmproj`): attach photos or screenshots and ask about them; the
  chat model answers. Tested with Bonsai 2 4B and Bonsai 2.5 27B. / Imágenes para modelos con visión:
  adjunta fotos o capturas y pregunta; responde el modelo de chat. Probado con Bonsai 2 4B y 2.5 27B.
- Audio and voice on the CPU (`scripts/models get futo_es kokoro …`): dictation, voice mode,
  transcripts, subtitles, cutting clips by what is said, who speaks and when, spoken language,
  sounds, noise removal and answers read aloud. / Audio y voz en la CPU: dictado, modo voz,
  transcripción, subtítulos, recortes por lo que se dice, quién habla y cuándo, idioma hablado,
  sonidos, limpieza de ruido y lectura en voz alta.
- GPU used by itself when there is one (Vulkan: NVIDIA, AMD, Intel), CPU otherwise, with the
  same downloads; recipe for the 27B model. / La GPU se usa sola cuando existe (Vulkan) y si
  no, la CPU, con las mismas descargas; receta del modelo de 27B.
- Photos (`scripts/models get ocr describe …`): read text, describe, find and outline objects,
  find faces without identifying them, remove the background, enlarge to Full HD or 4K, depth, and
  search photos by what they show. / Fotos: leer texto, describir, encontrar y recortar
  objetos, ubicar rostros sin identificarlos, quitar el fondo, ampliar a Full HD o 4K, profundidad
  y buscar fotos por lo que muestran.
- Separate the voice, drums, bass and other instruments of a song (`scripts/models get
  separa_musica`). / Separar la voz, batería, bajo y otros instrumentos de una canción.
- Translate (Spanish ↔ English locally, other languages with the chat model), translated
  subtitles, dubbing, extract names and data from a text, and ask your attached documents.
  / Traducir (español ↔ inglés en local, otros idiomas con el modelo de chat), subtítulos
  traducidos, doblaje, sacar nombres y datos de un texto, y preguntar a tus documentos adjuntos.
- Places, distances and Wikipedia without internet (`scripts/models get lugares wikipedia_es`).
  / Lugares, distancias y Wikipedia sin internet.
- Optional, off by default (`setup --internet`): weather, exchange rates, news, web search with
  your own SearXNG and stocks with your own Finnhub key. / Opcional, apagado por defecto: clima,
  tipo de cambio, noticias, búsqueda web con tu SearXNG y acciones con tu llave de Finnhub.
- Stick figure videos from a story or a topic (`scripts/models get monitos`): script, voices,
  subtitles, music and sounds, horizontal or vertical. Your image engine draws the scenes.
  / Videos de monitos a partir de una historia o un tema: guion, voces, subtítulos, música y
  sonidos, horizontales o verticales. Los escenarios los dibuja tu motor de imágenes.
- Social kit for any video: cover pictures, texts to copy, subtitles, vertical cut and a .zip.
  / Kit para redes de cualquier video: portadas, textos, subtítulos, corte vertical y un .zip.
- Draw and edit pictures (`setup --image-engine …`): Bonsai Image on stable-diffusion.cpp, with
  progress and stop. / Dibuja y edita imágenes: Bonsai Image con stable-diffusion.cpp, con
  avance y botón para detener.
- Optional memory, off by default: facts you state about yourself are remembered across
  chats; view and forget them. / Memoria opcional, apagada por defecto: recuerda lo que
  dices de ti entre chats; puedes verla y olvidar datos.
- Optional songs with ACE Music (https://acemusic.ai): lyrics, singing, instrumentals, radio spots, music videos with
  karaoke and a stick figure band. / Canciones opcionales con ACE Music (https://acemusic.ai): letra, voz,
  instrumentales, perifoneo, videos musicales con karaoke y una banda de monitos.
- Optional 3D models from a photo or a name with Idol (`scripts/setup-3d`, NVIDIA GPU; DINOv3 license
  from Meta). / Modelos 3D opcionales desde una foto o un nombre con Idol (GPU NVIDIA; licencia de
  DINOv3 de Meta).
- Advanced and optional: remove a model's refusals (abliteration) with Heretic or OBLITERATUS,
  separate AGPL-3.0 programs downloaded apart (`scripts/setup-ablitera`, `scripts/ablitera`); the
  result is a GGUF for Velanovus. / Avanzado y opcional: quitar las negativas de un modelo con
  Heretic u OBLITERATUS, programas AGPL-3.0 que se bajan aparte; el resultado es un GGUF.
- Advanced and optional: PentAGI installer (`scripts/setup-pentagi`), only for systems you are
  authorized to test; needs Docker, and one of its containers is equivalent to root. / Avanzado y
  opcional: instalador de PentAGI, solo para sistemas con autorización; necesita Docker y uno de
  sus contenedores equivale a root.
- Compress and unpack files in the chat: images, audio and video to small modern formats, the
  rest to zip or tar.xz; unpacking refuses unsafe paths, links and zip bombs. / Comprime y
  descomprime archivos en el chat: imágenes, audio y video a formatos modernos, lo demás a zip
  o tar.xz; al descomprimir rechaza rutas inseguras, enlaces y bombas de compresión.
- Conversation history on disk or memory-only (`--no-history`); delete one or all
  conversations; export your data. / Historial en disco o solo en memoria; borrar una o todas
  las conversaciones; exportar tus datos.
- Listens only on `127.0.0.1`; the model server gets a random key on each start.
  / Escucha solo en `127.0.0.1`; el servidor del modelo recibe una clave aleatoria en cada arranque.
- Scripts: `doctor`, `setup`, `start`, `stop`, `status`, `smoke`, `uninstall`.
- Release archives: Linux x86_64 binary and source, with `SHA256SUMS`.
  / Paquetes: binario Linux x86_64 y código fuente, con `SHA256SUMS`.

Not included yet: Windows, macOS and ARM.
See `docs/compatibility.md`. / Aún no incluido: Windows, macOS y ARM. Ver `docs/compatibility.md`.
