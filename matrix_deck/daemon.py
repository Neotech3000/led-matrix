"""Cross-platform background daemon for the LED Matrix engine.

The control window is a client. Closing it must not stop the Python
process that drives the physical wells. Windows, macOS, and Linux each
get a native detach path, PID/state files, and a clean shutdown.
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from matrix_deck.paths import log_path, pid_path, runtime_dir, state_path
from matrix_deck.window import fetch_health, request_quit, wait_ready

# Win32 process-creation flags (subprocess does not define DETACHED_PROCESS).
CREATE_NEW_PROCESS_GROUP = 0x00000200
DETACHED_PROCESS = 0x00000008
CREATE_NO_WINDOW = 0x08000000

HEALTH_TIMEOUT = 0.4
STOP_WAIT_SECONDS = 4.0
SPAWN_WAIT_SECONDS = 8.0


def pid_alive(pid: int) -> bool:
    """True when *pid* still names a live process."""
    if pid <= 0:
        return False
    if sys.platform == "win32":
        return _windows_pid_alive(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _windows_pid_alive(pid: int) -> bool:
    try:
        import ctypes
        from ctypes import wintypes
    except ImportError:
        return False
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
    if not handle:
        return False
    try:
        exit_code = wintypes.DWORD()
        kernel32.GetExitCodeProcess.restype = wintypes.BOOL
        kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
            return True
        STILL_ACTIVE = 259
        return int(exit_code.value) == STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def read_pid() -> int | None:
    path = pid_path()
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    try:
        pid = int(text.splitlines()[0])
    except (TypeError, ValueError, IndexError):
        return None
    return pid if pid > 0 else None


def read_state() -> dict:
    try:
        data = json.loads(state_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    pid = read_pid()
    if pid and "pid" not in data:
        data["pid"] = pid
    return data


def write_runtime(pid: int, host: str, port: int, version: str) -> None:
    directory = runtime_dir()
    directory.mkdir(parents=True, exist_ok=True)
    pid_path().write_text(f"{int(pid)}\n", encoding="utf-8")
    payload = {
        "pid": int(pid),
        "host": host,
        "port": int(port),
        "version": version,
        "started": time.time(),
    }
    state_path().write_text(json.dumps(payload), encoding="utf-8")


def clear_runtime(pid: int | None = None) -> None:
    current = read_pid()
    if pid is not None and current is not None and current != pid:
        return
    for path in (pid_path(), state_path()):
        try:
            path.unlink()
        except OSError:
            pass


def daemon_popen_kwargs(log_handle) -> dict:
    """Platform-specific detach flags for the background engine process."""
    kwargs: dict = {
        "stdin": subprocess.DEVNULL,
        "stdout": log_handle,
        "stderr": log_handle,
        "close_fds": True,
    }
    if sys.platform == "win32":
        kwargs["creationflags"] = CREATE_NEW_PROCESS_GROUP | DETACHED_PROCESS | CREATE_NO_WINDOW
        kwargs["close_fds"] = False
    else:
        kwargs["start_new_session"] = True
    return kwargs


def daemon_command(args) -> list[str]:
    """Argv that starts the engine+HTTP server with no GUI."""
    cmd = [
        sys.executable,
        "-m",
        "matrix_deck",
        "--daemon",
        "--host",
        str(args.host),
        "--port",
        str(args.port),
        "--fps",
        str(args.fps),
        "--brightness",
        str(args.brightness),
        "--left-anim",
        str(args.left_anim),
        "--right-anim",
        str(args.right_anim),
    ]
    if getattr(args, "simulate", False):
        cmd.append("--simulate")
    if getattr(args, "swap", False):
        cmd.append("--swap")
    if getattr(args, "flip_left", False):
        cmd.append("--flip-left")
    if getattr(args, "flip_right", False):
        cmd.append("--flip-right")
    if getattr(args, "left", None):
        cmd.extend(["--left", str(args.left)])
    if getattr(args, "right", None):
        cmd.extend(["--right", str(args.right)])
    if getattr(args, "no_web", False):
        cmd.append("--no-web")
    return cmd


def spawn_daemon(args) -> subprocess.Popen:
    """Start a detached engine process that outlives the control window."""
    log = log_path()
    log.parent.mkdir(parents=True, exist_ok=True)
    handle = open(log, "a", encoding="utf-8")
    kwargs = daemon_popen_kwargs(handle)
    kwargs["cwd"] = str(Path(__file__).resolve().parent.parent)
    proc = subprocess.Popen(daemon_command(args), **kwargs)
    try:
        handle.close()
    except OSError:
        pass
    return proc


def preview_url(host: str, port: int) -> str:
    bind = "127.0.0.1" if host in ("0.0.0.0", "::") else host
    return f"http://{bind}:{port}"


def running_health(host: str, port: int) -> dict | None:
    return fetch_health(preview_url(host, port), timeout=HEALTH_TIMEOUT)


def terminate_pid(pid: int) -> None:
    """Ask a daemon PID to exit, using a signal that exists on this OS."""
    if pid <= 0 or pid == os.getpid():
        return
    if sys.platform == "win32":
        try:
            os.kill(pid, signal.CTRL_BREAK_EVENT)
            return
        except (OSError, ValueError, AttributeError):
            pass
        try:
            subprocess.run(
                ["taskkill", "/PID", str(pid), "/T"],
                check=False,
                capture_output=True,
            )
        except FileNotFoundError:
            pass
        return
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        pass


def wait_until_stopped(host: str, port: int, timeout: float = STOP_WAIT_SECONDS) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        health = running_health(host, port)
        pid = read_pid()
        alive = bool(pid and pid_alive(pid))
        if not health and not alive:
            return True
        time.sleep(0.12)
    return running_health(host, port) is None


def stop_daemon(host: str, port: int, free_port=None) -> bool:
    """Stop the background engine. HTTP quit first, then PID, then the port."""
    url = preview_url(host, port)
    health = running_health(host, port)
    pid = read_pid()
    if health:
        request_quit(url)
        if wait_until_stopped(host, port, timeout=2.0):
            clear_runtime()
            return True
    if pid and pid_alive(pid):
        terminate_pid(pid)
        if wait_until_stopped(host, port, timeout=2.0):
            clear_runtime()
            return True
    if free_port is not None and running_health(host, port):
        free_port(port)
        time.sleep(0.2)
    stopped = running_health(host, port) is None
    if stopped:
        clear_runtime()
    return stopped


def ensure_daemon(args, version: str, free_port=None) -> dict:
    """Attach to a live daemon or spawn one. Never binds the GUI process to the port."""
    host = args.host
    port = args.port
    health = running_health(host, port)
    if health and health.get("ok"):
        if health.get("version") == version:
            return {"ok": True, "attached": True, "spawned": False, "health": health}
        request_quit(preview_url(host, port))
        wait_until_stopped(host, port, timeout=1.5)
        if running_health(host, port):
            stop_daemon(host, port, free_port=free_port)
    elif health is None:
        pid = read_pid()
        if pid and pid_alive(pid):
            if wait_ready(preview_url(host, port), timeout=2.0):
                health = running_health(host, port)
                if health and health.get("version") == version:
                    return {"ok": True, "attached": True, "spawned": False, "health": health}

    stale = read_pid()
    if stale and not pid_alive(stale):
        clear_runtime(stale)

    proc = spawn_daemon(args)
    if not wait_ready(preview_url(host, port), timeout=SPAWN_WAIT_SECONDS):
        return {
            "ok": False,
            "attached": False,
            "spawned": True,
            "pid": proc.pid,
            "error": f"background engine did not start on port {port}",
        }
    health = running_health(host, port)
    return {
        "ok": bool(health and health.get("ok")),
        "attached": False,
        "spawned": True,
        "pid": proc.pid,
        "health": health,
    }
