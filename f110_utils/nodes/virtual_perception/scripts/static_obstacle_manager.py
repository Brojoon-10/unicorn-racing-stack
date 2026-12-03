#!/usr/bin/env python3
"""static_obstacle_manager — click-to-place virtual static obstacles (ROS 1).

The pitwall RViz config has a "Publish Point" tool on ~click_topic
(default /vp/clicked_point — NOT /clicked_point, which the f110 simulator burns
into its map and set_pose/save_carto_map also listen to). Each click appends a
static obstacle; all are published as f110_msgs/ObstacleArray on
/sim/static_obstacles (-> scan_overlay, tracking_merger, opponent collision).
/sim/clear_obstacles (Empty) removes them all.
"""
import rospy
from f110_msgs.msg import Obstacle, ObstacleArray
from geometry_msgs.msg import PointStamped
from std_msgs.msg import Empty
from visualization_msgs.msg import Marker, MarkerArray


class StaticObstacleManager:
    def __init__(self):
        self.size = float(rospy.get_param('~size', 0.3))
        self.obstacles = []
        self._prev_n = 0
        self.pub = rospy.Publisher(rospy.get_param('~topic', '/sim/static_obstacles'),
                                   ObstacleArray, queue_size=10)
        # shares the opponent's marker topic -> one RViz MarkerArray display shows both
        self.viz = rospy.Publisher('/vil/opponents_viz', MarkerArray, queue_size=1)
        click_topic = rospy.get_param('~click_topic', '/vp/clicked_point')
        rospy.Subscriber(click_topic, PointStamped, self._click_cb, queue_size=10)
        rospy.Subscriber('/sim/clear_obstacles', Empty, self._clear_cb, queue_size=1)
        rospy.Timer(rospy.Duration(0.1), self._publish)
        rospy.loginfo('[static_obstacle_manager] "Publish Point" on %s adds; /sim/clear_obstacles clears',
                      click_topic)

    def _click_cb(self, msg):
        self.obstacles.append((msg.point.x, msg.point.y))
        rospy.loginfo('[static_obstacle_manager] added @ (%.2f, %.2f) (total %d)',
                      msg.point.x, msg.point.y, len(self.obstacles))

    def _clear_cb(self, _msg):
        n = len(self.obstacles)
        self.obstacles = []
        rospy.loginfo('[static_obstacle_manager] cleared %d obstacles', n)

    def _publish(self, _event):
        stamp = rospy.Time.now()
        arr = ObstacleArray()
        arr.header.stamp = stamp
        arr.header.frame_id = 'map'
        viz = MarkerArray()
        for i, (x, y) in enumerate(list(self.obstacles)):
            o = Obstacle()
            o.id = 100 + i
            o.x_m, o.y_m = x, y
            o.size = self.size
            o.is_static = True
            o.is_visible = True
            arr.obstacles.append(o)

            m = Marker()
            m.header.frame_id = 'map'
            m.header.stamp = stamp
            m.ns, m.id = 'static_obs', i
            m.type = Marker.CUBE
            m.action = Marker.ADD
            m.lifetime = rospy.Duration(0.3)
            m.pose.position.x, m.pose.position.y, m.pose.position.z = x, y, 0.1
            m.pose.orientation.w = 1.0
            m.scale.x = m.scale.y = self.size
            m.scale.z = 0.2
            m.color.b, m.color.a = 1.0, 0.8
            viz.markers.append(m)
        # per-id DELETE (not DELETEALL: the topic is shared with the opponent box)
        for i in range(len(self.obstacles), self._prev_n):
            dm = Marker()
            dm.header.frame_id = 'map'
            dm.ns, dm.id = 'static_obs', i
            dm.action = Marker.DELETE
            viz.markers.append(dm)
        self._prev_n = len(self.obstacles)
        self.pub.publish(arr)
        if viz.markers:
            self.viz.publish(viz)


if __name__ == '__main__':
    rospy.init_node('static_obstacle_manager')
    StaticObstacleManager()
    rospy.spin()
