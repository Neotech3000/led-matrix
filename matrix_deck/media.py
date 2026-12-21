"""Decode GIF/video clips and fit them onto 9×34 / 18×34 greyscale wells."""

from __future__ import annotations

import hashlib
import json
import shutil
import struct
import subprocess
from dataclasses import dataclass
from pathlib import Path

from matrix_deck.gifdec import GifError, decode_gif

PANEL_W = 9
PANEL_H = 34
SPAN_W = 18
SPAN_H = 34
MAX_SOURCE_FRAMES = 3600
TARGET_FPS = 15
INTERMEDIATE_MAX = 160
GIF_EXTS = {".gif"}
VIDEO_EXTS = {".mp4", ".webm", ".mov", ".m4v", ".avi", ".mkv", ".mpeg", ".mpg"}
ALLOWED_EXTS = GIF_EXTS | VIDEO_EXTS
FIT_MODES = ("contain", "cover", "stretch")
ROTATIONS = (0, 90, 180, 270)
CACHE_MAGIC = b"LMFR"
FFMPEG_HINT = "This clip needs ffmpeg to play. GIFs still work. Install ffmpeg and try the video again."


class MediaError(ValueError):
    """User-facing decode or fit error."""


@dataclass
class SourceFrame:
    width: int
    height: int
    duration_ms: int
    gray: bytes  # width * height, 0–255


@dataclass
class PlayClip:
    width: int
    height: int
    frames: list[bytes]
    durations: list[int]


def ffmpeg_path() -> str | None:
    return shutil.which("ffmpeg")


def ffprobe_path() -> str | None:
    return shutil.which("ffprobe")


def kind_for_name(name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext in GIF_EXTS:
        return "gif"
    if ext in VIDEO_EXTS:
        return "video"
    raise MediaError("Use a GIF or a video file (.mp4, .webm, .mov, …).")


def decode_source(path: Path, kind: str | None = None) -> list[SourceFrame]:
    kind = kind or kind_for_name(path.name)
    if kind == "gif":
        return _decode_gif_file(path)
    return _decode_video_file(path)


def render_playclip(
    source: list[SourceFrame],
    width: int,
    height: int,
    *,
    fit: str = "contain",
    rotate: int = 0,
    invert: bool = False,
    contrast: float = 1.0,
    brightness: int = 0,
    threshold: bool = False,
    dither: bool = False,
) -> PlayClip:
    fit = fit if fit in FIT_MODES else "contain"
    rotate = rotate if rotate in ROTATIONS else 0
    frames: list[bytes] = []
    durations: list[int] = []
    for item in source:
        gray, sw, sh = item.gray, item.width, item.height
        if rotate:
            gray, sw, sh = rotate_gray(gray, sw, sh, rotate)
        fitted = fit_gray(gray, sw, sh, width, height, fit)
        frames.append(
            grade_gray(
                fitted,
                width,
                height,
                invert=invert,
                contrast=contrast,
                brightness=brightness,
                threshold=threshold,
                dither=dither,
            )
        )
        durations.append(max(20, int(item.duration_ms)))
    if not frames:
        blank = bytes(width * height)
        frames = [blank]
        durations = [100]
    return PlayClip(width, height, frames, durations)


def cache_key(
    clip_id: str,
    width: int,
    height: int,
    *,
    fit: str,
    rotate: int,
    invert: bool,
    contrast: float,
    brightness: int,
    threshold: bool,
    dither: bool,
) -> str:
    payload = (
        f"{clip_id}|{width}x{height}|{fit}|{rotate}|{int(invert)}|"
        f"{round(float(contrast), 3)}|{int(brightness)}|{int(threshold)}|{int(dither)}"
    )
    return hashlib.sha1(payload.encode("utf-8")).hexdigest()[:16]


def save_playclip(path: Path, clip: PlayClip) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    header = struct.pack(
        "<4sHHHH",
        CACHE_MAGIC,
        clip.width,
        clip.height,
        len(clip.frames),
        0,
    )
    with path.open("wb") as handle:
        handle.write(header)
        for duration, frame in zip(clip.durations, clip.frames):
            handle.write(struct.pack("<H", max(20, min(65535, int(duration)))))
            handle.write(frame)


def load_playclip(path: Path) -> PlayClip | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) < 12:
        return None
    magic, width, height, count, _ = struct.unpack_from("<4sHHHH", data, 0)
    if magic != CACHE_MAGIC or width <= 0 or height <= 0 or count <= 0:
        return None
    pixels = width * height
    offset = 12
    frames: list[bytes] = []
    durations: list[int] = []
    for _ in range(count):
        if offset + 2 + pixels > len(data):
            return None
        duration = struct.unpack_from("<H", data, offset)[0]
        offset += 2
        frames.append(data[offset : offset + pixels])
        durations.append(max(20, duration))
        offset += pixels
    return PlayClip(width, height, frames, durations)


def rotate_gray(gray: bytes, width: int, height: int, degrees: int) -> tuple[bytes, int, int]:
    degrees = degrees % 360
    if degrees == 0:
        return gray, width, height
    if degrees == 180:
        out = bytearray(width * height)
        for y in range(height):
            for x in range(width):
                out[(height - 1 - y) * width + (width - 1 - x)] = gray[y * width + x]
        return bytes(out), width, height
    nw, nh = height, width
    out = bytearray(nw * nh)
    if degrees == 90:
        for y in range(height):
            for x in range(width):
                out[x * nw + (height - 1 - y)] = gray[y * width + x]
    else:  # 270
        for y in range(height):
            for x in range(width):
                out[(width - 1 - x) * nw + y] = gray[y * width + x]
    return bytes(out), nw, nh


def fit_gray(gray: bytes, sw: int, sh: int, dw: int, dh: int, fit: str) -> bytes:
    if sw <= 0 or sh <= 0:
        return bytes(dw * dh)
    if fit == "stretch":
        return _sample(gray, sw, sh, dw, dh, 0.0, 0.0, float(sw), float(sh))
    scale_x = dw / sw
    scale_y = dh / sh
    if fit == "cover":
        scale = max(scale_x, scale_y)
        vw = dw / scale
        vh = dh / scale
        sx = (sw - vw) / 2.0
        sy = (sh - vh) / 2.0
        return _sample(gray, sw, sh, dw, dh, sx, sy, vw, vh)
    # contain
    scale = min(scale_x, scale_y)
    ow = max(1, int(round(sw * scale)))
    oh = max(1, int(round(sh * scale)))
    sampled = _sample(gray, sw, sh, ow, oh, 0.0, 0.0, float(sw), float(sh))
    out = bytearray(dw * dh)
    ox = (dw - ow) // 2
    oy = (dh - oh) // 2
    for y in range(oh):
        dest_y = oy + y
        if dest_y < 0 or dest_y >= dh:
            continue
        for x in range(ow):
            dest_x = ox + x
            if dest_x < 0 or dest_x >= dw:
                continue
            out[dest_y * dw + dest_x] = sampled[y * ow + x]
    return bytes(out)


def grade_gray(
    gray: bytes,
    width: int,
    height: int,
    *,
    invert: bool,
    contrast: float,
    brightness: int,
    threshold: bool,
    dither: bool,
) -> bytes:
    contrast = max(0.2, min(3.0, float(contrast)))
    brightness = max(-128, min(128, int(brightness)))
    pixels = [0] * (width * height)
    for i, value in enumerate(gray):
        v = (value - 128) * contrast + 128 + brightness
        if invert:
            v = 255 - v
        pixels[i] = 0 if v < 0 else 255 if v > 255 else int(v)
    if dither:
        _floyd_steinberg(pixels, width, height)
        return bytes(pixels)
    if threshold:
        return bytes(255 if v >= 128 else 0 for v in pixels)
    return bytes(pixels)


def split_span(frame: bytes) -> tuple[bytes, bytes]:
    """Split an 18×34 row-major frame into left and right 9×34 panels."""
    left = bytearray(PANEL_W * PANEL_H)
    right = bytearray(PANEL_W * PANEL_H)
    for y in range(PANEL_H):
        src = y * SPAN_W
        dest = y * PANEL_W
        left[dest : dest + PANEL_W] = frame[src : src + PANEL_W]
        right[dest : dest + PANEL_W] = frame[src + PANEL_W : src + SPAN_W]
    return bytes(left), bytes(right)


def _sample(
    gray: bytes,
    sw: int,
    sh: int,
    dw: int,
    dh: int,
    sx: float,
    sy: float,
    vw: float,
    vh: float,
) -> bytes:
    out = bytearray(dw * dh)
    for y in range(dh):
        fy = sy + (y + 0.5) * vh / dh - 0.5
        y0 = int(fy)
        y1 = y0 + 1
        wy = fy - y0
        y0 = 0 if y0 < 0 else sh - 1 if y0 >= sh else y0
        y1 = 0 if y1 < 0 else sh - 1 if y1 >= sh else y1
        for x in range(dw):
            fx = sx + (x + 0.5) * vw / dw - 0.5
            x0 = int(fx)
            x1 = x0 + 1
            wx = fx - x0
            x0 = 0 if x0 < 0 else sw - 1 if x0 >= sw else x0
            x1 = 0 if x1 < 0 else sw - 1 if x1 >= sw else x1
            p00 = gray[y0 * sw + x0]
            p10 = gray[y0 * sw + x1]
            p01 = gray[y1 * sw + x0]
            p11 = gray[y1 * sw + x1]
            top = p00 + (p10 - p00) * wx
            bot = p01 + (p11 - p01) * wx
            value = int(top + (bot - top) * wy)
            out[y * dw + x] = 0 if value < 0 else 255 if value > 255 else value
    return bytes(out)


def _floyd_steinberg(pixels: list[int], width: int, height: int) -> None:
    for y in range(height):
        for x in range(width):
            i = y * width + x
            old = pixels[i]
            new = 255 if old >= 128 else 0
            pixels[i] = new
            err = old - new
            if x + 1 < width:
                pixels[i + 1] = _clamp(pixels[i + 1] + err * 7 // 16)
            if y + 1 < height:
                if x > 0:
                    pixels[i + width - 1] = _clamp(pixels[i + width - 1] + err * 3 // 16)
                pixels[i + width] = _clamp(pixels[i + width] + err * 5 // 16)
                if x + 1 < width:
                    pixels[i + width + 1] = _clamp(pixels[i + width + 1] + err * 1 // 16)


def _clamp(value: int) -> int:
    if value < 0:
        return 0
    if value > 255:
        return 255
    return value


def _rgb_to_gray(rgb: bytes, width: int, height: int) -> bytes:
    out = bytearray(width * height)
    for i in range(width * height):
        o = i * 3
        out[i] = (rgb[o] * 30 + rgb[o + 1] * 59 + rgb[o + 2] * 11) // 100
    return bytes(out)


def _decode_gif_file(path: Path) -> list[SourceFrame]:
    try:
        frames = decode_gif(path.read_bytes())
    except (OSError, GifError) as exc:
        raise MediaError(f"Could not read that GIF ({exc}).") from exc
    source: list[SourceFrame] = []
    for frame in frames[:MAX_SOURCE_FRAMES]:
        gray = _rgb_to_gray(frame.rgb, frame.width, frame.height)
        gray, width, height = _maybe_shrink(gray, frame.width, frame.height)
        source.append(SourceFrame(width, height, frame.duration_ms, gray))
    return source


def _decode_video_file(path: Path) -> list[SourceFrame]:
    ffmpeg = ffmpeg_path()
    if not ffmpeg:
        raise MediaError(FFMPEG_HINT)
    width, height, fps = _probe_video(path)
    fps = max(1.0, min(float(TARGET_FPS), fps or float(TARGET_FPS)))
    scale_w, scale_h = _intermediate_size(width, height)
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(path),
        "-an",
        "-vf",
        f"fps={fps:.3f},scale={scale_w}:{scale_h}:flags=area,format=gray",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "gray",
        "pipe:1",
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=180, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise MediaError("ffmpeg could not decode that video.") from exc
    if proc.returncode != 0 or not proc.stdout:
        detail = (proc.stderr or b"").decode("utf-8", "replace").strip()
        raise MediaError(detail or "ffmpeg could not decode that video.")
    frame_size = scale_w * scale_h
    raw = proc.stdout
    count = min(MAX_SOURCE_FRAMES, len(raw) // frame_size)
    if count <= 0:
        raise MediaError("That video had no frames.")
    duration = max(20, int(round(1000.0 / fps)))
    source = []
    for index in range(count):
        start = index * frame_size
        source.append(SourceFrame(scale_w, scale_h, duration, raw[start : start + frame_size]))
    return source


def _probe_video(path: Path) -> tuple[int, int, float]:
    probe = ffprobe_path()
    if probe:
        cmd = [
            probe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,r_frame_rate,avg_frame_rate",
            "-of",
            "json",
            str(path),
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=30, check=False)
            payload = json.loads(proc.stdout.decode("utf-8") or "{}")
            stream = (payload.get("streams") or [{}])[0]
            width = int(stream.get("width") or 0)
            height = int(stream.get("height") or 0)
            fps = _parse_rate(stream.get("avg_frame_rate") or stream.get("r_frame_rate"))
            if width > 0 and height > 0:
                return width, height, fps
        except (OSError, ValueError, json.JSONDecodeError, subprocess.TimeoutExpired, IndexError):
            pass
    ffmpeg = ffmpeg_path()
    if not ffmpeg:
        raise MediaError(FFMPEG_HINT)
    # Fallback: decode one gray frame at native size is expensive; assume a modest size.
    return 160, 90, float(TARGET_FPS)


def _parse_rate(value) -> float:
    text = str(value or "")
    if "/" in text:
        num, den = text.split("/", 1)
        try:
            denom = float(den)
            return float(num) / denom if denom else float(TARGET_FPS)
        except ValueError:
            return float(TARGET_FPS)
    try:
        return float(text)
    except ValueError:
        return float(TARGET_FPS)


def _intermediate_size(width: int, height: int) -> tuple[int, int]:
    width = max(1, int(width))
    height = max(1, int(height))
    longest = max(width, height)
    if longest <= INTERMEDIATE_MAX:
        return width, height
    scale = INTERMEDIATE_MAX / longest
    return max(1, int(round(width * scale))), max(1, int(round(height * scale)))


def _maybe_shrink(gray: bytes, width: int, height: int) -> tuple[bytes, int, int]:
    nw, nh = _intermediate_size(width, height)
    if nw == width and nh == height:
        return gray, width, height
    return fit_gray(gray, width, height, nw, nh, "stretch"), nw, nh
