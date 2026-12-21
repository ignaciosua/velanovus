# AGENTS.md

Instructions for AI coding agents (and humans) working on or verifying Velanovus.

Human install guide: [README.md](README.md) / [README.es.md](README.es.md). This file is the
same flow without prompts, plus how to verify it.

## Install and run without prompts

Everything in one command (chat model, engines and what you choose; `--dry-run` shows it first):

```bash
./scripts/install --yes --preset recomendado --accept futo   # see --help for --with, --chat, --remove
```

Ask the user before passing `--accept`: those are licenses and terms that they accept.
Or step by step, with files you already have:

```bash
./scripts/doctor
./scripts/setup --build --non-interactive --lang auto \
  --model /abs/path/model.gguf --llama-server /abs/path/llama-server
./scripts/doctor --configured
./scripts/start      # detached; prints the URL when the model is ready
./scripts/status     # exit 0 only when healthy
./scripts/smoke      # real chat in es and en, then deletes the test conversations
./scripts/stop
```

`--non-interactive` never reads stdin and fails with exit code 2 naming the missing flag.
Every script has `--help`. Exit codes: `0` ok, `1` operational failure, `2` invalid usage
or configuration. Model recipe: `docs/models.md`. Settings: `docs/configuration.md`.

Getting llama-server and a model: use `./scripts/install`, or follow docs/models.md, which pins
exact files and SHA-256 sums. Ask the user before downloading a different model, and
never use model files, keys or data that belong to someone else.

## Acceptance: when is the install done?

All three must hold, in this order. Anything else is a failure to report:

1. `./scripts/doctor --configured` exits `0` and prints `doctor: no failures`.
2. `./scripts/status` exits `0` and prints `state:    running` and `model:    ready`.
3. `./scripts/smoke` exits `0` and its last line is `smoke ok`.

Then tell the user the URL that `./scripts/start` printed (default `http://127.0.0.1:8090`).

## Diagnosing failures

Re-run the failing script and read its message: each failure names its cause and fix.
Then use the symptom table in [docs/troubleshooting.md](docs/troubleshooting.md).
Logs: `~/.local/state/velanovus/api.log` and `llama-server.log`.

| Failure | Typical cause | Action |
|---|---|---|
| exit 2 from any script | invalid option or config | fix the named flag or key; `setup` changes need `--reconfigure` |
| `port … in use` | another program | choose free ports with `setup --reconfigure`; never stop the other program |
| `start` fails, log shows SIGILL / `.so` / out of memory | llama-server build or model size | see troubleshooting; do not retry blindly |
| `smoke` reports an `error event` | model loading, context too small, key mismatch | the code is in the output; see `docs/api.md` |

## You can verify everything yourself

An agent with a shell can run the **whole** verification, including the browser,
without a person in the loop. Browser tests run headless with Playwright; no display,
GPU, account or model download is required for the default run.

| What | Command (from the repo root) | Needs |
|---|---|---|
| Everything below except the browser | `./scripts/verify` (add `--e2e` for the browser, `--real-model` for a real GGUF) | Go, gcc for `-race`, shellcheck |
| Unit and integration tests | `go vet ./... && go test -count=1 ./...` | Go ≥ 1.22 |
| Race detector | `CGO_ENABLED=1 go test -race -count=1 ./...` | Go + gcc |
| Static binary | `CGO_ENABLED=0 go build -trimpath -buildvcs=false -o velanovus ./server && ./velanovus --version` | Go |
| Browser tests (fake model) | `cd tests/e2e && npm ci --ignore-scripts && npx playwright install chromium && npx playwright test` | Go, Node ≥ 20 |
| Browser tests (real model, CPU) | same, with `VELANOVUS_E2E_LLAMA_SERVER=/abs/path/llama-server VELANOVUS_E2E_MODEL=/abs/path/model.gguf` (add `VELANOVUS_E2E_MMPROJ=/abs/path/mmproj.gguf` for a vision model) | `llama-server` + a chat GGUF |
| Expert self-checks | `PYTHON=<venv>/bin/python ./expertos/prueba.sh` | the experts' venv, `~/.local/share/velanovus/worker`; experts with a model run only if it is installed |
| Browser and script tests with the experts | add `VELANOVUS_E2E_WORKER_PYTHON=<venv>/bin/python` | the experts' venv |

The browser suite starts its own model server and Velanovus on `127.0.0.1:18098` and
`127.0.0.1:18090` with a throwaway config and data directory, and stops them afterwards.
Make sure those ports are free. It checks, in Spanish and English: language auto-detection
and manual switch, streaming, the Stop button, history after reload, deleting one or all
conversations, session isolation between two browsers, the mobile layout, that model output
is never rendered as HTML, and that **the page makes no request outside loopback**.
With a real model, the two tests that need a scripted model output are skipped.

`tests/scripts_test.sh` runs the whole script lifecycle (setup, idempotent re-setup, doctor,
start, status, smoke behind hostile proxy variables, crash recovery, no orphans after SIGKILL,
failed start cleanup, uninstall) in a temporary HOME whose path contains spaces, on ports
18190/18198.

`tests/fakellama` is a tiny stand-in for `llama-server`: messages containing `SLOW` stream
forever until stopped, `LOADING` returns 503, `TOOLCALC` (when tools are offered) calls the
`calcula` expert, anything else is echoed back with each image part shown as `[image]`;
`GET /props` reports vision.

`./scripts/verify` also checks the Python experts when they are installed or
`VELANOVUS_E2E_WORKER_PYTHON` is set. CI does it in the job `experts`.

## Developing: where things are

Code, comments and internal names are in Spanish; configuration, scripts and docs are in English.
Use the official name of each part: [docs/glosario.md](docs/glosario.md) lists them in both languages, with its files.

| Area | Files | Notes |
|---|---|---|
| Start, configuration, child processes | `server/arranque.go`, `server/config.go` | A new setting also goes in `scripts/setup`, `docs/configuration.md` and `tests/scripts_test.sh`. Server flags such as `-escucha` are for development only and log message text |
| Chat | `server/chat.go`, `server/main.go`, `server/prompt.go` | Routes are in `rutas()` in `main.go`. Keep `docs/api.md` in sync |
| Folder agent | `server/agente*.go`, `server/ui/agente.html`, `expertos/agente_cli.py` (terminal) | [docs/agent.md](docs/agent.md) |
| Skill Caster | `expertos/habilidades.py`, `server/agente_habilidades.go` | [docs/skill-caster.md](docs/skill-caster.md) |
| Phone at home | `server/lan.go` | Off by default. What comes from there counts as public (`publico`) |
| Scheduled tasks | `server/programadas.go` | |
| Games and simulations | `server/simulacion.go`, `edicion.go`, `sprites.go`, `sonidos.go`, `modelos3d.go` | They run in the browser, in a sandboxed frame |
| Notes, memory, data | `server/notas.go`, `memoria.go`, `privacidad.go`, `persistencia.go` | Memory starts off. Logs never carry message text: use `deTexto` |
| Compatible API | `server/api_publica.go` | |
| Page | `server/ui/index.html`, `idioma.js` | No build step, no outside resources. Every Spanish text needs its English pair in `idioma.js` |
| Experts | `expertos/expertos.json` (list), `programas/` (no model), `externos/` (with a model) | `orquesta.py` plans and runs them. What each one needs is in `NECESITA`; without it the expert is not offered |
| Worker | `expertos/trabajador.py` | HTTP on a local port, with a key |
| Models and catalogs | `expertos/modelos.json`, `modelos.py`, `catalogos/` | `scripts/models get NAME`. Pin the revision and the SHA-256 |
| GPU networks | `expertos/redes.py` | One at a time, released after 30 s; CPU as fallback. Use fp32 on the GPU: fp16 often gives wrong results without an error. The exception is `qwen3_emb`, whose fp16 vectors were compared with fp32 |

To add an expert: write the module with its self-check under `__main__`, add it to `expertos.json` and
`NECESITA`, pin new packages with their SHA-256 in `expertos/requirements.txt`, and document its model in
`docs/models.md` and `THIRD_PARTY_NOTICES.md`.

Small models make real mistakes with tools (wrong expert, invented paths or offsets). Before
changing a prompt, description or orchestrator rule, measure with a real model: ask the same
question several times in new conversations and count right expert *and* right result.
Make experts forgiving (fallbacks with a `note`), never more permissive.

Models are never bundled or redistributed. A new recipe in `docs/models.md` names the
official repository, a pinned revision, every file's SHA-256 and the license, and records
what was measured.

## Rules for agents

- Report failures as they are: the step, the exit code and a sanitized cause.
  **Never declare success because an endpoint returned HTTP 200**: a chat stream can
  carry an `error` event with status 200 (see `docs/api.md`).
- Use only synthetic data in tests, fixtures and reports. Never paste real conversations,
  keys, cookies or personal paths into logs, issues or commits.
- Do not expose the server beyond `127.0.0.1` (the only exception is `--lan`, which the user turns on), add telemetry or remote resources, or run code the
  model wrote outside its sandbox (see `SECURITY.md`).
- Do not stop processes you did not start; stop your own by PID, never by name or port.
- Do not use `sudo`, edit system files or install system packages; everything installs
  under the user's home. Ask before deleting `data_dir`, `local.json` or model files:
  `./scripts/uninstall` deliberately keeps them.
