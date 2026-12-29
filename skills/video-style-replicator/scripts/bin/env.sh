# . "$S/bin/env.sh"     the first line of every shell of a film job (S = the skill's scripts folder). It starts no program.
#   ffmpeg / ffprobe go through the gate of this folder (Windows; read the top of ffgate.rs). Elsewhere they stay the installed ones
#   numpy with one buffer per CPU thread promises 0.5 to 1 GB of memory in every small script; with two threads it is 0.05 to 0.1
# PowerShell:  $env:PATH = "$S\bin;$env:PATH"; $env:OPENBLAS_NUM_THREADS = "2"
_vsr="${BASH_SOURCE[0]:-$0}"; _vsr="${_vsr//\\//}"
case "$_vsr" in */*) _vsr="${_vsr%/*}" ;; *) _vsr="." ;; esac
case "$_vsr" in
  [A-Za-z]:/*) _d="${_vsr%%:*}"; _vsr="/${_d,,}${_vsr#*:}" ;;
  /*) ;;
  *) _vsr="$PWD/$_vsr" ;;
esac
case ":$PATH:" in *":$_vsr:"*) ;; *) PATH="$_vsr:$PATH" ;; esac
export PATH OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-2}"
unset _vsr _d
