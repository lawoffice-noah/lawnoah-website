#!/usr/bin/env python3
from pathlib import Path
import re

path = Path(__file__).with_name('seo_normalize.py')
text = path.read_text(encoding='utf-8')

if '"en/404.html",' not in text:
    text = text.replace(
        '    "404.html",\n',
        '    "404.html",\n    "en/404.html",\n',
        1,
    )

replacement = '''def rewrite_site_hrefs(text: str, page_url: str, html_to_clean: dict[str, str], clean_paths: set[str]) -> str:
    pattern = re.compile(
        r"(?P<prefix><a\\b[^>]*?\\bhref\\s*=\\s*)(?P<quote>[\\\"'])(?P<value>.*?)(?P=quote)",
        re.I | re.S,
    )

    def repl(match: re.Match) -> str:
        raw = match.group("value").strip()
        if not raw or raw.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            return match.group(0)
        absolute = urljoin(page_url, raw)
        parsed = urlparse(absolute)
        if parsed.netloc.lower() not in {"lawnoah.com", "www.lawnoah.com"}:
            return match.group(0)
        path_value = parsed.path or "/"
        target = html_to_clean.get(path_value)
        if target is None and path_value in clean_paths:
            target = path_value
        if target is None and path_value.endswith("/index.html"):
            candidate = path_value[:-10] + "/"
            if candidate in clean_paths:
                target = candidate
        if target is None:
            return match.group(0)
        value = target
        if parsed.query:
            value += "?" + parsed.query
        if parsed.fragment:
            value += "#" + parsed.fragment
        return match.group("prefix") + match.group("quote") + value + match.group("quote")

    return pattern.sub(repl, text)
'''

pattern = re.compile(
    r'def rewrite_site_hrefs\(.*?\n\ndef set_hreflang',
    flags=re.S,
)
text, count = pattern.subn(
    lambda _match: replacement + '\n\ndef set_hreflang',
    text,
    count=1,
)
if count != 1:
    raise SystemExit('rewrite_site_hrefs function not found')

path.write_text(text, encoding='utf-8')
print('ANCHOR_NORMALIZATION_PATCH_PASS')
