#!/usr/bin/env python3
"""Per-map ego start pose for the gym simulator.

gym_bridge spawns the ego at the single (sx, sy, stheta) in config/SIM/sim.yaml,
which only fits one track. If maps/<map>/sim_spawn.yaml exists:

    x: 7.547      # [m] map frame
    y: 0.310
    yaw: 0.711    # [rad]

this node waits until the bridge is up (first /car_state/odom), then moves the
ego there through /sim/initialpose (the same path as RViz "2D Pose Estimate")
and exits. Without the file it exits immediately, so other maps are unchanged.
"""
import math
import os

import rclpy
import yaml
from geometry_msgs.msg import PoseWithCovarianceStamped
from nav_msgs.msg import Odometry
from rclpy.node import Node


class SimSpawn(Node):
    def __init__(self):
        super().__init__('sim_spawn')
        self.declare_parameter('map_dir', '')
        path = os.path.join(self.get_parameter('map_dir').value, 'sim_spawn.yaml')
        self.target = None
        if os.path.isfile(path):
            with open(path) as f:
                d = yaml.safe_load(f)
            self.target = (float(d['x']), float(d['y']), float(d['yaw']))
            self.get_logger().info('spawn pose from %s: x=%.3f y=%.3f yaw=%.3f' % ((path,) + self.target))
        self.pub = self.create_publisher(PoseWithCovarianceStamped, '/sim/initialpose', 10)
        self.odom = None
        self.create_subscription(Odometry, '/car_state/odom', self._odom_cb, 10)

    def _odom_cb(self, msg):
        self.odom = msg

    def publish_spawn(self):
        x, y, yaw = self.target
        m = PoseWithCovarianceStamped()
        m.header.frame_id = 'map'
        m.header.stamp = self.get_clock().now().to_msg()
        m.pose.pose.position.x, m.pose.pose.position.y = x, y
        m.pose.pose.orientation.z, m.pose.pose.orientation.w = math.sin(yaw / 2), math.cos(yaw / 2)
        self.pub.publish(m)

    def at_target(self):
        if self.odom is None:
            return False
        p = self.odom.pose.pose.position
        return math.hypot(p.x - self.target[0], p.y - self.target[1]) < 0.1


def main():
    rclpy.init()
    node = SimSpawn()
    try:
        if node.target is None:
            return
        while rclpy.ok() and node.odom is None:          # bridge (env) is up
            rclpy.spin_once(node, timeout_sec=0.2)
        for _ in range(50):                               # retry until the ego is there (~10 s max)
            node.publish_spawn()
            end = node.get_clock().now().nanoseconds + 200_000_000
            while rclpy.ok() and node.get_clock().now().nanoseconds < end:
                rclpy.spin_once(node, timeout_sec=0.05)
            if node.at_target():
                node.get_logger().info('ego placed at the map start pose')
                return
        node.get_logger().warn('ego did not reach the spawn pose (is gym_bridge running?)')
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
