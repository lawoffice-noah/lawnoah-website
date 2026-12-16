from __future__ import annotations

import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUG = "2026-supreme-court-attachment-mutual-rescission"
KO_HREF = f"/insights/{SLUG}"
EN_HREF = f"/en/insights/{SLUG}"
PAGE_SIZE = 4

KO_CARD = f'''<a class="ni-card" href="{KO_HREF}"><div class="ni-card-meta"><span>기업·거래</span><span>2026-12-16</span></div><h3>대법원 전원합의체 판례 변경 — 채권 가압류 후 합의해제·합의해지의 대항력</h3><p>압류·가압류 후 합의해제로 채권 소멸을 주장할 수 없다는 판례 변경과 세 가지 예외, 제3채무자의 대응을 정리합니다.</p><div class="ni-card-footer"><span>리포트 읽기 →</span><span class="ni-card-number">01</span></div></a>'''
EN_CARD = f'''<a class="ni-card" href="{EN_HREF}"><div class="ni-card-meta"><span>Corporate &amp; Transactions</span><span>2026-12-16</span></div><h3>Korean Supreme Court En Banc Change — Mutual Rescission or Termination After Attachment</h3><p>The Court reversed the rule on post-attachment mutual rescission and identified three exceptions and practical responses for third-party debtors.</p><div class="ni-card-footer"><span>Read report →</span><span class="ni-card-number">01</span></div></a>'''
KO_HOME = f'''<a class="home-insight-item" href="{KO_HREF}"><div class="home-insight-meta"><span>기업·거래</span><span>2026.12.16</span></div><div><h3>대법원 전원합의체 — 가압류 후 합의해제 판례 변경</h3><p>사후 합의의 대항력, 세 가지 예외와 제3채무자의 대응을 정리합니다.</p></div><span class="arrow">→</span></a>'''
EN_HOME = f'''<a class="home-insight-item" href="{EN_HREF}"><div class="home-insight-meta"><span>Corporate &amp; Transactions</span><span>2026.12.16</span></div><div><h3>Supreme Court En Banc — Mutual Rescission After Attachment</h3><p>The new opposability rule, three exceptions and third-party debtor responses.</p></div><span class="arrow">→</span></a>'''

CARD_RE = re.compile(r'<a class="ni-card" href="[^"]+">.*?</a>', re.S)
HOME_RE = re.compile(r'<a class="home-insight-item" href="[^"]+">.*?</a>', re.S)
NUMBER_RE = re.compile(r'<span class="ni-card-number">\d+</span>')
HREF_RE = re.compile(r'<a class="ni-card" href="([^"]+)">')


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def write(path: str, text: str) -> None:
    (ROOT / path).write_text(text, encoding="utf-8")


def page_path(prefix: str, page: int) -> str:
    base = "note.html" if page == 1 else f"note-page-{page}.html"
    return f"{prefix}{base}"


def extract_cards(text: str) -> list[str]:
    match = re.search(
        r'<div class="ni-cards">(.*?)</div><nav aria-label="Pagination" class="ni-pager">',
        text,
        re.S,
    )
    if not match:
        raise RuntimeError("Could not locate paginated card container")
    return CARD_RE.findall(match.group(1))


def renumber(cards: list[str]) -> list[str]:
    result: list[str] = []
    for index, card in enumerate(cards, start=1):
        card = NUMBER_RE.sub(
            f'<span class="ni-card-number">{index:02d}</span>', card, count=1
        )
        result.append(card)
    return result


def build_pager(prefix: str, page: int, total_pages: int) -> str:
    parts: list[str] = []
    web_prefix = "/en/" if prefix else "/"
    if page > 1:
        prev = f"{web_prefix}note" if page == 2 else f"{web_prefix}note-page-{page - 1}"
        parts.append(f'<a href="{prev}">← 이전</a>' if not prefix else f'<a href="{prev}">← Previous</a>')
    parts.append(f'<span>{page} / {total_pages}</span>')
    if page < total_pages:
        nxt = f"{web_prefix}note-page-{page + 1}"
        parts.append(f'<a href="{nxt}">다음 →</a>' if not prefix else f'<a href="{nxt}">Next →</a>')
    return "".join(parts)


def replace_page(text: str, cards: list[str], prefix: str, page: int, total_pages: int, total: int) -> str:
    joined = "".join(cards)
    pattern = re.compile(
        r'(<div class="ni-cards">).*?(</div><nav aria-label="Pagination" class="ni-pager">).*?(</nav>)',
        re.S,
    )
    replacement = (
        r'\1' + joined + r'\2' + build_pager(prefix, page, total_pages) + r'\3'
    )
    text, count = pattern.subn(replacement, text, count=1)
    if count != 1:
        raise RuntimeError(f"Could not replace page {page} for prefix {prefix}")
    if prefix:
        text, count = re.subn(
            r'(<div class="ni-list-head"><h2>All Insights</h2><p>)\d+ reports(</p>)',
            rf'\g<1>{total} reports\2', text, count=1,
        )
    else:
        text, count = re.subn(
            r'(<div class="ni-list-head"><h2>전체 인사이트</h2><p>)\d+개 리포트(</p>)',
            rf'\g<1>{total}개 리포트\2', text, count=1,
        )
    if count != 1:
        raise RuntimeError(f"Could not update report count for {prefix} page {page}")
    return text


def update_paginated(prefix: str, new_card: str, new_href: str) -> None:
    page = 1
    paths: list[str] = []
    cards: list[str] = []
    while True:
        path = page_path(prefix, page)
        full = ROOT / path
        if not full.exists():
            break
        paths.append(path)
        cards.extend(extract_cards(read(path)))
        page += 1
    cards = [card for card in cards if f'href="{new_href}"' not in card]
    cards.insert(0, new_card)
    cards = renumber(cards)
    total = len(cards)
    total_pages = math.ceil(total / PAGE_SIZE)
    if total_pages != len(paths):
        raise RuntimeError(
            f"Expected existing page count to remain {len(paths)}, got {total_pages}"
        )
    for page_no, path in enumerate(paths, start=1):
        chunk = cards[(page_no - 1) * PAGE_SIZE : page_no * PAGE_SIZE]
        write(path, replace_page(read(path), chunk, prefix, page_no, total_pages, total))


def update_home(path: str, new_item: str, new_href: str) -> None:
    text = read(path)
    pattern = re.compile(
        r'(<div class="home-insights-list">)(.*?)(</div>\s*</div>\s*<nav class="home-channel-bar")',
        re.S,
    )
    match = pattern.search(text)
    if not match:
        raise RuntimeError(f"Could not find home Insight list in {path}")
    items = [item for item in HOME_RE.findall(match.group(2)) if f'href="{new_href}"' not in item]
    items.insert(0, new_item)
    items = items[:3]
    text = text[: match.start()] + match.group(1) + "".join(items) + match.group(3) + text[match.end() :]
    write(path, text)


def update_topic(path: str, new_card: str, new_href: str, english: bool) -> None:
    text = read(path)
    pattern = re.compile(
        r'(<div class="ni-cards">)(.*?)(</div></section><section class="ni-channel-section">)',
        re.S,
    )
    match = pattern.search(text)
    if not match:
        raise RuntimeError(f"Could not find topic card list in {path}")
    cards = [card for card in CARD_RE.findall(match.group(2)) if f'href="{new_href}"' not in card]
    cards.insert(0, new_card)
    cards = renumber(cards)
    text = text[: match.start()] + match.group(1) + "".join(cards) + match.group(3) + text[match.end() :]
    if english:
        text, count = re.subn(
            r'(<div class="ni-list-head"><h2>Corporate &amp; Transactions</h2><p>)\d+ reports(</p>)',
            rf'\g<1>{len(cards)} reports\2', text, count=1,
        )
    else:
        text, count = re.subn(
            r'(<div class="ni-list-head"><h2>기업·거래</h2><p>)\d+개 리포트(</p>)',
            rf'\g<1>{len(cards)}개 리포트\2', text, count=1,
        )
    if count != 1:
        raise RuntimeError(f"Could not update topic count in {path}")
    write(path, text)


def validate(prefix: str, expected_href: str) -> None:
    cards: list[str] = []
    page = 1
    while (ROOT / page_path(prefix, page)).exists():
        cards.extend(extract_cards(read(page_path(prefix, page))))
        page += 1
    hrefs = [HREF_RE.search(card).group(1) for card in cards if HREF_RE.search(card)]
    if len(cards) != 34 or len(set(hrefs)) != 34:
        raise RuntimeError(f"Invalid index set for {prefix}: {len(cards)} cards, {len(set(hrefs))} unique")
    if hrefs[0] != expected_href:
        raise RuntimeError(f"New report is not first for {prefix}")
    numbers = [int(re.search(r'ni-card-number">(\d+)<', card).group(1)) for card in cards]
    if numbers != list(range(1, 35)):
        raise RuntimeError(f"Invalid numbering for {prefix}: {numbers}")


def main() -> None:
    update_paginated("", KO_CARD, KO_HREF)
    update_paginated("en/", EN_CARD, EN_HREF)
    update_home("index.html", KO_HOME, KO_HREF)
    update_home("en/index.html", EN_HOME, EN_HREF)
    update_topic("insights/topics/corporate.html", KO_CARD, KO_HREF, False)
    update_topic("en/insights/topics/corporate.html", EN_CARD, EN_HREF, True)
    validate("", KO_HREF)
    validate("en/", EN_HREF)
    print("INSIGHT_34_INDEX_GENERATION_PASS")


if __name__ == "__main__":
    main()
