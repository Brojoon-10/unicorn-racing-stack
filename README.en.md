# UNICORN Racing Stack — ROS 2 Jazzy simulation deploy (`sim_deploy_ros2`)

[한국어](README.md) | **English**

The F1TENTH autonomous racing stack (perception → tracking → prediction → planning →
state machine → control), packaged **simulation-only** to run straight against the
f1tenth_gym simulator. Virtual opponents and obstacles are placed and driven from the
RViz **pitwall** panel. For the real car use the `jazzy` branch.

Pick one install path — both give you the same `unicorn` environment.

| | for | command |
|---|---|---|
| **A. Docker** | Linux / Windows | VS Code `Reopen in Container` |
| **B. conda** | native Linux / macOS | `./setup_conda_sim.sh` |

## Install

<details>
<summary><b>A. Docker (VS Code Dev Container)</b></summary>

**0. prerequisites (once)**

Windows — install in this order, all with the default options.

1. [Git](https://git-scm.com/download/win)
2. [Docker Desktop](https://www.docker.com/products/docker-desktop/) → start it → accept the terms.
   Ready when it shows **Engine running** at the bottom left (reboot if the installer asks).
   Docker Desktop turns on WSL 2 by itself.
3. [VS Code](https://code.visualstudio.com/) → Extensions tab (`Ctrl+Shift+X`) → search **Dev Containers** (Microsoft) → Install
4. If VS Code was already open **before** Docker Desktop was installed: **File → Exit** (closes every window) and start it again
   (otherwise VS Code cannot find docker and the image pull fails)

Linux — [Docker Engine](https://docs.docker.com/engine/install/) (add your user to the `docker` group), [VS Code](https://code.visualstudio.com/) + the **Dev Containers** extension.

**1. clone — where**

Any folder, e.g. `C:\Users\<name>\repos` (better not a OneDrive-synced Desktop/Documents folder).
Open a terminal there (PowerShell on Windows):

```bash
git clone --recursive -b sim_deploy_ros2 https://github.com/Brojoon-10/unicorn-racing-stack.git
```

→ this creates `unicorn-racing-stack`. **That is the folder to open in VS Code** (the one that contains `.devcontainer`).

**2. open in the container**

1. VS Code → **File → Open Folder** → the `unicorn-racing-stack` folder above (this folder, not its parent or a subfolder)
2. `Ctrl+Shift+P` → **Dev Containers: Reopen in Container**
   (or click "Reopen in Container" if VS Code offers it at the bottom right)
3. pick **UNICORN sim (Windows)** on Windows, **UNICORN sim (Linux)** on Linux
4. the first time it builds the image (15-20 min); **show log** in the bottom-right notification shows the progress.
   When done, the bottom left shows `Dev Container: UNICORN sim (...)`.

- Next time: open the same folder and do step 2 — it starts at once, no rebuild.
- If "No Python found … install uv" pops up, click **Cancel** (it appears before the extension finds the env; harmless).
- Windows: a WSL distro's own time sync (it freezes the sim for seconds) is turned off automatically when the container opens (`.docker/wsl_time_fix.ps1`).

**3. run** — the VS Code terminal is already inside the container, in the `unicorn` env.

```bash
ros2 launch stack_master sim_race.launch.xml
```

- Windows: the RViz window opens on the Windows desktop (no X server needed).
- Linux: run `xhost +local:` once per login on the host, otherwise the RViz window cannot open.

**updating / editing the code**

```bash
git pull                     # in the container terminal (the source folder is mounted)
cbuild <pkg> [...]           # build the changed packages + re-source (plain cbuild = everything)
```

- launch files and configs (yaml, rviz) are linked to the source and apply without a build; after editing code (C++/Python) run `cbuild`.
- if `.docker/Dockerfile` or `environment.yml` changed: `Ctrl+Shift+P` → **Dev Containers: Rebuild Container**.

<details>
<summary>without VS Code (scripts)</summary>

Builds the image and registers the `unicorn-sim` command (short for the docker compose
commands below). Installs Docker too if it is missing.

```bash
./setup_docker_sim.sh            # Linux   (add --smoke to run the automated test at the end)
setup_docker_sim.bat             # Windows (or double-click it in Explorer; -Smoke for the test)
```

In a new shell (Windows: a new cmd / PowerShell window):

```bash
unicorn-sim                      # simulator + race stack + RViz pitwall
unicorn-sim f                    # another map
unicorn-sim shell                # shell in the container (unicorn env entered)
unicorn-sim smoke                # headless automated test
unicorn-sim build                # rebuild the image after git pull
```

The same with docker compose directly (on Windows add `-f .docker/docker-compose.windows.yml`):

```bash
docker compose -f .docker/docker-compose.yml build build        # build the image
docker compose -f .docker/docker-compose.yml run --rm smoke     # automated test
xhost +local:                                                   # Linux, once per session
docker compose -f .docker/docker-compose.yml run --rm sim       # run the sim (MAP=f for another map)
docker compose -f .docker/docker-compose.yml run --rm shell     # shell
```
</details>
</details>

<details>
<summary><b>B. conda (<code>unicorn</code> env)</b></summary>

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

### RViz guide

You drive everything from the RViz **toolbar** (tools you click on the map) and the
**pitwall panel** on the right (buttons).

<table>
<tr><td colspan="3"><img src="docs/guide/toolbar.png" width="100%" alt="toolbar"/></td></tr>
<tr><th width="6%"></th><th width="34%">toolbar tool</th><th width="60%">use</th></tr>
<tr><td align="center">①</td><td><b>2D Pose Estimate</b></td><td>move the ego car</td></tr>
<tr><td align="center">②</td><td><b>2D Goal Pose</b></td><td>place / move the opponent</td></tr>
<tr><td align="center">③</td><td><b>Publish Point</b></td><td>place a static obstacle</td></tr>
</table>

<table>
<tr><td rowspan="9" width="34%" valign="top"><img src="docs/guide/panel.png" width="100%" alt="pitwall panel"/></td><th width="5%"></th><th width="27%">pitwall panel</th><th width="34%">use</th></tr>
<tr><td align="center">①</td><td><b>STATE</b></td><td>state machine state<br>(GB_TRACK, TRAILING, OVERTAKE …)</td></tr>
<tr><td align="center">②</td><td><b>Telemetry</b></td><td>event log (lap times, …)</td></tr>
<tr><td align="center">③</td><td><b>Ego control</b></td><td>ego input: <b>Joy</b> / <b>Keyboard</b></td></tr>
<tr><td align="center">④</td><td><b>Remove opponent</b><br><b>Clear static obstacles</b></td><td>remove the opponent<br>remove all static obstacles</td></tr>
<tr><td align="center">⑤</td><td><b>Manual</b> / <b>Path</b> / <b>FTG</b></td><td>opponent driver</td></tr>
<tr><td align="center">⑥</td><td><b>Ego LiDAR</b> / <b>Opp LiDAR</b></td><td>lidar off (faster sim)</td></tr>
<tr><td align="center">⑦</td><td><b>LiDAR Overlay</b><br><b>Tracking Merge</b></td><td>draw the virtual opponent into the scan<br>merge it into tracking</td></tr>
<tr><td align="center">⑧</td><td><b>Opp speed − / +</b></td><td>opponent speed ratio ±0.05<br>(default ×0.6 of the ego speed; current value shown next to the buttons)</td></tr>
</table>

#### 1. After launch

![after launch](docs/guide/01_start.png)

① shows the state; ③ the car sits **stopped** at the map's start point. You start it from ② **Ego control** (step 5).

#### 2. Move the ego car

![ego pose](docs/guide/02_ego_pose.png)

① click **2D Pose Estimate** → on the track, **press and drag in the driving direction**, then release → ② the car is moved there, facing that way.

#### 3. Place the opponent

![opponent](docs/guide/03_opp_spawn.png)

① click **2D Goal Pose** → place it the same way (press, drag the heading) → ② the opponent appears; if it already exists it is moved there.

#### 4. Start the opponent

![opponent start](docs/guide/04_opp_start.png)

① **Path** makes the opponent drive the raceline. **FTG** is lidar gap-following, **Manual** stops it (waits for teleop).
② **Opp speed − / +** changes its speed cap in 0.5 m/s steps (default 2.0 m/s; on Path it drives the smaller of the raceline speed and the cap).

Keyboard teleop in Manual:
`ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/opp_cmd_vel`

#### 5. Start the ego car

![ego start](docs/guide/05_ego_start.png)

① pick the input under **Ego control**:

- **Keyboard**: `A` autonomous · `H` manual · arrow keys drive · `Space` stop
- **Joy**: the same switch with the gamepad's auto / manual buttons

② once autonomous, the state changes; behind the opponent it goes TRAILING → OVERTAKE.

#### 6. Static obstacles

![static obstacle](docs/guide/06_obstacle.png)

① click **Publish Point** → click on the track → ② an obstacle appears (add as many as you like). ③ **Clear static obstacles** removes them all.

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
