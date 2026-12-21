"""Serve the UI preview on loopback, excluding backend code and configuration."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import sys
import webbrowser

ROOT = Path(__file__).resolve().parent
TEST = "--test" in sys.argv
PORT = 8828 if TEST else 8827
ROUTES = {
    "/" + file.relative_to(ROOT).as_posix(): file
    for folder in (ROOT, ROOT / "assets")
    for file in folder.iterdir()
    if file.is_file() and not file.is_symlink()
    and file.suffix in {".js", ".css", ".html", ".csv", ".txt", ".webp", ".png"}
}
ROUTES["/"] = ROOT / ("tests/browser-flow.html" if TEST else "index.html")


class Preview(SimpleHTTPRequestHandler):
    def send_head(self):
        file = ROUTES.get(urlsplit(self.path).path)
        if not file or not file.is_file():
            self.send_error(404)
            return None
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(str(file)))
        self.send_header("Content-Length", str(file.stat().st_size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        return file.open("rb")


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", PORT), Preview) as server:
        url = f"http://127.0.0.1:{PORT}/"
        print(f"Loreact preview at {url}  |  Ctrl+C to stop")
        if "--no-browser" not in sys.argv:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
