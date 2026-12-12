"""Serve only the public site and admin interface on localhost."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit
from pathlib import Path
import os


class PublicFilesHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if path == "/admin.html":
            self.send_response(302)
            self.send_header("Location", "/Fontend/admin/")
            self.end_headers()
            return
        parts = path.split("/")
        if any(part.startswith(".") for part in parts if part) or not (
            path == "/"
            or path.startswith(("/Fontend/", "/maps-location/"))
        ):
            self.send_error(404)
            return
        if path == "/":
            self.path = "/Fontend/index.html"
        if self.command == "HEAD":
            super().do_HEAD()
        else:
            super().do_GET()

    do_HEAD = do_GET


if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent.parent)
    ThreadingHTTPServer(("127.0.0.1", 8765), PublicFilesHandler).serve_forever()
