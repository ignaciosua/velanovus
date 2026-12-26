#!/usr/bin/env bash
# Usage: PYTHON=/path/to/python expertos/prueba.sh
# Runs the self-check of the orchestrator and of every program expert (no model needed).
# Experts with a model run only if it is installed (scripts/models).
# ejecuta_codigo needs bubblewrap: it is skipped where bwrap does not work.
# On Windows (Git Bash) the engines simulated with a shell script are skipped: genera_imagen, cancion, modelo_3d.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONPATH=. PYTHONDONTWRITEBYTECODE=1
py=${PYTHON:-python3} mal=0   # every check runs, also after a failure
"$py" orquesta.py | tail -n 1
"$py" modelos.py --prueba 2>/dev/null | tail -n 1
"$py" trabajador.py --prueba | tail -n 1
for m in habilidades internet audio fonetica redes externos/tipo_cambio externos/busca_web externos/acciones externos/wikipedia externos/habla $([[ ${OS:-} == Windows_NT ]] || echo externos/genera_imagen) externos/kit_redes externos/descomprime externos/comprime externos/describe; do "$py" "$m.py" || { echo "FAILED: $m" >&2; mal=1; }; done
export VELANOVUS_INTERNET=1   # only so the experts register: these checks use simulated answers
for m in $("$py" -c "import orquesta as o; print(*[n for n, e in o.registro().items() if e.get('tipo') == 'externo' and n != 'video_monitos' and any(x[0] == '@' for x in o.NECESITA.get(n, []))])" | tr -d '\r'); do
  "$py" "externos/$m.py" || { echo "FAILED: $m" >&2; mal=1; }
done
[[ ${OS:-} == Windows_NT ]] || "$py" externos/modelo_3d.py 2>/dev/null | tail -n 1   # simulated 3D engine
# simulated music engine: needs ffmpeg
if command -v ffmpeg ffprobe >/dev/null; then for m in $([[ ${OS:-} == Windows_NT ]] || echo cancion) video_musical; do "$py" "externos/$m.py" 2>/dev/null || { echo "FAILED: $m" >&2; mal=1; }; done; else echo "skipped: cancion video_musical (need ffmpeg)"; fi
# simulated drawings and voice: only needs the "monitos" download and ffmpeg
if "$py" -c "import modelos, shutil, sys; sys.exit(not (modelos.instalado('monitos') and shutil.which('ffmpeg')))"; then for m in video_monitos banda_monitos; do "$py" externos/$m.py | tail -n 1; done; else echo "skipped: video_monitos banda_monitos (needs scripts/models get monitos, and ffmpeg)"; fi
if "$py" -c "import orquesta, sys; sys.exit(bool(orquesta.faltan('video3d')))"; then "$py" graba3d.py --prueba; else echo "skipped: graba3d (needs Chrome or Chromium, and ffmpeg)"; fi
"$py" externos/crea_documento.py 2>/dev/null
for f in catalogos/[a-z]*.py; do "$py" -m "catalogos.$(basename "$f" .py)" && echo "ok catalog $(basename "$f" .py)"; done
for f in programas/[a-z]*.py; do
  m=$(basename "$f" .py)
  grep -q '__main__' "$f" || continue
  if [[ $m == ejecuta_codigo ]] && ! bwrap --ro-bind / / --unshare-all true 2>/dev/null; then echo "skipped: $m (bwrap)"; continue; fi
  if [[ $m == collatz && ${OS:-} == Windows_NT ]]; then echo "skipped: $m (gcc)"; continue; fi
  "$py" -m "programas.$m" >/dev/null || { echo "FAILED: $m" >&2; mal=1; }
  echo "ok $m"
done
exit "$mal"
