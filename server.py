#!/usr/bin/env python3
import http.client
import json
import mimetypes
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit


APP_DIR = Path(__file__).resolve().parent
DOCKER_SOCKET = os.environ.get("DOCKER_SOCKET", "/var/run/docker.sock")
PORT = int(os.environ.get("PORT", "8080"))
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
}


class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, socket_path, timeout=5):
        super().__init__("localhost", timeout=timeout)
        self.socket_path = socket_path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.socket_path)


def docker_containers():
    connection = UnixHTTPConnection(DOCKER_SOCKET)
    try:
        connection.request(
            "GET",
            "/containers/json?all=1",
            headers={"Accept": "application/json"},
        )
        response = connection.getresponse()
        body = response.read()
        if response.status != 200:
            detail = body.decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"Docker API returned HTTP {response.status}: {detail}")
        payload = json.loads(body)
    finally:
        connection.close()

    if not isinstance(payload, list):
        raise RuntimeError("Docker API returned an unexpected response")

    containers = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        names = item.get("Names") or []
        name = names[0].lstrip("/") if names else item.get("Id", "unknown")[:12]
        containers.append(
            {
                "id": str(item.get("Id", ""))[:12],
                "name": name,
                "image": item.get("Image", ""),
                "state": item.get("State", "unknown"),
                "status": item.get("Status", ""),
                "created": item.get("Created"),
                "ports": item.get("Ports") or [],
            }
        )
    containers.sort(key=lambda container: container["name"].casefold())
    return containers


class Handler(BaseHTTPRequestHandler):
    server_version = "TrueNASDockerMonitor/1.0"

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_security_headers()
            self.end_headers()
            self.wfile.write(b"ok")
            return
        if path == "/api/containers":
            self.send_containers()
            return
        if path in STATIC_FILES:
            self.send_static(path)
            return
        self.send_error(404)

    def do_POST(self):
        self.send_error(405)

    def send_containers(self):
        try:
            payload = {"containers": docker_containers()}
        except (OSError, http.client.HTTPException, json.JSONDecodeError, RuntimeError) as error:
            payload = {"error": str(error)}
            status = 503
        else:
            status = 200
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_security_headers()
        self.end_headers()
        self.wfile.write(body)

    def send_static(self, path):
        filename, content_type = STATIC_FILES[path]
        try:
            body = (APP_DIR / filename).read_bytes()
        except OSError:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type or mimetypes.guess_type(filename)[0])
        self.send_header("Content-Length", str(len(body)))
        self.send_security_headers()
        self.end_headers()
        self.wfile.write(body)

    def send_security_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; connect-src 'self'; style-src 'self'; "
            "script-src 'self'; base-uri 'none'; frame-ancestors 'none'",
        )

    def log_message(self, format_string, *args):
        super().log_message(format_string, *args)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    server.serve_forever()
