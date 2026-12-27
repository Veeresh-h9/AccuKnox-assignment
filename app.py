"""Container-ready Wisecow: fortune + cowsay over HTTP or TLS."""
import html
import os
import ssl
import subprocess
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", "4499"))


def wisdom():
    fortune = subprocess.run(["fortune", "-s"], capture_output=True, text=True,
                             timeout=5, check=True).stdout
    cow = subprocess.run(["cowsay"], input=fortune, capture_output=True, text=True,
                         timeout=5, check=True).stdout
    return ("<!doctype html><html lang='en'><meta charset='utf-8'>"
            "<title>Wisecow</title><body><h1>Wisecow</h1><pre>"
            + html.escape(cow) + "</pre></body></html>").encode()


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, body, content_type="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/healthz":
            self.respond(200, b"ok\n")
        elif path == "/":
            try:
                self.respond(200, wisdom(), "text/html; charset=utf-8")
            except (OSError, subprocess.SubprocessError):
                self.respond(503, b"Wisdom temporarily unavailable\n")
        else:
            self.respond(404, b"Not found\n")

    do_HEAD = do_GET


def server(port=PORT, cert=None, key=None):
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    if bool(cert) != bool(key):
        srv.server_close()
        raise ValueError("TLS_CERT and TLS_KEY must both be specified")
    if cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(cert, key)
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    return srv


if __name__ == "__main__":
    with server(cert=os.getenv("TLS_CERT"), key=os.getenv("TLS_KEY")) as httpd:
        httpd.serve_forever()
