#!/usr/bin/env python3
"""tracking_merger — object-level VIL seam (ROS 1 port).

  /tracking/obstacles_raw (real tracking) ─┐
  /sim/dynamic_obstacles  (virtual)       ─┼─► /tracking/obstacles (merged)
  /sim/static_obstacles   (virtual)       ─┘

When virtual perception is on, base_system sets the rosparam
/virtual_perception/tracking_out = /tracking/obstacles_raw so multi_tracking
publishes there and this node owns /tracking/obstacles. Real tracking output is
always passed through; the virtual obstacles are added only while
/vp/inject_mode == 'merge' (in 'overlay' mode they already enter via the lidar
through scan_overlay -> detect -> tracking, so adding them here would double them).
Virtual obstacles get their Frenet fields from /global_waypoints.
"""
import threading

import numpy as np
import rospy
from f110_msgs.msg import ObstacleArray, WpntArray
from std_msgs.msg import String

try:
    from frenet_converter.frenet_converter import FrenetConverter
except Exception:  # noqa: BLE001
    FrenetConverter = None


class TrackingMerger:
    def __init__(self):
        p = rospy.get_param
        in_topic = p('~in_topic', '/tracking/obstacles_raw')
        out_topic = p('~out_topic', '/tracking/obstacles')
        virtual_topics = p('~virtual_topics', ['/sim/dynamic_obstacles', '/sim/static_obstacles'])
        self.watchdog = float(p('~watchdog_sec', 0.5))
        # drop virtual/real obstacles further than this from the raceline (walls); 0 = off
        self.max_obstacle_d = float(p('~max_obstacle_d', 1.0))
        self.merge_enabled = str(p('~inject_mode', 'overlay')).strip().lower() == 'merge'

        self.lock = threading.Lock()
        self.real = None        # (obstacles, time)
        self.virt = {}          # topic -> (obstacles, time)
        self.converter = None

        for t in virtual_topics:
            rospy.Subscriber(t, ObstacleArray, self._virt_cb, callback_args=t, queue_size=10)
        rospy.Subscriber(in_topic, ObstacleArray, self._real_cb, queue_size=10)
        rospy.Subscriber('/vp/inject_mode', String, self._mode_cb, queue_size=10)
        rospy.Subscriber('/global_waypoints', WpntArray, self._gb_cb, queue_size=1)
        self.pub = rospy.Publisher(out_topic, ObstacleArray, queue_size=10)
        rospy.Timer(rospy.Duration(1.0 / float(p('~rate_hz', 25.0))), self._tick)
        rospy.loginfo('[tracking_merger] %s + virtual -> %s (mode=%s)', in_topic, out_topic,
                      'merge' if self.merge_enabled else 'overlay')

    def _real_cb(self, msg):
        with self.lock:
            self.real = (list(msg.obstacles), rospy.Time.now())

    def _virt_cb(self, msg, topic):
        with self.lock:
            self.virt[topic] = (list(msg.obstacles), rospy.Time.now())

    def _mode_cb(self, msg):
        self.merge_enabled = msg.data.strip().lower() == 'merge'

    def _gb_cb(self, msg):
        if FrenetConverter is None or len(msg.wpnts) < 3 or self.converter is not None:
            return
        x = np.array([w.x_m for w in msg.wpnts])
        y = np.array([w.y_m for w in msg.wpnts])
        try:
            self.converter = FrenetConverter(x, y)
        except Exception as e:  # noqa: BLE001
            rospy.logwarn('[tracking_merger] FrenetConverter init failed: %s', e)

    def _fill_frenet(self, obstacles):
        """Fill s/d for obstacles that only carry x/y (virtual ones) and drop the
        ones outside the racing corridor. Real tracking output already has s/d."""
        if self.converter is None:
            return obstacles
        kept = []
        for o in obstacles:
            if o.s_center == 0.0 and o.s_start == 0.0 and o.d_center == 0.0:
                try:
                    fr = np.asarray(self.converter.get_frenet(np.array([o.x_m]), np.array([o.y_m])),
                                    dtype=np.float64).reshape(2, -1)
                    s, d = float(fr[0, 0]), float(fr[1, 0])
                except Exception:  # noqa: BLE001
                    continue
                half = max(o.size, 0.05) * 0.5
                o.s_center, o.d_center = s, d
                o.s_start, o.s_end = s - half, s + half
                o.d_left, o.d_right = d + half, d - half
            if self.max_obstacle_d > 0.0 and abs(o.d_center) > self.max_obstacle_d:
                continue
            kept.append(o)
        return kept

    def _fresh(self, entry, now):
        if entry is None:
            return []
        obs, t = entry
        return obs if (now - t).to_sec() < self.watchdog else []

    def _tick(self, _event):
        now = rospy.Time.now()
        out = ObstacleArray()
        out.header.stamp = now
        out.header.frame_id = 'map'
        with self.lock:
            real = list(self._fresh(self.real, now))
            virt = [o for e in self.virt.values() for o in self._fresh(e, now)] if self.merge_enabled else []
        out.obstacles = real + self._fill_frenet(virt)
        self.pub.publish(out)


if __name__ == '__main__':
    rospy.init_node('tracking_merger')
    TrackingMerger()
    rospy.spin()
