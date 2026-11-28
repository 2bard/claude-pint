"""A small animated GIF writer (standard library only), used for the
website's animation.

    write_gif(path, frames)  # frames: [(rows, delay_in_hundredths_of_a_second)]

Each frame's rows are lists of (r, g, b) tuples. GIF has no partial
transparency, so frames should already be composited onto a background.
"""
import struct
from collections import Counter

MAX_COLOURS = 256
MAX_CODE = 4095  # GIF codes are at most 12 bits


def flatten(rgba_rows, background):
    """Composite rows of straight-alpha RGBA bytes onto a solid colour."""
    flat = []
    for row in rgba_rows:
        out = []
        for i in range(0, len(row), 4):
            r, g, b, a = row[i:i + 4]
            a /= 255
            out.append(tuple(int(c * a + bg * (1 - a) + 0.5) for c, bg in zip((r, g, b), background)))
        flat.append(out)
    return flat


def palette(rows):
    """The frame's colours, at most 256. If there are too many, channels are
    rounded to coarser steps until they fit, except for the most common colour
    (the background), which stays exact so it matches the page.
    Returns (colours, quantise)."""
    background = Counter(c for row in rows for c in row).most_common(1)[0][0]
    step = 1
    while True:
        def quantise(c, step=step):
            if c == background:
                return c
            return tuple(min(255, round(v / step) * step) for v in c)
        colours = sorted({quantise(c) for row in rows for c in row})
        if len(colours) <= MAX_COLOURS:
            return colours, quantise
        step *= 2


def lzw(indices, min_size):
    """Compress palette indices with GIF's variant of LZW."""
    clear, end = 1 << min_size, (1 << min_size) + 1
    out, buffer, buffered_bits = bytearray(), 0, 0

    def emit(code, size):
        nonlocal buffer, buffered_bits
        buffer |= code << buffered_bits
        buffered_bits += size
        while buffered_bits >= 8:
            out.append(buffer & 0xFF)
            buffer >>= 8
            buffered_bits -= 8

    def fresh_table():
        return {(i,): i for i in range(clear)}, end + 1, min_size + 1

    table, next_code, size = fresh_table()
    emit(clear, size)
    run = ()
    for index in indices:
        longer = run + (index,)
        if longer in table:
            run = longer
            continue
        emit(table[run], size)
        if next_code < MAX_CODE:
            table[longer] = next_code
            next_code += 1
            if next_code > (1 << size) and size < 12:
                size += 1
        else:  # table full: start again
            emit(clear, size)
            table, next_code, size = fresh_table()
        run = (index,)
    if run:
        emit(table[run], size)
    emit(end, size)
    if buffered_bits:
        out.append(buffer & 0xFF)
    return bytes(out)


def sub_blocks(data):
    """GIF stores data in chunks of up to 255 bytes, ending with an empty one."""
    chunks = (data[i:i + 255] for i in range(0, len(data), 255))
    return b"".join(bytes([len(c)]) + c for c in chunks) + b"\x00"


def write_gif(path, frames):
    """Write frames, each with its own palette, looping forever."""
    first_rows = frames[0][0]
    width, height = len(first_rows[0]), len(first_rows)
    out = bytearray(b"GIF89a" + struct.pack("<HHBBB", width, height, 0, 0, 0))
    out += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"  # loop forever
    for rows, delay in frames:
        colours, quantise = palette(rows)
        index = {c: n for n, c in enumerate(colours)}
        bits = max(2, (len(colours) - 1).bit_length())
        table = b"".join(bytes(c) for c in colours) + bytes(3 * ((1 << bits) - len(colours)))
        out += b"\x21\xf9\x04\x00" + struct.pack("<H", delay) + b"\x00\x00"  # frame delay
        out += b"\x2c" + struct.pack("<HHHHB", 0, 0, width, height, 0x80 | (bits - 1)) + table
        pixels = [index[quantise(c)] for row in rows for c in row]
        out += bytes([bits]) + sub_blocks(lzw(pixels, bits))
    out += b"\x3b"
    with open(path, "wb") as f:
        f.write(out)
