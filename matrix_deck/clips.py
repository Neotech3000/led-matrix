"""Saved GIF/video clips, stored in the cross-platform app data directory."""

from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path
from uuid import uuid4

from matrix_deck.media import (
    ALLOWED_EXTS,
    FFMPEG_HINT,
    MediaError,
    cache_key,
    decode_source,
    ffmpeg_path,
    kind_for_name,
    load_playclip,
    render_playclip,
    save_playclip,
)
from matrix_deck.paths import clips_dir

MAX_UPLOAD = 180 * 1024 * 1024
SAFE_NAME = re.compile(r"[^A-Za-z0-9._ -]+")
DEFAULT_SLOT = {
    "clipId": "",
    "fit": "contain",
    "rotate": 90,
    "invert": False,
    "contrast": 1.0,
    "brightness": 0,
    "threshold": False,
    "dither": True,
    "speed": 1.0,
    "paused": False,
}


def index_path() -> Path:
    return clips_dir() / "index.json"


def player_path() -> Path:
    return clips_dir() / "player.json"


def clip_dir(clip_id: str) -> Path:
    return clips_dir() / clip_id


def default_player() -> dict:
    return {
        "layout": "separate",
        "left": dict(DEFAULT_SLOT),
        "right": dict(DEFAULT_SLOT),
        "together": dict(DEFAULT_SLOT),
    }


def _clean_slot(raw) -> dict:
    slot = dict(DEFAULT_SLOT)
    if not isinstance(raw, dict):
        return slot
    slot["clipId"] = str(raw.get("clipId") or "").strip()[:40]
    fit = str(raw.get("fit") or "contain")
    slot["fit"] = fit if fit in ("contain", "cover", "stretch") else "contain"
    try:
        rotate = int(raw.get("rotate", 90))
    except (TypeError, ValueError):
        rotate = 90
    slot["rotate"] = rotate if rotate in (0, 90, 180, 270) else 90
    slot["invert"] = bool(raw.get("invert", False))
    try:
        slot["contrast"] = max(0.2, min(3.0, float(raw.get("contrast", 1.0))))
    except (TypeError, ValueError):
        slot["contrast"] = 1.0
    try:
        slot["brightness"] = max(-128, min(128, int(raw.get("brightness", 0))))
    except (TypeError, ValueError):
        slot["brightness"] = 0
    slot["threshold"] = bool(raw.get("threshold", False))
    slot["dither"] = bool(raw.get("dither", True))
    try:
        slot["speed"] = max(0.25, min(2.5, float(raw.get("speed", 1.0))))
    except (TypeError, ValueError):
        slot["speed"] = 1.0
    slot["paused"] = bool(raw.get("paused", False))
    return slot


def normalize_player(raw) -> dict:
    data = default_player()
    if not isinstance(raw, dict):
        return data
    layout = str(raw.get("layout") or "separate")
    data["layout"] = layout if layout in ("separate", "together") else "separate"
    data["left"] = _clean_slot(raw.get("left"))
    data["right"] = _clean_slot(raw.get("right"))
    data["together"] = _clean_slot(raw.get("together"))
    return data


def load_index() -> list[dict]:
    try:
        raw = json.loads(index_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return []
    items = raw.get("clips") if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return []
    cleaned = []
    for item in items:
        if not isinstance(item, dict):
            continue
        clip_id = str(item.get("id") or "").strip()
        if not clip_id:
            continue
        cleaned.append(
            {
                "id": clip_id,
                "name": str(item.get("name") or "Clip")[:80],
                "kind": str(item.get("kind") or "gif"),
                "filename": str(item.get("filename") or ""),
                "bytes": int(item.get("bytes") or 0),
            }
        )
    return cleaned


def save_index(items: list[dict]) -> None:
    clips_dir().mkdir(parents=True, exist_ok=True)
    _atomic_write(index_path(), json.dumps({"clips": items}, indent=2) + "\n")


def load_player() -> dict:
    try:
        raw = json.loads(player_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        return default_player()
    return normalize_player(raw)


def save_player(data: dict) -> dict:
    cleaned = normalize_player(data)
    clips_dir().mkdir(parents=True, exist_ok=True)
    _atomic_write(player_path(), json.dumps(cleaned, indent=2) + "\n")
    return cleaned


def list_clips() -> dict:
    return {
        "clips": load_index(),
        "ffmpeg": bool(ffmpeg_path()),
        "ffmpegHint": "" if ffmpeg_path() else FFMPEG_HINT,
        "player": load_player(),
    }


def add_clip(filename: str, payload: bytes) -> dict:
    if not payload:
        raise MediaError("That file was empty.")
    if len(payload) > MAX_UPLOAD:
        raise MediaError("That file is too large (180 MB max).")
    name = Path(str(filename or "clip")).name
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise MediaError("Use a GIF or a video file (.mp4, .webm, .mov, …).")
    kind = kind_for_name(name)
    if kind == "video" and not ffmpeg_path():
        raise MediaError(FFMPEG_HINT)
    clip_id = "c-" + uuid4().hex[:10]
    folder = clip_dir(clip_id)
    folder.mkdir(parents=True, exist_ok=True)
    stored = folder / f"source{ext}"
    stored.write_bytes(payload)
    try:
        frames = decode_source(stored, kind)
    except MediaError:
        _rmtree(folder)
        raise
    except Exception as exc:
        _rmtree(folder)
        raise MediaError(f"Could not read that clip ({exc}).") from exc
    record = {
        "id": clip_id,
        "name": _display_name(name),
        "kind": kind,
        "filename": stored.name,
        "bytes": len(payload),
        "frames": len(frames),
    }
    items = load_index()
    items.append({k: record[k] for k in ("id", "name", "kind", "filename", "bytes")})
    save_index(items)
    _write_meta(folder, record)
    return record


def delete_clip(clip_id: str) -> dict:
    clip_id = str(clip_id or "").strip()
    items = [item for item in load_index() if item["id"] != clip_id]
    save_index(items)
    folder = clip_dir(clip_id)
    if folder.is_dir() and folder.parent == clips_dir():
        _rmtree(folder)
    player = load_player()
    changed = False
    for key in ("left", "right", "together"):
        if player[key]["clipId"] == clip_id:
            player[key]["clipId"] = ""
            changed = True
    if changed:
        save_player(player)
    return list_clips()


def source_path(clip_id: str) -> Path | None:
    for item in load_index():
        if item["id"] == clip_id:
            path = clip_dir(clip_id) / item["filename"]
            return path if path.is_file() else None
    return None


def playclip_for(clip_id: str, width: int, height: int, slot: dict):
    clip_id = str(clip_id or "").strip()
    if not clip_id:
        return None
    path = source_path(clip_id)
    if path is None:
        return None
    slot = _clean_slot(slot)
    key = cache_key(
        clip_id,
        width,
        height,
        fit=slot["fit"],
        rotate=slot["rotate"],
        invert=slot["invert"],
        contrast=slot["contrast"],
        brightness=slot["brightness"],
        threshold=slot["threshold"],
        dither=slot["dither"],
    )
    cache = clip_dir(clip_id) / f"{key}.lmc"
    cached = load_playclip(cache)
    if cached is not None and cached.width == width and cached.height == height:
        return cached
    source = decode_source(path)
    rendered = render_playclip(
        source,
        width,
        height,
        fit=slot["fit"],
        rotate=slot["rotate"],
        invert=slot["invert"],
        contrast=slot["contrast"],
        brightness=slot["brightness"],
        threshold=slot["threshold"],
        dither=slot["dither"],
    )
    try:
        save_playclip(cache, rendered)
    except OSError:
        pass
    return rendered


def update_player(payload: dict) -> dict:
    current = load_player()
    payload = payload if isinstance(payload, dict) else {}
    if "layout" in payload:
        current["layout"] = payload.get("layout")
    for key in ("left", "right", "together"):
        if key in payload and isinstance(payload[key], dict):
            merged = dict(current[key])
            merged.update(payload[key])
            current[key] = merged
    # Flat fields apply to the named slot or to both separate wells.
    slot_name = str(payload.get("slot") or "").strip()
    flat = {k: payload[k] for k in DEFAULT_SLOT if k in payload}
    if flat:
        targets = [slot_name] if slot_name in ("left", "right", "together") else (
            ["together"] if current.get("layout") == "together" else ["left", "right"]
        )
        if slot_name in ("left", "right", "together"):
            targets = [slot_name]
        for key in targets:
            merged = dict(current[key])
            merged.update(flat)
            current[key] = merged
    return save_player(current)


def _display_name(filename: str) -> str:
    stem = Path(filename).stem.strip() or "Clip"
    cleaned = SAFE_NAME.sub("", stem).strip() or "Clip"
    return cleaned[:80]


def _write_meta(folder: Path, record: dict) -> None:
    _atomic_write(folder / "meta.json", json.dumps(record, indent=2) + "\n")


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, tmp_name = tempfile.mkstemp(prefix="clip.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(handle, "w", encoding="utf-8") as tmp:
            tmp.write(text)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _rmtree(folder: Path) -> None:
    if not folder.exists():
        return
    for child in folder.iterdir():
        if child.is_file():
            child.unlink()
        elif child.is_dir():
            _rmtree(child)
    try:
        folder.rmdir()
    except OSError:
        pass
