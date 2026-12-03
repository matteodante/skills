#!/usr/bin/env python3
"""TCP relay + inactivity watchdog that stops a Colab session after N idle seconds."""

from __future__ import annotations

import argparse
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

DEFAULT_IDLE_SECONDS = 7200  # 2 hours


class ActivityTracker:
    """Thread-safe tracker for active connections and last traffic timestamp."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.last_activity = time.monotonic()
        self.active_connections = 0

    def touch(self) -> None:
        with self._lock:
            self.last_activity = time.monotonic()

    def open_conn(self) -> None:
        with self._lock:
            self.active_connections += 1
            self.last_activity = time.monotonic()

    def close_conn(self) -> None:
        with self._lock:
            self.active_connections = max(0, self.active_connections - 1)
            self.last_activity = time.monotonic()

    def idle_seconds(self) -> float:
        with self._lock:
            if self.active_connections > 0:
                return 0.0
            return time.monotonic() - self.last_activity


def resolve_colab_bin() -> str:
    env_bin = os.environ.get("COLAB_BIN")
    if env_bin:
        return env_bin
    found = shutil.which("colab")
    if found:
        return found
    candidate = Path.home() / ".local" / "bin" / ("colab.exe" if os.name == "nt" else "colab")
    return str(candidate)


def stop_colab_session(session: str, target_port: int, stop_script: str | None) -> int:
    if stop_script and Path(stop_script).is_file():
        bash_bin = r"C:\Program Files\Git\bin\bash.exe" if os.name == "nt" else "bash"
        env = os.environ.copy()
        env.setdefault("COLAB_BIN", resolve_colab_bin())
        cmd = [bash_bin, stop_script, "--session", session, "--port", str(target_port)]
        print(f"[autostop] Running {bash_bin} {stop_script} ...", flush=True)
        return subprocess.call(cmd, env=env)

    colab_bin = resolve_colab_bin()
    print(f"[autostop] Running {colab_bin} stop -s {session} ...", flush=True)
    return subprocess.call([colab_bin, "stop", "-s", session])


def pipe_sockets(src: socket.socket, dst: socket.socket, tracker: ActivityTracker) -> None:
    try:
        while True:
            chunk = src.recv(65536)
            if not chunk:
                break
            tracker.touch()
            dst.sendall(chunk)
    except OSError:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def handle_client(
    client_sock: socket.socket,
    target_host: str,
    target_port: int,
    tracker: ActivityTracker,
) -> None:
    tracker.open_conn()
    upstream: socket.socket | None = None
    try:
        upstream = socket.create_connection((target_host, target_port), timeout=10.0)
        upstream.settimeout(None)
        client_sock.settimeout(None)
        t_up = threading.Thread(target=pipe_sockets, args=(client_sock, upstream, tracker), daemon=True)
        t_dn = threading.Thread(target=pipe_sockets, args=(upstream, client_sock, tracker), daemon=True)
        t_up.start()
        t_dn.start()
        t_up.join()
        t_dn.join()
    except OSError as exc:
        print(f"[autostop] Upstream {target_host}:{target_port} error: {exc}", file=sys.stderr, flush=True)
    finally:
        for sock in (client_sock, upstream):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
        tracker.close_conn()


def default_stop_script() -> str | None:
    # Check standard repo layout relative to skills/colab-uncensored/scripts/
    repo_root = Path(__file__).resolve().parents[3]
    candidate = repo_root / "vendor" / "alesha-tools" / "colab-g4-glm53" / "stop.sh"
    return str(candidate) if candidate.is_file() else None


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Inactivity-triggered autostop proxy for tunneled Colab LLM endpoints."
    )
    parser.add_argument("--listen-port", type=int, default=18100, help="Local port for clients (default: 18100).")
    parser.add_argument("--target-port", type=int, default=18101, help="SSH tunnel port (default: 18101).")
    parser.add_argument("--target-host", default="127.0.0.1", help="Tunnel host (default: 127.0.0.1).")
    parser.add_argument("--session", default="glm53", help="Colab session name (default: glm53).")
    parser.add_argument(
        "--idle-seconds",
        type=int,
        default=DEFAULT_IDLE_SECONDS,
        help=f"Idle timeout in seconds before stopping Colab (default: {DEFAULT_IDLE_SECONDS} = 2h).",
    )
    parser.add_argument(
        "--check-interval",
        type=float,
        default=30.0,
        help="Seconds between inactivity checks (default: 30).",
    )
    parser.add_argument(
        "--stop-script",
        default=default_stop_script(),
        help="Optional stop.sh path (defaults to vendor/alesha-tools/colab-g4-glm53/stop.sh if present).",
    )
    args = parser.parse_args()

    tracker = ActivityTracker()
    stop_event = threading.Event()

    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", args.listen_port))
    server.listen(64)
    server.settimeout(1.0)

    print(
        f"[autostop] Listening on 127.0.0.1:{args.listen_port} -> {args.target_host}:{args.target_port} "
        f"(session={args.session}, idle_timeout={args.idle_seconds}s)",
        flush=True,
    )

    def monitor_idle() -> None:
        while not stop_event.wait(timeout=args.check_interval):
            idle = tracker.idle_seconds()
            if idle >= args.idle_seconds:
                print(
                    f"[autostop] No traffic for {int(idle)}s (limit {args.idle_seconds}s). Stopping session...",
                    flush=True,
                )
                stop_event.set()
                try:
                    server.close()
                except OSError:
                    pass
                rc = stop_colab_session(args.session, args.target_port, args.stop_script)
                print(f"[autostop] Stop command exited with code {rc}.", flush=True)
                return

    monitor_thread = threading.Thread(target=monitor_idle, daemon=True)
    monitor_thread.start()

    try:
        while not stop_event.is_set():
            try:
                client_sock, _ = server.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(
                target=handle_client,
                args=(client_sock, args.target_host, args.target_port, tracker),
                daemon=True,
            ).start()
    except KeyboardInterrupt:
        print("\n[autostop] Interrupted; exiting without stopping Colab.", flush=True)
        stop_event.set()
    finally:
        try:
            server.close()
        except OSError:
            pass

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
