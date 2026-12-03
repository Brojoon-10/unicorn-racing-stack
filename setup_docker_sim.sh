#!/usr/bin/env bash
#
# setup_docker_sim.sh — set up the SIM-ONLY stack in Docker in ONE shot.
#
#   ./setup_docker_sim.sh            # install Docker if needed, build the image, add `unicorn-sim`
#   ./setup_docker_sim.sh --smoke    # same, then run the headless smoke test
#
# Then, in a new shell:
#   unicorn-sim                      # simulator + full race stack + RViz pitwall (map ifac_roboracer)
#   unicorn-sim f                    # another map (stack_master/maps/<map>)
#   unicorn-sim shell | smoke | build
#
# Linux (Ubuntu/Debian/...) or Windows WSL2 (clone INSIDE WSL; WSLg shows RViz).
# What it does, in order:
#   0) git submodules (race_utils/unicorn_gym + race_utils/raycaster)
#   1) Docker Engine + compose plugin via get.docker.com if missing (sudo), start the
#      daemon, add you to the `docker` group (sudo docker is used until you re-login)
#   2) build the image unicorn-sim:jazzy (.docker/Dockerfile = conda env + pip + colcon)
#   3) register `alias unicorn-sim=.../.docker/unicorn-sim` in ~/.bashrc (+ ~/.zshrc)
#   4) optional: headless smoke test (--smoke)
set -eo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"
SMOKE=0
for a in "$@"; do
  case "$a" in
    --smoke) SMOKE=1 ;;
    -h|--help) sed -n 2,20p "$0"; exit 0 ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done

say() { printf '\n\033[1;36m==>\033[0m %s\n' "$*"; }
SUDO=""; [ "$(id -u)" -ne 0 ] && SUDO="sudo"

[ "$(uname -s)" = Linux ] || { echo "ERROR: run this on Linux or inside WSL2 (not Git Bash / macOS)." >&2; exit 1; }
case "$REPO" in /mnt/[a-z]/*)
  echo "WARNING: the repo is on the Windows drive ($REPO)." >&2
  echo "         Clone it inside WSL (e.g. ~/unicorn_ws/src) — CRLF/permissions break the build." >&2 ;;
esac

# --- 0. submodules -------------------------------------------------------------
say "git submodules"
git -C "$REPO" submodule update --init --recursive

# --- 1. Docker -----------------------------------------------------------------
if ! command -v docker >/dev/null 2>&1; then
  say "installing Docker Engine (get.docker.com, needs sudo)"
  command -v curl >/dev/null 2>&1 || { $SUDO apt-get update && $SUDO apt-get install -y curl; }
  curl -fsSL https://get.docker.com | $SUDO sh
fi
if ! $SUDO docker info >/dev/null 2>&1; then
  say "starting the Docker daemon"
  $SUDO systemctl enable --now docker 2>/dev/null || $SUDO service docker start
  for _ in $(seq 20); do $SUDO docker info >/dev/null 2>&1 && break; sleep 1; done
  $SUDO docker info >/dev/null 2>&1 || { echo "ERROR: the Docker daemon is not running." >&2; exit 1; }
fi
$SUDO docker compose version >/dev/null 2>&1 || {
  say "installing the docker compose plugin"
  $SUDO apt-get update && $SUDO apt-get install -y docker-compose-plugin
}
if docker info >/dev/null 2>&1; then
  DOCKER="docker"
else
  DOCKER="$SUDO docker"
  if [ -n "$SUDO" ] && ! id -nG "$USER" | grep -qw docker; then
    say "adding $USER to the docker group (takes effect after re-login / new WSL shell)"
    $SUDO usermod -aG docker "$USER"
  fi
fi

# --- 2. image ------------------------------------------------------------------
say "building image unicorn-sim:jazzy (first time ~15-20 min, then cached)"
$DOCKER compose -f "$REPO/.docker/docker-compose.yml" build build

# --- 3. `unicorn-sim` command ---------------------------------------------------
chmod +x "$REPO/.docker/unicorn-sim"
ALIAS_LINE="alias unicorn-sim='$REPO/.docker/unicorn-sim'"
for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
  if [ "$rc" = "$HOME/.zshrc" ] && ! command -v zsh >/dev/null 2>&1; then continue; fi
  touch "$rc"
  if grep -qF "alias unicorn-sim=" "$rc"; then
    sed -i "\#alias unicorn-sim=#c\\$ALIAS_LINE" "$rc"
  else
    printf '\n# unicorn-racing-stack sim (Docker)\n%s\n' "$ALIAS_LINE" >> "$rc"
  fi
done
# X11 access for RViz on a native Linux desktop (WSLg needs nothing)
if [ -n "$DISPLAY" ] && ! command -v xhost >/dev/null 2>&1 && command -v apt-get >/dev/null 2>&1 \
   && ! grep -qi microsoft /proc/version; then
  $SUDO apt-get install -y x11-xserver-utils >/dev/null 2>&1 || true
fi

# --- 4. smoke --------------------------------------------------------------------
if [ "$SMOKE" = 1 ]; then
  say "headless smoke test"
  $DOCKER compose -f "$REPO/.docker/docker-compose.yml" run --rm smoke
fi

say "done. Open a NEW shell, then:"
echo "    unicorn-sim            # sim + race stack + RViz pitwall (map ifac_roboracer)"
echo "    unicorn-sim f          # another map"
echo "    unicorn-sim shell      # shell inside the image (unicorn env entered)"
echo "    unicorn-sim smoke      # headless end-to-end test"
echo "    unicorn-sim build      # rebuild the image after pulling changes"
