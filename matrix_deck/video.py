"""Video / GIF player animations for one well or both wells spanned."""

from __future__ import annotations

import threading
import time

from matrix_deck.anim import Animation
from matrix_deck.canvas import Canvas
from matrix_deck.clips import load_player, playclip_for
from matrix_deck.media import PANEL_H, PANEL_W, SPAN_H, SPAN_W, PlayClip, split_span

VIDEO_IDS = frozenset({"video-gif", "video-span"})


class _Clock:
    def __init__(self) -> None:
        self.elapsed = 0.0
        self.index = 0
        self.clip_key = ""

    def reset(self) -> None:
        self.elapsed = 0.0
        self.index = 0


class VideoRuntime:
    """Loads cached matrix frames and advances playback clocks."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clips: dict[str, PlayClip] = {}
        self._clocks = {"left": _Clock(), "right": _Clock(), "together": _Clock()}
        self.player = load_player()

    def reload_player(self) -> dict:
        with self._lock:
            self.player = load_player()
            return dict(self.player)

    def set_player(self, data: dict) -> None:
        with self._lock:
            self.player = data
            for clock in self._clocks.values():
                clock.reset()

    def invalidate(self) -> None:
        with self._lock:
            self._clips.clear()
            for clock in self._clocks.values():
                clock.reset()
            self.player = load_player()

    def slot(self, name: str) -> dict:
        with self._lock:
            return dict(self.player.get(name) or {})

    def layout(self) -> str:
        with self._lock:
            return str(self.player.get("layout") or "separate")

    def control(self, slot: str, action: str) -> dict:
        from matrix_deck.clips import save_player

        with self._lock:
            player = dict(self.player)
            target = slot if slot in ("left", "right", "together") else (
                "together" if player.get("layout") == "together" else "left"
            )
            current = dict(player.get(target) or {})
            if action == "pause":
                current["paused"] = True
            elif action == "play":
                current["paused"] = False
            elif action == "toggle":
                current["paused"] = not bool(current.get("paused"))
            elif action == "restart":
                current["paused"] = False
                self._clocks[target].reset()
            player[target] = current
            self.player = save_player(player)
            return dict(self.player)

    def frame_for(self, slot: str, width: int, height: int, dt: float) -> bytes:
        with self._lock:
            settings = dict(self.player.get(slot) or {})
            clip_id = str(settings.get("clipId") or "")
            key = f"{slot}|{clip_id}|{width}x{height}|{settings}"
            clip = self._clips.get(key)
            if clip is None and clip_id:
                try:
                    clip = playclip_for(clip_id, width, height, settings)
                except Exception:
                    clip = None
                if clip is not None:
                    self._clips[key] = clip
            clock = self._clocks[slot]
            if clock.clip_key != key:
                clock.clip_key = key
                clock.reset()
            if clip is None or not clip.frames:
                return _placeholder(width, height, int(time.monotonic() * 6) % max(1, height))
            if not settings.get("paused"):
                speed = max(0.25, min(2.5, float(settings.get("speed") or 1.0)))
                clock.elapsed += max(0.0, dt) * speed
                duration = max(0.02, clip.durations[clock.index] / 1000.0)
                guard = 0
                while clock.elapsed >= duration and guard < len(clip.frames) + 2:
                    clock.elapsed -= duration
                    clock.index = (clock.index + 1) % len(clip.frames)
                    duration = max(0.02, clip.durations[clock.index] / 1000.0)
                    guard += 1
            return clip.frames[clock.index]

    def info(self, slot: str) -> dict:
        settings = self.slot(slot)
        clip_id = settings.get("clipId") or ""
        return {
            "clipId": clip_id,
            "fit": settings.get("fit"),
            "rotate": settings.get("rotate"),
            "paused": bool(settings.get("paused")),
            "speed": settings.get("speed"),
            "invert": bool(settings.get("invert")),
            "dither": bool(settings.get("dither")),
            "threshold": bool(settings.get("threshold")),
            "layout": self.layout(),
        }


_RUNTIME: VideoRuntime | None = None
_RUNTIME_LOCK = threading.Lock()


def runtime() -> VideoRuntime:
    global _RUNTIME
    with _RUNTIME_LOCK:
        if _RUNTIME is None:
            _RUNTIME = VideoRuntime()
        return _RUNTIME


def reset_runtime() -> VideoRuntime:
    global _RUNTIME
    with _RUNTIME_LOCK:
        _RUNTIME = VideoRuntime()
        return _RUNTIME


class VideoPlayer(Animation):
    id = "video-gif"
    name = "Video / GIF"
    description = "Play a GIF or video on this well. Rotate 90° for landscape clips like Bad Apple."
    kind = "video"

    def __init__(self) -> None:
        self.side = "left"

    def step(self, dt: float, canvas: Canvas) -> None:
        frame = runtime().frame_for(self.side, PANEL_W, PANEL_H, dt)
        canvas.pixels[:] = frame[: PANEL_W * PANEL_H]

    def click(self, x: int = 0, y: int = 0, erase: bool = False) -> None:
        runtime().control(self.side, "toggle")

    def key(self, code: str) -> None:
        if code in {"Space", "KeyP"}:
            runtime().control(self.side, "toggle")
        elif code in {"KeyR", "Home"}:
            runtime().control(self.side, "restart")

    def info(self) -> dict:
        data = runtime().info(self.side)
        data["mode"] = "separate"
        return data


class VideoSpan(Animation):
    id = "video-span"
    name = "Video / GIF together"
    description = "Play one GIF or video across both wells as a single 18×34 canvas."
    kind = "video"

    def __init__(self) -> None:
        self.side = "left"
        self._span: bytes | None = None

    def step(self, dt: float, canvas: Canvas) -> None:
        # Engine prefers step_span so both wells share one clock. This fallback
        # still paints the correct half if a well is stepped on its own.
        span = runtime().frame_for("together", SPAN_W, SPAN_H, dt if self.side == "left" else 0.0)
        left, right = split_span(span)
        canvas.pixels[:] = left if self.side != "right" else right

    def click(self, x: int = 0, y: int = 0, erase: bool = False) -> None:
        runtime().control("together", "toggle")

    def key(self, code: str) -> None:
        if code in {"Space", "KeyP"}:
            runtime().control("together", "toggle")
        elif code in {"KeyR", "Home"}:
            runtime().control("together", "restart")

    def info(self) -> dict:
        data = runtime().info("together")
        data["mode"] = "together"
        return data


def step_span(left: Canvas, right: Canvas, dt: float) -> None:
    span = runtime().frame_for("together", SPAN_W, SPAN_H, dt)
    left_px, right_px = split_span(span)
    left.pixels[:] = left_px
    right.pixels[:] = right_px


def _placeholder(width: int, height: int, tick: int) -> bytes:
    pixels = bytearray(width * height)
    for y in range(height):
        for x in range(width):
            edge = x == 0 or y == 0 or x == width - 1 or y == height - 1
            band = (y + tick) % 8 == 0
            pixels[y * width + x] = 90 if edge else 40 if band else 8
    # Simple play triangle in the middle.
    cy = height // 2
    cx = width // 2
    for row in range(-3, 4):
        span = 3 - abs(row)
        for col in range(span + 1):
            xx = cx - 1 + col
            yy = cy + row
            if 0 <= xx < width and 0 <= yy < height:
                pixels[yy * width + xx] = 200
    return bytes(pixels)
