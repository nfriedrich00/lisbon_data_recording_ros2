#!/usr/bin/env python3

import argparse
import os
import signal
import sys
import time
from datetime import datetime, timezone

import serial


running = True


def stop_recording(signum, frame):
    global running
    running = False


def nmea_to_decimal(value: str, hemisphere: str) -> float:
    """
    Convert an NMEA coordinate into decimal degrees.

    Latitude format:  DDMM.MMMM
    Longitude format: DDDMM.MMMM
    """
    if not value or not hemisphere:
        raise ValueError("Missing coordinate")

    raw = float(value)
    degrees = int(raw // 100)
    minutes = raw - degrees * 100
    decimal = degrees + minutes / 60.0

    if hemisphere in ("S", "W"):
        decimal = -decimal

    return decimal


def parse_nmea_position(line: str):
    """
    Parse valid RMC or GGA sentences.

    Returns:
        (longitude, latitude, altitude, timestamp)
        or None when the sentence has no valid fix.
    """
    fields = line.split(",")

    sentence_type = fields[0][-3:]

    if sentence_type == "RMC":
        # RMC:
        # 0 type, 1 time, 2 status, 3 lat, 4 N/S,
        # 5 lon, 6 E/W, 7 speed, 8 course, 9 date
        if len(fields) < 10 or fields[2] != "A":
            return None

        latitude = nmea_to_decimal(fields[3], fields[4])
        longitude = nmea_to_decimal(fields[5], fields[6])
        altitude = 0.0

        timestamp = parse_rmc_timestamp(fields[1], fields[9])
        return longitude, latitude, altitude, timestamp

    if sentence_type == "GGA":
        # GGA:
        # 0 type, 1 time, 2 lat, 3 N/S, 4 lon, 5 E/W,
        # 6 fix quality, 7 satellites, 8 HDOP, 9 altitude
        if len(fields) < 10:
            return None

        try:
            fix_quality = int(fields[6] or "0")
        except ValueError:
            return None

        if fix_quality == 0:
            return None

        latitude = nmea_to_decimal(fields[2], fields[3])
        longitude = nmea_to_decimal(fields[4], fields[5])
        altitude = float(fields[9] or "0")

        # GGA contains only a time, not a date. Use today's UTC date.
        timestamp = parse_gga_timestamp(fields[1])
        return longitude, latitude, altitude, timestamp

    return None


def parse_rmc_timestamp(time_text: str, date_text: str) -> str:
    """Convert RMC UTC date/time to ISO 8601."""
    try:
        parsed = datetime.strptime(
            date_text[:6] + time_text[:6],
            "%d%m%y%H%M%S",
        ).replace(tzinfo=timezone.utc)

        return parsed.isoformat().replace("+00:00", "Z")
    except (ValueError, IndexError):
        return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def parse_gga_timestamp(time_text: str) -> str:
    """Combine a GGA time with today's UTC date."""
    now = datetime.now(timezone.utc)

    try:
        parsed_time = datetime.strptime(time_text[:6], "%H%M%S").time()
        parsed = datetime.combine(
            now.date(),
            parsed_time,
            tzinfo=timezone.utc,
        )
        return parsed.isoformat().replace("+00:00", "Z")
    except (ValueError, IndexError):
        return now.isoformat().replace("+00:00", "Z")


def write_kml(filename: str, points):
    """
    Rewrite the KML atomically so it remains valid while recording.
    """
    temporary_filename = filename + ".tmp"

    with open(temporary_filename, "w", encoding="utf-8") as output:
        output.write(
            """<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"
     xmlns:gx="http://www.google.com/kml/ext/2.2">
  <Document>
    <name>GNSS Track</name>
    <Style id="trackStyle">
      <LineStyle>
        <color>ff0000ff</color>
        <width>4</width>
      </LineStyle>
    </Style>
    <Placemark>
      <name>Recorded track</name>
      <styleUrl>#trackStyle</styleUrl>
      <gx:Track>
"""
        )

        for longitude, latitude, altitude, timestamp in points:
            output.write(f"        <when>{timestamp}</when>\n")
            output.write(
                f"        <gx:coord>{longitude:.8f} "
                f"{latitude:.8f} {altitude:.2f}</gx:coord>\n"
            )

        output.write(
            """      </gx:Track>
    </Placemark>
  </Document>
</kml>
"""
        )

        output.flush()
        os.fsync(output.fileno())

    os.replace(temporary_filename, filename)


def main():
    parser = argparse.ArgumentParser(
        description="Record NMEA GNSS positions to a KML track."
    )
    parser.add_argument(
        "--device",
        default=(
            "/dev/serial/by-id/"
            "usb-u-blox_AG_-_www.u-blox.com_"
            "u-blox_GNSS_receiver-if00"
        ),
        help="Serial GNSS device",
    )
    parser.add_argument(
        "--baud",
        type=int,
        default=9600,
        help="Serial baud rate, usually 9600 for NMEA",
    )
    parser.add_argument(
        "--output",
        default="track.kml",
        help="Output KML filename",
    )
    parser.add_argument(
        "--minimum-distance",
        type=float,
        default=0.0,
        help=(
            "Reserved for future distance filtering. "
            "Currently every valid position is recorded."
        ),
    )
    args = parser.parse_args()

    signal.signal(signal.SIGINT, stop_recording)
    signal.signal(signal.SIGTERM, stop_recording)

    points = []
    last_position = None

    print(f"Reading from: {args.device}")
    print(f"Writing to:   {args.output}")
    print("Press Ctrl+C to stop cleanly.")

    try:
        with serial.Serial(
            args.device,
            args.baud,
            timeout=2,
        ) as gps:
            while running:
                raw_line = gps.readline()

                if not raw_line:
                    continue

                line = raw_line.decode(
                    "ascii",
                    errors="ignore",
                ).strip()

                if not line.startswith("$"):
                    continue

                try:
                    position = parse_nmea_position(line)
                except (ValueError, IndexError):
                    continue

                if position is None:
                    continue

                longitude, latitude, altitude, timestamp = position

                # Avoid recording the same RMC/GGA position twice in succession.
                coordinate_key = (
                    round(longitude, 8),
                    round(latitude, 8),
                    round(altitude, 2),
                )

                if coordinate_key == last_position:
                    continue

                last_position = coordinate_key
                points.append(position)
                write_kml(args.output, points)

                print(
                    f"{timestamp}  "
                    f"lat={latitude:.8f}  "
                    f"lon={longitude:.8f}  "
                    f"alt={altitude:.2f} m"
                )

    except serial.SerialException as error:
        print(f"Serial error: {error}", file=sys.stderr)
        return 1
    except PermissionError:
        print(
            f"Permission denied opening {args.device}",
            file=sys.stderr,
        )
        return 1
    finally:
        if points:
            write_kml(args.output, points)

        print(f"\nStopped. Recorded {len(points)} position(s).")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
