#!/usr/bin/env bash
# Integration test for scripts/: full lifecycle in a throwaway HOME whose path
# contains spaces, with tests/fakellama standing in for llama-server.
# Uses ports 18190/18198. Run from anywhere; exits non-zero on the first failure.
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
GOMODCACHE=$(go env GOMODCACHE) GOCACHE=$(go env GOCACHE) # before HOME changes
export GOMODCACHE GOCACHE
T=$(mktemp -d "${TMPDIR:-/tmp}/vela test.XXXXXX")
export HOME="$T/home dir" XDG_CONFIG_HOME="$T/home dir/.config" XDG_DATA_HOME="$T/home dir/.local/share" XDG_STATE_HOME="$T/home dir/.local/state"
unset VELANOVUS_BIN VELANOVUS_CONFIG LLAMA_API_KEY
mkdir -p "$HOME" "$T/llama dir" "$T/models dir"
S="$ROOT/scripts"
STATE="$XDG_STATE_HOME/velanovus"

cleanup() {
  "$S/stop" >/dev/null 2>&1 || true
  rm -rf "$T"
}
trap cleanup EXIT

step=0
check() { # description, command...
  step=$((step + 1))
  local d=$1
  shift
  if "$@" >"$T/out" 2>&1; then printf '[ok]   %02d %s\n' "$step" "$d"; else
    printf '[fail] %02d %s\n' "$step" "$d"
    sed 's/^/       /' "$T/out"
    exit 1
  fi
}
fails_with() { # expected-exit-code command...
  local want=$1 rc=0
  shift
  "$@" || rc=$?
  [[ $rc == "$want" ]] || { echo "expected exit $want, got $rc"; return 1; }
}
pid_of() { sed -n 's/.*"pid":\([0-9]*\).*/\1/p' "$STATE/run.json"; }

(cd "$ROOT" && GOTOOLCHAIN=local go build -o "$T/llama dir/llama-server" ./tests/fakellama)
printf 'not a real model\n' >"$T/models dir/model.gguf"
SETUP=(--model "$T/models dir/model.gguf" --llama-server "$T/llama dir/llama-server"
  --listen 127.0.0.1:18190 --model-url http://127.0.0.1:18198 --lang es --no-experts --non-interactive)

check "setup without model fails with exit 2" fails_with 2 "$S/setup" --build --non-interactive --listen 127.0.0.1:18190
check "setup --build (non-interactive)" "$S/setup" --build "${SETUP[@]}"
check "config written 0600" test "$(stat -c %a "$XDG_CONFIG_HOME/velanovus/local.json")" = 600
check "setup again with same options keeps config" "$S/setup" "${SETUP[@]}"
check "setup with a changed value needs --reconfigure (exit 2)" fails_with 2 "$S/setup" "${SETUP[@]/es/en}"
if command -v python3 >/dev/null; then
  check "ablitera --list-models shows the default model" bash -c "'$S/ablitera' --list-models | grep -q 'Qwen/Qwen3.5-4B'"
  check "ablitera rejects a GGUF model (exit 2)" fails_with 2 "$S/ablitera" --model model.gguf
  check "ablitera rejects --max-kl 0 (exit 2)" fails_with 2 "$S/ablitera" --max-kl 0
  check "ablitera picks a Heretic trial that keeps the model" python3 -I -B "$ROOT/expertos/ablitera/motor.py" --prueba
  check "ablitera accepts a Hugging Face model ID" bash -c "rc=0; out=\$('$S/ablitera' --model Qwen/Qwen3.5-4B 2>&1) || rc=\$?; test \$rc = 1 && grep -q 'no está instalado' <<<\"\$out\""
fi
check "links of the docs and files of the glossary" python3 -B "$ROOT/tests/docs_test.py"
check "the installation assistant (simulated computer)" python3 "$ROOT/tests/asistente_test.py"
check "the terminal agent when the connection is lost" python3 "$ROOT/tests/agente_cli_test.py"
# The one-line installer, with a stand-in release served from disk (no network).
R="$T/release dir" P="$T/release dir/download/v9.9.9/p/velanovus-v9.9.9-linux-amd64"
mkdir -p "$P/scripts" && cp "$S/get.sh" "$S/velanovus" "$P/scripts/" && printf '#!/bin/sh\necho "assistant $*"\n' >"$P/scripts/install" && chmod +x "$P/scripts/install"
tar -C "$R/download/v9.9.9/p" -czf "$R/download/v9.9.9/velanovus-v9.9.9-linux-amd64.tar.gz" velanovus-v9.9.9-linux-amd64
echo "$(printf '0%.0s' {1..64})  velanovus-v9.9.9-linux-amd64.tar.gz" >"$R/download/v9.9.9/SHA256SUMS"
GH="$T/get home"
G=(env HOME="$GH" XDG_DATA_HOME= VELANOVUS_RELEASES="file://${R// /%20}" bash "$S/get.sh" --version v9.9.9)
check "get.sh refuses a download that does not match SHA256SUMS" bash -c "rc=0; ${G[*]@Q} --no-onboard >/dev/null 2>&1 || rc=\$?; test \$rc = 1 && test ! -e '$GH/.local/share/velanovus/app/v9.9.9'"
(cd "$R/download/v9.9.9" && sha256sum velanovus-v9.9.9-linux-amd64.tar.gz >SHA256SUMS)
check "get.sh installs the release and the velanovus command" bash -c "${G[*]@Q} --no-onboard && '$GH/.local/bin/velanovus' help | grep -q update"
check "get.sh adds Velanovus to the applications menu" grep -qx "Exec=\"$GH/.local/bin/velanovus\" app" "$GH/.local/share/applications/velanovus.desktop"
check "get.sh adds ~/.local/bin to PATH in .bashrc once" test "$(grep -c '# velanovus: PATH' "$GH/.bashrc")" = 1
sed -i '/# velanovus: PATH/d' "$GH/.bashrc"
check "get.sh --update leaves PATH as it was" bash -c "${G[*]@Q} --update >/dev/null 2>&1; ! grep -q '# velanovus: PATH' '$GH/.bashrc'"
check "get.sh hands its options to the assistant" bash -c "${G[*]@Q} --yes --preset esencial </dev/null | grep -q 'assistant --yes --preset esencial'"
check "velanovus setup runs the assistant; update with nothing newer stops" bash -c "'$GH/.local/bin/velanovus' setup --dry-run | grep -q 'assistant --dry-run' && HOME='$GH' XDG_DATA_HOME= VELANOVUS_VERSION=v9.9.9 '$GH/.local/bin/velanovus' update | grep -q 'already the newest'"
check "the installer of the .deb runs get.sh and says how to go on" bash -c "env HOME='$GH' LANG=en XDG_DATA_HOME= VELANOVUS_RELEASES='file://${R// /%20}' VELANOVUS_GET='file://${S// /%20}/get.sh' '$ROOT/instalador/velanovus-setup' --version v9.9.9 --no-onboard </dev/null | grep -q '^Done. From now on'"
check "the installer of the .deb fails if the download fails" bash -c "rc=0; env LANG=en VELANOVUS_GET='file://$T/no-such-file' '$ROOT/instalador/velanovus-setup' </dev/null || rc=\$?; test \"\$rc\" -eq 1"
mkdir -p "$T/term" && printf '#!/bin/sh\nprintf "%%s\\n" "$@" >"%s"\n' "$T/term/args" >"$T/term/xdg-terminal-exec" && chmod +x "$T/term/xdg-terminal-exec"
check "the Velanovus icon goes on with an unfinished installation, in a terminal" bash -c "PATH='$T/term':\$PATH VELANOVUS_BIN='$T/none' '$S/velanovus' app </dev/null && grep -qx '$S/install' '$T/term/args'"
check "the Windows installer is ASCII with CRLF line ends" python3 -c "b = open('$ROOT/instalador/Velanovus-Setup.cmd', 'rb').read(); b.decode('ascii'); assert b.count(b'\n') == b.count(b'\r\n') > 20"
check "velanovus rejects an unknown command (exit 2)" fails_with 2 "$S/velanovus" nope
check "setup-ablitera rejects an unknown engine (exit 2)" fails_with 2 "$S/setup-ablitera" --engine nope
check "setup-pentagi --help" "$S/setup-pentagi" --help
check "setup-docker --help" "$S/setup-docker" --help
lanzadores() { # pip launchers moved from .new: "#!PATH" without spaces, "'''exec' \"PATH\"" on line 2 with spaces
  local d=$T/lanz
  mkdir -p "$d/con espacio/x.new/bin" "$d/sin/y.new/bin"
  # shellcheck disable=SC2016 # "$0" "$@" are literal text of the launcher
  printf '#!/bin/sh\n%sexec%s "%s" "$0" "$@"\n' "''"''"'" "'" "$d/con espacio/x.new/bin/python" >"$d/con espacio/x.new/bin/h"
  printf '#!%s\n' "$d/sin/y.new/bin/python" >"$d/sin/y.new/bin/h"
  mv "$d/con espacio/x.new" "$d/con espacio/x" && mv "$d/sin/y.new" "$d/sin/y"
  # shellcheck disable=SC1090 # only the function, taken from the script under test
  source <(sed -n '/^arregla_shebang()/,/^}/p' "$S/setup-ablitera")
  arregla_shebang "$d/con espacio/x" "$d/con espacio/x.new" && arregla_shebang "$d/sin/y" "$d/sin/y.new"
  grep -qF "$d/con espacio/x/bin/python" "$d/con espacio/x/bin/h" && grep -qF "#!$d/sin/y/bin/python" "$d/sin/y/bin/h" && ! grep -rqF ".new/" "$d"
}
check "setup-ablitera fixes pip launchers after the move, also in paths with spaces" lanzadores
check "doctor --configured" "$S/doctor" --configured
touch "$HOME/mmproj.gguf"
check "setup --mmproj stores the projector, doctor sees it, --no-mmproj removes it" bash -c "'$S/setup' ${SETUP[*]@Q} --reconfigure --mmproj '$HOME/mmproj.gguf' >/dev/null && grep -q '\"mmproj\": \"$HOME/mmproj.gguf\"' '$XDG_CONFIG_HOME/velanovus/local.json' && '$S/doctor' --configured | grep -q 'vision projector readable' && '$S/setup' ${SETUP[*]@Q} --reconfigure --no-mmproj >/dev/null && grep -q '\"mmproj\": \"\"' '$XDG_CONFIG_HOME/velanovus/local.json'"
check "setup --tts-model needs --tts-mmproj; both are stored, --no-tts removes them" bash -c "rc=0; '$S/setup' ${SETUP[*]@Q} --reconfigure --tts-model '$HOME/mmproj.gguf' >/dev/null 2>&1 || rc=\$?; test \$rc = 2 && '$S/setup' ${SETUP[*]@Q} --reconfigure --tts-model '$HOME/mmproj.gguf' --tts-mmproj '$HOME/mmproj.gguf' >/dev/null && '$S/doctor' --configured | grep -q 'voice model readable' && '$S/setup' ${SETUP[*]@Q} --reconfigure --no-tts >/dev/null && grep -q '\"tts_model\": \"\"' '$XDG_CONFIG_HOME/velanovus/local.json'"
check "setup --image-engine needs the three model files; all are stored, doctor runs it, --no-images removes them" bash -c "rc=0; '$S/setup' ${SETUP[*]@Q} --reconfigure --image-engine '$ROOT/tests/fakesd' >/dev/null 2>&1 || rc=\$?; test \$rc = 2 && '$S/setup' ${SETUP[*]@Q} --reconfigure --image-engine '$ROOT/tests/fakesd' --image-model '$HOME/mmproj.gguf' --image-vae '$HOME/mmproj.gguf' --image-text-model '$HOME/mmproj.gguf' --image-size 768 >/dev/null && grep -q '\"image_size\": 768' '$XDG_CONFIG_HOME/velanovus/local.json' && '$S/doctor' --configured | grep -q 'image engine runs' && '$S/setup' ${SETUP[*]@Q} --reconfigure --no-images >/dev/null && grep -q '\"image_engine\": \"\"' '$XDG_CONFIG_HOME/velanovus/local.json'"
check "setup --music-engine stores it, doctor runs it, --no-music removes it" bash -c "'$S/setup' ${SETUP[*]@Q} --reconfigure --music-engine '$ROOT/tests/fakesd' >/dev/null && '$S/doctor' --configured | grep -q 'music engine runs' && '$S/setup' ${SETUP[*]@Q} --reconfigure --no-music >/dev/null && grep -q '\"music_engine\": \"\"' '$XDG_CONFIG_HOME/velanovus/local.json'"
check "status before start reports stopped (exit 1)" fails_with 1 "$S/status"

check "start" "$S/start"
check "start again does not duplicate" bash -c "'$S/start' | grep -q 'already running'"
check "status running" "$S/status"
check "velanovus is its own session leader (survives terminal close)" bash -c "test \"\$(ps -o sid= -p $(pid_of) | tr -d ' ')\" = $(pid_of)"
check "listeners only on 127.0.0.1" bash -c "! ss -ltn | grep -E ':(18190|18198)\b' | grep -v '127.0.0.1:'"
check "smoke with hostile proxy variables" env HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 ALL_PROXY=http://127.0.0.1:9 "$S/smoke"
P="$HOME/mi proyecto"; mkdir -p "$P"
agente_aplica() { # a folder not allowed yet: option 2 (asks), a message, apply
  local out; out=$(printf '2\ncrea hola.txt\na\n/salir\n' | "$S/velanovus" agente "$P") &&
    grep -q '+hola desde el agente' <<<"$out" && grep -q 'Listo: creé hola.txt.' <<<"$out" &&
    [[ -f $P/hola.txt ]] && grep -q '"preguntar"' "$XDG_CONFIG_HOME/velanovus/agente.json"
}
agente_deshace() {
  local out; rm -f "$P/hola.txt"
  # velanovus FOLDER = the agent there
  out=$(printf 'crea hola.txt\na\n/deshacer\n' | "$S/velanovus" "$P") && grep -Eq "deshecho|undone" <<<"$out" && [[ ! -e $P/hola.txt ]]
}
agente_continua() { # velanovus -c in the folder: the last saved conversation comes back
  local out; out=$(cd "$P" && printf '/salir\n' | "$S/velanovus" -c) && grep -Eq "(Continúo|Resuming): crea hola.txt" <<<"$out"
}
check "velanovus agente adds the folder, asks with the diff and applies" agente_aplica
check "velanovus FOLDER opens the agent; /deshacer undoes the change" agente_deshace
check "velanovus -c resumes the last conversation of the folder" agente_continua
agente_memoria() { # the terminal keeps its identity, so what it remembers stays between runs
  printf '/memoria on\n/salir\n' | "$S/velanovus" "$P" >/dev/null || return 1
  local out; out=$(printf '/memoria\n/salir\n' | "$S/velanovus" "$P") && grep -Eq "(memoria|memory) on" <<<"$out"
}
check "the terminal agent keeps its memory between runs (/memoria)" agente_memoria
check "velanovus without a terminal shows the help" bash -c "'$S/velanovus' </dev/null | grep -q 'Usage: velanovus'"
check "the agent refuses the whole home folder and says why" bash -c "out=\$(cd '$HOME' && '$S/velanovus' agente </dev/null 2>&1); grep -q 'carpeta de proyecto\\|project folder' <<<\"\$out\""
if [[ -n ${VELANOVUS_TEST_ELECTRON_ZIP:-} && -n ${DISPLAY:-}${WAYLAND_DISPLAY:-} ]]; then   # the zip of scripts/app's pinned Electron
  app_abre() {
    local out; out=$(VELANOVUS_ELECTRON_URL="file://$VELANOVUS_TEST_ELECTRON_ZIP" VELANOVUS_APP_PRUEBA=1 "$S/velanovus" app 2>&1)
    grep -q '"carpetas":"function"' <<<"$out" && grep -q '"avisa":"function"' <<<"$out" && grep -q '"node":"undefined"' <<<"$out" && grep -q '"titulo":"Velanovus' <<<"$out"
  }
  check "velanovus app installs the checked Electron and opens the local page, with the folder picker and without Node" app_abre
else
  echo "[skip] desktop app (needs VELANOVUS_TEST_ELECTRON_ZIP and a display)"
fi
check "model server rejects requests without the ephemeral key" bash -c "test \"\$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' -X POST -H 'Content-Type: application/json' -d '{\"messages\":[{\"role\":\"user\",\"content\":\"x\"}]}' http://127.0.0.1:18198/v1/chat/completions)\" = 401"
key_check() { # the ephemeral key is in llama-server's environment and in nobody's argv
  local child key
  child=$(pgrep -P "$(pid_of)")
  key=$(tr '\0' '\n' <"/proc/$child/environ" | sed -n 's/^LLAMA_API_KEY=//p')
  [[ ${#key} -eq 64 ]] || { echo "key not passed via environment"; return 1; }
  ! pgrep -f -- "$key" >/dev/null
}
check "ephemeral API key only in the child's environment, never in argv" key_check
check "no conversation text in logs" bash -c "! grep -ri -e 'lluvia' -e 'about rain' '$STATE'"
canary() { # a message is stored with its conversation and nowhere else
  local jar="$T/canary.jar" code files out
  curl --noproxy '*' -s -o /dev/null -c "$jar" -X POST http://127.0.0.1:18190/v1/sesion
  out=$(curl --noproxy '*' -sN -b "$jar" -H 'Content-Type: application/json' -d '{"mensaje":"VELANOVUS_CANARY_7351","idioma":"en"}' http://127.0.0.1:18190/v1/chat)
  [[ $out == *'event: fin'* ]] || return 1
  files=$(grep -rl VELANOVUS_CANARY_7351 "$STATE" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME")
  [[ -n $files ]] && ! grep -v '/conversaciones/' <<<"$files" || return 1
  code=$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' -b "$jar" -X DELETE http://127.0.0.1:18190/v1/mis-datos)
  [[ $code == 200 ]] && ! grep -rl VELANOVUS_CANARY_7351 "$STATE" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME"
}
check "a message is only in its conversation file, and deleting it leaves nothing" canary

child=$(pgrep -P "$(pid_of)" || true)
check "llama-server runs as a child of velanovus" test -n "$child"
kill -KILL "$child"
for _ in $(seq 50); do kill -0 "$(pid_of)" 2>/dev/null || break; sleep 0.1; done
check "if llama-server dies, velanovus exits and status fails" fails_with 1 "$S/status"
check "start cleans the stale run.json and recovers" "$S/start"
check "smoke after recovery" "$S/smoke"

vpid=$(pid_of)
kill -KILL "$vpid"
for _ in $(seq 50); do pgrep -f "$T/llama dir/llama-server" >/dev/null || break; sleep 0.1; done
no_model_process() { ! pgrep -f "$T/llama dir/llama-server" >/dev/null; }
check "SIGKILL of velanovus also stops llama-server (no orphans)" no_model_process
check "stop with stale run.json is idempotent" "$S/stop"

check "start" "$S/start"
check "stop" "$S/stop"
check "stop again is idempotent" "$S/stop"
check "ports released" bash -c "! ss -ltn | grep -E ':(18190|18198)\b'"
check "velanovus FOLDER starts Velanovus when it is stopped" bash -c "printf '/salir\\n' | '$S/velanovus' '$P' >/dev/null && '$S/status' >/dev/null && '$S/stop' >/dev/null"

check "reconfigure to a model server that dies at once" "$S/setup" --reconfigure "${SETUP[@]/$T\/llama dir\/llama-server//bin/false}"
check "start fails cleanly (exit 1)" fails_with 1 "$S/start"
no_failed_leftovers() { [[ ! -e $STATE/run.json ]] && ! pgrep -f "$XDG_DATA_HOME/velanovus/bin/velanovus" >/dev/null; }
check "failed start leaves no run.json and no process" no_failed_leftovers
check "unknown key in local.json is rejected (exit 2)" bash -c "sed -i 's/\"language\"/\"languaje\"/' '$XDG_CONFIG_HOME/velanovus/local.json'; rc=0; '$S/start' || rc=\$?; test \$rc = 2"
sed -i 's/"languaje"/"language"/' "$XDG_CONFIG_HOME/velanovus/local.json"

# Velanovus Web: the chat goes to the public API (a stand-in on 18195); the folder agent and files stay here.
python3 -I "$ROOT/tests/web_falso.py" 18195 & webpid=$!
echo vn-prueba >"$T/web-key"
web_chat() {
  local jar=$T/jar-web
  curl --noproxy '*' -s -o /dev/null -c "$jar" -X POST http://127.0.0.1:18190/v1/sesion
  grep -q 'hola nube' <<<"$(curl --noproxy '*' -s -b "$jar" -H 'Content-Type: application/json' -d '{"mensaje":"hola nube"}' http://127.0.0.1:18190/v1/chat)"
}
check "setup --web stores web_api and the key file, without a model" env VELANOVUS_WEB=http://127.0.0.1:18195 "$S/setup" "${SETUP[@]}" --reconfigure --web "$T/web-key"
check "doctor warns that messages leave this computer" bash -c "'$S/doctor' --configured | grep -q 'your messages leave this computer'"
check "start in Velanovus Web" "$S/start"
check "status says Velanovus Web" bash -c "'$S/status' | grep -q 'model:    Velanovus Web'"
check "the chat answers through Velanovus Web" web_chat
check "velanovus agente refuses: files do not leave" bash -c "out=\$(cd '$T' && '$S/agente' </dev/null 2>&1); grep -q 'modo privado\\|private mode' <<<\"\$out\""
check "no local model server in Velanovus Web" bash -c "! ss -ltn | grep -q ':18198\\b'"
check "stop" "$S/stop"
check "setup --private goes back to the local model" bash -c "'$S/setup' ${SETUP[*]@Q} --reconfigure --private >/dev/null && grep -q '\"web_api\": \"\"' '$XDG_CONFIG_HOME/velanovus/local.json' && grep -q '\"manage_model_server\": true' '$XDG_CONFIG_HOME/velanovus/local.json'"
kill "$webpid"
check "setup --lan stores the home network address; --no-lan turns it off" bash -c "c='$XDG_CONFIG_HOME/velanovus/local.json'; '$S/setup' ${SETUP[*]@Q} --reconfigure --lan >/dev/null && grep -q '\"lan_listen\": \"0.0.0.0:8091\"' \"\$c\" && '$S/setup' ${SETUP[*]@Q} --reconfigure --no-lan >/dev/null && grep -q '\"lan_listen\": \"\"' \"\$c\""
check "setup --guardian toggles off, velanovus, and system" bash -c "c='$XDG_CONFIG_HOME/velanovus/local.json'; '$S/setup' ${SETUP[*]@Q} --reconfigure --guardian >/dev/null && grep -q '\"guardian\": \"velanovus\"' \"\$c\" && '$S/setup' ${SETUP[*]@Q} --reconfigure --guardian-system >/dev/null && grep -q '\"guardian\": \"system\"' \"\$c\" && '$S/setup' ${SETUP[*]@Q} --reconfigure --no-guardian >/dev/null && grep -q '\"guardian\": \"off\"' \"\$c\""
check "setup-guardian prepares private rules and IOC files (0700/0600)" bash -c "'$S/setup-guardian' >/dev/null && test -d '$XDG_DATA_HOME/velanovus/data/guardian/rules' && test -f '$XDG_DATA_HOME/velanovus/data/guardian/ioc_sha256.txt' && test \$(stat -c %a '$XDG_DATA_HOME/velanovus/data/guardian/ioc_sha256.txt') = 600"
check "guardian CLI toggles mode, runs quick scan and read-only ALL IN hunt" bash -c "'$S/start' >/dev/null && '$S/guardian' on | grep -q 'velanovus' && '$S/guardian' status | grep -q 'mode:        velanovus' && '$S/guardian' scan | grep -q 'Quick scan finished' && '$S/guardian' hunt --yes --no-ai | grep -q 'ALL IN finished' && '$S/guardian' off | grep -q 'off' && '$S/stop' >/dev/null"

# With the experts: a stand-in venv that points at an installed one, so the test needs no network.
if [[ -n ${VELANOVUS_E2E_WORKER_PYTHON:-} ]]; then
  venv="$XDG_DATA_HOME/velanovus/worker"
  mkdir -p "$venv/bin"
  printf '#!/bin/sh\nexec "%s" "$@"\n' "$VELANOVUS_E2E_WORKER_PYTHON" >"$venv/bin/python"
  chmod +x "$venv/bin/python"
  sha256sum "$ROOT/expertos/requirements.txt" | cut -d' ' -f1 >"$venv/.requirements.sha256"
  EXP=("${SETUP[@]/--no-experts/--reconfigure}")
  check "setup with the experts" "$S/setup" "${EXP[@]}" --python "$VELANOVUS_E2E_WORKER_PYTHON"
  check "doctor sees the experts" bash -c "'$S/doctor' --configured | grep -q 'Python experts ready'"
  check "start with the experts" "$S/start"
  check "status shows them" bash -c "'$S/status' | grep -q 'experts:  ready'"
  check "smoke with an exact calculation" bash -c "'$S/smoke' | grep -q '15% of 840 = 126'"
  wpid() { pgrep -f "$XDG_DATA_HOME/velanovus/expertos/trabajador.py"; }
  wport=$(tr '\0' ' ' <"/proc/$(wpid)/cmdline" | sed -n 's/.*--puerto \([0-9]*\).*/\1/p')
  check "the experts reject calls without the key" bash -c "test \"\$(curl --noproxy '*' -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$wport/salud)\" = 401"
  kill -KILL "$(wpid)"
  check "the experts come back by themselves" bash -c "for _ in \$(seq 60); do '$S/status' | grep -q 'experts:  ready' && exit 0; sleep 0.5; done; exit 1"
  check "smoke after that" "$S/smoke"
  no_experts_left() { "$S/stop" && ! wpid; }
  check "stop leaves no experts running" no_experts_left
  check "experts code removed later by uninstall" test -f "$XDG_DATA_HOME/velanovus/expertos/trabajador.py"
else
  echo "[skip] experts (set VELANOVUS_E2E_WORKER_PYTHON)"
fi

mkdir -p "$XDG_DATA_HOME/velanovus/data" && echo keep >"$XDG_DATA_HOME/velanovus/data/marker"
check "uninstall" "$S/uninstall"
check "binary removed, data and config kept" bash -c "test ! -e '$XDG_DATA_HOME/velanovus/bin/velanovus' && test -f '$XDG_DATA_HOME/velanovus/data/marker' && test -f '$XDG_CONFIG_HOME/velanovus/local.json'"
echo "scripts integration: all $step checks passed"
