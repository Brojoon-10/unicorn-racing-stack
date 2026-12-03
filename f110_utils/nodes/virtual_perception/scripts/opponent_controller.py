#!/usr/bin/env python3
"""opponent_controller — drives the virtual opponent (ROS 1 port).

Publishes AckermannDriveStamped on /opp_drive for opponent_vehicle. Mode is
picked at runtime from the pitwall panel via /sim/opp_mode:

  - "manual": teleop — run `rosrun teleop_twist_keyboard teleop_twist_keyboard.py
              cmd_vel:=/opp_cmd_vel` (Twist -> speed/steer). Default.
  - "path"  : pure pursuit along /global_waypoints (or centerline.csv next to the map).
  - "ftg"   : Follow-The-Gap on the opponent's own lidar (/opp_scan).

Panel speed +/- (/sim/opp_speed_delta) moves the speed cap in every mode.
"""
import csv
import math
import os

import numpy as np
import rospy
from ackermann_msgs.msg import AckermannDriveStamped
from f110_msgs.msg import WpntArray
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, Float32, String

from virtual_perception import yaw_from_quat


class FollowTheGap:
    """Follow-The-Gap (numpy-only, angles from scan metadata)."""
    PREPROCESS_CONV_SIZE = 3
    STRAIGHTS_STEERING_ANGLE = np.pi / 18   # 10 deg
    MILD_CURVE_ANGLE = np.pi / 6            # 30 deg
    ULTRASTRAIGHTS_ANGLE = np.pi / 60       # 3 deg
    MAX_STEER = 0.4

    def __init__(self, safety_radius=30, max_lidar_dist=20.0, range_offset=0, track_width=2.0):
        self.SAFETY_RADIUS = int(safety_radius)
        self.MAX_LIDAR_DIST = float(max_lidar_dist)
        self.range_offset = int(range_offset)
        self.track_width = float(track_width)
        self.velocity = 0.0

    def set_vel(self, v):
        self.velocity = float(v)

    def _preprocess(self, ranges):
        if self.range_offset > 0:
            ranges = ranges[self.range_offset:len(ranges) - self.range_offset]
        proc = np.asarray(ranges, dtype=np.float64)
        proc = np.nan_to_num(proc, nan=self.MAX_LIDAR_DIST, posinf=self.MAX_LIDAR_DIST)
        kernel = np.ones(self.PREPROCESS_CONV_SIZE) / self.PREPROCESS_CONV_SIZE
        return np.clip(np.convolve(proc, kernel, 'same'), 0.0, self.MAX_LIDAR_DIST)

    def _safety_border(self, ranges):
        filtered = ranges.copy()
        n = len(ranges)
        i = 0
        while i < n - 1:
            if ranges[i + 1] - ranges[i] > 0.5:
                for j in range(self.SAFETY_RADIUS):
                    if i + j < n:
                        filtered[i + j] = min(filtered[i + j], ranges[i])
                i += max(self.SAFETY_RADIUS - 2, 1)
            i += 1
        i = n - 1
        while i > 0:
            if ranges[i - 1] - ranges[i] > 0.5:
                for j in range(self.SAFETY_RADIUS):
                    if i - j >= 0:
                        filtered[i - j] = min(filtered[i - j], ranges[i])
                i -= max(self.SAFETY_RADIUS - 2, 1)
            i -= 1
        return filtered

    def _radius(self, max_speed):
        return min(5.0, self.track_width / 2.0 + 2.0 * (self.velocity / max(max_speed, 1e-3)))

    @staticmethod
    def _find_largest_gap(ranges, radius):
        bin_ranges = np.where(ranges >= radius, 1, 0)
        if bin_ranges.sum() == 0:
            return None
        bin_diffs = np.abs(np.diff(bin_ranges))
        bin_diffs[0] = 1
        bin_diffs[-1] = 1
        diff_idxs = bin_diffs.nonzero()[0]
        high_gaps = [np.mean(bin_ranges[diff_idxs[i]:diff_idxs[i + 1]]) > 0.5
                     for i in range(len(diff_idxs) - 1)]
        widths = np.array(high_gaps) * np.diff(diff_idxs)
        if len(widths) == 0 or widths.max() <= 0:
            return None
        gap_left = diff_idxs[int(np.argmax(widths))]
        return gap_left, gap_left + int(widths.max())

    def process(self, ranges, angle_min, angle_increment, max_speed):
        proc = self._safety_border(self._preprocess(ranges))
        gap = self._find_largest_gap(proc, self._radius(max_speed))
        if gap is None:
            return 0.3 * max_speed, 0.0
        beam_idx = (gap[0] + gap[1]) // 2 + self.range_offset
        steer = float(np.clip(angle_min + beam_idx * angle_increment, -self.MAX_STEER, self.MAX_STEER))
        a = abs(steer)
        if a > self.MILD_CURVE_ANGLE:
            return 0.30 * max_speed, steer
        if a > self.STRAIGHTS_STEERING_ANGLE:
            return 0.45 * max_speed, steer
        if a > self.ULTRASTRAIGHTS_ANGLE:
            return 0.80 * max_speed, steer
        return max_speed, steer


class OpponentController:
    def __init__(self):
        p = rospy.get_param
        self.mode = p('~mode', 'manual')
        self.max_speed = float(p('~max_speed', 2.0))
        self.wheelbase = float(p('~wheelbase', 0.33))
        self.lookahead = float(p('~lookahead', 1.2))
        self.steer_gain = float(p('~teleop_steer_gain', 1.0))
        self.path_pts = None
        self.path_speeds = None
        self._load_centerline(p('~map_path', ''), p('~centerline_csv', 'centerline.csv'))

        self.ftg = FollowTheGap(safety_radius=p('~ftg_safety_radius', 30),
                                max_lidar_dist=p('~ftg_max_lidar_dist', 10.0),
                                range_offset=p('~ftg_range_offset', 0),
                                track_width=p('~track_width', 2.0))
        self.scan = self.odom = self.teleop = None

        self.drive_pub = rospy.Publisher(p('~opp_drive_topic', '/opp_drive'),
                                         AckermannDriveStamped, queue_size=10)
        self.opp_lidar_pub = rospy.Publisher('/sim/opp_lidar_enable', Bool, queue_size=1, latch=False)

        rospy.Subscriber(p('~opp_scan_topic', '/opp_scan'), LaserScan, self._scan_cb, queue_size=1)
        rospy.Subscriber(p('~opp_odom_topic', '/opp_racecar/odom'), Odometry, self._odom_cb, queue_size=1)
        rospy.Subscriber(p('~global_wpnts_topic', '/global_waypoints'), WpntArray, self._wp_cb, queue_size=1)
        rospy.Subscriber('/sim/opp_mode', String, self._mode_cb, queue_size=1)
        rospy.Subscriber('/sim/opp_speed_delta', Float32, self._speed_cb, queue_size=10)
        rospy.Subscriber('/opp_cmd_vel', Twist, self._teleop_cb, queue_size=1)

        rospy.Timer(rospy.Duration(0.025), self._loop)   # 40 Hz
        rospy.loginfo('[opponent_controller] up (mode=%s, max_speed=%.1f). Pick Path/FTG on the pitwall panel.',
                      self.mode, self.max_speed)

    def _load_centerline(self, map_path, csv_name):
        """Fallback path source until /global_waypoints arrives: centerline.csv
        (columns x_m,y_m) next to the map yaml."""
        if not map_path:
            return
        csv_path = os.path.join(os.path.dirname(os.path.abspath(map_path)), csv_name)
        if not os.path.exists(csv_path):
            return
        xs, ys = [], []
        try:
            with open(csv_path, 'r') as f:
                for row in csv.DictReader(f):
                    xs.append(float(row['x_m']))
                    ys.append(float(row['y_m']))
        except Exception as e:  # noqa: BLE001
            rospy.logwarn('[opponent_controller] could not read %s (%s)', csv_path, e)
            return
        if xs:
            self.path_pts = np.column_stack([xs, ys])
            rospy.loginfo('[opponent_controller] centerline (%d pts) from %s', len(xs), csv_path)

    # --- callbacks ---
    def _scan_cb(self, msg):
        self.scan = msg

    def _odom_cb(self, msg):
        self.odom = msg

    def _wp_cb(self, msg):
        if msg.wpnts:
            self.path_pts = np.array([[w.x_m, w.y_m] for w in msg.wpnts])
            spd = np.array([w.vx_mps for w in msg.wpnts])
            self.path_speeds = spd if np.any(spd > 0.0) else None

    def _teleop_cb(self, msg):
        self.teleop = msg

    def _mode_cb(self, msg):
        m = msg.data.strip().lower()
        if m in ('manual', 'path', 'ftg'):
            self.mode = m
            rospy.loginfo('[opponent_controller] mode -> %s', m)
            if m == 'ftg':
                self.opp_lidar_pub.publish(Bool(data=True))   # FTG needs the opponent lidar

    def _speed_cb(self, msg):
        self.max_speed = float(np.clip(self.max_speed + msg.data, 0.0, 8.0))
        rospy.loginfo('[opponent_controller] speed cap %.1f m/s', self.max_speed)

    def _pure_pursuit(self):
        q = self.odom.pose.pose
        x, y, yaw = q.position.x, q.position.y, yaw_from_quat(q.orientation)
        pts = self.path_pts
        n = len(pts)
        nearest = int(np.argmin(np.hypot(pts[:, 0] - x, pts[:, 1] - y)))
        idx = nearest
        for k in range(n):
            j = (nearest + k) % n
            if math.hypot(pts[j, 0] - x, pts[j, 1] - y) >= self.lookahead:
                idx = j
                break
        dx, dy = pts[idx, 0] - x, pts[idx, 1] - y
        lx = math.cos(-yaw) * dx - math.sin(-yaw) * dy
        ly = math.sin(-yaw) * dx + math.cos(-yaw) * dy
        l2 = lx * lx + ly * ly
        if l2 < 1e-6 or lx <= 0.0:
            return 0.5, 0.0
        steer = float(np.clip(math.atan(self.wheelbase * (2.0 * ly / l2)), -0.4, 0.4))
        cruise = float(self.path_speeds[idx]) if self.path_speeds is not None else self.max_speed
        return min(cruise, self.max_speed), steer

    def _loop(self, _event):
        if self.mode == 'manual':
            if self.teleop is None:
                return
            speed = float(np.clip(self.teleop.linear.x, -self.max_speed, self.max_speed))
            steer = float(np.clip(self.teleop.angular.z * self.steer_gain, -0.4, 0.4))
        elif self.mode == 'ftg':
            if self.scan is None:
                return
            v = 0.0
            if self.odom is not None:
                v = math.hypot(self.odom.twist.twist.linear.x, self.odom.twist.twist.linear.y)
            self.ftg.set_vel(v)
            speed, steer = self.ftg.process(self.scan.ranges, self.scan.angle_min,
                                            self.scan.angle_increment, self.max_speed)
        elif self.mode == 'path':
            if self.odom is None or self.path_pts is None:
                return
            speed, steer = self._pure_pursuit()
        else:
            return
        msg = AckermannDriveStamped()
        msg.header.stamp = rospy.Time.now()
        msg.drive.speed = float(speed)
        msg.drive.steering_angle = float(steer)
        self.drive_pub.publish(msg)


if __name__ == '__main__':
    rospy.init_node('opponent_controller')
    OpponentController()
    rospy.spin()
