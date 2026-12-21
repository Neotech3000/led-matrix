"""Built-in GIF loops drawn for the LED wells. Original art, no third-party media."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Tall 9×34 loops play upright. Wide loops are landscape and rotate 90° onto the span.
CATALOG = (
    {
        "id": "sample-waterfall",
        "name": "Waterfall",
        "file": "waterfall.gif",
        "fit": "contain",
        "rotate": 0,
        "span": False,
    },
    {
        "id": "sample-rocket",
        "name": "Rocket",
        "file": "rocket.gif",
        "fit": "contain",
        "rotate": 0,
        "span": False,
    },
    {
        "id": "sample-equalizer",
        "name": "Equalizer",
        "file": "equalizer.gif",
        "fit": "contain",
        "rotate": 0,
        "span": False,
    },
    {
        "id": "sample-runner",
        "name": "Runner",
        "file": "runner.gif",
        "fit": "contain",
        "rotate": 0,
        "span": False,
    },
    {
        "id": "sample-silhouette",
        "name": "Silhouette",
        "file": "silhouette.gif",
        "fit": "contain",
        "rotate": 90,
        "span": True,
    },
    {
        "id": "sample-orbit",
        "name": "Orbit",
        "file": "orbit.gif",
        "fit": "contain",
        "rotate": 90,
        "span": True,
    },
)

LEFT_ID = "sample-waterfall"
RIGHT_ID = "sample-rocket"
TOGETHER_ID = "sample-silhouette"


def by_id(clip_id: str) -> dict | None:
    for item in CATALOG:
        if item["id"] == clip_id:
            return dict(item)
    return None


def sample_path(clip_id: str) -> Path | None:
    item = by_id(clip_id)
    if item is None:
        return None
    path = ROOT / item["file"]
    return path if path.is_file() else None


def public_samples(hidden: set[str] | None = None) -> list[dict]:
    hidden = hidden or set()
    items = []
    for item in CATALOG:
        if item["id"] in hidden:
            continue
        path = ROOT / item["file"]
        items.append(
            {
                "id": item["id"],
                "name": item["name"],
                "kind": "gif",
                "filename": item["file"],
                "bytes": path.stat().st_size if path.is_file() else 0,
                "sample": True,
                "span": item["span"],
                "fit": item["fit"],
                "rotate": item["rotate"],
            }
        )
    return items
