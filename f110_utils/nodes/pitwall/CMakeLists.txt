cmake_minimum_required(VERSION 3.0.2)
project(pitwall)

add_compile_options(-std=c++14)

find_package(catkin REQUIRED COMPONENTS roscpp rospy std_msgs rviz pluginlib)
find_package(Qt5 REQUIRED COMPONENTS Core Widgets)

catkin_python_setup()

catkin_package(
  INCLUDE_DIRS include
  LIBRARIES pitwall
  CATKIN_DEPENDS roscpp rospy std_msgs
)

include_directories(include ${catkin_INCLUDE_DIRS})

# --- C++ producer library: pitwall::log / pitwall::event -------------------
add_library(pitwall src/pitwall.cpp)
target_link_libraries(pitwall ${catkin_LIBRARIES})

# --- RViz panel ------------------------------------------------------------
set(CMAKE_AUTOMOC ON)
add_library(pitwall_panel
  src/pitwall_panel.cpp
  include/pitwall/pitwall_panel.hpp)
# QT_NO_KEYWORDS: no clash between Qt's signals/slots/emit macros and boost
target_compile_definitions(pitwall_panel PRIVATE QT_NO_KEYWORDS)
target_link_libraries(pitwall_panel ${catkin_LIBRARIES} Qt5::Widgets Qt5::Core)

catkin_install_python(PROGRAMS scripts/monitor_node.py
  DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})

install(TARGETS pitwall pitwall_panel
  ARCHIVE DESTINATION ${CATKIN_PACKAGE_LIB_DESTINATION}
  LIBRARY DESTINATION ${CATKIN_PACKAGE_LIB_DESTINATION}
  RUNTIME DESTINATION ${CATKIN_PACKAGE_BIN_DESTINATION})
install(DIRECTORY include/${PROJECT_NAME}/
  DESTINATION ${CATKIN_PACKAGE_INCLUDE_DESTINATION})
install(FILES plugin_description.xml
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
install(DIRECTORY launch
  DESTINATION ${CATKIN_PACKAGE_SHARE_DESTINATION})
