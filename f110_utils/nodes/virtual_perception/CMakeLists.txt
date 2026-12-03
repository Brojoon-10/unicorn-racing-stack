cmake_minimum_required(VERSION 3.0.2)
project(virtual_perception)

find_package(catkin REQUIRED COMPONENTS rospy)

catkin_python_setup()
catkin_package()

catkin_install_python(PROGRAMS
  scripts/opponent_vehicle.py
  scripts/opponent_controller.py
  scripts/static_obstacle_manager.py
  scripts/scan_overlay.py
  scripts/tracking_merger.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION}
)

install(DIRECTORY launch DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
