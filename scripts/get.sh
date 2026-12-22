#!/usr/bin/env bash
# Usage: curl -fsSL https://velanovus.com/install | bash
#        ... | bash -s -- [options for the assistant, e.g. --yes --preset recomendado --accept futo]
#
# Installs Velanovus for your user, from scratch and without sudo: downloads the newest
# release from GitHub and checks it against its SHA256SUMS, brings its own Python if this
# computer has none that works, adds the "velanovus" command and opens the guided assistant.
#
#   --version vX.Y.Z   that release instead of the newest (or VELANOVUS_VERSION)
#                      (VELANOVUS_RELEASES: another releases page, with /latest and /download/VERSION/, for tests)
#   --no-onboard       install the program only; run "velanovus setup" later
#   --no-modify-path   do not add ~/.local/bin to PATH in ~/.bashrc and ~/.zshrc
#   --update           (used by "velanovus update") install the newest and keep what you chose
#   anything else      goes to the assistant (see "velanovus setup --help")
#
# Exit codes: 0 ok, 1 failure, 2 invalid usage.

# Everything is inside main, so a download cut halfway runs nothing.
main() {
  set -euo pipefail
  local repo=ignaciosua/velanovus ver=${VELANOVUS_VERSION:-} onboard=1 update=0 ruta=1 a=() x
  while (($#)); do
    case $1 in
      --version) [[ $# -ge 2 ]] || { echo "error: --version needs a value" >&2; return 2; }; ver=$2; shift ;;
      --no-onboard) onboard=0 ;;
      --no-modify-path) ruta=0 ;;
      --update) update=1 ruta=0 ;;   # an update leaves PATH as you had it
      -h|--help) sed -n '2,/^$/{s/^# \{0,1\}//p}' "${BASH_SOURCE[0]:-/dev/null}" 2>/dev/null || echo "see https://github.com/$repo"; return 0 ;;
      *) a+=("$1") ;;
    esac
    shift
  done
  local es=0
  [[ ${LC_ALL:-${LC_MESSAGES:-${LANG:-}}} == es* || " ${a[*]} " == *" --lang es "* ]] && es=1
  [[ " ${a[*]} " == *" --lang en "* ]] && es=0
  t() { if ((es)); then printf '%s' "$1"; else printf '%s' "$2"; fi; }
  say() { if [[ -t 1 ]]; then printf '\033[1m==>\033[0m %s\n' "$*"; else printf '==> %s\n' "$*"; fi; }
  die() { printf 'error: %s\n' "$1" >&2; exit "${2:-1}"; }

  case $(uname -s)/$(uname -m) in
    Linux/x86_64) ;;
    Darwin/*) die "$(t "Velanovus todavía no funciona en macOS: por ahora solo en Linux x86_64." "Velanovus does not run on macOS yet: for now only on Linux x86_64.")" ;;
    MINGW*|MSYS*|CYGWIN*) die "$(t "en Windows, abre PowerShell y corre:" "on Windows, open PowerShell and run:") irm https://raw.githubusercontent.com/$repo/main/scripts/get.ps1 | iex" ;;
    *) die "$(t "Velanovus necesita Linux x86_64 (esto es" "Velanovus needs Linux x86_64 (this is") $(uname -s) $(uname -m))" ;;
  esac
  [[ $(id -u) != 0 ]] || die "$(t "córrelo como tu usuario normal, no como root (nunca necesita sudo)" "run it as your normal user, not as root (it never needs sudo)")"
  local falta=() pm
  for x in curl tar sha256sum; do command -v $x >/dev/null || falta+=("$x"); done
  if ((${#falta[@]})); then   # the install command of this distribution
    pm="sudo apt install"; command -v dnf >/dev/null && pm="sudo dnf install"; command -v pacman >/dev/null && pm="sudo pacman -S"; command -v zypper >/dev/null && pm="sudo zypper install"
    falta=("${falta[@]/sha256sum/coreutils}")
    die "$(t "falta ${falta[*]}. Instálalo y vuelve a correr el comando:" "${falta[*]} is required. Install it and run the command again:")
  $pm ${falta[*]}
  curl -fsSL https://velanovus.com/install | bash"
  fi

  local data
  data=${XDG_DATA_HOME:-}; [[ $data == /* ]] || data=$HOME/.local/share
  data=$data/velanovus
  local app=$data/app bin=$HOME/.local/bin tmp=""
  local rel=${VELANOVUS_RELEASES:-https://github.com/$repo/releases}   # another releases page, for tests; the server's update notice uses the same
  trap 'rm -rf "${tmp:-/nonexistent}"' EXIT
  if [[ -z $ver ]]; then   # the release page redirects to the newest tag; no API, no rate limit
    ver=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "$rel/latest") || die "$(t "no pude conectar con GitHub" "could not reach GitHub")"
    ver=${ver##*/}
  fi
  [[ $ver =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "not a version: $ver" 2
  local old
  old=$(readlink "$app/current" 2>/dev/null || true)
  mkdir -p "$app"

  if [[ $old == "$ver" && -x $app/$ver/scripts/install ]]; then
    ((update)) && { say "$(t "Velanovus $ver ya es la más nueva" "Velanovus $ver is already the newest")"; return 0; }
  else
    local f=velanovus-$ver-linux-amd64.tar.gz base=$rel/download
    tmp=$(mktemp -d "$app/.get.XXXXXX")
    say "$(t "Descargando Velanovus $ver" "Downloading Velanovus $ver")"
    curl -fL --progress-bar -o "$tmp/$f" "$base/$ver/$f" || die "$(t "falló la descarga" "download failed"): $base/$ver/$f"
    curl -fsSL -o "$tmp/SHA256SUMS" "$base/$ver/SHA256SUMS" || die "$(t "falló la descarga" "download failed"): SHA256SUMS"
    (cd "$tmp" && grep -E "  $f\$" SHA256SUMS | sha256sum -c --quiet) || die "$(t "la descarga no coincide con SHA256SUMS; no se instaló nada" "the download does not match SHA256SUMS; nothing was installed")"
    tar -xzf "$tmp/$f" -C "$tmp"
    rm -rf "${app:?}/$ver"
    mv "$tmp/velanovus-$ver-linux-amd64" "$app/$ver"
    rm -rf "${tmp:?}"
  fi
  ln -sfn "$ver" "$app/current"
  mkdir -p "$bin"
  ln -sfn "$app/current/scripts/velanovus" "$bin/velanovus"
  # In the applications menu: the desktop app (velanovus app starts Velanovus and downloads Electron the first time).
  local apps=${XDG_DATA_HOME:-}; [[ $apps == /* ]] || apps=$HOME/.local/share
  mkdir -p "$apps/applications"
  printf '[Desktop Entry]\nType=Application\nName=Velanovus\nComment=%s\nExec="%s" app\nStartupWMClass=Velanovus\nIcon=%s\nTerminal=false\nCategories=Utility;\n' \
    "$(t "Asistente local y privado" "Local, private assistant")" "$bin/velanovus" "$app/current/icono.png" >"$apps/applications/velanovus.desktop"
  for x in "$app"/v*; do   # keep this version and the one before, to go back by hand if needed
    [[ -d $x && ${x##*/} != "$ver" && ${x##*/} != "$old" ]] && rm -rf "${x:?}"
  done

  # Python 3.12-3.14 with venv. If there is none, a private one only for Velanovus: python-build-standalone, pinned.
  okpy() { "$1" -I -c 'import sys, venv, ensurepip; sys.exit(not (3, 12) <= sys.version_info[:2] <= (3, 14))' >/dev/null 2>&1; }
  local p=""
  for x in python3 python3.13 python3.12 python3.14; do command -v $x >/dev/null && okpy "$(command -v $x)" && { p=$x; break; }; done
  if [[ -z $p ]] && ! okpy "$data/python/bin/python3"; then
    local pv=cpython-3.13.18+20261215-x86_64-unknown-linux-gnu-install_only.tar.gz pr=20261215
    local ps=f047c0214cc4e037b2189b0d48be9e499bb51d8342fe981d4584b2e1414f9740
    tmp=$(mktemp -d "$app/.get.XXXXXX")
    say "$(t "No hay un Python 3.12-3.14 con venv: descargo uno propio para Velanovus (65 MiB, python-build-standalone)" "No Python 3.12-3.14 with venv here: downloading a private one for Velanovus (65 MiB, python-build-standalone)")"
    curl -fL --progress-bar -o "$tmp/py.tgz" "https://github.com/astral-sh/python-build-standalone/releases/download/$pr/${pv/+/%2B}" || die "$(t "falló la descarga de Python" "the Python download failed")"
    echo "$ps  $tmp/py.tgz" | sha256sum -c --quiet || die "$(t "el Python descargado no coincide con su SHA-256" "the downloaded Python does not match its SHA-256")"
    tar -xzf "$tmp/py.tgz" -C "$tmp"
    rm -rf "${data:?}/python"
    mv "$tmp/python" "$data/python"
    rm -rf "${tmp:?}"
  fi
  say "$(t "Instalado: $app/$ver" "Installed: $app/$ver")"

  case :$PATH: in *:"$bin":*) ;; *)
    if ((ruta)); then   # new terminals find "velanovus"; this one is a child of curl | bash and cannot be changed
      for x in "$HOME/.bashrc" "$HOME/.zshrc"; do
        [[ $x == */.bashrc || -f $x ]] || continue
        # shellcheck disable=SC2016 # the line must keep $HOME and $PATH for the shell to expand
        grep -qs '# velanovus: PATH' "$x" || printf '\nexport PATH="$HOME/.local/bin:$PATH"  # velanovus: PATH\n' >>"$x"
      done
      say "$(t "Agregué ~/.local/bin al PATH en ~/.bashrc (y ~/.zshrc si existe); vale en las terminales nuevas" "Added ~/.local/bin to PATH in ~/.bashrc (and ~/.zshrc if it exists); new terminals will have it")"
    else
      say "$(t "$bin no está en tu PATH: usa $bin/velanovus" "$bin is not in your PATH: use $bin/velanovus")"
    fi ;;
  esac

  if ((update)); then exec "$app/current/scripts/install" --yes "${a[@]}"; fi
  ((onboard)) || { say "$(t "Siguiente: velanovus setup" "Next: velanovus setup")"; return 0; }
  if [[ " ${a[*]} " == *" --yes "* ]] || ! (exec </dev/tty) 2>/dev/null; then
    exec "$app/current/scripts/install" "${a[@]}"   # without a terminal the assistant needs --yes and says so
  fi
  exec "$app/current/scripts/install" "${a[@]}" </dev/tty   # curl | bash uses stdin for the script: ask through the terminal
}
main "$@"
