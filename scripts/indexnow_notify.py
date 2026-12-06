#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

BASE = "https://lawnoah.com"
DEFAULT_ENDPOINT = "https://searchadvisor.naver.com/indexnow"
EXCLUDED_HTML = {
    "404.html",
    "en/404.html",
    "google7d598adf83393e38.html",
    "naver1e5d8d3348763c6758fed7d9841740bc.html",
}

@dataclass(frozen=True)
class ChangedUrl:
    url: str
    status: str

def canonical_url_for_path(path: str) -> str | None:
    rel = path.replace("\\", "/").lstrip("./")
    if rel in EXCLUDED_HTML or not rel.endswith(".html"):
        return None
    if rel == "index.html":
        return BASE + "/"
    if rel == "en/index.html":
        return BASE + "/en/"
    return BASE + "/" + rel[:-5]

def git_changed_paths(before: str, after: str) -> list[tuple[str, str]]:
    zero_before = not before or set(before) == {"0"}
    command = (
        ["git", "diff-tree", "--root", "--no-commit-id", "--name-status", "-r", after]
        if zero_before
        else ["git", "diff", "--name-status", f"{before}..{after}", "--"]
    )
    output = subprocess.check_output(command, text=True, encoding="utf-8")
    changed: list[tuple[str, str]] = []
    for raw in output.splitlines():
        parts = raw.split("\t")
        if len(parts) < 2:
            continue
        status = parts[0]
        if status.startswith("R") and len(parts) >= 3:
            changed.append((parts[1], "D"))
            changed.append((parts[2], "A"))
        else:
            changed.append((parts[-1], status[:1]))
    return changed

def changed_urls(before: str, after: str) -> list[ChangedUrl]:
    seen: dict[str, str] = {}
    for path, status in git_changed_paths(before, after):
        url = canonical_url_for_path(path)
        if url:
            seen[url] = status
    return [ChangedUrl(url, seen[url]) for url in sorted(seen)]

def fetch(url: str, timeout: int = 20) -> tuple[int, str, bytes]:
    request = Request(
        url,
        headers={
            "User-Agent": "LAW-NOAH-IndexNow/1.0",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Cache-Control": "no-cache",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        return response.status, response.geturl(), response.read()

def wait_until_live(urls: list[ChangedUrl], attempts: int, delay: int) -> None:
    pending = [entry for entry in urls if entry.status != "D"]
    last_errors: dict[str, str] = {}
    for attempt in range(1, attempts + 1):
        remaining: list[ChangedUrl] = []
        for entry in pending:
            try:
                status, final_url, body = fetch(entry.url)
                expected = urlparse(entry.url)
                actual = urlparse(final_url)
                if status != 200:
                    raise RuntimeError(f"HTTP {status}")
                if (actual.scheme, actual.netloc, actual.path) != (expected.scheme, expected.netloc, expected.path):
                    raise RuntimeError(f"unexpected final URL {final_url}")
                if b"<html" not in body[:4096].lower() and b"<!doctype html" not in body[:4096].lower():
                    raise RuntimeError("response is not HTML")
                last_errors.pop(entry.url, None)
            except Exception as exc:
                last_errors[entry.url] = str(exc)
                remaining.append(entry)
        if not remaining:
            return
        pending = remaining
        if attempt < attempts:
            time.sleep(delay)
    raise SystemExit("IndexNow live readiness failed: " + json.dumps(last_errors, ensure_ascii=False))

def submit(endpoint: str, host: str, key: str, key_location: str, urls: list[str]) -> dict:
    payload = {"host": host, "key": key, "keyLocation": key_location, "urlList": urls}
    request = Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": "LAW-NOAH-IndexNow/1.0"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            status = response.status
            body = response.read().decode("utf-8", "replace")
    except HTTPError as exc:
        status = exc.code
        body = exc.read().decode("utf-8", "replace")
    except URLError as exc:
        raise SystemExit(f"IndexNow network error: {exc}") from exc
    if status not in {200, 202}:
        raise SystemExit(f"IndexNow rejected request: HTTP {status} {body[:500]}")
    return {"status": status, "response": body[:500], "submitted": len(urls)}

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", required=True)
    parser.add_argument("--after", required=True)
    parser.add_argument("--key", required=True)
    parser.add_argument("--key-location", required=True)
    parser.add_argument("--endpoint", default=DEFAULT_ENDPOINT)
    parser.add_argument("--attempts", type=int, default=20)
    parser.add_argument("--delay", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Fa-f0-9-]{8,128}", args.key):
        raise SystemExit("Invalid IndexNow key format")
    entries = changed_urls(args.before, args.after)
    urls = [entry.url for entry in entries]
    if not urls:
        print(json.dumps({"indexnow": "SKIP", "reason": "no changed indexable HTML"}, ensure_ascii=False))
        return
    result = {"indexnow": "DRY_RUN" if args.dry_run else "READY", "urls": urls, "statuses": {entry.url: entry.status for entry in entries}}
    if args.dry_run:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    wait_until_live(entries, args.attempts, args.delay)
    result.update(submit(args.endpoint, urlparse(BASE).netloc, args.key, args.key_location, urls))
    result["indexnow"] = "ACCEPTED"
    print(json.dumps(result, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
