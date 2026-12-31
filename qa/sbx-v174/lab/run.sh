#!/usr/bin/env bash
# Requires private Linux training binaries. All results go outside Git.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
run_pair() {
    nice -n 8 "$PY" -B "$here/tour.py" "$@" "${WORKERS:-1}"
}
run_pair aa1 control orig,press 0 1 120
case "${1:-full}" in
  check) exit 0 ;;
  full) ;;
  *) echo 'Choose check or full' >&2; exit 2 ;;
esac
run_pair longA mroute orig,press 2 4 240
run_pair staffA mroute jan-maul,jan-sariss 2 2 210
run_pair longB mroute press,orig 2 4 240
staff=mara-maul,mara-sariss,red-maul,red-sariss
run_pair staffB mroute "$staff" 2 1 210
run_pair probeA mroute jan-maul,jan-sariss 2 2 210
run_pair probeB mroute "$staff" 2 1 210
