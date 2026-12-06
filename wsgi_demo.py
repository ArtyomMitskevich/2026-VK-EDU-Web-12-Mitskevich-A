import json
from pathlib import Path
from time import time_ns
from urllib.parse import parse_qsl
from wsgiref.util import FileWrapper


SAMPLE_FILE = Path(__file__).resolve().parent / "questions" / "static" / "sample.html"
SAMPLE_HTML = SAMPLE_FILE.read_bytes()
HTML_TYPE = "text/html; charset=utf-8"


def respond(start_response, status, content_type, body):
    start_response(status, [("Content-Type", content_type), ("Content-Length", str(len(body)))])
    return [body]


def application(environ, start_response):
    path = environ["PATH_INFO"]
    if path == "/sample.html":
        start_response("200 OK", [("Content-Type", HTML_TYPE), ("Content-Length", str(len(SAMPLE_HTML)))])
        return environ.get("wsgi.file_wrapper", FileWrapper)(SAMPLE_FILE.open("rb"))
    if path == "/benchmark/":
        timestamp = f"{time_ns():020d}".encode("ascii")
        body = SAMPLE_HTML.replace(b"00000000000000000000", timestamp)
        return respond(start_response, "200 OK", HTML_TYPE, body)
    if path != "/":
        return respond(start_response, "404 Not Found", "text/plain; charset=utf-8", b"Not found")

    get_params = parse_qsl(environ.get("QUERY_STRING", ""), keep_blank_values=True)
    post_params = []
    if environ["REQUEST_METHOD"] == "POST":
        media_type = environ.get("CONTENT_TYPE", "").split(";", 1)[0]
        if media_type and media_type != "application/x-www-form-urlencoded":
            return respond(start_response, "415 Unsupported Media Type", "text/plain; charset=utf-8",
                           b"Use application/x-www-form-urlencoded")
        length = int(environ.get("CONTENT_LENGTH") or 0)
        data = environ["wsgi.input"].read(length).decode("utf-8", errors="replace")
        post_params = parse_qsl(data, keep_blank_values=True)
    body = json.dumps({"GET": get_params, "POST": post_params}, ensure_ascii=False).encode("utf-8")
    return respond(start_response, "200 OK", "application/json; charset=utf-8", body)
