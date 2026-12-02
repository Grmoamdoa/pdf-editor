from __future__ import annotations

import socket
import sys
import threading
import time
from urllib.error import URLError
from urllib.request import urlopen

import uvicorn
import webview

from app.main import APP_DISPLAY_NAME, app


def _pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        sock.listen(1)
        return int(sock.getsockname()[1])


def _wait_for_server(base_url: str, timeout_seconds: float = 20.0) -> None:
    deadline = time.monotonic() + timeout_seconds
    health_url = f"{base_url}/api/health"
    while time.monotonic() < deadline:
        try:
            with urlopen(health_url, timeout=1.5) as response:
                if response.status == 200:
                    return
        except URLError:
            time.sleep(0.2)
    raise RuntimeError(f"Timed out waiting for local server at {health_url}.")


def _run_server(port: int) -> tuple[uvicorn.Server, threading.Thread, str]:
    base_url = f"http://127.0.0.1:{port}"
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False,
        reload=False,
    )
    server = uvicorn.Server(config)
    server.install_signal_handlers = lambda: None
    thread = threading.Thread(target=server.run, name="pdf-editor-server", daemon=True)
    thread.start()
    _wait_for_server(base_url)
    return server, thread, base_url


def main() -> None:
    port = _pick_free_port()
    server, thread, base_url = _run_server(port)

    window = webview.create_window(
        APP_DISPLAY_NAME,
        base_url,
        width=1320,
        height=920,
        min_size=(980, 720),
    )

    def _shutdown() -> None:
        server.should_exit = True
        thread.join(timeout=10)

    window.events.closed += _shutdown
    gui = "cocoa" if sys.platform == "darwin" else None
    webview.start(gui=gui, debug=False)


if __name__ == "__main__":
    main()
