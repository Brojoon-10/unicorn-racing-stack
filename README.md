# UNICORN Racing Stack — ROS 2 Jazzy 시뮬레이션 배포본 (`sim_deploy_ros2`)

**한국어** | [English](README.en.md)

F1TENTH 자율주행 레이싱 스택(인지 → 추적 → 예측 → 계획 → 상태머신 → 제어)을
f1tenth_gym 시뮬레이터에서 바로 돌리는 **시뮬 전용** 배포본입니다. 가상 상대차와
장애물은 RViz **pitwall** 패널에서 놓고 조작합니다. 실차용은 `jazzy` 브랜치를 쓰세요.

설치 방법은 둘 중 하나를 고르면 됩니다. 어느 쪽이든 같은 `unicorn` 환경이 됩니다.

| | 대상 | 명령 |
|---|---|---|
| **A. Docker** | Linux / Windows | VS Code에서 `Reopen in Container` |
| **B. conda** | Linux / macOS에 직접 설치 | `./setup_conda_sim.sh` |

## 설치

<details>
<summary><b>A. Docker 설치 (VS Code Dev Container)</b></summary>

**0. 준비 (처음 한 번)**

Windows — 아래 순서대로 설치합니다. 모두 기본 옵션 그대로 설치하면 됩니다.

1. [Git](https://git-scm.com/download/win) 설치
2. [Docker Desktop](https://www.docker.com/products/docker-desktop/) 설치 → 실행 → 약관 동의.
   왼쪽 아래에 **Engine running** 이 보이면 준비 끝 (설치 중 재부팅하라고 하면 재부팅).
   WSL 2 도 Docker Desktop 이 알아서 켭니다.
3. [VS Code](https://code.visualstudio.com/) 설치 → 왼쪽 확장 탭(`Ctrl+Shift+X`)에서 **Dev Containers** (Microsoft) 검색 → 설치
4. Docker Desktop 을 설치하기 **전에** VS Code 가 켜져 있었다면: VS Code 메뉴 **파일 → 종료** 로 창을 모두 닫고 다시 켜기
   (안 그러면 VS Code 가 docker 를 못 찾아 이미지 받기가 실패함)

Linux — [Docker Engine](https://docs.docker.com/engine/install/) (사용자를 `docker` 그룹에 추가), [VS Code](https://code.visualstudio.com/) + **Dev Containers** 확장.

**1. 클론 — 어디에 받나**

아무 폴더나 됩니다. 예: `C:\Users\<이름>\repos` (OneDrive 로 동기화되는 바탕 화면·문서 폴더는 피하는 게 좋음).
그 폴더에서 터미널(Windows 는 PowerShell)을 열고:

```bash
git clone --recursive -b sim_deploy_ros2 https://github.com/Brojoon-10/unicorn-racing-stack.git
```

→ `unicorn-racing-stack` 폴더가 생깁니다. **이 폴더가 VS Code 로 열 폴더**입니다 (안에 `.devcontainer` 폴더가 있는 곳).

**2. 컨테이너로 열기**

1. VS Code → **파일 → 폴더 열기** → 위의 `unicorn-racing-stack` 폴더 선택 (그 위·아래 폴더가 아니라 이 폴더)
2. `Ctrl+Shift+P` → **Dev Containers: Reopen in Container** 입력·선택
   (오른쪽 아래에 "Reopen in Container" 알림이 뜨면 그걸 눌러도 됨)
3. 설정 선택: Windows 는 **UNICORN sim (Windows)**, Linux 는 **UNICORN sim (Linux)**
4. 처음 한 번 이미지를 빌드합니다 (15~20분). 오른쪽 아래 알림의 **show log** 를 누르면 진행 상황이 보입니다.
   끝나면 왼쪽 아래에 `Dev Container: UNICORN sim (...)` 이 표시됩니다.

- 다음부터는 같은 폴더를 열고 2번만 하면 빌드 없이 바로 들어갑니다.
- "No Python found … install uv" 창이 뜨면 **Cancel** (확장이 환경을 찾기 전에 뜨는 창, 무시해도 됨).
- Windows: WSL 배포판(Ubuntu 등)의 시간 동기화가 시뮬을 몇 초씩 멈추게 하는 문제는 컨테이너가 열릴 때 자동으로 처리됩니다 (`.docker/wsl_time_fix.ps1`).

**3. 실행** — VS Code 터미널은 이미 컨테이너 안, `unicorn` 환경에 들어가 있습니다.

```bash
ros2 launch stack_master sim_race.launch.xml
```

- Windows: RViz 창이 Windows 화면에 바로 뜹니다 (X 서버 설치 필요 없음).
- Linux: 화면을 켤 때마다 호스트 터미널에서 한 번 `xhost +local:` 을 실행해야 RViz 창이 뜹니다.

**코드 업데이트·수정**

```bash
git pull                     # 컨테이너 터미널에서 (소스 폴더가 그대로 연결돼 있음)
cbuild <패키지> [...]         # 바뀐 패키지 빌드 + 다시 source (패키지 이름 없이 cbuild = 전체)
```

- launch 파일·설정(yaml, rviz)은 소스와 연결돼 있어 빌드 없이 바로 반영됩니다. 코드(C++/Python)를 고쳤으면 `cbuild`.
- `.docker/Dockerfile` 이나 `environment.yml` 이 바뀌었으면 `Ctrl+Shift+P` → **Dev Containers: Rebuild Container**.

<details>
<summary>VS Code 없이 (스크립트)</summary>

이미지를 빌드하고 `unicorn-sim` 명령(아래 docker compose 명령의 줄임말)을 등록합니다.
Docker가 없으면 설치도 합니다.

```bash
./setup_docker_sim.sh            # Linux   (--smoke 를 붙이면 끝나고 자동 테스트까지)
setup_docker_sim.bat             # Windows (탐색기에서 더블클릭해도 됨, -Smoke 로 자동 테스트)
```

새 터미널(Windows는 새 cmd / PowerShell 창)에서:

```bash
unicorn-sim                      # 시뮬 + 레이싱 스택 + RViz pitwall
unicorn-sim f                    # 다른 맵
unicorn-sim shell                # 컨테이너 셸 (unicorn 환경 진입 상태)
unicorn-sim smoke                # 화면 없이 자동 테스트
unicorn-sim build                # git pull 후 이미지 다시 빌드
```

같은 일을 docker compose로 직접 하려면 (Windows는 `-f .docker/docker-compose.windows.yml` 를 추가):

```bash
docker compose -f .docker/docker-compose.yml build build        # 이미지 빌드
docker compose -f .docker/docker-compose.yml run --rm smoke     # 자동 테스트
xhost +local:                                                   # Linux, 세션마다 한 번
docker compose -f .docker/docker-compose.yml run --rm sim       # 시뮬 실행 (MAP=f 로 맵 변경)
docker compose -f .docker/docker-compose.yml run --rm shell     # 셸
```
</details>
</details>

<details>
<summary><b>B. conda 설치 (<code>unicorn</code> 환경)</b></summary>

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

### RViz 조작 가이드

조작은 RViz 상단 **툴바**(지도 위를 클릭하는 도구)와 오른쪽 **pitwall 패널**(버튼)로 합니다.

<table>
<tr><td colspan="3"><img src="docs/guide/toolbar.png" width="100%" alt="toolbar"/></td></tr>
<tr><th width="6%"></th><th width="34%">툴바 도구</th><th width="60%">용도</th></tr>
<tr><td align="center">①</td><td><b>2D Pose Estimate</b></td><td>ego(내 차) 위치 옮기기</td></tr>
<tr><td align="center">②</td><td><b>2D Goal Pose</b></td><td>상대차 놓기 / 옮기기</td></tr>
<tr><td align="center">③</td><td><b>Publish Point</b></td><td>정적 장애물 놓기</td></tr>
</table>

<table>
<tr><td rowspan="9" width="34%" valign="top"><img src="docs/guide/panel.png" width="100%" alt="pitwall 패널"/></td><th width="5%"></th><th width="27%">pitwall 패널</th><th width="34%">용도</th></tr>
<tr><td align="center">①</td><td><b>STATE</b></td><td>상태머신 상태<br>(GB_TRACK, TRAILING, OVERTAKE …)</td></tr>
<tr><td align="center">②</td><td><b>Telemetry</b></td><td>랩 타임 등 이벤트 로그</td></tr>
<tr><td align="center">③</td><td><b>Ego control</b></td><td>ego 입력 장치: <b>Joy</b> / <b>Keyboard</b></td></tr>
<tr><td align="center">④</td><td><b>Remove opponent</b><br><b>Clear static obstacles</b></td><td>상대차 제거<br>정적 장애물 전부 삭제</td></tr>
<tr><td align="center">⑤</td><td><b>Manual</b> / <b>Path</b> / <b>FTG</b></td><td>상대차 주행 방식</td></tr>
<tr><td align="center">⑥</td><td><b>Ego LiDAR</b> / <b>Opp LiDAR</b></td><td>라이다 끄기 (시뮬이 빨라짐)</td></tr>
<tr><td align="center">⑦</td><td><b>LiDAR Overlay</b><br><b>Tracking Merge</b></td><td>가상 상대차를 스캔에 넣기<br>추적 결과에 합치기</td></tr>
<tr><td align="center">⑧</td><td><b>Opp speed − / +</b></td><td>상대차 속도 배율 ±0.05<br>(기본 ego 속도의 ×0.6, 현재 값은 버튼 옆에 표시)</td></tr>
</table>

#### 1. 실행 직후

![실행 직후](docs/guide/01_start.png)

① 상태가 표시되고, ③ 차는 맵 시작점에 **정지 상태**로 놓입니다. 출발은 ② **Ego control**에서 합니다(5단계).

#### 2. ego 위치 바꾸기

![ego 위치](docs/guide/02_ego_pose.png)

① **2D Pose Estimate** 클릭 → 트랙 위 원하는 지점을 **누른 채 진행 방향으로 드래그**하고 놓습니다 → ② 차가 그 자리, 그 방향으로 옮겨집니다.

#### 3. 상대차 놓기

![상대차 놓기](docs/guide/03_opp_spawn.png)

① **2D Goal Pose** 클릭 → 같은 방법(누르고 방향으로 드래그)으로 놓습니다 → ② 상대차가 생깁니다. 이미 있으면 그 자리로 옮겨집니다.

#### 4. 상대차 출발

![상대차 출발](docs/guide/04_opp_start.png)

① **Path**를 누르면 상대차가 raceline을 따라 출발합니다. **FTG**는 라이다 기반 gap-follow 주행, **Manual**은 정지(키보드 조작 대기)입니다.
② **Opp speed − / +**로 속도 상한을 0.5 m/s씩 조절합니다(기본 2.0 m/s, Path에서는 raceline 속도와 상한 중 작은 값).

Manual 상태에서 키보드로 상대차 조작:
`ros2 run teleop_twist_keyboard teleop_twist_keyboard --ros-args -r cmd_vel:=/opp_cmd_vel`

#### 5. ego 출발

![ego 출발](docs/guide/05_ego_start.png)

① **Ego control**에서 입력 장치를 고릅니다.

- **Keyboard**: `A` 자율주행 · `H` 수동주행 · 방향키 조작 · `Space` 정지
- **Joy**: 조이패드의 자율/수동 버튼으로 같은 전환

② 자율주행이 시작되면 상태가 바뀝니다. 상대차를 만나면 TRAILING(따라가기) → OVERTAKE(추월)로 넘어갑니다.

#### 6. 정적 장애물

![정적 장애물](docs/guide/06_obstacle.png)

① **Publish Point** 클릭 → 트랙 위를 클릭하면 ② 장애물이 생깁니다(여러 개 가능). ③ **Clear static obstacles**로 전부 지웁니다.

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
