#!/usr/bin/env python3
"""scan_overlay — sensor-level VIL seam / LiDAR merging (ROS 1 port).

  /scan_raw (real or simulated lidar) ─┐
  /sim/dynamic_obstacles  (virtual)   ─┼─► /scan  (real ranges + virtual boxes)
  /sim/static_obstacles   (virtual)   ─┘

Republishes the base scan UNCHANGED (passthrough) until fresh virtual obstacles
arrive, then overlays each as a square of side `size` centred at (x_m, y_m)
(min(real_range, box_range) per beam). Everything downstream of /scan
(detection, tracking, localization) sees the virtual objects as if real.

ROS 1 f110_msgs/Obstacle has no `theta` field, so the box heading is taken from
the opponent odometry (/opp_racecar/odom) for the opponent (id == ~opponent_id)
and 0 for static obstacles (squares; heading barely matters).

Active only while /vp/inject_mode == 'overlay' (the other seam, 'merge', is
tracking_merger; the two are mutually exclusive).
"""
import math
import threading

import numpy as np
import rospy
import tf2_ros
from f110_msgs.msg import ObstacleArray
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import String

from virtual_perception import yaw_from_quat


def overlay_box(scan, cx, cy, theta, half, px, py, dx, dy):
    """min(scan, distance to a `2*half` square centred at (cx, cy), rotated by
    theta) per beam (ray vs 4 edges). scan/dx/dy are arrays over beams."""
    c, s = math.cos(theta), math.sin(theta)
    loc = np.array([[-half, -half], [half, -half], [half, half], [-half, half]])
    V = loc @ np.array([[c, s], [-s, c]]) + np.array([cx, cy])
    E = np.roll(V, -1, 0) - V
    for a, e in zip(V, E):
        det = e[0] * dy - e[1] * dx
        safe = np.abs(det) > 1e-12
        den = np.where(safe, det, 1.0)
        wx, wy = a[0] - px, a[1] - py
        t = (e[0] * wy - e[1] * wx) / den
        u = (dx * wy - dy * wx) / den
        ok = safe & (t > 0) & (u >= 0) & (u <= 1) & (t < scan)
        scan = np.where(ok, t, scan)
    return scan


class ScanOverlay:
    def __init__(self):
        p = rospy.get_param
        in_topic = p('~in_topic', '/scan_raw')
        out_topic = p('~out_topic', '/scan')
        obstacle_topics = p('~obstacle_topics', ['/sim/dynamic_obstacles', '/sim/static_obstacles'])
        self.scan_dist = float(p('~scan_distance_to_base_link', 0.275))
        self.watchdog = float(p('~watchdog_sec', 0.5))
        self.opponent_id = int(p('~opponent_id', 1))
        self.map_frame = p('~map_frame', 'map')
        self.enabled = str(p('~inject_mode', 'overlay')).strip().lower() == 'overlay'

        self.lock = threading.Lock()
        self.ego = None          # (x, y, yaw) base_link in map
        self.opp_yaw = 0.0
        self.obs = {}            # topic -> (obstacles, recv_time)

        # rospy runs each subscriber in its own thread, so the /tf listener keeps
        # filling the buffer while _scan_cb waits in lookup_transform at the scan
        # stamp (keeps the boxes pinned instead of trailing the motion).
        self.tf_buffer = tf2_ros.Buffer(rospy.Duration(5.0))
        self.tf_listener = tf2_ros.TransformListener(self.tf_buffer)

        for topic in obstacle_topics:
            rospy.Subscriber(topic, ObstacleArray, self._obs_cb, callback_args=topic, queue_size=10)
        rospy.Subscriber(p('~ego_odom_topic', '/car_state/odom'), Odometry, self._ego_cb, queue_size=10)
        rospy.Subscriber(p('~opp_odom_topic', '/opp_racecar/odom'), Odometry, self._opp_cb, queue_size=10)
        rospy.Subscriber('/vp/inject_mode', String, self._mode_cb, queue_size=10)

        self.pub = rospy.Publisher(out_topic, LaserScan, queue_size=10)
        rospy.Subscriber(in_topic, LaserScan, self._scan_cb, queue_size=1, buff_size=2 ** 20)
        rospy.loginfo('[scan_overlay] %s -> %s (passthrough until virtual obstacles arrive; mode=%s)',
                      in_topic, out_topic, 'overlay' if self.enabled else 'merge')

    def _obs_cb(self, msg, topic):
        with self.lock:
            self.obs[topic] = (list(msg.obstacles), rospy.Time.now())

    def _ego_cb(self, msg):
        q = msg.pose.pose
        self.ego = (q.position.x, q.position.y, yaw_from_quat(q.orientation))

    def _opp_cb(self, msg):
        self.opp_yaw = yaw_from_quat(msg.pose.pose.orientation)

    def _mode_cb(self, msg):
        self.enabled = msg.data.strip().lower() == 'overlay'

    def _fresh_obstacles(self):
        now = rospy.Time.now()
        out = []
        with self.lock:
            for obstacles, t in self.obs.values():
                if (now - t).to_sec() < self.watchdog:
                    out.extend(obstacles)
        return out

    def _laser_pose(self, stamp, frame_id):
        """Laser origin (x, y, yaw) in map AT THE SCAN STAMP (same transform RViz
        and the consumers use to project the scan). Falls back to the latest
        ego odom + mounting offset if TF is not available."""
        try:
            tf = self.tf_buffer.lookup_transform(self.map_frame, frame_id, stamp,
                                                 rospy.Duration(0.005))
            t = tf.transform
            return t.translation.x, t.translation.y, yaw_from_quat(t.rotation)
        except Exception:  # noqa: BLE001 — any tf2 failure -> odom fallback
            if self.ego is None:
                return None
            ex, ey, eyaw = self.ego
            return (ex + self.scan_dist * math.cos(eyaw),
                    ey + self.scan_dist * math.sin(eyaw), eyaw)

    def _scan_cb(self, msg):
        obstacles = self._fresh_obstacles() if self.enabled else []
        pose = self._laser_pose(msg.header.stamp, msg.header.frame_id) if obstacles else None
        if pose is None:
            self.pub.publish(msg)                       # passthrough
            return

        px, py, yaw = pose
        n = len(msg.ranges)
        ang = yaw + msg.angle_min + np.arange(n) * msg.angle_increment
        dx, dy = np.cos(ang), np.sin(ang)

        orig = np.asarray(msg.ranges, dtype=np.float64)
        valid = np.isfinite(orig) & (orig > 0.0)
        eff = np.where(valid, orig, msg.range_max)      # no-return -> open for overlay
        work = eff.copy()
        for o in obstacles:
            half = max(float(o.size), 0.01) / 2.0
            theta = self.opp_yaw if o.id == self.opponent_id else 0.0
            work = overlay_box(work, float(o.x_m), float(o.y_m), theta, half, px, py, dx, dy)

        hit = work < eff
        out = LaserScan()
        out.header = msg.header
        out.angle_min = msg.angle_min
        out.angle_max = msg.angle_max
        out.angle_increment = msg.angle_increment
        out.time_increment = msg.time_increment
        out.scan_time = msg.scan_time
        out.range_min = msg.range_min
        out.range_max = msg.range_max
        out.ranges = np.where(hit, work, orig).astype(np.float32).tolist()
        out.intensities = msg.intensities
        self.pub.publish(out)


if __name__ == '__main__':
    rospy.init_node('scan_overlay')
    ScanOverlay()
    rospy.spin()
