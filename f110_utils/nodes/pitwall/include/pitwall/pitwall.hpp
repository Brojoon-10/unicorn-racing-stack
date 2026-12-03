// pitwall (ROS 1) — one-line telemetry logging for the UNICORN racing stack.
//
//   pitwall::log("speed", 2.0);      // -> /pitwall/speed  (std_msgs/Float64)
//   pitwall::event("lap_start");     // -> /pitwall/events (std_msgs/String)
//
// Publishers are advertised lazily and publish ONLY while something subscribes
// (pitwall panel / rosbag record / foxglove_bridge); otherwise a cheap no-op.
// Requires ros::init() to have run; before that the calls do nothing.
#pragma once

#include <string>

namespace pitwall
{

void log(const std::string & key, double value);
void event(const std::string & name);

}  // namespace pitwall
