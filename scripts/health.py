import os
from http.client import HTTPConnection
from urllib.parse import urlsplit

origin = urlsplit(os.environ["PUBLIC_URL"])
conn = HTTPConnection("127.0.0.1", 8000, timeout=4)
conn.request(
    "GET",
    "/health/",
    headers={"Host": origin.netloc, "X-Forwarded-Proto": origin.scheme},
)
if conn.getresponse().status != 200:
    raise SystemExit(1)
