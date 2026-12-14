#!/usr/bin/env python3
from __future__ import annotations

import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE_SIZE = 4
NEW_SLUG = "2026-youth-sexual-protection-act-sunflower-center"

NEW_CARDS = {
    "ko": (
        f'<a class="ni-card" href="/insights/{NEW_SLUG}">'
        '<div class="ni-card-meta"><span>개인·가족·재산</span><span>2026-12-14</span></div>'
        '<h3>2026년 아청법 개정 — 해바라기센터 신고의무·피해지원·친권상실 청구 절차</h3>'
        '<p>2026년 12월 10일부터 해바라기센터의 신고의무, 피해지원 업무와 친권상실·후견인 변경 청구 절차가 법률에 명시됐습니다. 두 개의 30일과 긴급 보호수단을 정리합니다.</p>'
        '<div class="ni-card-footer"><span>리포트 읽기 →</span><span class="ni-card-number">00</span></div></a>'
    ),
    "en": (
        f'<a class="ni-card" href="/en/insights/{NEW_SLUG}">'
        '<div class="ni-card-meta"><span>Individuals, Family &amp; Property</span><span>2026-12-14</span></div>'
        '<h3>South Korea’s 2026 Child and Youth Sexual Protection Amendment — Sunflower Center Reporting and Parental-Authority Proceedings</h3>'
        '<p>Mandatory reporting, victim-support functions, the two 30-day periods for parental-authority proceedings, and urgent protection measures from 10 December 2026.</p>'
        '<div class="ni-card-footer"><span>Read report →</span><span class="ni-card-number">00</span></div></a>'
    ),
}

NEW_HOME = {
    "ko": (
        f'<a class="home-insight-item" href="/insights/{NEW_SLUG}">'
        '<div class="home-insight-meta"><span>개인·가족·재산</span><span>2026.12.14</span></div>'
        '<div><h3>2026년 아청법 개정 — 해바라기센터 신고의무</h3>'
        '<p>피해지원·친권상실 청구 절차, 두 개의 30일과 긴급 보호수단을 정리합니다.</p></div>'
        '<span class="arrow">→</span></a>'
    ),
    "en": (
        f'<a class="home-insight-item" href="/en/insights/{NEW_SLUG}">'
        '<div class="home-insight-meta"><span>Individuals, Family &amp; Property</span><span>2026.12.14</span></div>'
        '<div><h3>South Korea’s 2026 Child and Youth Sexual Protection Amendment</h3>'
        '<p>Sunflower Center reporting duties, parental-authority proceedings and urgent protection measures.</p></div>'
        '<span class="arrow">→</span></a>'
    ),
}

CARD_RE = re.compile(r'<a class="ni-card" href="[^"]+">.*?</a>', re.S)
HOME_CARD_RE = re.compile(r'<a class="home-insight-item" href="[^"]+">.*?</a>', re.S)
HREF_RE = re.compile(r'href="([^"]+)"')
NUMBER_RE = re.compile(r'(<span class="ni-card-number">)\d+(</span>)')


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")


def href(block: str) -> str:
    match = HREF_RE.search(block)
    if not match:
        raise RuntimeError("Card without href")
    return match.group(1)


def renumber(block: str, number: int) -> str:
    value = f"{number:02d}"
    updated, count = NUMBER_RE.subn(rf"\g<1>{value}\g<2>", block, count=1)
    if count != 1:
        raise RuntimeError(f"Unable to renumber card {href(block)}")
    return updated


def note_paths(language: str) -> list[Path]:
    prefix = ROOT / "en" if language == "en" else ROOT
    return [prefix / "note.html", *[prefix / f"note-page-{page}.html" for page in range(2, 9)]]


def pager(language: str, page: int, total_pages: int) -> str:
    prefix = "/en" if language == "en" else ""
    if language == "en":
        previous_label, next_label = "← Previous", "Next →"
    else:
        previous_label, next_label = "← 이전", "다음 →"
    parts: list[str] = []
    if page > 1:
        previous_href = f"{prefix}/note" if page == 2 else f"{prefix}/note-page-{page - 1}"
        parts.append(f'<a href="{previous_href}">{previous_label}</a>')
    parts.append(f"<span>{page} / {total_pages}</span>")
    if page < total_pages:
        next_href = f"{prefix}/note-page-{page + 1}"
        parts.append(f'<a href="{next_href}">{next_label}</a>')
    return '<nav aria-label="Pagination" class="ni-pager">' + "".join(parts) + "</nav>"


def replace_report_count(text: str, language: str, count: int) -> str:
    label = f"{count} reports" if language == "en" else f"{count}개 리포트"
    pattern = re.compile(r'(<div class="ni-list-head"><h2>.*?</h2><p>).*?(</p>)', re.S)
    updated, replacements = pattern.subn(rf"\g<1>{label}\g<2>", text, count=1)
    if replacements != 1:
        raise RuntimeError("Unable to replace report count")
    return updated


def rebuild_note_pages(language: str) -> list[str]:
    paths = note_paths(language)
    cards: dict[str, str] = {}
    order: list[str] = []
    for path in paths:
        for block in CARD_RE.findall(read(path)):
            key = href(block)
            cards[key] = block
            if key not in order:
                order.append(key)

    new_href = f"/{'en/' if language == 'en' else ''}insights/{NEW_SLUG}"
    cards[new_href] = NEW_CARDS[language]
    order = [new_href, *[item for item in order if item != new_href]]
    if len(order) != 31:
        raise RuntimeError(f"Expected 31 {language} insight cards, found {len(order)}")

    total_pages = math.ceil(len(order) / PAGE_SIZE)
    changed: list[str] = []
    for page, path in enumerate(paths, start=1):
        text = replace_report_count(read(path), language, len(order))
        selected = order[(page - 1) * PAGE_SIZE : page * PAGE_SIZE]
        start_number = (page - 1) * PAGE_SIZE + 1
        card_html = "".join(renumber(cards[key], start_number + offset) for offset, key in enumerate(selected))
        replacement = f'<div class="ni-cards">{card_html}</div>{pager(language, page, total_pages)}'
        pattern = re.compile(r'<div class="ni-cards">.*?</div><nav[^>]*class="ni-pager"[^>]*>.*?</nav>', re.S)
        text, replacements = pattern.subn(replacement, text, count=1)
        if replacements != 1:
            raise RuntimeError(f"Unable to replace cards and pager in {path}")
        write(path, text)
        changed.append(path.relative_to(ROOT).as_posix())
    return changed


def rebuild_topic(language: str) -> str:
    path = ROOT / ("en/insights/topics/individuals.html" if language == "en" else "insights/topics/individuals.html")
    text = read(path)
    existing = CARD_RE.findall(text)
    cards = {href(block): block for block in existing}
    new_href = f"/{'en/' if language == 'en' else ''}insights/{NEW_SLUG}"
    cards[new_href] = NEW_CARDS[language]
    order = [new_href, *[href(block) for block in existing if href(block) != new_href]]
    if len(order) != 7:
        raise RuntimeError(f"Expected 7 {language} individual-topic cards, found {len(order)}")
    text = replace_report_count(text, language, len(order))
    card_html = "".join(renumber(cards[key], index) for index, key in enumerate(order, start=1))
    pattern = re.compile(r'<div class="ni-cards">.*?</div></section><section class="ni-channel-section">', re.S)
    replacement = f'<div class="ni-cards">{card_html}</div></section><section class="ni-channel-section">'
    text, replacements = pattern.subn(replacement, text, count=1)
    if replacements != 1:
        raise RuntimeError(f"Unable to replace topic cards in {path}")
    write(path, text)
    return path.relative_to(ROOT).as_posix()


def rebuild_home(language: str) -> str:
    path = ROOT / ("en/index.html" if language == "en" else "index.html")
    text = read(path)
    existing = HOME_CARD_RE.findall(text)
    cards = {href(block): block for block in existing}
    stalking_href = f"/{'en/' if language == 'en' else ''}insights/2027-stalking-victim-protection-order"
    building_href = f"/{'en/' if language == 'en' else ''}insights/2026-specific-building-regularization"
    if stalking_href not in cards or building_href not in cards:
        raise RuntimeError(f"Expected existing home cards missing from {path}")
    home_html = NEW_HOME[language] + cards[stalking_href] + cards[building_href]
    pattern = re.compile(r'<div class="home-insights-list">.*?</div>\s*</div>\s*<nav class="home-channel-bar"', re.S)
    replacement = f'<div class="home-insights-list">{home_html}</div>\n</div>\n<nav class="home-channel-bar"'
    text, replacements = pattern.subn(replacement, text, count=1)
    if replacements != 1:
        raise RuntimeError(f"Unable to replace home insights in {path}")
    write(path, text)
    return path.relative_to(ROOT).as_posix()


def validate() -> None:
    for language in ("ko", "en"):
        cards: list[str] = []
        for path in note_paths(language):
            text = read(path)
            cards.extend(CARD_RE.findall(text))
            expected_count = "31 reports" if language == "en" else "31개 리포트"
            if expected_count not in text:
                raise RuntimeError(f"Count missing in {path}")
        links = [href(card) for card in cards]
        if len(links) != 31 or len(set(links)) != 31:
            raise RuntimeError(f"Invalid {language} pagination: {len(links)} cards, {len(set(links))} unique")
        new_href = f"/{'en/' if language == 'en' else ''}insights/{NEW_SLUG}"
        if links[0] != new_href:
            raise RuntimeError(f"New {language} insight is not first")

        topic_path = ROOT / ("en/insights/topics/individuals.html" if language == "en" else "insights/topics/individuals.html")
        topic_cards = CARD_RE.findall(read(topic_path))
        if len(topic_cards) != 7 or href(topic_cards[0]) != new_href:
            raise RuntimeError(f"Invalid {language} topic page")

        home_path = ROOT / ("en/index.html" if language == "en" else "index.html")
        home_cards = HOME_CARD_RE.findall(read(home_path))
        if len(home_cards) != 3 or href(home_cards[0]) != new_href:
            raise RuntimeError(f"Invalid {language} home page")


def main() -> None:
    changed: list[str] = []
    for language in ("ko", "en"):
        changed.extend(rebuild_note_pages(language))
        changed.append(rebuild_topic(language))
        changed.append(rebuild_home(language))
    validate()
    print("INSIGHT31_INDEX_SYNC_PASS")
    for path in sorted(changed):
        print(path)


if __name__ == "__main__":
    main()
