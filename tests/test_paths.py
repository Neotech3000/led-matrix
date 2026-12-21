import os
import unittest
from pathlib import Path
from unittest.mock import patch

from matrix_deck.library import data_dir, library_path
from matrix_deck.paths import browser_profile_dir, clips_dir, log_path, pid_path, runtime_dir, state_path
from matrix_deck.window import profile_dir


class PathTests(unittest.TestCase):
    def test_linux_keeps_existing_share_dir(self):
        with patch("sys.platform", "linux"):
            with patch.object(Path, "home", return_value=Path("/home/enoch")):
                self.assertEqual(data_dir(), Path("/home/enoch/.local/share/led-matrix"))
                self.assertEqual(library_path(), Path("/home/enoch/.local/share/led-matrix/library.json"))
                self.assertEqual(clips_dir(), Path("/home/enoch/.local/share/led-matrix/clips"))
                self.assertEqual(log_path(), Path("/home/enoch/.local/state/led-matrix.log"))
                with patch.dict(os.environ, {"XDG_RUNTIME_DIR": "/run/user/1000"}, clear=False):
                    self.assertEqual(runtime_dir(), Path("/run/user/1000/led-matrix"))
                    self.assertEqual(pid_path(), Path("/run/user/1000/led-matrix/daemon.pid"))
                with patch.dict(os.environ, {"XDG_RUNTIME_DIR": ""}, clear=False):
                    self.assertEqual(runtime_dir(), Path("/home/enoch/.local/state/led-matrix"))
                self.assertEqual(
                    browser_profile_dir(),
                    Path("/home/enoch/.local/share/led-matrix/chromium"),
                )

    def test_macos_application_support(self):
        with patch("sys.platform", "darwin"):
            with patch.object(Path, "home", return_value=Path("/Users/enoch")):
                self.assertEqual(
                    data_dir(),
                    Path("/Users/enoch/Library/Application Support/led-matrix"),
                )
                self.assertEqual(
                    library_path(),
                    Path("/Users/enoch/Library/Application Support/led-matrix/library.json"),
                )
                self.assertEqual(
                    clips_dir(),
                    Path("/Users/enoch/Library/Application Support/led-matrix/clips"),
                )
                self.assertEqual(log_path(), Path("/Users/enoch/Library/Logs/led-matrix.log"))
                self.assertEqual(
                    runtime_dir(),
                    Path("/Users/enoch/Library/Application Support/led-matrix"),
                )
                self.assertEqual(
                    state_path(),
                    Path("/Users/enoch/Library/Application Support/led-matrix/daemon.json"),
                )

    def test_windows_appdata(self):
        env = {
            "APPDATA": r"C:\Users\enoch\AppData\Roaming",
            "LOCALAPPDATA": r"C:\Users\enoch\AppData\Local",
        }
        with patch("sys.platform", "win32"):
            with patch.dict(os.environ, env, clear=False):
                self.assertEqual(data_dir(), Path(r"C:\Users\enoch\AppData\Roaming") / "led-matrix")
                self.assertEqual(
                    library_path(),
                    Path(r"C:\Users\enoch\AppData\Roaming") / "led-matrix" / "library.json",
                )
                self.assertEqual(
                    clips_dir(),
                    Path(r"C:\Users\enoch\AppData\Roaming") / "led-matrix" / "clips",
                )
                self.assertEqual(
                    log_path(),
                    Path(r"C:\Users\enoch\AppData\Roaming") / "led-matrix" / "led-matrix.log",
                )
                self.assertEqual(runtime_dir(), Path(r"C:\Users\enoch\AppData\Local") / "led-matrix")
                self.assertEqual(
                    pid_path(),
                    Path(r"C:\Users\enoch\AppData\Local") / "led-matrix" / "daemon.pid",
                )

    def test_profile_dir_uses_data_dir(self):
        with patch("matrix_deck.window.browser_profile_dir", return_value=Path("/tmp/led-matrix-profile")):
            with patch.object(Path, "mkdir"):
                self.assertEqual(profile_dir(), Path("/tmp/led-matrix-profile"))
