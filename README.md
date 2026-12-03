# UNICORN Racing Stack — ROS 2 Jazzy 시뮬레이션 배포본 (`sim_deploy_ros2`)

**한국어** | [English](README.en.md)

F1TENTH 자율주행 레이싱 스택(인지 → 추적 → 예측 → 계획 → 상태머신 → 제어)을
f1tenth_gym 시뮬레이터에서 바로 돌리는 **시뮬 전용** 배포본입니다. 가상 상대차와
장애물은 RViz **pitwall** 패널에서 놓고 조작합니다. 실차용은 `jazzy` 브랜치를 쓰세요.

설치 방법은 둘 중 하나를 고르면 됩니다. 어느 쪽이든 같은 `unicorn` 환경이 됩니다.

| | 대상 | 명령 |
|---|---|---|
| **A. conda** | Linux / macOS에 직접 설치 | `./setup_conda_sim.sh` |
| **B. Docker** | 아무 Linux, Windows(WSL2) | `./setup_docker_sim.sh` |

## 설치

<details>
<summary><b>A. conda 설치 (<code>unicorn</code> 환경)</b></summary>

**1. conda** — 이미 있으면 건너뜁니다.

```bash
curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"
bash "Miniforge3-$(uname)-$(uname -m).sh" && exec $SHELL
conda config --set auto_activate_base false
```

**2. 클론** (colcon 워크스페이스 안으로)

```bash
mkdir -p ~/unicorn_ws/src && cd ~/unicorn_ws/src
git clone --recursive -b sim_deploy_ros2 https://github.com/Brojoon-10/unicorn-racing-stack.git
cd unicorn-racing-stack
```

**3. 설치** — 스크립트 하나로 conda 환경 생성, `unicorn` alias 등록, pip 패키지, colcon 빌드까지 합니다.

```bash
./setup_conda_sim.sh
```

**4. 실행** — 새 터미널에서:

```bash
unicorn                                        # 환경 진입 (conda + DDS + 워크스페이스)
ros2 launch stack_master sim_race.launch.xml
```

<details>
<summary>같은 과정을 수동으로</summary>

```bash
git submodule update --init --recursive
conda env create -f environment.yml
echo "alias unicorn='source $(pwd)/unicorn.sh'" >> ~/.bashrc
source unicorn.sh
pip install -r requirements.txt
pip install -e ./race_utils/unicorn_gym/f1tenth_gym
pip install --no-build-isolation -e ./race_utils/raycaster/range_libc/pywrapper
pip install "git+https://github.com/ForzaETH/CCMA.git"
pip uninstall -y quadprog && conda install -y --force-reinstall -c conda-forge quadprog=0.1.13   # 반드시 마지막
cbuild
```
</details>
</details>

<details>
<summary><b>B. Docker 설치 (원클릭)</b></summary>

**1. 클론** — Windows는 WSL2 Ubuntu **안에서** 클론합니다(`/mnt/c/...` 아래 말고).

```bash
mkdir -p ~/unicorn_ws/src && cd ~/unicorn_ws/src
git clone --recursive -b sim_deploy_ros2 https://github.com/Brojoon-10/unicorn-racing-stack.git
cd unicorn-racing-stack
```

**2. 설치** — Docker가 없으면 설치하고(sudo), 이미지를 빌드하고, `unicorn-sim` 명령을 등록합니다.
처음 빌드는 15~20분 걸립니다.

```bash
./setup_docker_sim.sh            # --smoke 를 붙이면 끝나고 자동 테스트까지
```

**3. 실행** — 새 터미널에서:

```bash
unicorn-sim                      # 시뮬 + 레이싱 스택 + RViz pitwall
unicorn-sim f                    # 다른 맵
unicorn-sim shell                # 컨테이너 셸 (unicorn 환경 진입 상태)
unicorn-sim smoke                # 화면 없이 자동 테스트
unicorn-sim build                # git pull 후 이미지 다시 빌드
```

**Windows**: WSL2 + Ubuntu를 설치하고 위 과정을 WSL 안에서 합니다. RViz 창은 WSLg가 띄워 줍니다.

<details>
<summary>compose로 직접 실행</summary>

```bash
docker compose -f .docker/docker-compose.yml build build        # 이미지 빌드
docker compose -f .docker/docker-compose.yml run --rm smoke     # 자동 테스트
xhost +local:                                                   # Linux X11, 세션마다 한 번
docker compose -f .docker/docker-compose.yml run --rm sim       # 시뮬 실행 (MAP=f 로 맵 변경)
docker compose -f .docker/docker-compose.yml run --rm shell     # 셸
```
</details>

<details>
<summary>VS Code Dev Container</summary>

같은 이미지를 개발 컨테이너로 엽니다. 소스가 마운트되어 Python·launch·설정 수정이 바로
반영되고, C++을 고치면 `cbuild`를 실행합니다.

1. VS Code에 **WSL**(Windows만), **Dev Containers** 확장 설치
2. 클론한 폴더 열기 (Windows: WSL에 연결해서 열기)
3. `Dev Containers: Reopen in Container` → **UNICORN sim (Docker image)** 선택
4. 터미널에서 `ros2 launch stack_master sim_race.launch.xml`
</details>
</details>

## 사용법

### 실행

```bash
ros2 launch stack_master sim_race.launch.xml                 # 기본 맵 ifac_roboracer
ros2 launch stack_master sim_race.launch.xml map:=f          # 다른 맵
```

| 인자 | 기본값 | 설명 |
|---|---|---|
| `map` | `ifac_roboracer` | `stack_master/maps/<map>/` 폴더 이름 |
| `virtual` | `true` | 가상 상대차·장애물 주입 (`false`면 시뮬 라이다 그대로) |
| `ot_planner` | `lane_change` | 추월 플래너 (`lane_change` / `sqp`) |

### 주행 시작

차는 정지 상태로 시작합니다. pitwall 패널 **Ego control**에서 입력 장치를 고른 뒤:

- **Keyboard**: `A` 자율주행 · `H` 수동주행 · 방향키 조작 · `Space` 정지
- **Joy**: 조이패드 버튼으로 같은 전환

### pitwall 패널 (RViz)

| 기능 | 방법 |
|---|---|
| 상대차 생성·이동 | 상단 툴바 **2D Goal Pose**로 위치와 방향 지정 |
| 상대차 주행 방식 | **Manual** / **Path**(raceline 추종) / **FTG** |
| 상대차 속도 | **Opp speed + / −** |
| 상대차 제거 | **Remove opponent** |
| 정적 장애물 | **Publish Point**로 클릭 → **Clear static obstacles**로 전체 삭제 |
| 가상 인지 주입 방식 | **LiDAR Overlay**(스캔에 그려 넣음) / **Tracking Merge**(추적 결과에 합침) |
| 라이다 끄기 (시뮬 가속) | **Ego LiDAR** / **Opp LiDAR** |
| 상태 | 상단 **STATE** 배너, **Telemetry** 로그 |

수동 상대차 조작(Manual): `ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/opp_cmd_vel`

### 맵

포함된 맵: `ifac_roboracer`(기본), `f`, `map_test` — `stack_master/maps/<map>/`

새 맵 추가:

1. `stack_master/maps/<새맵>/`에 `<새맵>.png`, `<새맵>.yaml`을 넣습니다.
2. raceline·섹터 생성:
   ```bash
   ros2 launch stack_master raceline_generator.launch.xml map:=<새맵>
   ```
   `global_waypoints.json`, `speed_scaling.yaml`, `ot_sectors.yaml`이 맵 폴더에 생깁니다.
3. `cbuild` 후 `ros2 launch stack_master sim_race.launch.xml map:=<새맵>`

raceline 미세 조정: `ros2 launch stack_master raceline_tuner.launch.xml map:=<맵>` (`sim_race` 대신 실행)

### launch 파일 (`stack_master/launch/`)

| launch | 내용 |
|---|---|
| `sim_race.launch.xml` | 전체: `sim_base_system` + 인지·추적 + 상태머신 + 플래너 + 상대 예측 + 제어 |
| `sim_base_system.launch.xml` | `sim_low_level` + raceline + 속도·추월 섹터 + Frenet 변환 + 랩 분석 |
| `sim_low_level.launch.xml` | 시뮬레이터(gym) + RViz pitwall + 가상 인지 + 키보드 입력 + mux |
| `pitwall.launch.xml` | 추가 pitwall RViz + rqt_reconfigure (다른 PC에서 볼 때) |
| `raceline_generator.launch.xml` | 맵에서 raceline·섹터 생성 |
| `raceline_tuner.launch.xml` | raceline 조정 |

### `unicorn` 환경 명령

| 명령 | 설명 |
|---|---|
| `unicorn` | 환경 진입 (항상 이걸로 진입, `conda activate` 단독 사용 X) |
| `cbuild [패키지...]` | colcon 빌드(Release) + 다시 source |
| `ros2kill` | ROS 2 프로세스 전부 종료 |
| `pitwall` | pitwall RViz만 따로 실행 |

## Acknowledgement

[ForzaETH race_stack](https://github.com/ForzaETH/race_stack),
[f1tenth_gym](https://github.com/f1tenth/f1tenth_gym),
[f1tenth_gym_ros](https://github.com/f1tenth/f1tenth_gym_ros),
[global_racetrajectory_optimization](https://github.com/TUMFTM/global_racetrajectory_optimization)의 오픈소스 코드를 바탕으로 합니다.
