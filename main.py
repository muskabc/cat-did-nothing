#!/usr/bin/env python3
"""Write the wordless cat-crime-scene illustration to /output/entry.png.

The picture ships beside this file as entry.png. This program validates it
(a whole 1024x1024 PNG, at most 1 MiB) and copies it to the output path,
using only the Python standard library.
"""

import binascii
import os
import struct
import sys

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
EXPECTED_WIDTH = 1024
EXPECTED_HEIGHT = 1024
MAX_BYTES = 1024 * 1024
DEFAULT_OUTPUT = "/output/entry.png"


def check_png(data):
    """Raise ValueError unless data is a whole 1024x1024 PNG within size.

    Beyond signature and dimensions this verifies every chunk CRC, that
    IHDR comes first exactly once with a sane header, that image data is
    present, and that nothing trails the closing IEND. A file that passes
    here will not be silently truncated or corrupted when a judge opens it.
    """
    if len(data) > MAX_BYTES:
        raise ValueError(f"image is {len(data)} bytes, over the 1 MiB cap")
    if len(data) < 8 or data[:8] != PNG_SIGNATURE:
        raise ValueError("image does not start with the PNG signature")

    offset = 8
    position = 0
    saw_ihdr = False
    saw_idat = False
    saw_iend = False
    while offset + 8 <= len(data):
        (length,) = struct.unpack(">I", data[offset : offset + 4])
        chunk_type = data[offset + 4 : offset + 8]
        if not chunk_type.isalpha():
            raise ValueError(f"chunk {position} has a non-letter type")
        chunk_end = offset + 8 + length + 4  # header + data + CRC
        if chunk_end > len(data):
            raise ValueError(f"truncated {chunk_type!r} chunk")
        payload = data[offset + 8 : offset + 8 + length]
        (stored_crc,) = struct.unpack(
            ">I", data[offset + 8 + length : chunk_end]
        )
        if binascii.crc32(chunk_type + payload) & 0xFFFFFFFF != stored_crc:
            raise ValueError(f"CRC mismatch in {chunk_type!r} chunk")
        if position == 0 and chunk_type != b"IHDR":
            raise ValueError("first PNG chunk is not IHDR")
        if chunk_type == b"IHDR":
            if saw_ihdr:
                raise ValueError("image has more than one IHDR chunk")
            if length != 13:
                raise ValueError("IHDR chunk is not 13 bytes")
            width, height = struct.unpack(">II", payload[:8])
            if (width, height) != (EXPECTED_WIDTH, EXPECTED_HEIGHT):
                raise ValueError(
                    f"image is {width}x{height}, "
                    f"expected {EXPECTED_WIDTH}x{EXPECTED_HEIGHT}"
                )
            bit_depth, colour_type = payload[8], payload[9]
            if bit_depth not in (1, 2, 4, 8, 16):
                raise ValueError(f"implausible PNG bit depth {bit_depth}")
            if colour_type not in (0, 2, 3, 4, 6):
                raise ValueError(f"implausible PNG colour type {colour_type}")
            if payload[10] != 0 or payload[11] != 0:
                raise ValueError("unsupported PNG compression/filter method")
            if payload[12] not in (0, 1):
                raise ValueError("unsupported PNG interlace method")
            saw_ihdr = True
        elif chunk_type == b"IDAT":
            if length:
                saw_idat = True
        elif chunk_type == b"IEND":
            if length != 0:
                raise ValueError("IEND chunk is not empty")
            if chunk_end != len(data):
                raise ValueError("bytes trail after the IEND chunk")
            saw_iend = True
            break
        offset = chunk_end
        position += 1

    if not saw_ihdr:
        raise ValueError("image has no IHDR chunk")
    if not saw_idat:
        raise ValueError("image has no IDAT image data")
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

    # A pid-scoped temp name keeps two runs sharing an output directory
    # from clobbering each other's half-written file before the rename.
    temporary = f"{destination}.{os.getpid()}.tmp"
    try:
        with open(temporary, "wb") as handle:
            handle.write(data)
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass  # Durability is best effort on exotic filesystems.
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
            handle.flush()
            try:
                os.fsync(handle.fileno())
            except OSError:
                pass

    try:
        os.chmod(destination, 0o644)
    except OSError:
        pass


def main(argv):
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "entry.png")
    destination = argv[1] if len(argv) > 1 else DEFAULT_OUTPUT

    try:
        with open(source, "rb") as handle:
            data = handle.read()
        check_png(data)
        write_output(data, destination)
    except (OSError, ValueError) as error:
        # One clear line on stderr beats a traceback in scorer logs.
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(f"wrote {destination} ({len(data)} bytes, 1024x1024 PNG)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
