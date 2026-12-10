"""Public demo gateway. Only fixed repository-owned examples can run."""
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NATIVE = os.environ.get("ARANDU_NATIVE", "/usr/local/bin/arandu-native")
DEMOS = {
    "/api/hello": ("run", "examples/hello.aru"),
    "/api/matrix": ("ai", "examples/math.json"),
    "/api/regression": ("ai", "examples/regression.json"),
    "/api/package": ("package", "packages/arandu-math.json"),
}
PAGE = (ROOT / "web" / "index.html").read_bytes()


def application(environ, start_response):
    path = environ.get("PATH_INFO", "")
    method = environ.get("REQUEST_METHOD", "")
    status, kind = "200 OK", "application/json; charset=utf-8"
    def encode(value):
        return json.dumps(value, ensure_ascii=False).encode("utf-8")
    if method not in ("GET", "HEAD"):
        status, body = "405 Method Not Allowed", encode({"error": "Método não permitido"})
    elif path == "/":
        kind, body = "text/html; charset=utf-8", PAGE
    elif path == "/health":
        body = encode({"status": "ok", "runtime": "Arandu Native", "version": "0.9.0-dev"})
    elif path in DEMOS:
        command, relative = DEMOS[path]
        try:
            result = subprocess.run([NATIVE, command, str(ROOT / relative)],
                                    capture_output=True, text=True, timeout=5, check=True)
            value = result.stdout.strip() if command == "run" else json.loads(result.stdout)
            body = encode({"ok": True, "output": value, "runtime": "C++17"})
        except (OSError, subprocess.SubprocessError, ValueError):
            status, body = "503 Service Unavailable", encode({"error": "Demonstração indisponível"})
    else:
        status, body = "404 Not Found", encode({"error": "Rota inexistente"})
    start_response(status, [
        ("Content-Type", kind), ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
        ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'"),
        ("Referrer-Policy", "no-referrer"), ("X-Frame-Options", "DENY"),
    ])
    return [b"" if method == "HEAD" else body]
