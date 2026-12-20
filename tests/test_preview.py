import unittest
from pathlib import Path

from matrix_deck.server import WEB_ROOT
from matrix_deck.window import CHROME_FLAGS, window_command
from unittest.mock import patch


class PreviewPerformanceTests(unittest.TestCase):
    def test_hot_path_uses_cached_led_sprites(self):
        js = (WEB_ROOT / "app.js").read_text()
        draw = js[js.find("function drawMatrix(") : js.find("function pill(")]
        atlas = js[js.find("function buildLedAtlas(") : js.find("function ensureLedAtlas(")]
        self.assertIn("function drawMatrix(", js)
        self.assertIn("drawImage", draw)
        self.assertNotIn("createRadialGradient", draw)
        self.assertIn("createRadialGradient", atlas)
        self.assertIn("pixelsEqual(surface.pixels, pixels)", draw)
        self.assertIn("previewDpr()", draw)

    def test_preview_pauses_when_the_window_is_hidden(self):
        js = (WEB_ROOT / "app.js").read_text()
        self.assertIn('document.addEventListener("visibilitychange"', js)
        self.assertIn("function previewHidden(", js)
        self.assertIn("HIDDEN_PREVIEW_MS", js)
        self.assertIn("if (!previewHidden())", js)
        self.assertIn("if (!document.hidden) refreshTheme(false);", js)

    def test_chromium_window_uses_lean_gpu_flags(self):
        self.assertIn("--disable-extensions", CHROME_FLAGS)
        self.assertIn("--renderer-process-limit=1", CHROME_FLAGS)
        self.assertIn("--disable-component-update", CHROME_FLAGS)
        self.assertIn("--disable-background-networking", CHROME_FLAGS)

        def fake_which(name):
            if name == "chromium":
                return "/usr/bin/chromium"
            return None

        with patch("matrix_deck.window.shutil.which", fake_which):
            cmd = window_command("http://127.0.0.1:43173")
        self.assertIsNotNone(cmd)
        self.assertIn("--renderer-process-limit=1", cmd)
        self.assertTrue(Path(WEB_ROOT / "app.js").is_file())
