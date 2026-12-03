# SIM-ONLY image for unicorn-racing-stack (branch sim_deploy_ros2).
# RoboStack / conda, ROS 2 Jazzy — the SAME flow as ./setup_conda_sim.sh
# (Miniforge -> `unicorn` env from environment.yml -> pip layer -> quadprog swap
# -> colcon build), so the container is entered with the same `unicorn` command.
#
#   # from the repo root (the dir that holds .docker/), submodules checked out:
#   docker compose -f .docker/docker-compose.yml build              # build image (= build test)
#   docker compose -f .docker/docker-compose.yml run --rm smoke     # headless smoke test
#   xhost +local: && docker compose -f .docker/docker-compose.yml run --rm sim   # RViz on host X
#
#   # or directly:
#   docker build -f .docker/Dockerfile -t unicorn-sim:jazzy .
#
# x86_64 and aarch64 (Miniforge URL is arch-aware).
ARG BASE=ubuntu:24.04
FROM ${BASE}

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
        wget git bzip2 ca-certificates procps \
        libgl1 libegl1 libglib2.0-0 libsm6 libxext6 libxrender1 libxtst6 libxi6 \
        xvfb x11-utils \
        python3 \
    && rm -rf /var/lib/apt/lists/*
# System python3 is NOT used by the stack (that is the conda `unicorn` env, first in PATH).
# It only exists so VS Code's Python Environments extension finds a "Global" Python:
# with none it pops "No Python found. Install uv and Python?" on every new container.

# Miniforge (conda/mamba), arch-aware
RUN arch=$(uname -m) && \
    wget -qO /tmp/mf.sh "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-${arch}.sh" && \
    bash /tmp/mf.sh -b -p /opt/conda && rm -f /tmp/mf.sh
ENV PATH=/opt/conda/bin:$PATH \
    PYTHONNOUSERSITE=1

# bash for the conda steps: RoboStack's activate.d hooks are bash scripts and do
# not run under /bin/sh (left ROS_VERSION empty -> broken builds).
SHELL ["/bin/bash", "-o", "pipefail", "-c"]

ARG REPO=/ws/src/unicorn-racing-stack

# 1) conda layer — only environment.yml, so this (slow) layer stays cached while
#    the source changes.
COPY environment.yml /tmp/environment.yml
RUN conda env create -f /tmp/environment.yml && conda clean -afy

# 2) source (context = repo root; see .dockerignore). Submodules must be checked
#    out on the host (git submodule update --init --recursive).
COPY . ${REPO}
# Windows clones: submodules (no .gitattributes there) may come with CRLF line
# endings, which break shell scripts and #! lines. Normalize the script types.
RUN find ${REPO} -type f \( -name "*.sh" -o -name "*.bash" -o -name "*.py" \) \
      -not -path "*/.git/*" -exec sed -i "s/\r$//" {} +
RUN if [ ! -f ${REPO}/race_utils/unicorn_gym/f1tenth_gym/setup.py ] || \
       [ ! -d ${REPO}/race_utils/raycaster/range_libc/pywrapper ]; then \
      echo "ERROR: submodules missing in build context — run: git submodule update --init --recursive" >&2; exit 1; \
    fi

# 3) pip layer — same as setup_conda_sim.sh step 4 (requirements, gym core,
#    range_libc, CCMA) ... except range_libc is a regular install: its compiled
#    module then lives in site-packages, not in the source tree that the dev
#    container mounts over /ws/src (an editable install would be hidden by it).
WORKDIR ${REPO}
RUN . /opt/conda/etc/profile.d/conda.sh && conda activate unicorn && \
    pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir -e ./race_utils/unicorn_gym/f1tenth_gym && \
    pip install --no-cache-dir --no-build-isolation ./race_utils/raycaster/range_libc/pywrapper && \
    pip install --no-cache-dir "git+https://github.com/ForzaETH/CCMA.git"
# ... then the quadprog swap (step 5: trajectory_planning_helpers re-pulls the
# broken PyPI wheel) and a hard import check of every runtime python dep.
RUN . /opt/conda/etc/profile.d/conda.sh && conda activate unicorn && \
    { pip uninstall -y quadprog || true; } && \
    conda install -y --force-reinstall -c conda-forge quadprog=0.1.13 && conda clean -afy && \
    python -c "import quadprog, numba, casadi, trajectory_planning_helpers, f110_gym, ccma, sklearn, skimage, filterpy, scipy, cv2, transforms3d; print('python deps OK')"

# 4) colcon build (the build test). pipefail -> image build fails on a colcon error.
WORKDIR /ws
RUN . /opt/conda/etc/profile.d/conda.sh && conda activate unicorn && \
    export ROS_VERSION="${ROS_VERSION:-2}" ROS_DISTRO="${ROS_DISTRO:-jazzy}" && \
    colcon build --symlink-install --base-paths src/unicorn-racing-stack \
        --cmake-args -DCMAKE_BUILD_TYPE=Release 2>&1 | tee /ws/colcon_build.log

# 5) the same `unicorn` entry as on a host install (conda env + CycloneDDS +
#    workspace + cbuild/ros2kill/pitwall). Interactive shells enter it automatically.
RUN { echo "alias unicorn='source ${REPO}/unicorn.sh'"; \
      echo "source ${REPO}/unicorn.sh"; } >> /root/.bashrc

COPY .docker/entrypoint.sh /entrypoint.sh
RUN sed -i "s/\r$//" /entrypoint.sh && chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]
CMD ["bash"]
