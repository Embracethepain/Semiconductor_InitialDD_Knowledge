"""Small, inert RGB derivatives. Both publication checks use only the standard library."""

import struct
import zlib

from .policy import require

SIDE = 1600
LIMIT = 8 * 1024**2
SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _block(name, data):
    return (
        struct.pack(">I", len(data))
        + name
        + data
        + struct.pack(">I", zlib.crc32(name + data))
    )


def _image(width, height, compressed):
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        SIGNATURE
        + _block(b"IHDR", header)
        + _block(b"IDAT", compressed)
        + _block(b"IEND", b"")
    )


def encode_view(image):
    """Regenerate from renderer pixels. Never copy attachments, metadata or source streams."""
    width, height = image.size
    require(
        0 < max(width, height) <= SIDE and image.mode == "RGB",
        "Invalid page dimensions",
    )
    pixels = image.tobytes()
    stride = 3 * width
    data = b"".join(
        b"\0" + pixels[i : i + stride] for i in range(0, len(pixels), stride)
    )
    return _image(width, height, zlib.compress(data, 6))


def verify_view(data):
    require(57 < len(data) <= LIMIT, "Invalid page size")
    width, height = struct.unpack_from(">II", data, 16)
    require(0 < width <= SIDE and 0 < height <= SIDE, "Invalid page dimensions")
    stream = data[41:-16]
    require(data == _image(width, height, stream), "Unexpected PNG blocks or checksum")
    reader = zlib.decompressobj()
    stride = 1 + width * 3
    try:
        pixels = reader.decompress(stream, height * stride + 1)
    except zlib.error:
        require(False, "Invalid page stream")
    require(
        reader.eof
        and not reader.unused_data
        and len(pixels) == height * stride
        and not any(pixels[::stride]),
        "Unexpected page data",
    )
