"""CLI entry point for the LED Matrix desktop app."""

from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import threading
import time

from matrix_deck import __version__
from matrix_deck.daemon import (
    clear_runtime,
    ensure_daemon,
    preview_url,
    running_health,
    stop_daemon,
    write_runtime,
)
from matrix_deck.engine import Deck
from matrix_deck.hardware import assign_left_right, discover_matrices, warn
from matrix_deck.paths import log_path
from matrix_deck.server import make_server
from matrix_deck.window import open_window, wait_ready


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="led-matrix",
        description="LED Matrix — control the Framework Laptop 16 LED panels.",
    )
    p.add_argument("--host", default="127.0.0.1", help="Preview server bind address (keep 127.0.0.1 unless you mean to share control on the LAN)")
    p.add_argument("--port", type=int, default=43173, help="Preview server port")
    p.add_argument("--gui", action="store_true", help="Open a desktop window (the installed app)")
    p.add_argument("--daemon", action="store_true", help="Run the background engine and preview server with no window")
    p.add_argument("--stop", "--quit", dest="stop", action="store_true", help="Stop the background LED Matrix engine and turn the wells off")
    p.add_argument("--status", action="store_true", help="Print whether the background engine is running")
    p.add_argument("--no-web", action="store_true", help="Drive hardware only, no browser preview")
    p.add_argument("--simulate", action="store_true", help="Ignore hardware and only run the preview")
    p.add_argument("--left", metavar="PATH", help="Serial path for the left matrix (COM3, /dev/cu.usbmodem*, /dev/ttyACM*)")
    p.add_argument("--right", metavar="PATH", help="Serial path for the right matrix")
    p.add_argument("--swap", action="store_true", help="Swap left/right device assignment and remember it (same as Swap L/R in the window)")
    p.add_argument("--flip-left", action="store_true", help="Rotate the left matrix 180°")
    p.add_argument("--flip-right", action="store_true", help="Rotate the right matrix 180°")
    p.add_argument("--fps", type=float, default=20.0, help="Animation frame rate")
    p.add_argument("--brightness", type=int, default=180, help="LED brightness 0–255")
    p.add_argument("--left-anim", default="flappy", help="Animation id for the left module")
    p.add_argument("--right-anim", default="fishtank", help="Animation id for the right module")
    p.add_argument("--list", action="store_true", help="List detected LED matrices and exit")
    return p


def _redirect_gui_logs() -> None:
    if sys.stderr.isatty():
        return
    path = log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a", encoding="utf-8")
    sys.stdout = handle
    sys.stderr = handle


def _pids_from_lsof(port: int) -> list[int]:
    try:
        out = subprocess.run(
            ["lsof", "-ti", f"tcp:{port}"],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return []
    pids: list[int] = []
    for token in out.stdout.split():
        try:
            pids.append(int(token))
        except ValueError:
            continue
    return pids


def _pids_from_netstat(port: int) -> list[int]:
    try:
        out = subprocess.run(
            ["netstat", "-ano"],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        return []
    pids: list[int] = []
    needle = f":{port}"
    for line in out.stdout.splitlines():
        if "LISTENING" not in line.upper() and "LISTEN" not in line.upper():
            continue
        if needle not in line:
            continue
        parts = line.split()
        if not parts:
            continue
        try:
            pids.append(int(parts[-1]))
        except ValueError:
            continue
    return pids


def free_listen_port(port: int) -> None:
    """Best-effort stop of whatever is still bound to the app port."""
    if sys.platform.startswith("linux"):
        try:
            subprocess.run(
                ["fuser", "-k", f"{port}/tcp"],
                check=False,
                capture_output=True,
            )
            return
        except FileNotFoundError:
            pass
    pids = _pids_from_lsof(port)
    if sys.platform == "win32":
        pids = pids or _pids_from_netstat(port)
        for pid in pids:
            try:
                subprocess.run(
                    ["taskkill", "/PID", str(pid), "/F"],
                    check=False,
                    capture_output=True,
                )
            except FileNotFoundError:
                pass
        return
    for pid in pids:
        if pid == os.getpid():
            continue
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass


def _status_cli(args) -> int:
    health = running_health(args.host, args.port)
    if health and health.get("ok"):
        pid = health.get("pid") or ""
        print(f"LED Matrix is running on {preview_url(args.host, args.port)} (pid {pid}, version {health.get('version')})")
        hardware = health.get("hardware") or {}
        if hardware:
            print(f"Left:  {hardware.get('left')}")
            print(f"Right: {hardware.get('right')}")
        return 0
    print("LED Matrix is not running.")
    return 1


def _stop_cli(args) -> int:
    preview = preview_url(args.host, args.port)
    health = running_health(args.host, args.port)
    if not health:
        from matrix_deck.daemon import pid_alive, read_pid

        pid = read_pid()
        if not (pid and pid_alive(pid)):
            print("LED Matrix is not running.")
            return 0
    stopped = stop_daemon(args.host, args.port, free_port=free_listen_port)
    if stopped:
        print("LED Matrix stopped. The wells are off.")
        return 0
    warn(f"could not stop the background engine on {preview}")
    return 1


def _gui_cli(args) -> int:
    _redirect_gui_logs()
    if args.host == "0.0.0.0":
        args.host = "127.0.0.1"
    preview = preview_url(args.host, args.port)
    result = ensure_daemon(args, __version__, free_port=free_listen_port)
    if not result.get("ok"):
        warn(result.get("error") or f"could not start the background engine on port {args.port}")
        return 1
    if result.get("attached"):
        print(f"LED Matrix: attached to the running engine at {preview}")
    else:
        print(f"LED Matrix: background engine started at {preview}")
    wait_ready(preview)
    open_window(preview)
    # Closing the control window leaves the daemon driving the wells.
    return 0


def _run_engine(args, *, daemon: bool) -> int:
    deck = Deck(
        fps=args.fps,
        brightness=args.brightness,
        flip_left=args.flip_left,
        flip_right=args.flip_right,
        pin_left=args.left,
        pin_right=args.right,
        simulate=args.simulate,
    )
    if args.left_anim != "flappy":
        deck.set_animation("left", args.left_anim)
    if args.right_anim != "fishtank":
        deck.set_animation("right", args.right_anim)

    deck.ensure_library()
    if args.swap:
        with deck._lock:
            deck.swap_wells = True
        deck.persist_library()
    if not args.simulate:
        info = deck.attach_hardware()
        if info["left"] not in ("simulated", "disconnected", "error"):
            print(f"Left  ({deck.left_anim.name}): {info['left']}")
        if info["right"] not in ("simulated", "disconnected", "error"):
            print(f"Right ({deck.right_anim.name}): {info['right']}")

    deck.start()

    httpd = None
    preview = preview_url(args.host, args.port)
    if not args.no_web:
        try:
            httpd = make_server(deck, args.host, args.port)
        except OSError:
            warn(f"port {args.port} is already in use")
            deck.stop()
            return 1
        threading.Thread(target=httpd.serve_forever, daemon=True, name="led-matrix-http").start()
        print(f"LED Matrix: {preview}")
        if deck.left_hw or deck.right_hw:
            print("Driving both modules.")
        else:
            print("No LED matrices found — simulator only until the modules are plugged in.")

    if daemon or not args.no_web:
        write_runtime(os.getpid(), args.host, args.port, __version__)

    stop = False

    def _handle(_signum, _frame):
        nonlocal stop
        stop = True
        if httpd is not None:
            httpd.shutdown()

    if httpd is not None:
        httpd.on_quit = lambda: _handle(None, None)

    signal.signal(signal.SIGINT, _handle)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle)
    if sys.platform == "win32" and hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, _handle)

    try:
        while not stop:
            time.sleep(0.4)
    except KeyboardInterrupt:
        pass
    finally:
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
        deck.stop()
        if daemon or not args.no_web:
            clear_runtime(os.getpid())
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.list:
        return _list_devices()
    if args.status:
        return _status_cli(args)
    if args.stop:
        return _stop_cli(args)
    if args.gui:
        return _gui_cli(args)
    if args.daemon:
        _redirect_gui_logs()
        return _run_engine(args, daemon=True)
    return _run_engine(args, daemon=False)


def _list_devices() -> int:
    devices = discover_matrices()
    if not devices:
        print("No Framework LED matrices found (VID 32AC PID 0020).")
        print("Plug both modules in beside the keyboard, then run this again.")
        return 1
    left, right = assign_left_right(devices)
    for dev in devices:
        print(f"{dev.path}")
        if dev.product:
            print(f"  product: {dev.product}")
        if dev.serial_number:
            print(f"  serial:  {dev.serial_number}")
        if dev.location:
            print(f"  usb:     {dev.location}")
        if dev is left:
            side = "left"
        elif dev is right:
            side = "right"
        else:
            side = "unused"
        print(f"  assign:  {side} (use --swap if this is backwards)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
