#!/usr/bin/env python3
"""opponent_vehicle — engine-agnostic virtual opponent (sim AND real car), ROS 1.

A single virtual opponent driven by a kinematic bicycle model. It is not part of
any physics engine, so the same node spawns an opponent next to the f110
simulator AND next to the real car (where scan_overlay draws it into the real
LiDAR scan).

Inputs:
  /opp_drive (AckermannDriveStamped)  : speed + steering from opponent_controller
  ~spawn_topic (PoseStamped)          : RViz "2D Nav Goal" tool set to /goal_pose
                                        -> spawn / relocate (NOT /move_base_simple/goal,
                                        which start_spline_node_v2 already uses)
  /sim/remove_opponent (Empty)        : park off-map / hide
  ~ego_odom_topic (Odometry)          : ego pose (collision + the opponent's own lidar)
  /sim/opp_lidar_enable (Bool)        : opponent self-lidar on/off
  /sim/static_obstacles (ObstacleArray): static obstacles (collision + own lidar)
Outputs:
  /sim/dynamic_obstacles (ObstacleArray, id=1) -> scan_overlay + tracking_merger
  /opp_racecar/odom (Odometry), TF map -> opp_racecar/base_link
  /opp_scan (LaserScan)               : opponent's own lidar (FTG); needs the
                                        2D-RayCaster + range_libc, else disabled
  /vil/opponents_viz (MarkerArray)
"""
import math

import numpy as np
import rospy
import tf2_ros
from ackermann_msgs.msg import AckermannDriveStamped
from f110_msgs.msg import Obstacle, ObstacleArray
from geometry_msgs.msg import PoseStamped, TransformStamped
from nav_msgs.msg import Odometry
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, Empty
from visualization_msgs.msg import Marker, MarkerArray

from virtual_perception import (find_raycaster_dir, load_raycast_engine,
                                quat_from_yaw, yaw_from_quat)


class OpponentVehicle:
    PARK = (1000.0, 1000.0, 0.0)

    def __init__(self):
        p = rospy.get_param
        self.wheelbase = float(p('~wheelbase', 0.33))
        self.length = float(p('~length', 0.58))
        self.box_size = float(p('~box_size', 0.2))      # detection box side (m) at base_link
        self.opp_scan_on = bool(p('~opp_lidar_default_on', True))
        self.beams = int(p('~scan_beams', 1080))
        self.fov = float(p('~scan_fov', 4.7))
        self.max_range = float(p('~max_range', 10.0))
        self.scan_dist = float(p('~scan_distance_to_base_link', 0.27))
        self.opp_frame = p('~opp_frame', 'opp_racecar/base_link')
        self.opp_laser_frame = p('~opp_laser_frame', 'opp_racecar/laser')
        rate = float(p('~rate_hz', 40.0))

        self.has_opp = bool(p('~start_with_opp', False))
        self.x, self.y, self.th = self.PARK
        self.v = 0.0
        self.cmd_speed = 0.0
        self.cmd_steer = 0.0
        self.ego_pose = None
        self.static_obs = []          # [(x, y, half), ...]
        self._in_collision = False

        # opponent's OWN lidar (map + ego box + static obstacles) for FTG
        self.eng = None
        map_path = p('~map_path', '')
        rc_dir = p('~raycaster_dir', '') or find_raycaster_dir()
        if not map_path:
            rospy.logwarn('[opponent_vehicle] no ~map_path -> opponent self-lidar disabled (FTG unavailable)')
        elif not rc_dir:
            rospy.logwarn('[opponent_vehicle] 2D-RayCaster not found (git submodule f110_utils/libs/raycaster, '
                          'or set RAYCASTER_DIR) -> opponent self-lidar disabled (FTG unavailable)')
        else:
            try:
                engine_cls = load_raycast_engine(rc_dir)
                occ, res, origin = engine_cls.load_map_yaml(map_path)
                self.eng = engine_cls('rm', max_range_m=self.max_range).set_map(occ, res, origin)
                rospy.loginfo('[opponent_vehicle] opponent lidar map loaded from %s', map_path)
            except Exception as e:  # noqa: BLE001 — any failure just disables the self-lidar
                rospy.logwarn('[opponent_vehicle] opponent self-lidar disabled (%s). '
                              'Build range_libc: pip install --no-build-isolation -e '
                              '<raycaster>/range_libc/pywrapper', e)

        self.obs_pub = rospy.Publisher(p('~dynamic_obstacles_topic', '/sim/dynamic_obstacles'),
                                       ObstacleArray, queue_size=10)
        self.viz_pub = rospy.Publisher('/vil/opponents_viz', MarkerArray, queue_size=1)
        self.odom_pub = rospy.Publisher(p('~opp_odom_topic', '/opp_racecar/odom'), Odometry, queue_size=10)
        self.scan_pub = rospy.Publisher(p('~opp_scan_topic', '/opp_scan'), LaserScan, queue_size=1)
        self.br = tf2_ros.TransformBroadcaster()

        rospy.Subscriber(p('~opp_drive_topic', '/opp_drive'), AckermannDriveStamped, self._drive_cb, queue_size=1)
        rospy.Subscriber(p('~spawn_topic', '/goal_pose'), PoseStamped, self._spawn_cb, queue_size=1)
        rospy.Subscriber('/sim/remove_opponent', Empty, self._remove_cb, queue_size=1)
        rospy.Subscriber(p('~ego_odom_topic', '/car_state/odom'), Odometry, self._ego_cb, queue_size=1)
        rospy.Subscriber('/sim/opp_lidar_enable', Bool, self._lidar_cb, queue_size=1)
        rospy.Subscriber('/sim/static_obstacles', ObstacleArray, self._static_cb, queue_size=1)

        self.dt = 1.0 / rate
        rospy.Timer(rospy.Duration(self.dt), self._loop)
        rospy.loginfo('[opponent_vehicle] up (has_opp=%s). Spawn with the RViz "Spawn Opponent" '
                      'goal tool (topic %s).', self.has_opp, p('~spawn_topic', '/goal_pose'))

    # ---- callbacks ----
    def _drive_cb(self, msg):
        self.cmd_speed = float(msg.drive.speed)
        self.cmd_steer = float(msg.drive.steering_angle)

    def _ego_cb(self, msg):
        q = msg.pose.pose
        self.ego_pose = (q.position.x, q.position.y, yaw_from_quat(q.orientation))

    def _spawn_cb(self, msg):
        self.x, self.y = msg.pose.position.x, msg.pose.position.y
        self.th = yaw_from_quat(msg.pose.orientation)
        self.v = self.cmd_speed = self.cmd_steer = 0.0
        rospy.loginfo('[opponent_vehicle] %s at (%.2f, %.2f)',
                      'moved' if self.has_opp else 'SPAWNED', self.x, self.y)
        self.has_opp = True

    def _remove_cb(self, _msg):
        if not self.has_opp:
            return
        self.has_opp = False
        self.x, self.y, self.th = self.PARK
        self.v = 0.0
        rospy.loginfo('[opponent_vehicle] REMOVED (parked off-map)')

    def _lidar_cb(self, msg):
        self.opp_scan_on = bool(msg.data)
        rospy.loginfo('[opponent_vehicle] opponent self-lidar %s', 'ON' if self.opp_scan_on else 'OFF')

    def _static_cb(self, msg):
        self.static_obs = [(o.x_m, o.y_m, 0.5 * max(float(o.size), 0.05)) for o in msg.obstacles]

    def _collides(self, x, y):
        """Circle-vs-circle against static obstacles and the ego."""
        half = 0.5 * self.length
        for sx, sy, shalf in self.static_obs:
            if math.hypot(x - sx, y - sy) < half + shalf:
                return True
        if self.ego_pose is not None and math.hypot(x - self.ego_pose[0], y - self.ego_pose[1]) < 2 * half:
            return True
        return False

    # ---- main loop ----
    def _loop(self, _event):
        if self.has_opp:
            # kinematic bicycle; hold position (v=0) if the next pose would overlap
            self.v = self.cmd_speed
            nx = self.x + self.v * math.cos(self.th) * self.dt
            ny = self.y + self.v * math.sin(self.th) * self.dt
            nth = self.th + self.v / self.wheelbase * math.tan(self.cmd_steer) * self.dt
            if self._collides(nx, ny):
                self.v = 0.0
                if not self._in_collision:
                    rospy.logwarn('[opponent_vehicle] collision -> opponent stopped')
                self._in_collision = True
            else:
                self.x, self.y, self.th = nx, ny, nth
                self._in_collision = False

        stamp = rospy.Time.now()
        self._publish_obstacle(stamp)
        self._publish_odom_tf(stamp)
        self._publish_opp_scan(stamp)

    def _publish_obstacle(self, stamp):
        arr = ObstacleArray()
        arr.header.stamp = stamp
        arr.header.frame_id = 'map'
        if self.has_opp:
            o = Obstacle()
            o.id = 1
            o.x_m, o.y_m = self.x, self.y
            o.size = self.box_size
            o.vs = self.v
            o.is_static = False
            o.is_visible = True
            if hasattr(o, 'theta'):     # newer f110_msgs carry the heading
                o.theta = self.th
            arr.obstacles.append(o)
        self.obs_pub.publish(arr)

        # detection box in the opponent's own frame, stamp 0 -> rides the latest TF
        m = Marker()
        m.header.frame_id = self.opp_frame
        m.header.stamp = rospy.Time(0)
        m.ns, m.id = 'opp_box', 0
        m.type = Marker.CUBE
        m.action = Marker.ADD if self.has_opp else Marker.DELETE
        m.pose.position.z = 0.1
        m.pose.orientation.w = 1.0
        m.scale.x = m.scale.y = self.box_size
        m.scale.z = 0.2
        m.color.r, m.color.g, m.color.b, m.color.a = 1.0, 0.1, 0.1, 0.85
        # heading arrow so the opponent's direction is visible without a car mesh
        a = Marker()
        a.header = m.header
        a.ns, a.id = 'opp_heading', 0
        a.type = Marker.ARROW
        a.action = m.action
        a.pose.position.z = 0.15
        a.pose.orientation.w = 1.0
        a.scale.x, a.scale.y, a.scale.z = 0.5, 0.08, 0.08
        a.color.r, a.color.g, a.color.b, a.color.a = 1.0, 0.6, 0.0, 0.9
        self.viz_pub.publish(MarkerArray(markers=[m, a]))

    def _publish_odom_tf(self, stamp):
        if not self.has_opp:
            return
        qx, qy, qz, qw = quat_from_yaw(self.th)
        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = 'map'
        odom.child_frame_id = self.opp_frame
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        odom.pose.pose.orientation.x, odom.pose.pose.orientation.y = qx, qy
        odom.pose.pose.orientation.z, odom.pose.pose.orientation.w = qz, qw
        odom.twist.twist.linear.x = self.v
        self.odom_pub.publish(odom)

        t = TransformStamped()
        t.header.stamp = stamp
        t.header.frame_id = 'map'
        t.child_frame_id = self.opp_frame
        t.transform.translation.x = self.x
        t.transform.translation.y = self.y
        t.transform.rotation = odom.pose.pose.orientation
        self.br.sendTransform(t)

    def _publish_opp_scan(self, stamp):
        if self.eng is None or not self.has_opp or not self.opp_scan_on:
            return
        lx = self.x + self.scan_dist * math.cos(self.th)
        ly = self.y + self.scan_dist * math.sin(self.th)
        ego = [[self.ego_pose[0], self.ego_pose[1], self.ego_pose[2]]] if self.ego_pose else None
        ranges = self.eng.scan_with_dynamics(
            np.array([lx, ly, self.th]), self.beams, self.fov,
            opp_poses=ego, opp_size=(self.box_size, self.box_size),
            obstacles=self.static_obs or None, miss=None)
        scan = LaserScan()
        scan.header.stamp = stamp
        scan.header.frame_id = self.opp_laser_frame
        scan.angle_min = -self.fov / 2.0
        scan.angle_max = self.fov / 2.0
        scan.angle_increment = self.fov / (self.beams - 1)
        scan.range_min = 0.0
        scan.range_max = self.max_range
        scan.ranges = np.asarray(ranges, np.float32).tolist()
        self.scan_pub.publish(scan)


if __name__ == '__main__':
    rospy.init_node('opponent_vehicle')
    OpponentVehicle()
    rospy.spin()
