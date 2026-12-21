# shellcheck shell=bash
# Shared helpers for scripts/*. Sourced, not executed.
set -euo pipefail
umask 077

# shellcheck disable=SC2034 # used by the scripts that source this file
VN_ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)

xdg_base() { # $1 = variable name, $2 = fallback under $HOME
  local v=${!1:-}
  if [[ $v == /* ]]; then printf '%s' "$v"; else printf '%s' "$HOME/$2"; fi
}
DATA_HOME="$(xdg_base XDG_DATA_HOME .local/share)/velanovus"
STATE_DIR="$(xdg_base XDG_STATE_HOME .local/state)/velanovus"
CONFIG_PATH=${VELANOVUS_CONFIG:-"$(xdg_base XDG_CONFIG_HOME .config)/velanovus/local.json"}
VN_BIN=${VELANOVUS_BIN:-"$DATA_HOME/bin/velanovus"}
RUN_JSON="$STATE_DIR/run.json"
# shellcheck disable=SC2034
API_LOG="$STATE_DIR/api.log"

# Exit codes: 0 ok, 1 operational/test failure, 2 usage or invalid configuration.
die() { printf 'error: %s\n' "$1" >&2; exit "${2:-1}"; }

need_bin() {
  [[ -x $VN_BIN ]] || die "velanovus is not installed at $VN_BIN. Run ./scripts/setup first." 1
}

vcurl() { curl --noproxy '*' -sS --max-time "${CURL_TIMEOUT:-10}" "$@"; }

# load_config sets CFG_<key> for every config key, plus CFG_state_dir and CFG_config_path.
# Values come from `velanovus -config-values` as key=value lines; nothing is eval'd.
load_config() {
  local out k v
  out=$("$VN_BIN" -config "$CONFIG_PATH" -config-values) || exit 2
  while IFS='=' read -r k v; do
    [[ $k =~ ^[a-z_]+$ ]] || continue
    printf -v "CFG_$k" '%s' "$v"
  done <<<"$out"
}

port_of() { printf '%s' "${1##*:}" | tr -dc '0-9'; }

port_in_use() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

# Process identity: PID + start time (field 22 of /proc/<pid>/stat) + executable.
proc_start() {
  local s
  s=$(cat "/proc/$1/stat" 2>/dev/null) || return 1
  s=${s##*) }
  # shellcheck disable=SC2086 # intentional word splitting of the stat fields
  set -- $s
  printf '%s' "${20}"
}
proc_exe() {
  local e
  e=$(readlink "/proc/$1/exe" 2>/dev/null) || return 1
  printf '%s' "${e% (deleted)}"
}

write_run() { # pid start exe
  local tmp="$RUN_JSON.tmp"
  printf '{"pid":%s,"start_time":"%s","exe":"%s"}\n' "$1" "$2" "$3" >"$tmp"
  mv -f "$tmp" "$RUN_JSON"
}

read_run() {
  [[ -f $RUN_JSON ]] || return 1
  RUN_PID=$(sed -n 's/.*"pid":\([0-9][0-9]*\).*/\1/p' "$RUN_JSON")
  RUN_START=$(sed -n 's/.*"start_time":"\([0-9]*\)".*/\1/p' "$RUN_JSON")
  RUN_EXE=$(sed -n 's/.*"exe":"\([^"]*\)".*/\1/p' "$RUN_JSON")
  [[ -n $RUN_PID && -n $RUN_START && -n $RUN_EXE ]]
}

# running_verified succeeds only if run.json names a live process that is still ours.
running_verified() {
  read_run || return 1
  [[ "$(proc_start "$RUN_PID" || true)" == "$RUN_START" && "$(proc_exe "$RUN_PID" || true)" == "$RUN_EXE" ]]
}

docker_env() { # Velanovus's rootless Docker (scripts/setup-docker), if installed: its CLI, Compose and socket
  DOCKER_SOCK="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/velanovus-docker.sock"
  if [[ -x $DATA_HOME/docker/bin/docker ]]; then
    export PATH="$DATA_HOME/docker/bin:$PATH" DOCKER_HOST="unix://$DOCKER_SOCK" DOCKER_CONFIG="$DATA_HOME/docker/cli"
  fi
}
help_from_header() { sed -n '2,/^$/{s/^# \{0,1\}//p}' "$0"; }
