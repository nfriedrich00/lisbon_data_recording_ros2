# Dockerized data recording with Realsense D435i, and serial GPS receiver

This projects provides the Dockerfile to create an image for a ros2 docker container to record images, camera intrinsics, and position data as a ros2 bag.
Additionally, it explains how to extract images from the bag.


## Build the docker image

Build the docker image:

```bash
docker build -t ros2-realsense-recorder .
```

## Run the docker container

Run the docker container from the image.
If possible, mount an external SSD and use it as volume, in order to record larger datasets (jetson orin2 only has around 80 GB free storage right now).

```bash
# Find the external SSD
# It is probably /dev/sda1, but it could change
ls /dev | grep sd

# Mount to the target folder
# if necessary, create the target folder for the mount point:
# mkdir /home/orin2/recordings_ssd
sudo mount /dev/sda1 /home/orin2/recordings_ssd

# Use the mount point or any other folder to save the ros2 bags
# as volume for the docker container with -v /path/to/folder:/bags

docker run -itd --rm --name ros2_recordings --privileged -v /dev:/dev -v /home/orin2/recordings_ssd:/bags ros2-realsense-recorder :latest
```


# Simple recording scenario

1. Connect camera, gps receiver, and external SSD

2. Connect via ssh

3. Mount the SSD

```bash
sudo mount /dev/sda1 /home/orin2/recordings_ssd
```

4. Set the desired resolution and framerate. See a list of allowed profiles below. 

```bash
expot CAMERA_PROFILE=1920x1080x30
```


5. Run the data recording

A. In the background:

```bash
docker run -itd --rm --name ros2_recordings --privileged -v /dev:/dev -v /home/orin2/recordings_ssd:/bags -e CAMERA_PROFILE=$CAMERA_PROFILE realsense_recording:latest
```


B. With interactive terminal:

```bash
docker run -it --rm --name ros2_recordings --privileged -v /dev:/dev -v /home/orin2/recordings_ssd:/bags -e CAMERA_PROFILE=$CAMERA_PROFILE realsense_recording:latest
```

6. Stop the data recording:

A. If you started the container in the background, stop the container:

```bash
docker stop ros2_recordings
```


B. If you opened the terminal, close tmux. The container will stop.

To close the terminal, press `Ctrl + B` and then `D`,
or press `Ctrl + C` in any window, and type `tmux kill-ses`.

7. Unmount SSD:

```bash
sudo umount /home/orin2/recordings_ssd
```

8. Shut down jetson:

```bash
sudo shutdown now
```


# Extract images from bag

This is an example of an easy way to use a ros2 environment to extract the images from the ros2 bag.
The folder contains a tested AI generated script to extract the images.
AI can easily generate scripts to extract the other messages, as needed.


The bag contains the following messages:

* Images as sensor_msgs/msg/Image
* Camera intrinscics as sensor_msgs/msg/CameraInfo
* Position as sensor_msgs/msg/NavSatFix


You need a ros2 environment to extract the images, preferably ros2 jazzy.

For example with docker.

1. Start the container:

```bash
ros2 run -itd --name ros2_image_extraction -v /home/orin2/recordings_ssd:/home/ubuntu/bags ros:jazzy
```

2. Change user password:

```bash
ros2 exec -it ros2_image_extraction bash
passwd ubuntu
# set new password, for example 'ubuntu'
exit
```

4. Copy conversion script:

```bash
docker cp extract_images_from_bag.py ros2_image_extraction:/home/ubuntu/
```

5. Run image extraction:

```bash
docker exec -itu ubuntu ros2_image_extraction bash
# Dependencies
sudo apt-get update
sudo apt-get install -y \
    ros-jazzy-rosbag2 \
    ros-jazzy-rosbag2-storage-mcap \
    ros-jazzy-cv-bridge \
    python3-opencv
# Script
mkdir /home/ubuntu/bags/images/
python3 /home/ubuntu/extract_color_images.py /home/ubuntu/bags/<name-of-bag> /home/ubuntu/bags/images/
```


# Help and troubleshooting

## No data recorded/Missing data

If all cables are connected, check if the nodes are running:

1. Start the container with interactive terinal:

See 5.B

2. Check if the camera is running:

`Ctrl + B`, then `0`.

It should print the following without any errors:

```bash
RealSense Node Is Up!
```

3. Check if the GPS receiver is working:

`Ctrl + B`, then `1`.

It should print the following without any errors:

```bash
Successfully connected to /dev/tty.usbserial at 4800.
```

4. Check the ros2 bag recording:

`Ctrl + B`, then `2`.

It should print the following without any errors:

```bash
All requested topics are subscribed. Stopping discovery...
Topics discovery stopped.
```

## Camera not working

Check connection and available camera profiles.
See Available Camera Profiles below.

## GPS Receiver not working

Make sure there is only one serial device connected.


# Available Camera Profiles

You can get a list of available camera profiles for the current connection with `ros2 param describe /camera/camera rgb_camera.color_profile` while the ros2 node is running

## With USB 3 cable

```yaml
1920x1080x30|1920x1080x15|1920x1080x6
1280x720x30|1280x720x15|1280x720x6
960x540x60|960x540x30|960x540x15|960x540x6
848x480x60|848x480x30|848x480x15|848x480x6
640x480x60|640x480x30|640x480x15|640x480x6
640x360x60|640x360x30|640x360x15|640x360x6
424x240x60|424x240x30|424x240x15|424x240x6
320x240x60|320x240x30|320x240x6
320x180x60|320x180x30|320x180x6
```

## With USB 2 cable

Less options, use `ros2 param describe rgb_camera.color_profile` to see the list, but you should really use an USB 3 cable.
