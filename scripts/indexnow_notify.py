#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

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


class NoRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class CanonicalLinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() != "link":
            return
        values = {
            name.lower(): value
            for name, value in attrs
            if name and value is not None
        }
        rel_tokens = set((values.get("rel") or "").lower().split())
        href = (values.get("href") or "").strip()
        if "canonical" in rel_tokens and href:
            self.hrefs.append(href)


NO_REDIRECT_OPENER = build_opener(NoRedirectHandler())


def canonical_url_for_path(path: str) -> str | None:
    rel = path.replace("\\", "/").lstrip("/")
    while rel.startswith("./"):
        rel = rel[2:]
    # Match the public HTML inventory, excluding internal review artifacts.
    if any(part.startswith(".") or part == "seo-audit" for part in rel.split("/")):
        return None
    if rel in EXCLUDED_HTML or not rel.endswith(".html"):
        return None
    if rel == "index.html":
        return BASE + "/"
    if rel in {"en/index.html", "ja/index.html", "de/index.html", "zh-cn/index.html"}:
        return BASE + "/" + rel.split("/")[0] + "/"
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


def url_identity(url: str) -> tuple[str, str, str, str, str]:
    parsed = urlparse(url)
    return (
        parsed.scheme.lower(),
        parsed.netloc.lower(),
        parsed.path or "/",
        parsed.params,
        parsed.query,
    )


def canonical_url_from_html(body: bytes, base_url: str) -> str:
    parser = CanonicalLinkParser()
    parser.feed(body.decode("utf-8", "replace"))
    unique = list(dict.fromkeys(parser.hrefs))
    if len(unique) != 1:
        raise RuntimeError(f"expected exactly one canonical link, found {len(unique)}")
    return urljoin(base_url, unique[0])


def fetch(url: str, timeout: int = 20) -> tuple[int, str, object, bytes]:
    request = Request(
        url,
        headers={
            "User-Agent": "LAW-NOAH-IndexNow/1.0",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Cache-Control": "no-cache",
        },
    )
    try:
        with NO_REDIRECT_OPENER.open(request, timeout=timeout) as response:
            return response.status, response.geturl(), response.headers, response.read()
    except HTTPError as exc:
        return exc.code, exc.geturl(), exc.headers, exc.read()


def validate_active_page(entry: ChangedUrl) -> int:
    status, response_url, _, body = fetch(entry.url)
    if status != 200:
        raise RuntimeError(f"HTTP {status}")
    if url_identity(response_url) != url_identity(entry.url):
        raise RuntimeError(f"unexpected response URL {response_url}")
    prefix = body[:4096].lower()
    if b"<html" not in prefix and b"<!doctype html" not in prefix:
        raise RuntimeError("response is not HTML")
    canonical = canonical_url_from_html(body, entry.url)
    if url_identity(canonical) != url_identity(entry.url):
        raise RuntimeError(f"canonical mismatch {canonical}")
    return status


def validate_removed_page(entry: ChangedUrl) -> int:
    status, _, headers, _ = fetch(entry.url)
    if status in {404, 410}:
        return status
    if status not in {301, 302}:
        raise RuntimeError(f"HTTP {status}; expected 404, 410, 301 or 302")
    location = (headers.get("Location") or "").strip()
    if not location:
        raise RuntimeError(f"HTTP {status} without Location")
    target = urljoin(entry.url, location)
    source_identity = url_identity(entry.url)
    target_identity = url_identity(target)
    if target_identity[:2] != source_identity[:2]:
        raise RuntimeError(f"redirect target leaves origin: {target}")
    if target_identity == source_identity:
        raise RuntimeError(f"redirect loop {target}")
    validate_active_page(ChangedUrl(target, "A"))
    return status


def validate_live_entry(entry: ChangedUrl) -> int:
    if entry.status == "D":
        return validate_removed_page(entry)
    return validate_active_page(entry)


def wait_until_live(
    urls: list[ChangedUrl],
    attempts: int,
    delay: int,
) -> dict[str, int]:
    pending = list(urls)
    verified: dict[str, int] = {}
    last_errors: dict[str, str] = {}
    for attempt in range(1, attempts + 1):
        remaining: list[ChangedUrl] = []
        for entry in pending:
            try:
                verified[entry.url] = validate_live_entry(entry)
                last_errors.pop(entry.url, None)
            except Exception as exc:
                last_errors[entry.url] = str(exc)
                remaining.append(entry)
        if not remaining:
            return verified
        pending = remaining
        if attempt < attempts:
            time.sleep(delay)
    raise SystemExit(
        "IndexNow live readiness failed: "
        + json.dumps(last_errors, ensure_ascii=False)
    )


def submit(
    endpoint: str,
    host: str,
    key: str,
    key_location: str,
    urls: list[str],
) -> dict:
    payload = {
        "host": host,
        "key": key,
        "keyLocation": key_location,
        "urlList": urls,
    }
    request = Request(
        endpoint,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "LAW-NOAH-IndexNow/1.0",
        },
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
        raise SystemExit(
            f"IndexNow rejected request: HTTP {status} {body[:500]}"
        )
    return {
        "status": status,
        "response": body[:500],
        "submitted": len(urls),
    }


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
        print(
            json.dumps(
                {
                    "indexnow": "SKIP",
                    "reason": "no changed indexable HTML",
                },
                ensure_ascii=False,
            )
        )
        return
    result = {
        "indexnow": "DRY_RUN" if args.dry_run else "READY",
        "urls": urls,
        "statuses": {entry.url: entry.status for entry in entries},
    }
    if args.dry_run:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    result["verified_http"] = wait_until_live(
        entries,
        args.attempts,
        args.delay,
    )
    result.update(
        submit(
            args.endpoint,
            urlparse(BASE).netloc,
            args.key,
            args.key_location,
            urls,
        )
    )
    result["indexnow"] = "ACCEPTED"
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
