#!/usr/bin/env bash
set -Eeuo pipefail

SESSION_NAME="recording"
BAG_ROOT="/bags"
TIMESTAMP="$(date +%Y%m%d_%H%M%S)"
BAG_OUTPUT="${BAG_ROOT}/camera_${CAMERA_PROFILE}_${TIMESTAMP}"

case "${CAMERA_PROFILE}" in
    1280x720x15|1280x720x30|1280x720x6|\
    1920x1080x15|1920x1080x30|1920x1080x6|\
    320x180x30|320x180x6|320x180x60|\
    320x240x30|320x240x6|320x240x60|\
    424x240x15|424x240x30|424x240x6|424x240x60|\
    640x360x15|640x360x30|640x360x6|640x360x60|\
    640x480x15|640x480x30|640x480x6|640x480x60|\
    848x480x15|848x480x30|848x480x6|848x480x60|\
    960x540x15|960x540x30|960x540x6|960x540x60)
        ;;
    *)
        echo "Error: unsupported CAMERA_PROFILE='${CAMERA_PROFILE}'" >&2
        echo "Examples: 1920x1080x15, 1280x720x30, 640x480x60" >&2
        exit 2
        ;;
esac


# If you use a gps receiver with serial connection, it should appear here.
SERIAL_DIR="/dev/serial/by-id"
# This is used by the nmea_navsat_driver
LINK="/dev/tty.usbserial"

if [ -d "${SERIAL_DIR}" ] && find "${SERIAL_DIR}" -mindepth 1 -maxdepth 1 -print -quit | grep -q .; then
    target="$(find "${SERIAL_DIR}" -mindepth 1 -maxdepth 1 -print -quit | xargs readlink -f || true)"
    if [ -n "${target}" ]; then
        rm -f "${LINK}"
        ln -s "${target}" "${LINK}"
        echo "Created symlink: ${LINK} -> ${target}"
    fi
else
    echo "No device found in ${SERIAL_DIR}; not creating ${LINK}"
fi

mkdir -p "${BAG_ROOT}"
set +u
source /opt/ros/jazzy/setup.bash
set -u

if tmux has-session -t "${SESSION_NAME}" 2>/dev/null; then
    echo "tmux session '${SESSION_NAME}' already exists; attaching to it."
    exec tmux attach-session -t "${SESSION_NAME}"
fi

tmux new-session -d -s "${SESSION_NAME}" -n realsense_camera \
    "bash -lc 'ros2 launch realsense2_camera rs_launch.py rgb_camera.color_profile:=${CAMERA_PROFILE}; exec bash'"
    #"bash -lc 'source /opt/ros/jazzy/setup.bash; ros2 launch realsense2_camera rs_launch.py; exec bash'"

tmux new-window -t "${SESSION_NAME}:" -n nmea_navsat_driver \
    "bash -lc 'ros2 launch nmea_navsat_driver nmea_serial_driver.launch.py; exec bash'"
    #"bash -lc 'cd /bags; python3 /opt/ros2-recording/record_gps_kml.py; exec bash'"

tmux new-window -t "${SESSION_NAME}:" -n bag \
    "bash -lc 'ros2 bag record -o \"${BAG_OUTPUT}\" --max-bag-size 1073741824 /camera/camera/color/image_raw /camera/camera/color/camera_info /fix; exec bash'"

tmux select-window -t "${SESSION_NAME}:realsense_camera"

echo "Started tmux session '${SESSION_NAME}'."
echo "ROS bag output: ${BAG_OUTPUT}"
echo "Detach with Ctrl-b d. Stop everything with: tmux kill-session -t ${SESSION_NAME}"

exec tmux attach-session -t "${SESSION_NAME}"
