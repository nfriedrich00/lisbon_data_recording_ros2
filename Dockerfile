FROM ros:jazzy

ENV DEBIAN_FRONTEND=noninteractive
ENV CAMERA_PROFILE=1920x1080x30

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        'ros-jazzy-librealsense2*' \
        ros-jazzy-realsense2-camera \
        ros-jazzy-rosbag2 \
        ros-jazzy-nmea-navsat-driver \
        tmux \
        vim \
        python3-pip \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m pip install --no-cache-dir --break-system-packages pyserial

WORKDIR /opt/ros2-recording

COPY --chmod=0755 record_data.sh /usr/local/bin/start-recording
COPY --chmod=0755 record_gps_kml.py /opt/ros2-recording/record_gps_kml.py

RUN mkdir -p /bags

VOLUME ["/bags"]
WORKDIR /bags

ENTRYPOINT ["/usr/local/bin/start-recording"]
