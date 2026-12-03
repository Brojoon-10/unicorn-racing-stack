# `.docker/` — SIM-ONLY container (RoboStack conda, ROS 2 Jazzy)

The image runs exactly the `setup_conda_sim.sh` flow (Miniforge → `unicorn` conda
env from `environment.yml` → pip layer → quadprog swap → `colcon build`), so a green
image build == the sim stack builds from scratch, and inside the container you use
the same `unicorn` environment (`cbuild`, `ros2kill`, `pitwall`) as on a host install.

| file | what |
|------|------|
| `Dockerfile` | sim image (the build *is* the build test) |
| `entrypoint.sh` | enters `unicorn` (conda + CycloneDDS + workspace), then runs the command |
| `docker-compose.yml` | `build` / `smoke` / `sim` / `shell` services |
| `docker-compose.dev.yml` | interactive `dev` container (host net + X11 + workspace mount, see `.devcontainer/`) |
| `smoke_test.sh` | headless `sim_low_level` + `sim_race`: required nodes alive, core topics carry data, no node deaths / tracebacks |
| `run_platform_test.sh` | build a base + run smoke + append `results.txt` |

## Quick start (repo root, submodules checked out)

```bash
git submodule update --init --recursive              # unicorn_gym + raycaster

docker compose -f .docker/docker-compose.yml build build        # build image
docker compose -f .docker/docker-compose.yml run --rm smoke     # headless smoke test

xhost +local:                                                   # Linux X11, once per session
docker compose -f .docker/docker-compose.yml run --rm sim       # sim_race + RViz pitwall
MAP=hangar docker compose -f .docker/docker-compose.yml run --rm sim
docker compose -f .docker/docker-compose.yml run --rm shell     # shell, `unicorn` already entered
```

Without compose:

```bash
docker build -f .docker/Dockerfile -t unicorn-sim:jazzy .
docker run --rm -it --net host -e DISPLAY=$DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix \
    unicorn-sim:jazzy ros2 launch stack_master sim_race.launch.xml          # default map ifac_roboracer; map:=f for the sample track
```

**Windows:** run the commands inside WSL2 (Ubuntu) with Docker Engine or Docker
Desktop's WSL integration. WSLg provides the X server (`DISPLAY=:0`), so RViz opens
as a normal Windows window.
