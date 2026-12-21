# -*- coding: utf-8 -*-
"""把最新遥测帧用 SSE 广播到局域网浏览器。只用标准库。"""
from __future__ import annotations

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import webui


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):  # 静音
        pass

    def _send(self, code, ctype, body: bytes):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        store = self.server.store
        if path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", webui.INDEX_HTML.encode("utf-8"))
            return
        if path == "/api/state":
            body = json.dumps(store.snapshot(), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self._send(200, "application/json; charset=utf-8", body)
            return
        if path == "/events":
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "keep-alive")
            self.send_header("X-Accel-Buffering", "no")
            self.end_headers()
            version = -1
            try:
                while self.server.running and not self.server.stop_event.is_set():
                    v, snap = store.wait_newer(version, timeout=1.0)
                    if v == version:
                        # 无新帧：心跳
                        self.wfile.write(b": keepalive\n\n")
                        self.wfile.flush()
                        continue
                    version = v
                    payload = json.dumps(snap, ensure_ascii=False, separators=(",", ":"))
                    self.wfile.write(("data: " + payload + "\n\n").encode("utf-8"))
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError, ValueError):
                pass
            return
        self._send(404, "text/plain; charset=utf-8", b"not found")


class _QuietServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        # 浏览器关 SSE 连接时正常会抛 ConnectionAbortedError，不往控制台喷栈
        import sys as _sys
        exc = _sys.exc_info()[1]
        if isinstance(exc, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError, OSError)):
            return
        super().handle_error(request, client_address)


class BroadcastServer:
    def __init__(self, store, port: int = 8765, host: str = "0.0.0.0"):
        self.store = store
        self.port = int(port)
        self.host = host
        self._httpd = None
        self._thread = None

    def start(self):
        if self._httpd is not None:
            return
        httpd = _QuietServer((self.host, self.port), _Handler)
        httpd.daemon_threads = True
        httpd.store = self.store
        httpd.running = True
        httpd.stop_event = threading.Event()
        self._httpd = httpd
        self._thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.2},
                                        name="http-broadcast", daemon=True)
        self._thread.start()

    def stop(self):
        httpd = self._httpd
        if httpd is None:
            return
        httpd.running = False
        httpd.stop_event.set()
        try:
            httpd.shutdown()
        except Exception:
            pass
        try:
            httpd.server_close()
        except Exception:
            pass
        self._httpd = None
        self._thread = None

    @property
    def running(self):
        return self._httpd is not None


def lan_addresses():
    """本机的局域网 IPv4 地址列表，主网卡排前面。"""
    ips = []
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.168.1.1", 9))
            ips.append(s.getsockname()[0])
        finally:
            s.close()
    except Exception:
        pass
    try:
        _, _, more = socket.gethostbyname_ex(socket.gethostname())
        for ip in more:
            if ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    out = []
    for ip in ips:
        if ip.startswith("127.") or ip.startswith("169.254."):
            continue
        out.append(ip)
    out.sort(key=lambda x: (0 if x.startswith("192.168.") else 1, x))
    return out
