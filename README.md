# UNICORN Autonomous Racing Stack
<a>
  <img src="./misc/unicorn_ontrack.jpg" alt="unicorn on track" style="width: 49%;"/>
</a>
<a>
  <img src="./misc/Unicorn.png" alt="Race highlight" style="width: 49%;"/>
</a>

This repository introduces the race stack of the **Unicorn team**, which won `2nd place` at **The 24th Roborace Autonomous Grand Prix Competition** held at ICRA 2025 in Atlanta, USA.

Check our Race highlight on Youtube!:

<a href="https://www.youtube.com/watch?v=i1krCBQKMIs">
  <img src="./misc/highlight_thumbnail.png" alt="Race highlight" style="width: 70%;"/>
</a>

**Note:** Click on the thumbnails to watch the videos.

## Installation
We provide an race stack installation guide.\
[INSTALLATION.md](./INSTALLATION.md).\
Also, you must read this file carefully.\
[READYTORUN.md](./READYTORUN.md).
## Getting started

After installation, the car (or the simulation environment) is ready to be tested. For examples on how to run the different modules on the car, refer to the [`stack_master` README](./stack_master/README.md). 

## Pitwall & virtual opponents (practice tooling)

Ported from the ROS 2 (jazzy) stack. Works in the simulator and on the real car.

| Piece | What it does |
|---|---|
| `f110_utils/nodes/virtual_perception` | virtual opponent (kinematic model + its own lidar), opponent driver (manual / path / FTG), click-to-place static obstacles, and the two injection seams: **LiDAR overlay** (`/scan_raw` + virtual boxes -> `/scan`) and **tracking merge** (`/tracking/obstacles_raw` + virtual -> `/tracking/obstacles`) |
| `f110_utils/nodes/pitwall` | RViz panel (state banner, telemetry feed, opponent / obstacle / seam / speed controls, ego Joy-Keyboard source), `pitwall.log()` / `pitwall.event()` (Python + C++, publish only while someone listens), `record.launch` (rosbag) |

```bash
# one-time: opponent lidar backend (needed for the opponent's FTG mode only)
git submodule update --init f110_utils/libs/raycaster
pip3 install pybind11 && pip3 install --no-build-isolation ./f110_utils/libs/raycaster/range_libc/pywrapper

# simulator: virtual perception is ON by default (virtual:=false to disable)
roslaunch stack_master base_system.launch sim:=true map:=<map>
# real car: OFF by default
roslaunch stack_master base_system.launch map:=<map> virtual:=true
```

- `virtual:=true` moves the scan producer (f110 simulator or the urg driver) to `/scan_raw`;
  `scan_overlay` owns `/scan`. `multi_tracking` publishes `/tracking/obstacles_raw` (rosparam
  `/virtual_perception/tracking_out`) and `tracking_merger` owns `/tracking/obstacles`.
- RViz (`stack_master/config/pitwall.rviz`, opened by the simulator when virtual):
  **Spawn Opponent** tool (`/goal_pose`) places the opponent, **Place Obstacle** tool
  (`/vp/clicked_point`) drops static obstacles; the **Pitwall** panel does the rest.
  The overlay/merge buttons pick the seam (`/vp/inject_mode`).
- Opponent teleop (Manual mode): `rosrun teleop_twist_keyboard teleop_twist_keyboard.py cmd_vel:=/opp_cmd_vel`.
- Ego keyboard driving on the car (`simple_mux`, Keyboard button on the panel):
  `rosrun stack_master keyboard_joy_node.py` on a machine with a display (needs `pynput`).
  The simulator keeps its own f110 joy/keyboard mux.
- Telemetry: `import pitwall; pitwall.log("speed", v); pitwall.event("lap done")` in any rospy
  node; record with `roslaunch pitwall record.launch` (bag in `~/pitwall_<stamp>.bag`).

## Acknowledgement
This project would not be possible without the use of multiple great open-sourced code bases as listed below:
This project benefited greatly from the open-sourced code provided by [ForzaETH](https://github.com/ForzaETH/race_stack), 
particularly in areas ranging from installation methods to the overall autonomous racing architecture. We would also like to acknowledge the use of other excellent open-source projects listed below:

- [F1TENTH Racecar Simulator](https://github.com/f1tenth/f1tenth_simulator)
- [Veddar VESC Interface](https://github.com/f1tenth/vesc)
- [Cartographer](https://github.com/cartographer-project/cartographer)
- [Cartographer ROS Integration](https://github.com/cartographer-project/cartographer_ros)
- [global_racetrajectory_optimization](https://github.com/TUMFTM/global_racetrajectory_optimization)
