#!/usr/bin/env bash
# Container entrypoint: enter the same `unicorn` environment a host install uses
# (conda env + CycloneDDS + ROS domain + colcon workspace), then run the command.
#
#   docker run --rm -it unicorn-sim:jazzy                                    # shell (unicorn env ready)
#   docker run --rm unicorn-sim:jazzy ros2 launch stack_master sim_race.launch.xml   # map:=ifac_roboracer (default)
#
# No `set -u`: RoboStack's activate.d hooks reference unbound vars (CONDA_BUILD).
export CONDA_BUILD="${CONDA_BUILD:-}"
# shellcheck disable=SC1091
source /ws/src/unicorn-racing-stack/unicorn.sh >/dev/null
export RAYCASTER_DIR=/ws/src/unicorn-racing-stack/race_utils/raycaster
exec "$@"
