"""pitwall (ROS 1) — one-line telemetry logging for the UNICORN racing stack.

    import pitwall
    pitwall.log("speed", 2.0)          # -> /pitwall/speed  (std_msgs/Float64)
    pitwall.event("lap 3 completed")   # -> /pitwall/events (std_msgs/String)

Publishers are created lazily and publish ONLY while something subscribes
(the pitwall RViz panel, `rosbag record` from record.launch, foxglove_bridge),
otherwise each call is a cheap no-op. Call from any rospy node after
rospy.init_node(); before that it silently does nothing.
"""
import os
import threading

import rospy
from std_msgs.msg import Float64, String

_lock = threading.Lock()
_scalar_pubs = {}
_event_pub = None

# Topic prefix; override with env PITWALL_TOPIC_PREFIX (e.g. "/_pitwall").
_PREFIX = (os.environ.get("PITWALL_TOPIC_PREFIX") or "/pitwall").rstrip("/") or "/pitwall"


def _sanitize(key):
    # ROS names allow only [A-Za-z0-9_/]; map everything else (e.g. '.') to '_'
    return "".join(c if (c.isalnum() or c in "_/") else "_" for c in str(key))


def _ready():
    return rospy.core.is_initialized() and not rospy.is_shutdown()


def log(key, value):
    """Log a scalar under ``key`` (no-op without a subscriber)."""
    if not _ready():
        return
    with _lock:
        pub = _scalar_pubs.get(key)
        if pub is None:
            pub = rospy.Publisher(_PREFIX + "/" + _sanitize(key), Float64, queue_size=50)
            _scalar_pubs[key] = pub
    if pub.get_num_connections() == 0:
        return
    pub.publish(Float64(data=float(value)))


def event(name):
    """Log a sparse event line on ``/pitwall/events`` (no-op without a subscriber)."""
    global _event_pub
    if not _ready():
        return
    with _lock:
        if _event_pub is None:
            _event_pub = rospy.Publisher(_PREFIX + "/events", String, queue_size=50)
        pub = _event_pub
    if pub.get_num_connections() == 0:
        return
    pub.publish(String(data=str(name)))
