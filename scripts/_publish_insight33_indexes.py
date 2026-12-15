#!/usr/bin/env python3
from __future__ import annotations

import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE_SIZE = 4
NEW_SLUG = "2026-life-safety-framework-act-victim-rights"

NEW_CARDS = {
    "ko": (
        f'<a class="ni-card" href="/insights/{NEW_SLUG}">'
        '<div class="ni-card-meta"><span>규제·제도</span><span>2026-12-15</span></div>'
        '<h3>2026년 생명안전기본법 시행 — 국가·기업에 사고정보를 요청하는 방법과 피해자 권리 13개 항목</h3>'
        '<p>피해자의 사고정보 요청권, 원칙적 10일 제공기한, 13개 세부 권리와 국민생명안전위원회·2027년 독립조사 제도를 정리합니다.</p>'
        '<div class="ni-card-footer"><span>리포트 읽기 →</span><span class="ni-card-number">00</span></div></a>'
    ),
    "en": (
        f'<a class="ni-card" href="/en/insights/{NEW_SLUG}">'
        '<div class="ni-card-meta"><span>Regulation &amp; Institutions</span><span>2026-12-15</span></div>'
        '<h3>South Korea’s 2026 Framework Act on Life and Safety — Accident-Information Requests and Victim Rights</h3>'
        '<p>Requests to government and related companies, the ten-day response period, thirteen enumerated rights and the independent-investigation regime effective in 2027.</p>'
        '<div class="ni-card-footer"><span>Read report →</span><span class="ni-card-number">00</span></div></a>'
    ),
}

NEW_HOME = {
    "ko": (
        f'<a class="home-insight-item" href="/insights/{NEW_SLUG}">'
        '<div class="home-insight-meta"><span>규제·제도</span><span>2026.12.15</span></div>'
        '<div><h3>2026년 생명안전기본법 시행 — 사고정보 요청권</h3>'
        '<p>국가·기업 상대 정보요청, 10일 제공기한과 피해자 권리를 정리합니다.</p></div>'
        '<span class="arrow">→</span></a>'
    ),
    "en": (
        f'<a class="home-insight-item" href="/en/insights/{NEW_SLUG}">'
        '<div class="home-insight-meta"><span>Regulation &amp; Institutions</span><span>2026.12.15</span></div>'
        '<div><h3>South Korea’s 2026 Framework Act on Life and Safety</h3>'
        '<p>Accident-information requests, the ten-day period and enumerated victim rights.</p></div>'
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
    updated, count = NUMBER_RE.subn(rf"\g<1>{number:02d}\g<2>", block, count=1)
    if count != 1:
        raise RuntimeError(f"Unable to renumber card {href(block)}")
    return updated


def prefix(language: str) -> Path:
    return ROOT / "en" if language == "en" else ROOT


def existing_note_paths(language: str) -> list[Path]:
    base = prefix(language)
    return [base / "note.html", *[base / f"note-page-{page}.html" for page in range(2, 9)]]


def note_path(language: str, page: int) -> Path:
    base = prefix(language)
    return base / ("note.html" if page == 1 else f"note-page-{page}.html")


def ensure_page_nine(language: str) -> Path:
    source = note_path(language, 8)
    target = note_path(language, 9)
    text = read(source).replace("note-page-8", "note-page-9").replace(" · 8", " · 9")
    write(target, text)
    return target


def pager(language: str, page: int, total_pages: int) -> str:
    lang_prefix = "/en" if language == "en" else ""
    previous_label, next_label = (("← Previous", "Next →") if language == "en" else ("← 이전", "다음 →"))
    parts: list[str] = []
    if page > 1:
        previous_href = f"{lang_prefix}/note" if page == 2 else f"{lang_prefix}/note-page-{page - 1}"
        parts.append(f'<a href="{previous_href}">{previous_label}</a>')
    parts.append(f"<span>{page} / {total_pages}</span>")
    if page < total_pages:
        next_href = f"{lang_prefix}/note-page-{page + 1}"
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
    cards: dict[str, str] = {}
    order: list[str] = []
    for path in existing_note_paths(language):
        for block in CARD_RE.findall(read(path)):
            key = href(block)
            cards[key] = block
            if key not in order:
                order.append(key)

    new_href = f"/{'en/' if language == 'en' else ''}insights/{NEW_SLUG}"
    cards[new_href] = NEW_CARDS[language]
    order = [new_href, *[item for item in order if item != new_href]]
    if len(order) != 33:
        raise RuntimeError(f"Expected 33 {language} insight cards, found {len(order)}")

    total_pages = math.ceil(len(order) / PAGE_SIZE)
    if total_pages != 9:
        raise RuntimeError(f"Expected 9 pages, found {total_pages}")
    ensure_page_nine(language)
    changed: list[str] = []
    for page in range(1, total_pages + 1):
        path = note_path(language, page)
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
    path = ROOT / ("en/insights/topics/regulatory.html" if language == "en" else "insights/topics/regulatory.html")
    text = read(path)
    existing = CARD_RE.findall(text)
    cards = {href(block): block for block in existing}
    new_href = f"/{'en/' if language == 'en' else ''}insights/{NEW_SLUG}"
    cards[new_href] = NEW_CARDS[language]
    order = [new_href, *[href(block) for block in existing if href(block) != new_href]]
    if len(order) != 5:
        raise RuntimeError(f"Expected 5 {language} regulatory-topic cards, found {len(order)}")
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
    new_href = f"/{'en/' if language == 'en' else ''}insights/{NEW_SLUG}"
    remaining = [block for block in existing if href(block) != new_href]
    if len(remaining) < 2:
        raise RuntimeError(f"Expected at least two existing home cards in {path}")
    home_html = NEW_HOME[language] + remaining[0] + remaining[1]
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
        for page in range(1, 10):
            path = note_path(language, page)
            text = read(path)
            cards.extend(CARD_RE.findall(text))
            expected_count = "33 reports" if language == "en" else "33개 리포트"
            if expected_count not in text:
                raise RuntimeError(f"Count missing in {path}")
        links = [href(card) for card in cards]
        if len(links) != 33 or len(set(links)) != 33:
            raise RuntimeError(f"Invalid {language} pagination: {len(links)} cards, {len(set(links))} unique")
        new_href = f"/{'en/' if language == 'en' else ''}insights/{NEW_SLUG}"
        if links[0] != new_href:
            raise RuntimeError(f"New {language} insight is not first")
        if len(CARD_RE.findall(read(note_path(language, 9)))) != 1:
            raise RuntimeError(f"Page 9 should contain exactly one {language} card")

        topic_path = ROOT / ("en/insights/topics/regulatory.html" if language == "en" else "insights/topics/regulatory.html")
        topic_cards = CARD_RE.findall(read(topic_path))
        if len(topic_cards) != 5 or href(topic_cards[0]) != new_href:
            raise RuntimeError(f"Invalid {language} regulatory topic page")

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
    print("INSIGHT33_INDEX_SYNC_PASS")
    for path in sorted(changed):
        print(path)


if __name__ == "__main__":
    main()
