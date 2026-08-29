#!/usr/bin/env python3
"""Config-driven local portal and reverse proxy for model explorer projects."""

from __future__ import annotations

import argparse
import atexit
import json
import os
import signal
import subprocess
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
CONFIG_PATH = ROOT / "projects.json"
PROCESSES: list[subprocess.Popen] = []


def load_projects() -> list[dict]:
    data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    projects = data.get("projects")
    if not isinstance(projects, list):
        raise ValueError("projects.json must contain a projects array")
    seen: set[str] = set()
    for project in projects:
        project_id = project.get("id", "")
        if not project_id.replace("-", "").isalnum() or project_id in seen:
            raise ValueError(f"invalid or duplicate project id: {project_id!r}")
        seen.add(project_id)
        if not Path(project["path"]).is_dir():
            raise ValueError(f"project directory does not exist: {project['path']}")
    return projects


def stop_projects() -> None:
    for process in PROCESSES:
        if process.poll() is None:
            process.terminate()
    for process in PROCESSES:
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            process.kill()


def start_projects(projects: list[dict]) -> None:
    for project in projects:
        process = subprocess.Popen(
            project["command"], cwd=project["path"],
            stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        PROCESSES.append(process)
    atexit.register(stop_projects)


class PortalHandler(SimpleHTTPRequestHandler):
    server_version = "ModelExplorerPortal/1.0"

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        if self.path == "/api/projects":
            return self.send_projects()
        if self.path.startswith("/projects/"):
            return self.proxy()
        return super().do_GET()

    def do_POST(self):
        if self.path.startswith("/projects/"):
            return self.proxy()
        self.send_error(HTTPStatus.NOT_FOUND)

    def send_projects(self):
        public = []
        for project in self.server.projects:
            item = {key: value for key, value in project.items() if key not in {"command", "upstream"}}
            item["url"] = f"/projects/{project['id']}/"
            public.append(item)
        body = json.dumps({"projects": public}, ensure_ascii=False).encode()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def proxy(self):
        parts = self.path.split("/", 3)
        if len(parts) < 3:
            return self.send_error(HTTPStatus.NOT_FOUND)
        project = next((item for item in self.server.projects if item["id"] == parts[2]), None)
        if not project:
            return self.send_error(HTTPStatus.NOT_FOUND, "Unknown project")
        suffix = "/" + parts[3] if len(parts) == 4 else "/"
        target = project["upstream"].rstrip("/") + suffix
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length) if length else None
        headers = {"Accept": self.headers.get("Accept", "*/*")}
        if self.headers.get("Content-Type"):
            headers["Content-Type"] = self.headers["Content-Type"]
        try:
            response = urlopen(Request(target, data=body, headers=headers, method=self.command), timeout=15)
            status, response_headers, content = response.status, response.headers, response.read()
        except HTTPError as error:
            status, response_headers, content = error.code, error.headers, error.read()
        except URLError:
            return self.send_error(HTTPStatus.BAD_GATEWAY, "Project service is unavailable")

        content_type = response_headers.get("Content-Type", "application/octet-stream")
        if "javascript" in content_type:
            prefix = f"/projects/{project['id']}"
            text = content.decode("utf-8")
            text = text.replace('"/api/', f'"{prefix}/api/').replace("`/api/", f"`{prefix}/api/")
            content = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, fmt, *args):
        print(f"[{self.log_date_time_string()}] {fmt % args}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Model Explorer project portal")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--no-start", action="store_true", help="do not start configured project servers")
    args = parser.parse_args()
    projects = load_projects()
    if not args.no_start:
        start_projects(projects)
        time.sleep(.25)
    server = ThreadingHTTPServer((args.host, args.port), lambda *a, **kw: PortalHandler(*a, directory=str(ROOT), **kw))
    server.projects = projects
    print(f"Model Explorer: http://{args.host}:{args.port}")
    print(f"Loaded {len(projects)} projects. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
