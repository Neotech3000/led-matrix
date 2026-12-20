import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from matrix_deck import __version__
from matrix_deck.daemon import (
    CREATE_NEW_PROCESS_GROUP,
    CREATE_NO_WINDOW,
    DETACHED_PROCESS,
    daemon_command,
    daemon_popen_kwargs,
    ensure_daemon,
    pid_alive,
    spawn_daemon,
    stop_daemon,
)
from matrix_deck.window import fetch_health, wait_ready


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return port


def _args(port: int, **extra):
    data = dict(
        host="127.0.0.1",
        port=port,
        fps=20.0,
        brightness=180,
        left_anim="flappy",
        right_anim="fishtank",
        simulate=True,
        swap=False,
        flip_left=False,
        flip_right=False,
        left=None,
        right=None,
        no_web=False,
    )
    data.update(extra)
    return SimpleNamespace(**data)


class DaemonHelperTests(unittest.TestCase):
    def test_posix_detach_uses_new_session(self):
        with patch("sys.platform", "linux"):
            kwargs = daemon_popen_kwargs(subprocess.DEVNULL)
        self.assertTrue(kwargs["start_new_session"])
        self.assertNotIn("creationflags", kwargs)

        with patch("sys.platform", "darwin"):
            kwargs = daemon_popen_kwargs(subprocess.DEVNULL)
        self.assertTrue(kwargs["start_new_session"])

    def test_windows_detach_uses_native_flags(self):
        with patch("sys.platform", "win32"):
            kwargs = daemon_popen_kwargs(subprocess.DEVNULL)
        flags = kwargs["creationflags"]
        self.assertTrue(flags & DETACHED_PROCESS)
        self.assertTrue(flags & CREATE_NEW_PROCESS_GROUP)
        self.assertTrue(flags & CREATE_NO_WINDOW)
        self.assertNotIn("start_new_session", kwargs)

    def test_daemon_command_has_no_gui_flag(self):
        cmd = daemon_command(_args(43173, left="COM3", swap=True))
        self.assertIn("--daemon", cmd)
        self.assertNotIn("--gui", cmd)
        self.assertIn("--simulate", cmd)
        self.assertIn("--swap", cmd)
        self.assertIn("COM3", cmd)

    def test_pid_alive_for_this_process(self):
        self.assertTrue(pid_alive(os.getpid()))
        self.assertFalse(pid_alive(0))
        self.assertFalse(pid_alive(-1))

    def test_spawn_daemon_passes_platform_kwargs(self):
        captured = {}

        def fake_popen(cmd, **kwargs):
            captured["cmd"] = cmd
            captured["kwargs"] = kwargs
            return SimpleNamespace(pid=4242)

        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"HOME": tmp, "XDG_RUNTIME_DIR": tmp}, clear=False):
                with patch("matrix_deck.daemon.subprocess.Popen", side_effect=fake_popen):
                    with patch("matrix_deck.daemon.log_path", return_value=Path(tmp) / "led-matrix.log"):
                        proc = spawn_daemon(_args(43173))
        self.assertEqual(proc.pid, 4242)
        self.assertIn("--daemon", captured["cmd"])
        if sys.platform == "win32":
            self.assertIn("creationflags", captured["kwargs"])
        else:
            self.assertTrue(captured["kwargs"]["start_new_session"])


class DaemonLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.port = _free_port()
        self.env = os.environ.copy()
        self.env["HOME"] = self.tmp.name
        self.env["XDG_RUNTIME_DIR"] = self.tmp.name
        self.env["LOCALAPPDATA"] = self.tmp.name
        self.env["APPDATA"] = self.tmp.name
        self._old_env = os.environ.copy()
        os.environ.update(self.env)
        self.procs: list[subprocess.Popen] = []

    def tearDown(self):
        stop_daemon("127.0.0.1", self.port)
        for proc in self.procs:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
        os.environ.clear()
        os.environ.update(self._old_env)

    def _spawn_daemon(self) -> subprocess.Popen:
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "matrix_deck",
                "--daemon",
                "--simulate",
                "--host",
                "127.0.0.1",
                "--port",
                str(self.port),
            ],
            cwd=str(Path(__file__).resolve().parents[1]),
            env=self.env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self.procs.append(proc)
        self.assertTrue(wait_ready(f"http://127.0.0.1:{self.port}", timeout=8.0))
        return proc

    def test_daemon_survives_and_gui_reattaches(self):
        proc = self._spawn_daemon()
        health = fetch_health(f"http://127.0.0.1:{self.port}")
        self.assertTrue(health and health.get("ok"))
        self.assertEqual(health.get("pid"), proc.pid)
        self.assertTrue(health.get("daemon"))

        opened = []

        def fake_open(url):
            opened.append(url)
            return "waited"

        with patch.dict(os.environ, self.env, clear=False):
            with patch("matrix_deck.__main__.open_window", side_effect=fake_open):
                from matrix_deck.__main__ import main

                code = main(["--gui", "--simulate", "--host", "127.0.0.1", "--port", str(self.port)])
        self.assertEqual(code, 0)
        self.assertEqual(opened, [f"http://127.0.0.1:{self.port}"])
        self.assertIsNone(proc.poll())
        health = fetch_health(f"http://127.0.0.1:{self.port}")
        self.assertTrue(health and health.get("ok"))
        self.assertEqual(health.get("pid"), proc.pid)

    def test_ensure_spawns_when_nothing_is_running(self):
        with patch.dict(os.environ, self.env, clear=False):
            with patch("matrix_deck.daemon.spawn_daemon", side_effect=lambda args: self._spawn_daemon()):
                result = ensure_daemon(_args(self.port), __version__)
        self.assertTrue(result["ok"])
        self.assertTrue(result["spawned"])
        self.assertFalse(result["attached"])

    def test_stop_cli_and_http_quit_end_the_daemon(self):
        proc = self._spawn_daemon()
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/quit",
            data=b"{}",
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=2) as res:
            payload = json.loads(res.read().decode("utf-8"))
        self.assertTrue(payload["ok"])
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline and proc.poll() is None:
            time.sleep(0.1)
        self.assertIsNotNone(proc.poll())
        self.assertIsNone(fetch_health(f"http://127.0.0.1:{self.port}"))

        proc = self._spawn_daemon()
        with patch.dict(os.environ, self.env, clear=False):
            from matrix_deck.__main__ import main

            code = main(["--stop", "--host", "127.0.0.1", "--port", str(self.port)])
        self.assertEqual(code, 0)
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline and proc.poll() is None:
            time.sleep(0.1)
        self.assertIsNotNone(proc.poll())
