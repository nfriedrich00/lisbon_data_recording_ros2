#!/usr/bin/env python3
"""
Extract lossless PNG images from one sensor_msgs/msg/Image topic in a ROS 2 bag.

Example:
    ./extract_color_images.py \
        rosbag2_2026_07_10-20_39_28 \
        /data/extracted/color
"""
# Ai generated an tested.

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import cv2
import rosbag2_py
from cv_bridge import CvBridge, CvBridgeError
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import Image


TOPIC = "/camera/camera/color/image_raw"
EXPECTED_TYPE = "sensor_msgs/msg/Image"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            f"Extract every image from {TOPIC} in a ROS 2 bag and save it "
            "as a lossless PNG."
        )
    )
    parser.add_argument(
        "bag",
        type=Path,
        help="ROS 2 bag directory containing metadata.yaml and one or more MCAP files.",
    )
    parser.add_argument(
        "output",
        type=Path,
        help="Directory in which PNG files will be created.",
    )
    parser.add_argument(
        "--png-compression",
        type=int,
        default=3,
        choices=range(0, 10),
        metavar="0-9",
        help=(
            "PNG compression level. All levels are lossless; 0 is fastest and "
            "9 usually creates the smallest files. Default: 3."
        ),
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Allow an existing non-empty output directory and replace matching files.",
    )
    parser.add_argument(
        "--progress-every",
        type=int,
        default=100,
        metavar="N",
        help="Print progress after every N images. Use 0 to disable. Default: 100.",
    )
    return parser.parse_args()


def validate_paths(bag: Path, output: Path, overwrite: bool) -> tuple[Path, Path]:
    bag = bag.expanduser().resolve()
    output = output.expanduser().resolve()

    if not bag.is_dir():
        raise ValueError(f"Bag directory does not exist: {bag}")

    metadata = bag / "metadata.yaml"
    if not metadata.is_file():
        raise ValueError(
            f"{bag} does not look like a ROS 2 bag directory: metadata.yaml is missing."
        )
