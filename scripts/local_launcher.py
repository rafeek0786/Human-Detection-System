"""Foreground loopback launcher with verified readiness and an external browser handoff."""
from pathlib import Path
import argparse
import errno
import importlib.util
import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

WINDOWS = os.name == "nt"


def reserve_listener(port):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if WINDOWS and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        elif not WINDOWS:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", port))
        listener.listen(128)
        listener.setblocking(False)
        return listener
    except BaseException:
        listener.close()
        raise


def healthy(url):
    # Local readiness must not be sent through an environment-configured proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(url + "/api/health", timeout=1) as response:
            data = response.read(65537)
            return (response.status == 200 and len(data) <= 65536
                    and json.loads(data).get("status") == "ready")
    except (OSError, ValueError, AttributeError, urllib.error.URLError):
        return False


def open_external_browser(url):
    if WINDOWS:
        # Windows ShellExecute/default URL association; ignores VS Code/BROWSER overrides.
        os.startfile(url)
    elif not webbrowser.open(url, new=2):
        raise OSError("The default browser did not accept the URL.")


def monitor_ready(server, url, timeout, stop, ready, failed, launch_browser):
    deadline = time.monotonic() + timeout
    while not stop.is_set():
        if getattr(server, "should_exit", False):
            return
        if time.monotonic() >= deadline:
            if not stop.is_set():
                print("Error: Application startup timed out waiting for a healthy server. "
                      "The new server is stopping; inspect the error above and retry.",
                      file=sys.stderr, flush=True)
                failed.set()
                server.should_exit = True
            return
        if server.started and healthy(url):
            if stop.is_set() or getattr(server, "should_exit", False):
                return
            ready.set()
            print("Application running successfully: " + url, flush=True)
            print("Press Ctrl+C in this terminal to stop the application.", flush=True)
            if launch_browser:
                try:
                    print("Opening your default external browser...", flush=True)
                    open_external_browser(url)
                except Exception as error:
                    reason = type(error).__name__
                    if getattr(error, "winerror", None) is not None:
                        reason += "; Windows error " + str(error.winerror)
                    print("Could not open the default external browser (" + reason + "). Open " + url
                          + " manually; the application is still running.",
                          file=sys.stderr, flush=True)
            return
        stop.wait(min(0.15, max(0, deadline - time.monotonic())))


def main(root, app, default_port, argv=None):
    parser = argparse.ArgumentParser(description="Start the local application and open your default browser.")
    parser.add_argument("--port", type=int, default=default_port)
    parser.add_argument("--no-browser", action="store_true", help="Do not open a browser (for automated checks).")
    parser.add_argument("--startup-timeout", type=float, default=90,
                        help="Health-check deadline in seconds (2–300; default 90).")
    args = parser.parse_args(argv)
    print("Starting application...", flush=True)
    if not 1024 <= args.port <= 65535:
        print("Error: Choose a local port from 1024 to 65535.", file=sys.stderr, flush=True)
        return 1
    if not 2 <= args.startup_timeout <= 300:
        print("Error: Startup timeout must be between 2 and 300 seconds.", file=sys.stderr, flush=True)
        return 1
    root = Path(root)
    if not (root / "frontend/dist/index.html").is_file():
        print("Error: The existing frontend build is missing. Follow this project's installation "
              "instructions before starting it.", file=sys.stderr, flush=True)
        return 1
    if any(importlib.util.find_spec(name) is None for name in ("fastapi", "uvicorn")):
        print("Error: API dependencies are missing from this Python environment. Use the existing "
              "private environment and this project's installation instructions.", file=sys.stderr, flush=True)
        return 1
    url = "http://127.0.0.1:" + str(args.port)
    try:
        listener = reserve_listener(args.port)
    except OSError as error:
        if error.errno == errno.EADDRINUSE or getattr(error, "winerror", None) == 10048:
            print("Error: " + url + " is already in use. No duplicate server was started. "
                  "Use the existing application or stop it with Ctrl+C first.", file=sys.stderr, flush=True)
        else:
            print("Error: Cannot reserve the local application port. Check Windows permissions "
                  "and whether another service uses " + url + ".", file=sys.stderr, flush=True)
        return 1
    stop, ready, failed = threading.Event(), threading.Event(), threading.Event()
    monitor = None
    try:
        import uvicorn
        config = uvicorn.Config(app, host="127.0.0.1", port=args.port, proxy_headers=False,
                                log_level="warning", access_log=False)
        server = uvicorn.Server(config)
        monitor = threading.Thread(target=monitor_ready,
                                   args=(server, url, args.startup_timeout, stop, ready, failed, not args.no_browser),
                                   name="application-readiness", daemon=True)
        monitor.start()
        # Keep Uvicorn in the main thread so its native Ctrl+C/graceful lifespan handling remains intact.
        server.run(sockets=[listener])
        if failed.is_set():
            return 1
        if not ready.is_set():
            print("Application stopped before startup completed. Check any server errors above.",
                  file=sys.stderr, flush=True)
            return 1
        print("Application stopped.", flush=True)
        return 0
    except KeyboardInterrupt:
        print("Application stopped.", flush=True)
        return 0
    except (Exception, SystemExit) as error:
        print("Error: Application failed to start (" + type(error).__name__
              + "). Check the server error above.", file=sys.stderr, flush=True)
        return 1
    finally:
        stop.set()
        if monitor is not None:
            monitor.join(timeout=2)
        listener.close()
