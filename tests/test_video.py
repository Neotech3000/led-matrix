import json
import os
import shutil
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from matrix_deck.canvas import Canvas
from matrix_deck.engine import Deck
from matrix_deck.gifdec import decode_gif
from matrix_deck.media import (
    PANEL_H,
    PANEL_W,
    SPAN_H,
    SPAN_W,
    decode_source,
    fit_gray,
    render_playclip,
    rotate_gray,
    split_span,
)
from matrix_deck.server import make_server
from matrix_deck.video import reset_runtime, step_span

FIXTURES = Path(__file__).resolve().parent / "fixtures"


def _serve(deck):
    httpd = make_server(deck, "127.0.0.1", 0)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    host, port = httpd.server_address
    return httpd, f"http://{host}:{port}"


def _get(url):
    with urllib.request.urlopen(url, timeout=5) as res:
        return res.status, res.read()


def _post(url, payload):
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as res:
            return res.status, json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def _upload(url, filename, payload):
    boundary = "----LedMatrixClip"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode("utf-8") + payload + f"\r\n--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            return res.status, json.loads(res.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def sample_gif() -> bytes:
    return (FIXTURES / "sample.gif").read_bytes()


def white_gif() -> bytes:
    return (FIXTURES / "white.gif").read_bytes()


class GifDecodeTests(unittest.TestCase):
    def test_roundtrip_animated_gif(self):
        raw = sample_gif()
        frames = decode_gif(raw)
        self.assertGreaterEqual(len(frames), 2)
        self.assertEqual(frames[0].width, 32)
        self.assertEqual(frames[0].height, 16)
        self.assertEqual(len(frames[0].rgb), 32 * 16 * 3)
        self.assertGreaterEqual(frames[0].duration_ms, 20)
        self.assertNotEqual(frames[0].rgb, frames[1].rgb)

    def test_rejects_non_gif(self):
        with self.assertRaises(Exception):
            decode_gif(b"not a gif")


class FitRotateTests(unittest.TestCase):
    def test_rotate_90_swaps_axes(self):
        gray = bytes([1, 2, 3, 4, 5, 6])  # 3x2
        rotated, width, height = rotate_gray(gray, 3, 2, 90)
        self.assertEqual((width, height), (2, 3))
        self.assertEqual(len(rotated), 6)

    def test_contain_letterboxes_wide_source(self):
        gray = bytes([200] * (16 * 4))
        fitted = fit_gray(gray, 16, 4, 9, 34, "contain")
        self.assertEqual(len(fitted), 9 * 34)
        self.assertEqual(fitted[0], 0)
        self.assertGreater(max(fitted), 0)

    def test_cover_fills_panel(self):
        gray = bytes([180] * (16 * 4))
        fitted = fit_gray(gray, 16, 4, 9, 34, "cover")
        self.assertEqual(len(fitted), 9 * 34)
        self.assertGreater(min(fitted), 0)

    def test_stretch_fills_panel(self):
        gray = bytes([90] * (4 * 4))
        fitted = fit_gray(gray, 4, 4, 9, 34, "stretch")
        self.assertTrue(all(value > 0 for value in fitted))

    def test_split_span_keeps_left_and_right_halves(self):
        frame = bytearray(SPAN_W * SPAN_H)
        for y in range(SPAN_H):
            for x in range(SPAN_W):
                frame[y * SPAN_W + x] = 10 if x < 9 else 200
        left, right = split_span(bytes(frame))
        self.assertEqual(len(left), PANEL_W * PANEL_H)
        self.assertTrue(all(value == 10 for value in left))
        self.assertTrue(all(value == 200 for value in right))


class ClipStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = patch.dict(os.environ, {"HOME": self.tmp.name, "APPDATA": self.tmp.name, "LOCALAPPDATA": self.tmp.name})
        self.home.start()
        reset_runtime()

    def tearDown(self):
        self.home.stop()
        self.tmp.cleanup()
        reset_runtime()

    def test_gif_upload_persists_and_deletes(self):
        from matrix_deck.clips import add_clip, delete_clip, list_clips
        from matrix_deck.paths import clips_dir

        record = add_clip("bounce.gif", sample_gif())
        self.assertTrue(record["id"].startswith("c-"))
        listed = list_clips()
        self.assertEqual(len(listed["clips"]), 1)
        self.assertTrue((clips_dir() / record["id"]).is_dir())
        delete_clip(record["id"])
        self.assertEqual(list_clips()["clips"], [])
        self.assertFalse((clips_dir() / record["id"]).exists())

    def test_downscale_cache_is_matrix_sized(self):
        from matrix_deck.clips import add_clip, playclip_for

        record = add_clip("panel.gif", sample_gif())
        slot = {"fit": "contain", "rotate": 90, "dither": True}
        clip = playclip_for(record["id"], PANEL_W, PANEL_H, slot)
        self.assertEqual(clip.width, 9)
        self.assertEqual(clip.height, 34)
        self.assertEqual(len(clip.frames[0]), 9 * 34)
        span = playclip_for(record["id"], SPAN_W, SPAN_H, slot)
        self.assertEqual(len(span.frames[0]), 18 * 34)

    def test_video_needs_ffmpeg_message_when_missing(self):
        from matrix_deck.clips import add_clip
        from matrix_deck.media import FFMPEG_HINT, MediaError

        with patch("matrix_deck.clips.ffmpeg_path", return_value=None):
            with self.assertRaises(MediaError) as raised:
                add_clip("clip.mp4", b"fake-mp4")
        self.assertIn("ffmpeg", str(raised.exception).lower())
        self.assertEqual(str(raised.exception), FFMPEG_HINT)


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = patch.dict(os.environ, {"HOME": self.tmp.name, "APPDATA": self.tmp.name, "LOCALAPPDATA": self.tmp.name})
        self.home.start()
        reset_runtime()

    def tearDown(self):
        self.home.stop()
        self.tmp.cleanup()
        reset_runtime()

    def test_separate_wells_can_play_different_clips(self):
        from matrix_deck.clips import add_clip, update_player
        from matrix_deck.video import runtime

        left = add_clip("left.gif", sample_gif())
        right = add_clip("right.gif", white_gif())
        player = update_player(
            {
                "layout": "separate",
                "left": {"clipId": left["id"], "rotate": 0, "fit": "stretch", "dither": False},
                "right": {"clipId": right["id"], "rotate": 0, "fit": "stretch", "dither": False},
            }
        )
        runtime().set_player(player)
        deck = Deck()
        deck.set_animation("left", "video-gif")
        deck.set_animation("right", "video-gif")
        deck.left_anim.step(0.05, deck.left_canvas)
        deck.right_anim.step(0.05, deck.right_canvas)
        self.assertEqual(deck.left_id, "video-gif")
        self.assertEqual(deck.right_id, "video-gif")
        self.assertNotEqual(bytes(deck.left_canvas.pixels), bytes(deck.right_canvas.pixels))

    def test_together_spans_both_wells_and_swap_keeps_logical_halves(self):
        from matrix_deck.clips import add_clip, update_player
        from matrix_deck.video import runtime

        record = add_clip("span.gif", sample_gif())
        player = update_player(
            {"layout": "together", "together": {"clipId": record["id"], "rotate": 0, "fit": "stretch", "dither": False}}
        )
        runtime().set_player(player)
        deck = Deck()
        deck.set_animation("left", "video-span")
        self.assertEqual(deck.left_id, "video-span")
        self.assertEqual(deck.right_id, "video-span")
        step_span(deck.left_canvas, deck.right_canvas, 0.05)
        before_left = bytes(deck.left_canvas.pixels)
        before_right = bytes(deck.right_canvas.pixels)
        self.assertEqual(len(before_left), 9 * 34)
        self.assertNotEqual(before_left, before_right)
        deck.simulate = True
        deck.toggle_swap()
        step_span(deck.left_canvas, deck.right_canvas, 0.0)
        self.assertEqual(bytes(deck.left_canvas.pixels), before_left)
        self.assertEqual(bytes(deck.right_canvas.pixels), before_right)

    def test_one_well_video_leaves_the_other_animation(self):
        deck = Deck()
        deck.set_animation("left", "video-gif")
        self.assertEqual(deck.left_id, "video-gif")
        self.assertEqual(deck.right_id, "fishtank")
        canvas = Canvas()
        deck.left_anim.step(0.05, canvas)
        self.assertEqual(len(canvas.pixels), 9 * 34)


class VideoApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = patch.dict(os.environ, {"HOME": self.tmp.name, "APPDATA": self.tmp.name, "LOCALAPPDATA": self.tmp.name})
        self.home.start()
        reset_runtime()
        self.deck = Deck()
        self.httpd, self.base = _serve(self.deck)

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.home.stop()
        self.tmp.cleanup()
        reset_runtime()

    def test_upload_select_and_delete_over_http(self):
        status, data = _upload(f"{self.base}/api/clips", "demo.gif", sample_gif())
        self.assertEqual(status, 200)
        clip_id = data["clip"]["id"]
        status, raw = _get(f"{self.base}/api/clips")
        listed = json.loads(raw)
        self.assertEqual(listed["clips"][0]["id"], clip_id)
        status, data = _post(f"{self.base}/api/animation", {"side": "left", "id": "video-gif"})
        self.assertEqual(status, 200)
        status, data = _post(
            f"{self.base}/api/video",
            {"slot": "left", "clipId": clip_id, "fit": "cover", "rotate": 90},
        )
        self.assertEqual(status, 200)
        self.assertEqual(data["player"]["left"]["clipId"], clip_id)
        self.assertEqual(data["player"]["left"]["fit"], "cover")
        status, data = _post(f"{self.base}/api/video", {"layout": "together"})
        self.assertEqual(data["player"]["layout"], "together")
        status, raw = _get(f"{self.base}/api/frame")
        frame = json.loads(raw)
        self.assertEqual(frame["left_anim"], "video-span")
        self.assertEqual(frame["right_anim"], "video-span")
        status, data = _post(f"{self.base}/api/clips/delete", {"id": clip_id})
        self.assertEqual(status, 200)
        self.assertEqual(data["clips"], [])


@unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg is required for video decode tests")
class VideoDecodeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = patch.dict(os.environ, {"HOME": self.tmp.name, "APPDATA": self.tmp.name, "LOCALAPPDATA": self.tmp.name})
        self.home.start()
        reset_runtime()

    def tearDown(self):
        self.home.stop()
        self.tmp.cleanup()
        reset_runtime()

    def test_ffmpeg_video_downscales_to_panel(self):
        from matrix_deck.clips import add_clip, playclip_for

        path = Path(self.tmp.name) / "clip.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-f",
                "lavfi",
                "-i",
                "testsrc=size=64x36:rate=8:duration=0.6",
                "-pix_fmt",
                "yuv420p",
                str(path),
            ],
            check=True,
        )
        source = decode_source(path, "video")
        self.assertGreaterEqual(len(source), 2)
        rendered = render_playclip(source, 9, 34, fit="contain", rotate=90, dither=True)
        self.assertEqual(len(rendered.frames[0]), 9 * 34)
        record = add_clip("clip.mp4", path.read_bytes())
        clip = playclip_for(record["id"], 18, 34, {"fit": "cover", "rotate": 90})
        self.assertEqual(clip.width, 18)
        self.assertEqual(len(clip.frames[0]), 18 * 34)
