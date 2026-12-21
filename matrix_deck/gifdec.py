"""Minimal GIF87a/GIF89a decoder (stdlib only)."""

from __future__ import annotations

from dataclasses import dataclass


class GifError(ValueError):
    """Raised when a file is not a readable GIF."""


@dataclass
class GifFrame:
    width: int
    height: int
    duration_ms: int
    rgb: bytes  # width * height * 3


def decode_gif(data: bytes) -> list[GifFrame]:
    """Decode an animated or still GIF into composited RGB frames."""
    if len(data) < 13 or data[:3] != b"GIF":
        raise GifError("not a GIF")
    reader = _Reader(data)
    reader.skip(6)
    width = reader.u16()
    height = reader.u16()
    if width <= 0 or height <= 0 or width > 4096 or height > 4096:
        raise GifError("GIF canvas is too large")
    packed = reader.u8()
    reader.u8()  # background index
    reader.u8()  # aspect
    gct = _read_table(reader, packed) if packed & 0x80 else []
    canvas = bytearray(width * height * 3)
    previous = bytearray(canvas)
    frames: list[GifFrame] = []
    delay_cs = 10
    transparent: int | None = None
    disposal = 0
    while True:
        if reader.remaining() <= 0:
            break
        marker = reader.u8()
        if marker == 0x3B:
            break
        if marker == 0x21:
            label = reader.u8()
            if label == 0xF9:
                block = reader.u8()
                if block >= 4:
                    flags = reader.u8()
                    delay_cs = reader.u16()
                    index = reader.u8()
                    transparent = index if flags & 0x01 else None
                    disposal = (flags >> 2) & 0x07
                    leftover = block - 4
                    if leftover:
                        reader.skip(leftover)
                else:
                    reader.skip(block)
                _skip_subblocks(reader)
            else:
                _skip_subblocks(reader)
            continue
        if marker != 0x2C:
            raise GifError("corrupt GIF block")
        left = reader.u16()
        top = reader.u16()
        fw = reader.u16()
        fh = reader.u16()
        ipacked = reader.u8()
        table = _read_table(reader, ipacked) if ipacked & 0x80 else gct
        if not table:
            raise GifError("GIF frame has no color table")
        interlaced = bool(ipacked & 0x40)
        min_code = reader.u8()
        compressed = _read_subblocks(reader)
        indexes = _lzw_decode(compressed, min_code, fw * fh)
        if interlaced:
            indexes = _deinterlace(indexes, fw, fh)
        if disposal == 3:
            previous = bytearray(canvas)
        _blit(canvas, width, height, left, top, fw, fh, indexes, table, transparent)
        duration = max(20, delay_cs * 10) if delay_cs else 100
        frames.append(GifFrame(width, height, duration, bytes(canvas)))
        if disposal == 2:
            _clear_rect(canvas, width, height, left, top, fw, fh)
        elif disposal == 3:
            canvas[:] = previous
        delay_cs = 10
        transparent = None
        disposal = 0
        if len(frames) > 8000:
            break
    if not frames:
        raise GifError("GIF has no frames")
    return frames


class _Reader:
    __slots__ = ("data", "pos")

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.pos = 0

    def remaining(self) -> int:
        return len(self.data) - self.pos

    def u8(self) -> int:
        if self.pos >= len(self.data):
            raise GifError("truncated GIF")
        value = self.data[self.pos]
        self.pos += 1
        return value

    def u16(self) -> int:
        return self.u8() | (self.u8() << 8)

    def skip(self, count: int) -> None:
        if count < 0 or self.pos + count > len(self.data):
            raise GifError("truncated GIF")
        self.pos += count

    def take(self, count: int) -> bytes:
        if count < 0 or self.pos + count > len(self.data):
            raise GifError("truncated GIF")
        chunk = self.data[self.pos : self.pos + count]
        self.pos += count
        return chunk


def _read_table(reader: _Reader, packed: int) -> list[tuple[int, int, int]]:
    size = 2 << (packed & 0x07)
    raw = reader.take(size * 3)
    table = []
    for i in range(size):
        o = i * 3
        table.append((raw[o], raw[o + 1], raw[o + 2]))
    return table


def _skip_subblocks(reader: _Reader) -> None:
    while True:
        size = reader.u8()
        if size == 0:
            return
        reader.skip(size)


def _read_subblocks(reader: _Reader) -> bytes:
    chunks = bytearray()
    while True:
        size = reader.u8()
        if size == 0:
            return bytes(chunks)
        chunks.extend(reader.take(size))


def _lzw_decode(data: bytes, min_code_size: int, expected: int) -> list[int]:
    if min_code_size < 2 or min_code_size > 8:
        raise GifError("bad GIF LZW code size")
    clear = 1 << min_code_size
    eoi = clear + 1
    code_size = min_code_size + 1
    next_code = eoi + 1
    table: list[bytes] = [bytes([i]) for i in range(clear)] + [b"", b""]
    out: list[int] = []
    bitbuf = 0
    bits = 0
    pos = 0
    prev: bytes | None = None

    def read_code() -> int | None:
        nonlocal bitbuf, bits, pos
        while bits < code_size:
            if pos >= len(data):
                return None
            bitbuf |= data[pos] << bits
            bits += 8
            pos += 1
        code = bitbuf & ((1 << code_size) - 1)
        bitbuf >>= code_size
        bits -= code_size
        return code

    while len(out) < expected:
        code = read_code()
        if code is None or code == eoi:
            break
        if code == clear:
            code_size = min_code_size + 1
            next_code = eoi + 1
            table = [bytes([i]) for i in range(clear)] + [b"", b""]
            prev = None
            continue
        if code < len(table) and table[code]:
            entry = table[code]
        elif prev is not None and code == next_code:
            entry = prev + prev[:1]
        else:
            raise GifError("corrupt GIF LZW stream")
        out.extend(entry)
        if prev is not None and next_code < 4096:
            table.append(prev + entry[:1])
            next_code += 1
            if next_code == (1 << code_size) and code_size < 12:
                code_size += 1
        prev = entry
    if len(out) < expected:
        out.extend([0] * (expected - len(out)))
    return out[:expected]


def _deinterlace(indexes: list[int], width: int, height: int) -> list[int]:
    rows = [indexes[y * width : (y + 1) * width] for y in range(height)]
    order: list[int] = []
    for start, step in ((0, 8), (4, 8), (2, 4), (1, 2)):
        order.extend(range(start, height, step))
    restored = [0] * (width * height)
    for src, dest in enumerate(order):
        restored[dest * width : (dest + 1) * width] = rows[src]
    return restored


def _blit(
    canvas: bytearray,
    width: int,
    height: int,
    left: int,
    top: int,
    fw: int,
    fh: int,
    indexes: list[int],
    table: list[tuple[int, int, int]],
    transparent: int | None,
) -> None:
    last = len(table) - 1
    for y in range(fh):
        cy = top + y
        if cy < 0 or cy >= height:
            continue
        for x in range(fw):
            cx = left + x
            if cx < 0 or cx >= width:
                continue
            index = indexes[y * fw + x]
            if transparent is not None and index == transparent:
                continue
            if index > last:
                index = last
            r, g, b = table[index]
            o = (cy * width + cx) * 3
            canvas[o] = r
            canvas[o + 1] = g
            canvas[o + 2] = b


def _clear_rect(canvas: bytearray, width: int, height: int, left: int, top: int, fw: int, fh: int) -> None:
    for y in range(fh):
        cy = top + y
        if cy < 0 or cy >= height:
            continue
        for x in range(fw):
            cx = left + x
            if cx < 0 or cx >= width:
                continue
            o = (cy * width + cx) * 3
            canvas[o] = 0
            canvas[o + 1] = 0
            canvas[o + 2] = 0
