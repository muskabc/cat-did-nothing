#!/usr/bin/env python3
"""Write the wordless cat-crime-scene illustration to /output/entry.png.

The picture ships beside this file as entry.png. This program validates it
(a whole 1024x1024 PNG, at most 1 MiB) and copies it to the output path,
using only the Python standard library.
"""

import os
import struct
import sys

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
MAX_BYTES = 1024 * 1024
DEFAULT_OUTPUT = "/output/entry.png"


def check_png(data):
    """Raise ValueError unless data is a whole 1024x1024 PNG within size."""
    if len(data) > MAX_BYTES:
        raise ValueError(f"image is {len(data)} bytes, over the 1 MiB cap")
    if len(data) < 8 or data[:8] != PNG_SIGNATURE:
        raise ValueError("image does not start with the PNG signature")

    offset = 8
    saw_ihdr = False
    saw_iend = False
    while offset + 8 <= len(data):
        (length,) = struct.unpack(">I", data[offset : offset + 4])
        chunk_type = data[offset + 4 : offset + 8]
        chunk_end = offset + 8 + length + 4  # header + data + CRC
        if chunk_end > len(data):
            raise ValueError(f"truncated {chunk_type!r} chunk")
        if chunk_type == b"IHDR":
            if length < 8:
                raise ValueError("IHDR chunk is too short")
            width, height = struct.unpack(
                ">II", data[offset + 8 : offset + 16]
            )
            if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
                raise ValueError(
                    f"image is {width}x{height}, "
                    f"expected {EXPECTED_WIDTH}x{EXPECTED_HEIGHT}"
                )
            saw_ihdr = True
        elif chunk_type == b"IEND":
            saw_iend = True
            break
        offset = chunk_end

    if not saw_ihdr:
        raise ValueError("image has no IHDR chunk")
    if not saw_iend:
        raise ValueError("image has no IEND chunk")


def write_output(data, destination):
    """Write data to destination, tolerating a scorer-owned output dir."""
    directory = os.path.dirname(os.path.abspath(destination))
    try:
        os.makedirs(directory, exist_ok=True)
    except OSError:
        pass  # The directory may already exist under another owner.
    try:
        os.chmod(directory, 0o755)
    except OSError:
        pass  # Best effort only; writing may still succeed.

    temporary = destination + ".tmp"
    try:
        with open(temporary, "wb") as handle:
            handle.write(data)
        os.replace(temporary, destination)
    except OSError:
        # Fall back to writing the destination directly.
        try:
            if os.path.exists(temporary):
                os.remove(temporary)
        except OSError:
            pass
        with open(destination, "wb") as handle:
            handle.write(data)

    try:
        os.chmod(destination, 0o644)
    except OSError:
        pass


def main(argv):
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "entry.png")
    destination = argv[1] if len(argv) > 1 else DEFAULT_OUTPUT

    with open(source, "rb") as handle:
        data = handle.read()
    check_png(data)
    write_output(data, destination)
    print(f"wrote {destination} ({len(data)} bytes, 1024x1024 PNG)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
