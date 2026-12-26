# Configuration

Velanovus reads one JSON file, `$XDG_CONFIG_HOME/velanovus/local.json`
(default `~/.config/velanovus/local.json`, mode `0600`). `./scripts/setup` writes it;
you can also edit it by hand while Velanovus is stopped. Unknown keys and invalid
values are rejected with a message naming the key.

**Precedence:** command-line flags > `VELANOVUS_*` environment variables > `local.json` > defaults.
The file is data only; it is never executed as a script.

| Key | Env variable / flag | Type | Default | Rules |
|---|---|---|---|---|
| `schema_version` | `VELANOVUS_SCHEMA_VERSION` / `-schema-version` | int | `1` | Only `1` |
| `language` | `VELANOVUS_LANGUAGE` / `-language` | string | `"auto"` | `auto`, `es` or `en`. `auto` follows the browser (`es*` → Spanish, `en*` → English, else English) |
| `listen` | `VELANOVUS_LISTEN` / `-listen` | string | `"127.0.0.1:8090"` | Must be `127.0.0.1:<port>` |
| `model_url` | `VELANOVUS_MODEL_URL` / `-model-url` | string | `"http://127.0.0.1:8098"` | `http://127.0.0.1:<port>` or `http://localhost:<port>`, port different from `listen` |
| `manage_model_server` | `VELANOVUS_MANAGE_MODEL_SERVER` / `-manage-model-server` | bool | `true` | `true`: Velanovus starts and stops `llama-server` itself. `false`: use a server already running at `model_url` |
| `model_path` | `VELANOVUS_MODEL_PATH` / `-model-path` | string | `""` | Absolute path to a `.gguf`; required when `manage_model_server` is `true` |
| `llama_server` | `VELANOVUS_LLAMA_SERVER` / `-llama-server` | string | `""` | Absolute path to the `llama-server` executable; required when managed |
| `context` | `VELANOVUS_CONTEXT` / `-context` | int | `0` | Tokens per conversation. `0` (or `12288`, the old default) chooses from the free memory of the graphics card, or of the computer without one: 12288 to 65536 (with the 27B, its first 32768 come before room is set aside for the experts). Or set 8192 – 1048576; Bonsai supports 262144. Each token takes 34 KiB with the 27B (stored compressed) and 32 KiB with the smaller ones, for each answer in `parallel` (at least two). Long conversations are compacted: the oldest part becomes a summary |
| `threads` | `VELANOVUS_THREADS` / `-threads` | int | `0` | 0 lets `llama-server` choose; otherwise 1 – 1024 |
| `parallel` | `VELANOVUS_PARALLEL` / `-parallel` | int | `2` | 1 – 64 simultaneous answers. `llama-server` gets `context` × `parallel` tokens (at least `context` × 2), shared: an answer may use the free part to reason |
| `startup_timeout_sec` | `VELANOVUS_STARTUP_TIMEOUT_SEC` / `-startup-timeout-sec` | int | `120` | ≥ 10. How long `./scripts/start` waits for the model to load |
| `data_dir` | `VELANOVUS_DATA_DIR` / `-data-dir` | string | `""` → `$XDG_DATA_HOME/velanovus/data` | Absolute path, outside the source checkout. Created `0700` |
| `history` | `VELANOVUS_HISTORY` / `-history` | bool | `true` | `false` keeps everything in a folder in memory (`$XDG_RUNTIME_DIR` or `/dev/shm`) that is deleted on exit |
| `mmproj` | `VELANOVUS_MMPROJ` / `-mmproj` | string | `""` | Absolute path to the vision projector (`mmproj-*.gguf`) of the model; with it `llama-server` gets `--mmproj` and attached images go to the model ([models.md](models.md#vision-recipe-sees-images)). With an external model server, configure the projector there; Velanovus asks it (`/props`) whether it sees images |
| `tts_model`, `tts_mmproj` | `VELANOVUS_TTS_MODEL`, `VELANOVUS_TTS_MMPROJ` / `-tts-model`, `-tts-mmproj` | string | `""` | Absolute paths to the Kokoro voice model and its voices file: enable 🔊 on answers ([models.md](models.md#audio-and-voice)). They go together and need `llama_server`, also when the chat model server is external |
| `image_engine`, `image_model`, `image_vae`, `image_text_model` | `VELANOVUS_IMAGE_ENGINE`… / `-image-engine`… | string | `""` | Absolute paths to `sd-cli` and its three model files: enable drawing ([models.md](models.md#image-recipe-draw-and-edit-pictures)). They go together and need `worker_python` |
| `image_size` | `VELANOVUS_IMAGE_SIZE` / `-image-size` | int | `0` | Side in pixels of a square picture, 256–1536; other formats keep the same area. Larger takes longer. `0`: 1024 on a GPU, 512 on the CPU |
| `music_engine` | `VELANOVUS_MUSIC_ENGINE` / `-music-engine` | string | `""` | Absolute path to `audiocpp_cli`: enables songs with [ACE Music](https://acemusic.ai), together with `./scripts/models get musica` ([models.md](models.md#music-recipe-songs-with-ace-music)). Needs `worker_python` and `ffmpeg` |
| `worker_python` | `VELANOVUS_WORKER_PYTHON` / `-worker-python` | string | `""` | Absolute path to the Python of the experts' venv; `./scripts/setup` creates it and sets this. Empty (`--no-experts`): chat only, the model gets no tools |
| `execute_code` | `VELANOVUS_EXECUTE_CODE` / `-execute-code` | bool | `false` | Lets the chat run Python code in a bubblewrap sandbox without network or access to your files. Needs `worker_python` and `bwrap` |
| `internet` | `VELANOVUS_INTERNET` / `-internet` | bool | `false` | Lets the weather, exchange rate and news experts download public data, and enables the two settings below. [privacy.md](privacy.md) lists what is sent and to whom. Needs `worker_python` |
| `search_url` | `VELANOVUS_SEARCH_URL` / `-search-url` | string | `""` | Address of your own [SearXNG](https://docs.searxng.org/) server with the `json` format enabled: enables web search. Needs `internet` |
| `web_api` | `VELANOVUS_WEB_API` / `-web-api` | string | `""` | Empty: private (the chat runs here). Set by `velanovus setup` when you choose Velanovus Web, e.g. `https://velanovus.com/api/v1`: the chat goes there and your messages leave this computer. Needs `manage_model_server: false`. [privacy.md](privacy.md) |
| `web_key_file` | `VELANOVUS_WEB_KEY_FILE` / `-web-key-file` | string | `""` | Absolute path of the `vn-…` key for `web_api` (the installer writes `~/.config/velanovus/web-key`, 0600). |
| `lan_listen` | `VELANOVUS_LAN_LISTEN` / `-lan-listen` | string | `""` | Empty: off. `0.0.0.0:8091` (`velanovus setup --lan`): also listen on your home network over HTTPS, for phones paired with a code from *Your data → Use from your phone*. Paired devices see what the public site shows: no folder agent, no diagnostics. [privacy.md](privacy.md) |
| `guardian` | `VELANOVUS_GUARDIAN` / `-guardian` | string | `"off"` | `"off"` (disabled), `"velanovus"` (local self-protection: config/key permissions, HTTP attack spikes, uploaded files, prompt injection), or `"system"` (also user-level persistence, downloads, processes, exposed local ports, custom scanner and read-only ALL IN deep hunt; see [guardian.md](guardian.md)) |
| `update_check` | `VELANOVUS_UPDATE_CHECK` / `-update-check` | bool | `true` | Twice a day at most, asks GitHub which release is the newest, to tell you in the app, the browser and `velanovus status` that you can update. Nothing is downloaded until you choose *Update*. [privacy.md](privacy.md) |
| `finnhub_key_file` | `VELANOVUS_FINNHUB_KEY_FILE` / `-finnhub-key-file` | string | `""` | File with your own [finnhub.io](https://finnhub.io/) key: enables US stock prices. Needs `internet` |

Every change requires a restart: `./scripts/stop && ./scripts/start`.

## Inspecting the effective configuration

```bash
~/.local/share/velanovus/bin/velanovus -print-config     # JSON, home shortened to ~
~/.local/share/velanovus/bin/velanovus -check-config     # validate only
```

## Common changes

Use `./scripts/setup --reconfigure` (it validates before writing) or edit the file while stopped.

```bash
./scripts/stop
./scripts/setup --reconfigure --listen 127.0.0.1:8190 --model-url http://127.0.0.1:8198   # ports
./scripts/setup --reconfigure --lang es                                                   # fixed Spanish
./scripts/setup --reconfigure --model /models/other.gguf --context 16384                   # model
./scripts/setup --reconfigure --no-history                                                # memory only
./scripts/doctor --configured && ./scripts/start && ./scripts/smoke
```

**Moving your data:** stop Velanovus, copy the whole `data_dir` (it contains the key
that signs your browser session; without it the browser starts a new, empty session),
keep permissions (`cp -a`), point `data_dir` to the new place, start, check your
conversations, and only then remove the old copy.

## Files Velanovus uses

| Path | Content |
|---|---|
| `$XDG_CONFIG_HOME/velanovus/local.json` | Configuration (`0600`) |
| `$XDG_DATA_HOME/velanovus/bin/velanovus` | Installed binary (`0755`) |
| `$XDG_DATA_HOME/velanovus/data/` | Conversations, attached files, notes, memory and the key that signs your browser session (`0700`/`0600`) |
| `$XDG_CONFIG_HOME/velanovus/agente.json` | Folders the agent may use, their mode and command rules (`0600`; see [agent.md](agent.md)) |
| `$XDG_STATE_HOME/velanovus/agente/puntos/` | The agent's restore points, one git repository per folder |
| `$XDG_DATA_HOME/velanovus/escritorio/` | Electron for the desktop app, downloaded by `velanovus app` |
| `$XDG_STATE_HOME/velanovus/` | `run.json` (running process), `api.log`, `llama-server.log` and `worker.log`, each capped at 5 MiB plus one `.1` backup |

Logs never contain message text. `llama-server.log` is written by `llama-server` itself.

## Optional tools installed outside Velanovus

These are separate programs, not settings in `local.json`. Velanovus does not run them.

**Abliteration** (remove a model's refusals with OBLITERATUS or Heretic): see
[models.md](models.md#abliteration-recipe-remove-refusals). Installed by
`./scripts/setup-ablitera` under `$XDG_DATA_HOME/velanovus/ablitera` and used with
`./scripts/ablitera`; run it while Velanovus is stopped, then point `model_path` to the new GGUF
with `./scripts/setup --reconfigure --model … --no-mmproj` (the result has no vision file).

**PentAGI** (autonomous penetration testing platform; source under MIT, Docker images under the
[VXControl EULA](https://github.com/vxcontrol/pentagi/blob/bfe9bf15a5748c71d265cad6c1ef8eab293ce98b/EULA.md),
lawful and authorized use only): `./scripts/setup-pentagi` downloads
its pinned release `v2.3.0` into `$XDG_DATA_HOME/velanovus/pentagi` and prepares `.env`. It is
only for systems you are authorized to test. It needs Docker and Docker Compose, at least 4 GB
of RAM, 20 GB of free disk and internet to download container images.

**Docker without root.** When you choose PentAGI, the installer runs `./scripts/setup-docker`: the
official static Docker `29.10.2` with its rootless extras and Compose `v5.8.1`, pinned by SHA-256, in
`$XDG_DATA_HOME/velanovus/docker`, for your user only, with its own socket
(`$XDG_RUNTIME_DIR/velanovus-docker.sock`); a system Docker is not touched. The only system step is
`newuidmap`/`newgidmap` (package `uidmap` on Debian/Ubuntu/Mint), a range in `/etc/subuid`, and an
AppArmor profile for `rootlesskit` where user namespaces are restricted (Ubuntu 24.04+). The installer
shows those commands and, if you say yes, runs them with `sudo`, which asks for your password: Velanovus
never sees or stores it. `./scripts/setup-docker --start | --stop | --status | --remove`. If the computer
already has a system Docker your user can use, that one is used instead. Edit `$XDG_DATA_HOME/velanovus/pentagi/.env` and set at
least one LLM provider key or your own Ollama / OpenAI-compatible endpoint, then:

```bash
./scripts/setup-pentagi --start     # docker compose up -d; web UI at https://127.0.0.1:8443 (or the next free port)
./scripts/setup-pentagi --stop      # docker compose down and stops Velanovus's Docker; flows and volumes are kept
./scripts/install --remove pentagi  # also deletes Velanovus's Docker with its images and volumes
```

`.env` is created with random passwords and the three main images pinned by digest. Change the
administrator password (`admin@pentagi.com` / `admin`) the first time you log in. Its four ports
(web 8443, pgvector 5432, exporter 9187, scraper 9443) move to the next free port if another program
uses them. Tested on 2026-12-21 through the installer: rootless Docker, the four containers up, web
login, administrator password changed (the old one then fails), stopped, and `--remove pentagi` left no
process, port or Docker data behind (6.5 GB of images freed). **One of its containers controls Docker**: with the rootless Docker above that means your
user's rights; with a system Docker it is the same as being root on this computer.
The containers it starts for a test can open ports to your network.

Its web interface binds to `127.0.0.1` by default. It stores flows in Docker volumes and sends
to the LLM provider and search services you configure there. By default it also checks
`update.pentagi.com` for new versions, and it includes the VXControl Cloud SDK (AGPL-3.0 with an
exception for PentAGI). Only the three main images are pinned by digest: `postgres-exporter`
is pinned by version, and the tool images a test pulls (Kali and others) are not pinned.
Velanovus's own local-only settings and no-telemetry rules are unchanged.

## Passing extra options to llama-server

Velanovus starts `llama-server` with `--host`, `--port`, `-m`, `-c`, `-np`, `-t`, `--mmproj`, `--jinja`, `--no-webui` and `--cache-ram` (1024 MiB by default; up to 6144 MiB for the 27B model when ample RAM is free, to keep long agent prompts warm across checker calls).
`llama-server` also reads its other options from `LLAMA_ARG_*` environment variables, and
it inherits the environment of `./scripts/start`. For example, to keep the model on the
CPU even when `llama-server` was built with GPU support:

```bash
./scripts/stop && LLAMA_ARG_N_GPU_LAYERS=0 ./scripts/start
```

See `llama-server --help` for the variable names. The API key variable is always
replaced by a fresh random key on each start.

## Using an external llama-server

Start it yourself on loopback with an API key, then:

```bash
./scripts/setup --reconfigure --no-manage-model-server --model-url http://127.0.0.1:8098
LLAMA_API_KEY=<the same key> ./scripts/start
```
