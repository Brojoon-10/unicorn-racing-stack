# UNICORN Racing Stack — ROS 2 Jazzy · **SIM-ONLY deploy** (`sim_deploy_ros2`)

A full **F1TENTH autonomous racing stack** on ROS 2 Jazzy — perception → tracking
→ prediction → planning → state machine → control — running against the in-repo
**f1tenth_gym** simulator, with a virtual opponent you spawn and drive from the RViz
pitwall panel.

This branch is the **simulation-only distribution** of the `jazzy` branch. Everything
that only the real car needs is removed, so a fresh install downloads and builds far
less:

| removed (car-only) | why it is safe to drop |
|---|---|
| `state_estimation/` — cartographer, cartographer_ros, particle_filter, kiss_icp | the gym bridge is ground-truth localization (`map → base_link` TF + `/car_state/odom`) |
| `sensor/` — urg_node, vesc (+`vesc_msgs`), transport_drivers, elrs_joy | the gym publishes `/scan`; `simple_mux` drives the gym; keyboard teleop replaces the RC receiver |
| `race_utils/odom_calib`, `TODO/system_identification` | real-car odometry / system-ID tools |
| car launches (`localization`, `mapping`, `vesc_calibration`), `config/CAR`, EKF/PF/cartographer configs | not part of the sim pipeline |
| conda deps: pcl, ceres-solver, boost, protobuf, glog, gflags, lua, cairo, robot_localization, asio | only cartographer / the car EKF / the vesc drivers used them |

The racing stack itself (perception, planners, prediction, state machine, controller,
pitwall, gym, virtual_perception) is **unchanged**. For the real car use the `jazzy`
branch; the ROS 1 stack lives on `ros1`.

Two ways to run it — both give you the same `unicorn` environment:

- **A. conda (RoboStack)** on Linux / macOS → `./setup_conda_sim.sh`
- **B. Docker** (any Linux, or Windows via WSL2) → `.docker/`

## A. conda install (`unicorn` env)

### 1. conda — skip if you already have it

```bash
curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"
bash "Miniforge3-$(uname)-$(uname -m).sh" && exec $SHELL
conda config --set auto_activate_base false
```

### 2. clone (into a colcon workspace)

```bash
mkdir -p ~/unicorn_ws/src && cd ~/unicorn_ws/src
git clone --recursive -b sim_deploy_ros2 https://github.com/Brojoon-10/unicorn-racing-stack.git
cd unicorn-racing-stack
```

Forgot `--recursive`? `git submodule update --init --recursive` (`race_utils/unicorn_gym`
and `race_utils/raycaster`; the setup script also does this). The colcon **workspace
root** is `~/unicorn_ws`.

### 3. install

```bash
./setup_conda_sim.sh
```

One script: creates the `unicorn` conda env (`environment.yml`), registers the
`unicorn` alias in `~/.bashrc` / `~/.zshrc`, installs the pip layer (requirements,
gym core, range_libc, CCMA), swaps in the working `quadprog`, raises the OS socket
buffers for CycloneDDS, and runs `colcon build` (Release).

<details><summary>the same steps by hand</summary>

```bash
git submodule update --init --recursive
conda env create -f environment.yml                                              # conda layer: ROS 2 Jazzy + sim deps
echo "alias unicorn='source $(pwd)/unicorn.sh'" >> ~/.bashrc                      # alias (add to ~/.zshrc too for zsh)
source unicorn.sh                                                                 # enter the env now
pip install -r requirements.txt                                                   # pip layer
pip install -e ./race_utils/unicorn_gym/f1tenth_gym                               # gym core -> f110_gym
pip install --no-build-isolation -e ./race_utils/raycaster/range_libc/pywrapper   # range_libc
pip install "git+https://github.com/ForzaETH/CCMA.git"                            # CCMA (avoidance planners, GP predictor)
pip uninstall -y quadprog && conda install -y --force-reinstall -c conda-forge quadprog=0.1.13   # quadprog swap (must be LAST)
cbuild                                                                            # colcon build (Release)
```
</details>

### 4. run

Open a **new shell**, then:

```bash
unicorn                                                   # conda + CycloneDDS + workspace, all sourced
ros2 launch stack_master sim_race.launch.xml             # full autonomy + virtual opponent (default map ifac_roboracer; map:=f etc.)
```

## B. Docker

```bash
git submodule update --init --recursive
docker compose -f .docker/docker-compose.yml build build        # build the image (= build test)
docker compose -f .docker/docker-compose.yml run --rm smoke     # headless smoke test
xhost +local:                                                   # Linux X11, once per session
docker compose -f .docker/docker-compose.yml run --rm sim       # sim_race + RViz pitwall
docker compose -f .docker/docker-compose.yml run --rm shell     # shell with `unicorn` already entered
```

VS Code: `.devcontainer/sim-docker/` opens this image as a dev container (checkout
mounted live; "Dev Containers: Reopen in Container" -> "UNICORN sim (Docker image)").

Windows: install WSL2 + Ubuntu, then Docker (Engine inside WSL, or Docker Desktop
with WSL integration) and run the commands above inside WSL; WSLg shows RViz as a
normal window. Details: [`.docker/README.md`](.docker/README.md).

## Sim launch files (`stack_master/launch/`)

All sim launches have the simulator baked in — there is no `sim:=` argument.

| launch | what |
|---|---|
| `sim_race.launch.xml map:=<map>` | **everything**: sim_base_system + perception (detect/tracking) + state machine + planners (recovery, start, static + dynamic avoidance) + GP opponent prediction + controller |
| `sim_base_system.launch.xml map:=<map>` | sim_low_level + global raceline + speed/overtaking sectors + Frenet services/odom + lap analyser |
| `sim_low_level.launch.xml map:=<map>` | gym bridge (+ RViz pitwall) + virtual_perception (opponent, static obstacles, scan overlay) + keyboard joy + mux |
| `pitwall.launch.xml` | an extra pitwall RViz + rqt_reconfigure (e.g. on a second machine) |
| `raceline_generator.launch.xml map:=<map>` | build `global_waypoints.json` + sector yamls from an existing map (`<map>.png/.yaml`) |
| `raceline_tuner.launch.xml map:=<map>` | interactively tune an existing raceline (run *instead of* sim_race) |

Common arguments of `sim_race`: `virtual:=true|false` (virtual opponent/obstacle
injection, default true), `ot_planner:=lane_change|sqp`, `vis_lane_change:=false`.

Maps live in `stack_master/maps/<map>/` (`ifac_roboracer` = default, `f`, `map_test`). New maps are made on the
real car (cartographer, `jazzy` branch); copy the map folder here and run
`raceline_generator` if it has no `global_waypoints.json` yet. Optional `sim_spawn.yaml`
(`x`, `y`, `yaw`) in the map folder sets the ego start pose in the sim (otherwise
`config/SIM/sim.yaml` `sx/sy/stheta`); `ifac_roboracer` starts on its first raceline point.

## The `unicorn` environment

Always enter with `unicorn` (sources `unicorn.sh`), never a bare `conda activate`:

- activates the `unicorn` conda env and sets `PYTHONNOUSERSITE=1` (no `~/.local` shadowing);
- selects **CycloneDDS** (`RMW_IMPLEMENTATION` must be set *after* `conda activate`;
  FastDDS busy-spins a core on this many-node graph) with the repo's `cyclonedds.xml`;
  `ROS_DOMAIN_ID` defaults to `1`;
- resets leaked system-ROS variables (a `source /opt/ros/...` in your rc file cannot shadow the env);
- sources the colcon workspace and defines `cbuild [pkgs...]` (colcon build Release +
  re-source), `ros2kill` (kill every ROS 2 process) and `pitwall`.
