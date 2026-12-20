#!/usr/bin/env bash
# Usage: curl -fsSL https://raw.githubusercontent.com/ignaciosua/velanovus/main/scripts/get.sh | bash
#        ... | bash -s -- [options for the assistant, e.g. --yes --preset recomendado --accept futo]
#
# Installs Velanovus for your user, without sudo: downloads the newest release from
# GitHub, checks it against its SHA256SUMS, puts it in ~/.local/share/velanovus/app,
# adds the "velanovus" command to ~/.local/bin and opens the guided assistant.
#
#   --version vX.Y.Z   that release instead of the newest (or VELANOVUS_VERSION)
#   --no-onboard       install the program only; run "velanovus setup" later
#   --update           (used by "velanovus update") install the newest and keep what you chose
#   anything else      goes to the assistant (see "velanovus setup --help")
#
# Exit codes: 0 ok, 1 failure, 2 invalid usage.

# Everything is inside main, so a download cut halfway runs nothing.
main() {
  set -euo pipefail
  local repo=ignaciosua/velanovus ver=${VELANOVUS_VERSION:-} onboard=1 update=0 a=() x
  while (($#)); do
    case $1 in
      --version) [[ $# -ge 2 ]] || { echo "error: --version needs a value" >&2; return 2; }; ver=$2; shift ;;
      --no-onboard) onboard=0 ;;
      --update) update=1 ;;
      -h|--help) sed -n '2,/^$/{s/^# \{0,1\}//p}' "${BASH_SOURCE[0]:-/dev/null}" 2>/dev/null || echo "see https://github.com/$repo"; return 0 ;;
      *) a+=("$1") ;;
    esac
    shift
  done
  say() { if [[ -t 1 ]]; then printf '\033[1m==>\033[0m %s\n' "$*"; else printf '==> %s\n' "$*"; fi; }
  die() { printf 'error: %s\n' "$1" >&2; exit "${2:-1}"; }

  [[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || die "Velanovus needs Linux x86_64 (this is $(uname -s) $(uname -m))"
  [[ $(id -u) != 0 ]] || die "run it as your normal user, not as root (it never needs sudo)"
  for x in curl tar sha256sum; do command -v $x >/dev/null || die "$x is required: sudo apt install $x"; done

  local data
  data=${XDG_DATA_HOME:-}; [[ $data == /* ]] || data=$HOME/.local/share
  data=$data/velanovus
  local app=$data/app bin=$HOME/.local/bin
  if [[ -z $ver ]]; then   # the release page redirects to the newest tag; no API, no rate limit
    ver=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "https://github.com/$repo/releases/latest") || die "could not reach GitHub"
    ver=${ver##*/}
  fi
  [[ $ver =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "not a version: $ver" 2
  local old
  old=$(readlink "$app/current" 2>/dev/null || true)

  if [[ $old == "$ver" && -x $app/$ver/scripts/install ]]; then
    ((update)) && { say "Velanovus $ver is already the newest"; return 0; }
    say "Velanovus $ver is already here"
  else
    local f=velanovus-$ver-linux-amd64.tar.gz base=${VELANOVUS_RELEASES:-https://github.com/$repo/releases/download} t
    mkdir -p "$app"
    t=$(mktemp -d "$app/.get.XXXXXX")
    trap 'rm -rf "$t"' EXIT
    say "Downloading Velanovus $ver"
    curl -fL --progress-bar -o "$t/$f" "$base/$ver/$f" || die "download failed: $base/$ver/$f"
    curl -fsSL -o "$t/SHA256SUMS" "$base/$ver/SHA256SUMS" || die "download failed: SHA256SUMS"
    (cd "$t" && grep -E "  $f\$" SHA256SUMS | sha256sum -c --quiet) || die "the download does not match SHA256SUMS; nothing was installed"
    tar -xzf "$t/$f" -C "$t"
    rm -rf "${app:?}/$ver"
    mv "$t/velanovus-$ver-linux-amd64" "$app/$ver"
    rm -rf "${t:?}"; trap - EXIT
  fi
  ln -sfn "$ver" "$app/current"
  mkdir -p "$bin"
  ln -sfn "$app/current/scripts/velanovus" "$bin/velanovus"
  for x in "$app"/v*; do   # keep this version and the one before, to go back by hand if needed
    [[ -d $x && ${x##*/} != "$ver" && ${x##*/} != "$old" ]] && rm -rf "${x:?}"
  done
  say "Installed in $app/$ver; command: $bin/velanovus"
  # shellcheck disable=SC2016 # the line to paste must keep $HOME and $PATH
  case :$PATH: in *:"$bin":*) ;; *) printf '   %s is not in your PATH. Add it with:\n     echo '\''export PATH="$HOME/.local/bin:$PATH"'\'' >> ~/.bashrc\n' "$bin" ;; esac

  if ((update)); then exec "$app/current/scripts/install" --yes "${a[@]}"; fi
  ((onboard)) || { say "Next: velanovus setup"; return 0; }
  if [[ " ${a[*]} " == *" --yes "* ]] || ! (exec </dev/tty) 2>/dev/null; then
    exec "$app/current/scripts/install" "${a[@]}"   # without a terminal the assistant needs --yes and says so
  fi
  exec "$app/current/scripts/install" "${a[@]}" </dev/tty   # curl | bash uses stdin for the script: ask through the terminal
}
main "$@"
