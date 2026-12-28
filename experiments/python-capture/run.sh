#!/bin/sh
# run.sh PROJECT_DIR SCENARIO.py OUT_DIR
# Runs a scenario against a GTK 4 Python app: private HOME, private X server, no network.
# Needs: bwrap, xvfb-run, dbus-run-session, ImageMagick `import`, PyGObject.
set -eu
[ $# -eq 3 ] || { echo "usage: $0 PROJECT_DIR SCENARIO.py OUT_DIR" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
project=$(cd "$1" && pwd)
scenario=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
mkdir -p "$3"
out=$(cd "$3" && pwd)
box=$(mktemp -d)
trap 'rm -rf "$box"' EXIT
mkdir -p "$box/home/.run" "$box/app" "$box/capture" "$box/out"
chmod 700 "$box/home/.run"

# The real /home is replaced, so the app cannot read or change the user's files
# and no real user name shows up in a path on a screenshot.
timeout "${CAPTURE_TIMEOUT:-90}" bwrap \
  --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs /run/user \
  --bind "$box" /home --bind "$box/home" /home/player \
  --ro-bind "$project" /home/app --ro-bind "$here" /home/capture \
  --ro-bind "$scenario" /home/scenario.py --bind "$out" /home/out \
  --unshare-net --unshare-pid --die-with-parent --clearenv \
  --setenv PATH /usr/bin:/bin --setenv HOME /home/player --setenv USER player \
  --setenv XDG_RUNTIME_DIR /home/player/.run --setenv LANG C.UTF-8 --setenv LANGUAGE en \
  --setenv GDK_BACKEND x11 --setenv GSK_RENDERER cairo --setenv LIBGL_ALWAYS_SOFTWARE 1 \
  --setenv GTK_A11Y none --setenv PYTHONPATH /home/app:/home/capture --setenv PYTHONDONTWRITEBYTECODE 1 \
  --setenv CAPTURE_OUT /home/out --chdir /home/app \
  xvfb-run -a -s "-screen 0 ${CAPTURE_SCREEN:-1200x850x24}" \
  dbus-run-session -- python3 /home/scenario.py
