#!/usr/bin/env bash
# Smoke test for the SIM-ONLY stack: bring launches up headless (Xvfb) and check
# that the core nodes are alive and the core topics actually carry data.
#
#   bash .docker/smoke_test.sh                                   # default: sim_low_level + sim_race (map f)
#   bash .docker/smoke_test.sh "race stack_master sim_race.launch.xml map:=f"   # custom: "<name> <pkg> <launch> [args]"
#
# Per launch it prints PASS/FAIL and writes /tmp/smoke/<name>.{log,nodes,topics}
# (node / topic lists, handy for diffing against another branch).
# Meant to run inside the image (entrypoint already entered `unicorn`), but it
# also works on a host after `unicorn`.
# NOTE: no `set -u` — RoboStack's activate.d hooks reference unbound vars.

if [ -z "${AMENT_PREFIX_PATH:-}" ] && [ -f /ws/src/unicorn-racing-stack/unicorn.sh ]; then
  export CONDA_BUILD="${CONDA_BUILD:-}"
  source /ws/src/unicorn-racing-stack/unicorn.sh >/dev/null
fi
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-42}"
OUT=/tmp/smoke; mkdir -p "$OUT"
WAIT_UP="${WAIT_UP:-60}"      # s to wait for /scan
SETTLE="${SETTLE:-25}"        # s to let the full graph come up after /scan

# virtual display so RViz / pygame / pynput don't abort (they are not under test)
if [ -z "${DISPLAY:-}" ] && command -v Xvfb >/dev/null 2>&1; then
  Xvfb :99 -screen 0 1280x1024x24 >/tmp/xvfb.log 2>&1 &
  export DISPLAY=:99
  sleep 1
fi

stop_all() {
  pkill -INT -f 'ros2 launch' 2>/dev/null; sleep 4
  pkill -9 -f -- '--ros-args' 2>/dev/null
  pkill -9 -f 'ros2 launch' 2>/dev/null
  pkill -9 -f rviz2 2>/dev/null
  ros2 daemon stop >/dev/null 2>&1
  sleep 2
}

has_data() {  # topic timeout -> 0 if one message arrives
  # 1) best_effort (matches sensor-data + reliable pubs), 2) transient_local
  # (latched topics such as /map, /global_waypoints published once at startup)
  timeout "$2" ros2 topic echo --once --no-arr --qos-reliability best_effort "$1" >/dev/null 2>&1 \
  || timeout "$2" ros2 topic echo --once --no-arr --qos-reliability reliable --qos-durability transient_local "$1" >/dev/null 2>&1
}

# required nodes / data topics per launch kind
REQ_NODES_LOW="bridge simple_mux keyboard_joy"
REQ_TOPICS_LOW="/scan /car_state/odom /map"
REQ_NODES_RACE="$REQ_NODES_LOW global_republisher speed_sector_tuner ot_sector_tuner frenet_conversion_server_node frenet_odom_republisher lap_analyser detect tracking state_machine recovery_spliner_node start_planner static_avoidance_planner planner_change waypoint_updater OpponentHalflap GP_trajectory opponent_propagation_predictor controller_manager"
REQ_TOPICS_RACE="$REQ_TOPICS_LOW /global_waypoints /global_waypoints_scaled /car_state/odom_frenet /behavior_strategy /local_waypoints /vesc/high_level/ackermann_cmd"

run_one() {  # name pkg launch [args...]
  local name="$1"; shift
  local kind=low; case "$*" in *race*) kind=race ;; esac
  local req_nodes req_topics
  if [ $kind = race ]; then req_nodes=$REQ_NODES_RACE; req_topics=$REQ_TOPICS_RACE
  else req_nodes=$REQ_NODES_LOW; req_topics=$REQ_TOPICS_LOW; fi

  echo "----- $name: ros2 launch $* -----"
  ros2 launch "$@" > "$OUT/${name}.log" 2>&1 &
  disown $!   # no "Killed" job noise when stop_all tears the graph down
  local up=0
  for _ in $(seq 1 "$WAIT_UP"); do
    ros2 topic list 2>/dev/null | grep -q '^/scan$' && { up=1; break; }
    sleep 1
  done
  sleep "$SETTLE"

  ros2 node list 2>/dev/null | sed 's#^/##' | sort -u > "$OUT/${name}.nodes"
  ros2 topic list 2>/dev/null | sort -u > "$OUT/${name}.topics"
  local fail=0 miss_nodes="" miss_topics="" n t
  for n in $req_nodes; do grep -qx "$n" "$OUT/${name}.nodes" || miss_nodes="$miss_nodes $n"; done
  for t in $req_topics; do has_data "$t" 8 || miss_topics="$miss_topics $t"; done
  local died tb
  died=$(grep 'process has died' "$OUT/${name}.log" | grep -vc 'rviz')
  tb=$(grep -c 'Traceback' "$OUT/${name}.log")
  stop_all

  echo "$name: scan_up=$up nodes=$(wc -l < "$OUT/${name}.nodes") topics=$(wc -l < "$OUT/${name}.topics") non_rviz_deaths=$died tracebacks=$tb"
  [ -n "$miss_nodes" ]  && { echo "  missing nodes :$miss_nodes"; fail=1; }
  [ -n "$miss_topics" ] && { echo "  no data on    :$miss_topics"; fail=1; }
  [ "$up" -eq 1 ] || fail=1
  [ "$died" -eq 0 ] || fail=1
  [ "$tb" -eq 0 ] || fail=1
  if [ $fail -eq 0 ]; then echo "$name: PASS"; return 0; fi
  echo "$name: FAIL"
  echo "--- deaths ---";      grep 'process has died' "$OUT/${name}.log" | grep -v rviz | head -n 10
  echo "--- first errors ---"; grep -iE 'Error|Traceback|No module|cannot|ImportError' "$OUT/${name}.log" \
    | grep -ivE 'shutdown|ExternalShutdown|signal_handler' | head -n 15
  return 1
}

rc=0
if [ $# -gt 0 ]; then
  for spec in "$@"; do
    # shellcheck disable=SC2086
    run_one $spec || rc=1
  done
else
  run_one lowlevel stack_master sim_low_level.launch.xml map:=f ego_lidar:=true || rc=1
  run_one race     stack_master sim_race.launch.xml      map:=f ego_lidar:=true || rc=1
fi

echo "================================"
[ "$rc" -eq 0 ] && echo "SMOKE: PASS" || echo "SMOKE: FAIL"
exit $rc
