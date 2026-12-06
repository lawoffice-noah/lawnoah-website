#!/usr/bin/env python3
from pathlib import Path
import re

path = Path(__file__).with_name('seo_normalize.py')
text = path.read_text(encoding='utf-8')

replacement = '''def set_hreflang(text: str, pair: tuple[str, str] | None) -> str:
    text = re.sub(
        r"<link\\b(?=[^>]*\\bhreflang\\s*=)[^>]*>\\s*",
        "",
        text,
        flags=re.I,
    )
    if pair is None:
        return text
    ko, en = pair
    block = (
        f'<link rel="alternate" hreflang="ko-KR" href="{ko}"/>\\n'
        f'<link rel="alternate" hreflang="en" href="{en}"/>\\n'
        f'<link rel="alternate" hreflang="x-default" href="{ko}"/>\\n'
    )
    canonical = re.search(
        r"<link\\b(?=[^>]*\\brel\\s*=\\s*[\\\"'][^\\\"']*canonical)[^>]*>",
        text,
        re.I,
    )
    if canonical:
        tail = text[canonical.end():].lstrip(" \\t\\r\\n")
        return text[:canonical.end()] + "\\n" + block + tail
    return text.replace("</head>", block + "</head>", 1)
'''

pattern = re.compile(r'def set_hreflang\(.*?\n\ndef set_rss_discovery', re.S)
text, count = pattern.subn(
    lambda _match: replacement + '\n\ndef set_rss_discovery',
    text,
    count=1,
)
if count != 1:
    raise SystemExit('set_hreflang function not found')

path.write_text(text, encoding='utf-8')
print('HREFLANG_IDEMPOTENCE_PATCH_PASS')
