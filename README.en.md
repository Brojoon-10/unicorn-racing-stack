# UNICORN Racing Stack — ROS 2 Jazzy simulation deploy (`sim_deploy_ros2`)

[한국어](README.md) | **English**

The F1TENTH autonomous racing stack (perception → tracking → prediction → planning →
state machine → control), packaged **simulation-only** to run straight against the
f1tenth_gym simulator. Virtual opponents and obstacles are placed and driven from the
RViz **pitwall** panel. For the real car use the `jazzy` branch.

Pick one install path — both give you the same `unicorn` environment.

| | for | command |
|---|---|---|
| **A. conda** | native Linux / macOS | `./setup_conda_sim.sh` |
| **B. Docker** | any Linux, Windows (WSL2) | `./setup_docker_sim.sh` |

## Install

<details>
<summary><b>A. conda (<code>unicorn</code> env)</b></summary>

**1. conda** — skip if you already have it.

```bash
curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"
bash "Miniforge3-$(uname)-$(uname -m).sh" && exec $SHELL
conda config --set auto_activate_base false
```

**2. clone** (into a colcon workspace)

```bash
mkdir -p ~/unicorn_ws/src && cd ~/unicorn_ws/src
git clone --recursive -b sim_deploy_ros2 https://github.com/Brojoon-10/unicorn-racing-stack.git
cd unicorn-racing-stack
```

**3. install** — one script: conda env, `unicorn` alias, pip packages, colcon build.

```bash
./setup_conda_sim.sh
```

**4. run** — in a new shell:

```bash
unicorn                                        # enter the env (conda + DDS + workspace)
ros2 launch stack_master sim_race.launch.xml
```

<details>
<summary>the same steps by hand</summary>

```bash
git submodule update --init --recursive
conda env create -f environment.yml
echo "alias unicorn='source $(pwd)/unicorn.sh'" >> ~/.bashrc
source unicorn.sh
pip install -r requirements.txt
pip install -e ./race_utils/unicorn_gym/f1tenth_gym
pip install --no-build-isolation -e ./race_utils/raycaster/range_libc/pywrapper
pip install "git+https://github.com/ForzaETH/CCMA.git"
pip uninstall -y quadprog && conda install -y --force-reinstall -c conda-forge quadprog=0.1.13   # must be last
cbuild
```
</details>
</details>

<details>
<summary><b>B. Docker (one click)</b></summary>

**1. clone** — on Windows, clone **inside** WSL2 Ubuntu (not under `/mnt/c/...`).

```bash
mkdir -p ~/unicorn_ws/src && cd ~/unicorn_ws/src
git clone --recursive -b sim_deploy_ros2 https://github.com/Brojoon-10/unicorn-racing-stack.git
cd unicorn-racing-stack
```

**2. install** — installs Docker if missing (sudo), builds the image, registers the
`unicorn-sim` command. The first build takes 15–20 min.

```bash
./setup_docker_sim.sh            # add --smoke to run the automated test at the end
```

**3. run** — in a new shell:

```bash
unicorn-sim                      # simulator + race stack + RViz pitwall
unicorn-sim f                    # another map
unicorn-sim shell                # shell in the container (unicorn env entered)
unicorn-sim smoke                # headless automated test
unicorn-sim build                # rebuild the image after git pull
```

**Windows**: install WSL2 + Ubuntu and do the above inside WSL; WSLg opens the RViz window.

<details>
<summary>with compose directly</summary>

```bash
docker compose -f .docker/docker-compose.yml build build        # build the image
docker compose -f .docker/docker-compose.yml run --rm smoke     # automated test
xhost +local:                                                   # Linux X11, once per session
docker compose -f .docker/docker-compose.yml run --rm sim       # run the sim (MAP=f for another map)
docker compose -f .docker/docker-compose.yml run --rm shell     # shell
```
</details>

<details>
<summary>VS Code Dev Container</summary>

Opens the same image as a dev container. The source is mounted, so Python / launch /
config edits are live; run `cbuild` after C++ changes.

1. Install the VS Code **WSL** (Windows only) and **Dev Containers** extensions
2. Open the cloned folder (Windows: connect to WSL, then open it)
3. `Dev Containers: Reopen in Container` → **UNICORN sim (Docker image)**
4. In the terminal: `ros2 launch stack_master sim_race.launch.xml`
</details>
</details>

## Usage

### Run

```bash
ros2 launch stack_master sim_race.launch.xml                 # default map ifac_roboracer
ros2 launch stack_master sim_race.launch.xml map:=f          # another map
```

| argument | default | |
|---|---|---|
| `map` | `ifac_roboracer` | folder name in `stack_master/maps/<map>/` |
| `virtual` | `true` | inject the virtual opponent / obstacles (`false` = raw sim lidar) |
| `ot_planner` | `lane_change` | overtaking planner (`lane_change` / `sqp`) |

### Start driving

The car starts stopped. Pick the input in the pitwall panel under **Ego control**, then:

- **Keyboard**: `A` autonomous · `H` manual · arrow keys drive · `Space` stop
- **Joy**: the same switch with gamepad buttons

### Pitwall panel (RViz)

| what | how |
|---|---|
| spawn / move the opponent | **2D Goal Pose** tool in the top toolbar (position + heading) |
| opponent driver | **Manual** / **Path** (follows the raceline) / **FTG** |
| opponent speed | **Opp speed + / −** |
| remove the opponent | **Remove opponent** |
| static obstacles | click with **Publish Point** → **Clear static obstacles** removes all |
| virtual perception injection | **LiDAR Overlay** (drawn into the scan) / **Tracking Merge** (merged into tracking) |
| lidar off (faster sim) | **Ego LiDAR** / **Opp LiDAR** |
| status | **STATE** banner, **Telemetry** feed |

Opponent teleop (Manual): `ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/opp_cmd_vel`

### Maps

Included: `ifac_roboracer` (default), `f`, `map_test` — `stack_master/maps/<map>/`

Add a map:

1. Put `<new>.png` and `<new>.yaml` in `stack_master/maps/<new>/`.
2. Generate the raceline and sectors:
   ```bash
   ros2 launch stack_master raceline_generator.launch.xml map:=<new>
   ```
   This writes `global_waypoints.json`, `speed_scaling.yaml` and `ot_sectors.yaml` into the map folder.
3. `cbuild`, then `ros2 launch stack_master sim_race.launch.xml map:=<new>`

Fine-tune a raceline: `ros2 launch stack_master raceline_tuner.launch.xml map:=<map>` (run instead of `sim_race`)

### Launch files (`stack_master/launch/`)

| launch | what |
|---|---|
| `sim_race.launch.xml` | everything: `sim_base_system` + perception/tracking + state machine + planners + opponent prediction + control |
| `sim_base_system.launch.xml` | `sim_low_level` + raceline + speed/overtaking sectors + Frenet conversion + lap analyser |
| `sim_low_level.launch.xml` | simulator (gym) + RViz pitwall + virtual perception + keyboard input + mux |
| `pitwall.launch.xml` | an extra pitwall RViz + rqt_reconfigure (e.g. on another PC) |
| `raceline_generator.launch.xml` | raceline + sectors from a map |
| `raceline_tuner.launch.xml` | tune a raceline |

### `unicorn` environment commands

| command | |
|---|---|
| `unicorn` | enter the env (always use this, not a bare `conda activate`) |
| `cbuild [pkgs...]` | colcon build (Release) + re-source |
| `ros2kill` | kill every ROS 2 process |
| `pitwall` | launch only the pitwall RViz |

## Acknowledgement

Built on open-source code from
[ForzaETH race_stack](https://github.com/ForzaETH/race_stack),
[f1tenth_gym](https://github.com/f1tenth/f1tenth_gym),
[f1tenth_gym_ros](https://github.com/f1tenth/f1tenth_gym_ros) and
[global_racetrajectory_optimization](https://github.com/TUMFTM/global_racetrajectory_optimization).
