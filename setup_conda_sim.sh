#!/usr/bin/env bash
#
# setup_conda_sim.sh — set up the SIM-ONLY unicorn-racing-stack in ONE shot.
#
#   conda activate base      # (or have conda/mamba on PATH — see README "Get started")
#   ./setup_conda_sim.sh     # creates the 'unicorn' env, installs deps, builds the sim stack
#
# This is the sim_deploy_ros2 branch: there are no sensor drivers, no
# cartographer / particle_filter / kiss_icp, so there is nothing to COLCON_IGNORE
# and the conda env skips every car-only dependency (pcl, ceres, boost, ...).
#
# Cross-platform: works from bash OR zsh (it always re-execs under bash), and it
# registers the 'unicorn' alias into BOTH ~/.bashrc and ~/.zshrc.
#
# What it does, in order:
#   0) git submodules (race_utils/unicorn_gym + race_utils/raycaster)
#   1) conda env create -f environment.yml          -> env 'unicorn' (ROS 2 Jazzy)
#   2) register `alias unicorn='source .../unicorn.sh'` in ~/.bashrc + ~/.zshrc
#   3) pip layer under the env (requirements, gym core, range_libc, CCMA)
#   4) swap the broken quadprog PyPI wheel for the conda-forge build
#   5) raise OS socket buffers for CycloneDDS (idempotent, sudo, non-fatal)
#   6) colcon build (Release)

# No `-u` (nounset): conda re-runs the env's activate.d hooks after every
# `conda activate`/`conda install`, and RoboStack's hooks reference unbound vars
# (e.g. CONDA_BUILD), which would abort the script. We still get -e and pipefail.
set -eo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]:-$0}")" && pwd)"   # .../src/unicorn-racing-stack
WS="$(cd "$REPO/../.." && pwd)"                            # colcon workspace root
ENV_NAME="unicorn"

say() { printf '\n\033[1;36m==>\033[0m %s\n' "$*"; }

# --- 0. sanity + submodules --------------------------------------------------
command -v conda >/dev/null 2>&1 || {
  echo "ERROR: conda/mamba not found on PATH." >&2
  echo "       Install Miniforge first — see the README 'Get started' section." >&2
  exit 1
}
if [ "$(basename "$(dirname "$REPO")")" != "src" ]; then
  echo "WARNING: expected this repo at <ws>/src/$(basename "$REPO"); the colcon" >&2
  echo "         workspace root is taken as $WS" >&2
fi
if [ -d "$REPO/.git" ] || [ -f "$REPO/.git" ]; then
  say "git submodules (unicorn_gym + raycaster)…"
  git -C "$REPO" submodule update --init --recursive
fi
for sm in race_utils/unicorn_gym/f1tenth_gym race_utils/raycaster/range_libc/pywrapper; do
  [ -d "$REPO/$sm" ] || { echo "ERROR: $sm missing — clone with --recursive (or run: git submodule update --init --recursive)" >&2; exit 1; }
done
source "$(conda info --base)/etc/profile.d/conda.sh"

# --- 1. conda env (ROS 2 Jazzy + toolchain + pinned libs) --------------------
if conda env list | awk '{print $1}' | grep -qxF "$ENV_NAME"; then
  say "conda env '$ENV_NAME' already exists — skipping create (run 'conda env update -f environment.yml' to refresh)"
else
  say "creating conda env '$ENV_NAME' from environment.yml (ROS 2 Jazzy, sim-only deps)…"
  conda env create -f "$REPO/environment.yml"
fi

# --- 2. register the 'unicorn' alias in bash AND zsh -------------------------
ALIAS_LINE="alias unicorn='source $REPO/unicorn.sh'"
for rc in "$HOME/.bashrc" "$HOME/.zshrc"; do
  # Only touch a zshrc if zsh is actually installed; always do bash.
  if [ "$rc" = "$HOME/.zshrc" ] && ! command -v zsh >/dev/null 2>&1; then
    continue
  fi
  touch "$rc"
  if grep -qF "source $REPO/unicorn.sh" "$rc"; then
    say "alias already in $(basename "$rc") — leaving it"
  else
    printf '\n# unicorn-racing-stack: enter the dev env with `unicorn`\n%s\n' "$ALIAS_LINE" >> "$rc"
    say "added 'unicorn' alias to $(basename "$rc")"
  fi
done

# --- 3. enter the env (with PYTHONNOUSERSITE so ~/.local can't shadow it) -----
conda activate "$ENV_NAME"
export PYTHONNOUSERSITE=1

# --- 4. pip layer ------------------------------------------------------------
say "pip: requirements + editable gym core + range_libc + CCMA…"
cd "$REPO"
pip install -r requirements.txt
pip install -e ./race_utils/unicorn_gym/f1tenth_gym                             # gym core -> f110_gym
pip install --no-build-isolation -e ./race_utils/raycaster/range_libc/pywrapper # range_libc
pip install "git+https://github.com/ForzaETH/CCMA.git"                          # CCMA smoothing (avoidance planners + GP predictor)

# --- 4b. numpy — macOS only: swap the PyPI wheel for the conda-forge build ----
# The pip layer above pulls the PyPI numpy wheel, which on macOS links Apple's
# Accelerate BLAS and crashes at import. Re-assert the conda-forge build. No-op on
# Linux. MUST run before the quadprog import test (quadprog imports numpy).
if [ "$(uname)" = "Darwin" ]; then
  say "macOS: restoring conda-forge numpy (pip pulled the Accelerate-linked PyPI wheel)…"
  pip uninstall -y numpy 2>/dev/null || true
  conda install -y --force-reinstall -c conda-forge "numpy=2.4"
  python -c "import numpy" || { echo "ERROR: numpy still broken after conda-forge reinstall" >&2; exit 1; }
fi

# --- 5. quadprog — swap the broken PyPI wheel (MUST be after step 4) ---------
# trajectory_planning_helpers re-pulls quadprog==0.1.7, whose wheel crashes the
# state machine at import; the conda-forge build is correct + API-compatible.
# --force-reinstall is REQUIRED (a plain install can report "already installed"
# over a ghost install). Verify the import and hard-fail if it is still broken:
# otherwise gb_optimizer dies at runtime and the whole raceline chain goes down.
say "swapping quadprog wheel for the conda-forge build…"
pip uninstall -y quadprog 2>/dev/null || true
conda install -y --force-reinstall -c conda-forge quadprog=0.1.13
if ! python -c "import quadprog" 2>/dev/null; then
  say "quadprog still not importable after install — clean reinstall…"
  conda remove -y --force quadprog 2>/dev/null || true
  pip uninstall -y quadprog 2>/dev/null || true
  conda install -y --force-reinstall -c conda-forge quadprog=0.1.13
  python -c "import quadprog" || { echo "ERROR: quadprog import still failing after reinstall" >&2; exit 1; }
fi
say "quadprog OK -> $(python -c 'import quadprog; print(quadprog.__file__)')"

# --- 6. OS socket buffers (so CycloneDDS can take the 10 MB cyclonedds.xml asks
#        for; the kernel default ~212 KB caps it otherwise). Idempotent. Needs
#        sudo; never fatal. -------------------------------------------------------
SOCKBUF_TARGET=26214400   # 25 MiB
case "$(uname)" in
  Linux)
    cur=$(sysctl -n net.core.rmem_max 2>/dev/null || echo 0)
    if [ "${cur:-0}" -ge "$SOCKBUF_TARGET" ]; then
      say "socket buffers already >= ${SOCKBUF_TARGET} (rmem_max=${cur}) — skipping"
    else
      say "raising net.core.r/wmem_max to ${SOCKBUF_TARGET} via /etc/sysctl.conf (sudo)…"
      { printf 'net.core.rmem_max=%s\nnet.core.wmem_max=%s\n' "$SOCKBUF_TARGET" "$SOCKBUF_TARGET" \
          | sudo tee -a /etc/sysctl.conf >/dev/null && sudo sysctl -p >/dev/null; } \
        || echo "  (skipped: no sudo / sysctl failed — DDS still works, just smaller buffers)"
    fi
    ;;
  Darwin)
    cur=$(sysctl -n kern.ipc.maxsockbuf 2>/dev/null || echo 0)
    if [ "${cur:-0}" -ge "$SOCKBUF_TARGET" ]; then
      say "macOS kern.ipc.maxsockbuf already >= ${SOCKBUF_TARGET} (${cur}) — skipping"
    else
      say "raising kern.ipc.maxsockbuf to ${SOCKBUF_TARGET} (sudo, this session only)…"
      sudo sysctl -w kern.ipc.maxsockbuf=$SOCKBUF_TARGET >/dev/null \
        || echo "  (skipped: no sudo — DDS still works, just smaller buffers)"
    fi
    ;;
esac

# --- 7. build ----------------------------------------------------------------
# Build in a CLEAN, isolated environment so a system ROS the caller's ~/.bashrc
# sourced (e.g. `source /opt/ros/noetic/setup.bash`) cannot leak into the build
# (colcon would bake /opt/ros/<distro> into install/setup.bash). Start from
# `env -i` and let conda build the env fresh.
say "colcon build (Release, in isolated env)…"
CONDA_BASE="$(conda info --base)"
env -i HOME="$HOME" USER="${USER:-$(id -un)}" TERM="${TERM:-xterm}" \
       PATH="/usr/bin:/bin" \
  bash -c '
    set -eo pipefail
    source "'"$CONDA_BASE"'/etc/profile.d/conda.sh"
    conda activate "'"$ENV_NAME"'"
    export PYTHONNOUSERSITE=1
    cd "'"$WS"'" && colcon build --symlink-install \
        --base-paths "src/'"$(basename "$REPO")"'" \
        --cmake-args -DCMAKE_BUILD_TYPE=Release
  '

say "done. Open a NEW shell (or 'source ~/.bashrc') then run:  unicorn"
echo "    ros2 launch stack_master sim_race.launch.xml        # default map ifac_roboracer"
