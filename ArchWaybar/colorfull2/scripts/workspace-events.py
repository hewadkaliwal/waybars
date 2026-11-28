#!/usr/bin/env python3
"""Watch the Hyprland event socket and refresh the Waybar workspace modules.

Runs forever (Waybar keeps it alive) and replaces the socat-based watcher.
Signals Waybar with SIGRTMIN+8 on any event that changes workspaces or windows.
"""

import fcntl
import json
import os
import signal
import socket
import subprocess
import sys

EVENTS = (
    "workspace>>",
    "activewindow>>",
    "openwindow>>",
    "closewindow>>",
    "movewindow>>",
    "createworkspace>>",
    "destroyworkspace>>",
    "renameworkspace>>",
)


def instance_signature() -> str:
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE")
    if signature:
        return signature

    try:
        instances = json.loads(
            subprocess.check_output(["hyprctl", "instances", "-j"], text=True)
        )
        if instances:
            return instances[0]["instance"]
    except (subprocess.CalledProcessError, FileNotFoundError, KeyError, IndexError):
        pass

    print("workspace-events: could not find a Hyprland instance", file=sys.stderr)
    sys.exit(0)


def signal_waybar() -> None:
    # Write fresh state first so every module shows the same frame.
    subprocess.run(
        ["python3", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 "workspace-cache.py")],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        ["pkill", "-RTMIN+8", "-x", "waybar"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def main() -> None:
    runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    socket_path = os.path.join(
        runtime_dir, "hypr", instance_signature(), ".socket2.sock"
    )

    if not os.path.exists(socket_path):
        print(f"workspace-events: socket not found: {socket_path}", file=sys.stderr)
        sys.exit(0)

    # Only one watcher at a time, even if Waybar respawns modules.
    lock_path = os.path.join(runtime_dir, "waybar-workspace-events.lock")
    lock_file = open(lock_path, "w")
    try:
        fcntl.flock(lock_file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        sys.exit(0)

    def shutdown(*_args) -> None:
        sys.exit(0)

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    signal_waybar()

    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
        sock.connect(socket_path)
        buffer = b""
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            buffer += chunk
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                if line.startswith(tuple(e.encode() for e in EVENTS)):
                    signal_waybar()


if __name__ == "__main__":
    main()
