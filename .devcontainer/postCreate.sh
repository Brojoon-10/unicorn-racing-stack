#!/usr/bin/env bash
# First-start setup for the dev container: build the RoboStack `unicorn` env and
# the colcon workspace against the MOUNTED source. Same steps as
# setup_conda_sim.sh (sim-only). Runs once; the env + install/ persist.
set -e
REPO=/ws/src/unicorn-racing-stack
source /opt/conda/etc/profile.d/conda.sh
export PYTHONNOUSERSITE=1

git -C "$REPO" submodule update --init --recursive || true

if ! conda env list | grep -q '/envs/unicorn'; then
  echo "[postCreate] creating conda env 'unicorn' (ROS 2 Jazzy, sim-only deps)…"
  conda env create -f "$REPO/environment.yml"
fi
conda activate unicorn

# pip layer (setup_conda_sim.sh step 4)
pip install -r "$REPO/requirements.txt"
pip install -e "$REPO/race_utils/unicorn_gym/f1tenth_gym"
pip install --no-build-isolation -e "$REPO/race_utils/raycaster/range_libc/pywrapper"
pip install "git+https://github.com/ForzaETH/CCMA.git"

# quadprog: replace the broken PyPI wheel with conda-forge (step 5)
pip uninstall -y quadprog 2>/dev/null || true
conda install -y --force-reinstall -c conda-forge quadprog=0.1.13
python -c 'import quadprog'

# build (ROS_VERSION/ROS_DISTRO defensively set in case activate.d didn't run)
cd /ws
export ROS_VERSION="${ROS_VERSION:-2}" ROS_DISTRO="${ROS_DISTRO:-jazzy}"
colcon build --symlink-install --base-paths src/unicorn-racing-stack \
    --cmake-args -DCMAKE_BUILD_TYPE=Release

grep -qF "unicorn.sh" ~/.bashrc || echo "alias unicorn='source $REPO/unicorn.sh'" >> ~/.bashrc
echo "[postCreate] done. In a new shell:  unicorn  then  ros2 launch stack_master sim_race.launch.xml  (default map ifac_roboracer)"
