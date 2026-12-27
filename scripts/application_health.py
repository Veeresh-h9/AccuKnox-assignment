#!/usr/bin/env python3
"""Check HTTP(S) availability, including status, latency and optional retries."""
import argparse
import json
import ssl
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen


def check(url, timeout=5, cafile=None):
    start = time.monotonic()
    status = None
    error = None
    try:
        context = ssl.create_default_context(cafile=cafile)
        req = Request(url, headers={"User-Agent": "wisecow-health/1.0"})
        with urlopen(req, timeout=timeout, context=context) as response:
            status = response.status
    except HTTPError as exc:
        status, error = exc.code, str(exc)
    except (URLError, TimeoutError, OSError, ValueError) as exc:
        error = str(exc)
    return {"url": url, "state": "up" if status and 200 <= status < 300 else "down",
            "status": status, "latency_ms": round((time.monotonic() - start) * 1000, 1),
            "error": error}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("url")
    p.add_argument("--timeout", type=float, default=5)
    p.add_argument("--attempts", type=int, default=1)
    p.add_argument("--interval", type=float, default=2)
    p.add_argument("--ca-file")
    args = p.parse_args()
    u = urlparse(args.url)
    if u.scheme not in ("http", "https") or not u.hostname:
        p.error("a valid HTTP(S) URL is required")
    if args.attempts < 1 or args.timeout <= 0 or args.interval < 0:
        p.error("attempts/timeout must be positive and interval nonnegative")
    for attempt in range(args.attempts):
        result = check(args.url, args.timeout, args.ca_file)
        print(json.dumps(result), flush=True)
        if result["state"] == "up":
            return 0
        if attempt + 1 < args.attempts:
            time.sleep(args.interval)
    return 1


if __name__ == "__main__":
    sys.exit(main())
