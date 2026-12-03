"""virtual_perception (ROS 1) — shared helpers for the virtual opponent nodes."""
import glob
import importlib.util
import math
import os
import sys


def yaw_from_quat(q):
    """Yaw (rad) of a geometry_msgs/Quaternion."""
    return math.atan2(2.0 * (q.w * q.z + q.x * q.y),
                      1.0 - 2.0 * (q.y * q.y + q.z * q.z))


def quat_from_yaw(yaw):
    """(x, y, z, w) for a pure rotation about z."""
    return 0.0, 0.0, math.sin(0.5 * yaw), math.cos(0.5 * yaw)


def find_raycaster_dir():
    """Locate the 2D-RayCaster checkout (holds raycaster.py) without hardcoding a
    path: $RAYCASTER_DIR wins, else walk up from this file to the catkin
    workspace and look for */f110_utils/libs/raycaster in its src/ tree (works
    from the source tree, devel/ and install/)."""
    env = os.environ.get('RAYCASTER_DIR')
    if env and os.path.isfile(os.path.join(env, 'raycaster.py')):
        return env
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = []
    d = here
    for _ in range(12):
        d = os.path.dirname(d)
        if not d or d == os.path.sep:
            break
        for pat in ('f110_utils/libs/raycaster',
                    'src/*/f110_utils/libs/raycaster',
                    'src/f110_utils/libs/raycaster'):
            candidates += glob.glob(os.path.join(d, pat))
    for c in candidates:
        if os.path.isfile(os.path.join(c, 'raycaster.py')):
            return c
    return ''


def load_raycast_engine(rc_dir):
    """Import RaycastEngine from <rc_dir>/raycaster.py. raycaster.py imports
    range_libc lazily; its pybind11 binding may be built in-tree
    (range_libc/pywrapper) instead of pip-installed, so put both on sys.path."""
    for p in (rc_dir, os.path.join(rc_dir, 'range_libc', 'pywrapper')):
        if p not in sys.path:
            sys.path.insert(0, p)
    spec = importlib.util.spec_from_file_location('raycaster', os.path.join(rc_dir, 'raycaster.py'))
    mod = importlib.util.module_from_spec(spec)
    sys.modules['raycaster'] = mod
    spec.loader.exec_module(mod)
    return mod.RaycastEngine
