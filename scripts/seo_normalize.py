#!/usr/bin/env python3
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, time, timezone, timedelta
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse, urlunparse

from bs4 import BeautifulSoup

BASE = "https://lawnoah.com"
ROOT = Path(__file__).resolve().parents[1]
KST = timezone(timedelta(hours=9))
EXCLUDED_HTML = {"404.html", "google7d598adf83393e38.html", "naver1e5d8d3348763c6758fed7d9841740bc.html"}

KO_HOME_DESCRIPTION = (
    "법률사무소 노아는 민사·형사·가사·상속·기업법무 등 다양한 법률문제에 대한 "
    "자문과 분쟁 대응을 제공합니다. 김보경 대표변호사가 직접 사건을 수행합니다."
)
EN_HOME_DESCRIPTION = (
    "LAW OFFICE NOAH provides Korean legal counsel and dispute representation in civil, criminal, "
    "family, inheritance, corporate and commercial matters. Managing Attorney Bokyung Kim handles matters directly."
)


def posix(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def canonical_path_for_file(path: Path) -> str | None:
    rel = posix(path)
    if rel in EXCLUDED_HTML or rel.startswith(".github/"):
        return None
    if rel == "index.html":
        return "/"
    if rel == "en/index.html":
        return "/en/"
    if not rel.endswith(".html"):
        return None
    return "/" + rel[:-5]


def canonical_url_for_file(path: Path) -> str | None:
    p = canonical_path_for_file(path)
    return BASE + p if p else None


def html_files() -> list[Path]:
    return sorted(
        p for p in ROOT.rglob("*.html")
        if ".git" not in p.parts and ".github" not in p.parts
    )


def indexable_html_files() -> list[Path]:
    return [p for p in html_files() if canonical_path_for_file(p)]


def pair_for_file(path: Path, all_paths: set[str]) -> tuple[str, str] | None:
    rel = posix(path)
    if rel.startswith("en/"):
        ko_rel = rel[3:]
        en_rel = rel
    else:
        ko_rel = rel
        en_rel = "en/" + rel
    if ko_rel in all_paths and en_rel in all_paths:
        ko_url = canonical_url_for_file(ROOT / ko_rel)
        en_url = canonical_url_for_file(ROOT / en_rel)
        if ko_url and en_url:
            return ko_url, en_url
    return None


def replace_attr_in_tag(tag: str, attr: str, value: str) -> str:
    pattern = re.compile(rf"(\b{re.escape(attr)}\s*=\s*)([\"'])(.*?)(\2)", re.I | re.S)
    if pattern.search(tag):
        return pattern.sub(lambda m: m.group(1) + m.group(2) + value + m.group(4), tag, count=1)
    return tag[:-1] + f' {attr}="{value}">' if tag.endswith(">") else tag


def replace_link_rel(text: str, rel_value: str, href: str) -> str:
    pattern = re.compile(r"<link\b[^>]*>", re.I)
    for m in pattern.finditer(text):
        tag = m.group(0)
        rel = re.search(r"\brel\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
        if rel and rel_value.lower() in rel.group(1).lower().split():
            return text[:m.start()] + replace_attr_in_tag(tag, "href", href) + text[m.end():]
    insert = f'<link rel="{rel_value}" href="{href}"/>\n'
    return text.replace("</head>", insert + "</head>", 1)


def replace_meta(text: str, key_attr: str, key_value: str, content: str) -> str:
    pattern = re.compile(r"<meta\b[^>]*>", re.I)
    for m in pattern.finditer(text):
        tag = m.group(0)
        key = re.search(rf"\b{re.escape(key_attr)}\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
        if key and key.group(1).lower() == key_value.lower():
            return text[:m.start()] + replace_attr_in_tag(tag, "content", content) + text[m.end():]
    insert = f'<meta {key_attr}="{key_value}" content="{html.escape(content, quote=True)}"/>\n'
    return text.replace("</head>", insert + "</head>", 1)


def normalize_absolute_lawnoah_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.netloc.lower() not in {"lawnoah.com", "www.lawnoah.com"}:
        return url
    path = parsed.path or "/"
    if path == "/index.html":
        path = "/"
    elif path == "/en/index.html":
        path = "/en/"
    elif path.endswith(".html"):
        path = path[:-5]
    return urlunparse(("https", "lawnoah.com", path, "", parsed.query, parsed.fragment))


def rewrite_internal_hrefs(text: str, current_url: str, clean_paths: set[str], html_paths: dict[str, str]) -> str:
    pattern = re.compile(r"(?P<prefix>\bhref\s*=\s*)(?P<quote>[\"'])(?P<value>.*?)(?P=quote)", re.I | re.S)

    def repl(m: re.Match) -> str:
        raw = m.group("value").strip()
        if not raw or raw.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            return m.group(0)
        absolute = urljoin(current_url, raw)
        parsed = urlparse(absolute)
        if parsed.netloc.lower() not in {"lawnoah.com", "www.lawnoah.com"}:
            return m.group(0)
        path = parsed.path or "/"
        target = None
        if path in html_paths:
            target = html_paths[path]
        elif path in clean_paths:
            target = path
        elif path.endswith("/index.html") and path[:-10] + "/" in clean_paths:
            target = path[:-10] + "/"
        if target is None:
            return m.group(0)
        value = target
        if parsed.query:
            value += "?" + parsed.query
        if parsed.fragment:
            value += "#" + parsed.fragment
        return m.group("prefix") + m.group("quote") + value + m.group("quote")

    return pattern.sub(repl, text)


def strip_existing_hreflang(text: str) -> str:
    return re.sub(r"\s*<link\b(?=[^>]*\bhreflang\s*=)[^>]*>\s*", "\n", text, flags=re.I)


def add_hreflang_block(text: str, pair: tuple[str, str] | None) -> str:
    text = strip_existing_hreflang(text)
    if not pair:
        return text
    ko_url, en_url = pair
    block = (
        f'<link rel="alternate" hreflang="ko-KR" href="{ko_url}"/>\n'
        f'<link rel="alternate" hreflang="en" href="{en_url}"/>\n'
        f'<link rel="alternate" hreflang="x-default" href="{ko_url}"/>\n'
    )
    canonical_match = re.search(r"<link\b(?=[^>]*\brel\s*=\s*[\"'][^\"']*canonical)[^>]*>", text, re.I)
    if canonical_match:
        return text[:canonical_match.end()] + "\n" + block + text[canonical_match.end():]
    return text.replace("</head>", block + "</head>", 1)


def add_rss_discovery(text: str, english: bool) -> str:
    text = re.sub(r"\s*<link\b(?=[^>]*type=[\"']application/rss\+xml[\"'])[^>]*>\s*", "\n", text, flags=re.I)
    href = BASE + ("/en/rss.xml" if english else "/rss.xml")
    title = "LAW NOAH Insights RSS" if english else "법률사무소 노아 인사이트 RSS"
    tag = f'<link rel="alternate" type="application/rss+xml" title="{title}" href="{href}"/>\n'
    return text.replace("</head>", tag + "</head>", 1)


def org_graph() -> dict:
    return {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "@id": f"{BASE}/#website",
                "name": "법률사무소 노아",
                "alternateName": ["LAW OFFICE NOAH", "LAW NOAH"],
                "url": f"{BASE}/",
                "publisher": {"@id": f"{BASE}/#organization"},
                "inLanguage": ["ko-KR", "en"],
            },
            {
                "@type": ["LegalService", "Organization"],
                "@id": f"{BASE}/#organization",
                "name": "법률사무소 노아",
                "alternateName": ["LAW OFFICE NOAH", "LAW NOAH"],
                "legalName": "법률사무소 노아",
                "url": f"{BASE}/",
                "email": "info@lawnoah.com",
                "logo": {"@type": "ImageObject", "url": f"{BASE}/assets/logo-burgundy-horizontal.png"},
                "image": [
                    f"{BASE}/assets/home-hero-stone.webp",
                    f"{BASE}/assets/lawnoah-practice-editorial.webp",
                    f"{BASE}/assets/lawnoah-insights-editorial.webp",
                ],
                "address": {
                    "@type": "PostalAddress",
                    "streetAddress": "현암로 21-9, 401호",
                    "addressLocality": "여주시",
                    "addressRegion": "경기도",
                    "postalCode": "12638",
                    "addressCountry": "KR",
                },
                "areaServed": {"@type": "Country", "name": "대한민국"},
                "founder": {"@id": f"{BASE}/#attorney"},
                "employee": {"@id": f"{BASE}/#attorney"},
                "sameAs": [
                    "https://blog.naver.com/lawoffice_noah",
                    "https://www.youtube.com/@lawoffice_noah",
                    "https://www.instagram.com/lawoffice_noah/",
                ],
            },
            {
                "@type": "Person",
                "@id": f"{BASE}/#attorney",
                "name": "김보경",
                "alternateName": ["Bokyung Kim", "Bo-Gyeong Kim"],
                "jobTitle": "변호사",
                "url": f"{BASE}/attorney",
                "worksFor": {"@id": f"{BASE}/#organization"},
                "knowsLanguage": ["ko", "en", "de", "ja"],
            },
        ],
    }


def replace_home_jsonld(text: str) -> str:
    script = '<script type="application/ld+json">\n' + json.dumps(org_graph(), ensure_ascii=False, indent=2) + '\n</script>'
    pattern = re.compile(r"<script\s+type=[\"']application/ld\+json[\"']>.*?</script>", re.I | re.S)
    if pattern.search(text):
        return pattern.sub(script, text, count=1)
    return text.replace("</head>", script + "\n</head>", 1)


def update_article_jsonld(text: str, english: bool) -> str:
    pattern = re.compile(r"<script\s+type=[\"']application/ld\+json[\"']>(.*?)</script>", re.I | re.S)
    replacements: list[tuple[int, int, str]] = []
    for m in pattern.finditer(text):
        try:
            data = json.loads(m.group(1))
        except Exception:
            continue
        if isinstance(data, dict) and data.get("@type") == "Article":
            data["author"] = {
                "@type": "Person",
                "@id": f"{BASE}/#attorney",
                "name": "Bokyung Kim" if english else "김보경",
                "url": f"{BASE}/en/attorney" if english else f"{BASE}/attorney",
            }
            data["publisher"] = {
                "@type": "Organization",
                "@id": f"{BASE}/#organization",
                "name": "LAW OFFICE NOAH" if english else "법률사무소 노아",
                "url": f"{BASE}/",
                "logo": {"@type": "ImageObject", "url": f"{BASE}/assets/logo-burgundy-horizontal.png"},
            }
            data["isPartOf"] = {"@id": f"{BASE}/#website"}
            repl = '<script type="application/ld+json">\n' + json.dumps(data, ensure_ascii=False, indent=2) + '\n</script>'
            replacements.append((m.start(), m.end(), repl))
            break
    for start, end, repl in reversed(replacements):
        text = text[:start] + repl + text[end:]
    return text


def visible_title(text: str) -> str:
    soup = BeautifulSoup(text, "lxml")
    h1 = soup.find("h1")
    if h1:
        return re.sub(r"\s+", " ", h1.get_text(" ", strip=True))
    if soup.title:
        return re.sub(r"\s*[|·].*$", "", soup.title.get_text(" ", strip=True)).strip()
    return ""


def add_page_jsonld(text: str, path: Path, canonical: str, english: bool) -> str:
    text = re.sub(r"\s*<script\s+id=[\"']lawnoah-page-jsonld[\"'][^>]*>.*?</script>\s*", "\n", text, flags=re.I | re.S)
    title = visible_title(text)
    rel = posix(path)
    if rel.startswith(("insights/", "en/insights/")) and "/topics/" not in rel:
        crumbs = [
            ("Home" if english else "홈", f"{BASE}/en/" if english else f"{BASE}/"),
            ("Insights" if english else "인사이트", f"{BASE}/en/note" if english else f"{BASE}/note"),
            (title, canonical),
        ]
    elif rel.startswith(("insights/topics/", "en/insights/topics/")):
        crumbs = [
            ("Home" if english else "홈", f"{BASE}/en/" if english else f"{BASE}/"),
            ("Insights" if english else "인사이트", f"{BASE}/en/note" if english else f"{BASE}/note"),
            (title, canonical),
        ]
    elif Path(rel).name.startswith("note"):
        crumbs = [
            ("Home" if english else "홈", f"{BASE}/en/" if english else f"{BASE}/"),
            ("Insights" if english else "인사이트", canonical),
        ]
    else:
        crumbs = [
            ("Home" if english else "홈", f"{BASE}/en/" if english else f"{BASE}/"),
            (title, canonical),
        ]
    graph: list[dict] = [{
        "@type": "BreadcrumbList",
        "@id": canonical + "#breadcrumb",
        "itemListElement": [
            {"@type": "ListItem", "position": i, "name": name, "item": url}
            for i, (name, url) in enumerate(crumbs, 1)
        ],
    }]
    if rel in {"attorney.html", "en/attorney.html"}:
        graph.insert(0, {
            "@type": "Person",
            "@id": f"{BASE}/#attorney",
            "name": "Bokyung Kim" if english else "김보경",
            "alternateName": ["김보경", "Bokyung Kim", "Bo-Gyeong Kim"],
            "jobTitle": "Attorney at Law" if english else "변호사",
            "url": canonical,
            "worksFor": {"@id": f"{BASE}/#organization"},
        })
    data = {"@context": "https://schema.org", "@graph": graph}
    script = '<script id="lawnoah-page-jsonld" type="application/ld+json">\n' + json.dumps(data, ensure_ascii=False, indent=2) + '\n</script>\n'
    return text.replace("</head>", script + "</head>", 1)


def normalize_note_page_metadata(text: str, rel: str, english: bool) -> str:
    m = re.fullmatch(r"(?:en/)?note-page-(\d+)\.html", rel)
    if not m:
        return text
    num = m.group(1)
    page_title = f"Insights | LAW OFFICE NOAH · {num}" if english else f"인사이트 | 법률사무소 노아 · {num}"
    text = re.sub(r"<title>.*?</title>", f"<title>{page_title}</title>", text, count=1, flags=re.S)
    text = replace_meta(text, "property", "og:title", page_title)
    return text


def normalize_html() -> None:
    files = html_files()
    all_rel = {posix(p) for p in files}
    clean_by_html_path: dict[str, str] = {}
    clean_paths: set[str] = set()
    for path in files:
        clean = canonical_path_for_file(path)
        if not clean:
            continue
        rel = posix(path)
        html_path = "/" + rel
        clean_by_html_path[html_path] = clean
        clean_paths.add(clean)

    for path in files:
        rel = posix(path)
        text = path.read_text(encoding="utf-8", errors="strict")
        if rel == "404.html":
            if not re.search(r'<meta\b[^>]*name=["\']robots["\']', text, re.I):
                text = text.replace("</head>", '<meta name="robots" content="noindex,follow"/>\n</head>', 1)
            path.write_text(text, encoding="utf-8")
            continue
        canonical = canonical_url_for_file(path)
        if not canonical:
            continue
        english = rel.startswith("en/")
        current_url = canonical

        # Normalize all explicit absolute site URLs first.
        text = re.sub(
            r"https?://(?:www\.)?lawnoah\.com(?:/[A-Za-z0-9_./%~:+-]*)?(?:\?[A-Za-z0-9_=&;%~:+-]*)?(?:#[A-Za-z0-9_.:%~+-]*)?",
            lambda m: normalize_absolute_lawnoah_url(m.group(0)),
            text,
        )
        text = replace_link_rel(text, "canonical", canonical)
        text = replace_meta(text, "property", "og:url", canonical)
        text = replace_meta(text, "property", "og:site_name", "LAW OFFICE NOAH" if english else "법률사무소 노아")
        text = add_hreflang_block(text, pair_for_file(path, all_rel))
        text = add_rss_discovery(text, english)
        text = rewrite_internal_hrefs(text, current_url, clean_paths, clean_by_html_path)
        text = normalize_note_page_metadata(text, rel, english)

        if rel == "index.html":
            text = replace_meta(text, "name", "description", KO_HOME_DESCRIPTION)
            text = replace_meta(text, "property", "og:description", KO_HOME_DESCRIPTION)
            text = replace_meta(text, "property", "og:site_name", "법률사무소 노아")
            text = replace_home_jsonld(text)
        elif rel == "en/index.html":
            text = replace_meta(text, "name", "description", EN_HOME_DESCRIPTION)
            text = replace_meta(text, "property", "og:description", EN_HOME_DESCRIPTION)
            text = replace_meta(text, "property", "og:site_name", "LAW OFFICE NOAH")
            text = replace_home_jsonld(text)
        else:
            if rel.startswith(("insights/", "en/insights/")) and "/topics/" not in rel:
                text = update_article_jsonld(text, english)
            text = add_page_jsonld(text, path, canonical, english)

        path.write_text(text, encoding="utf-8")


def extract_jsonld(text: str) -> list[dict]:
    soup = BeautifulSoup(text, "lxml")
    out: list[dict] = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or script.get_text())
        except Exception:
            continue
        if isinstance(data, dict):
            out.append(data)
    return out


def article_data(text: str) -> dict | None:
    for data in extract_jsonld(text):
        if data.get("@type") == "Article":
            return data
        for item in data.get("@graph", []) if isinstance(data.get("@graph"), list) else []:
            if isinstance(item, dict) and item.get("@type") == "Article":
                return item
    return None


def canonical_from_text(text: str) -> str:
    soup = BeautifulSoup(text, "lxml")
    link = soup.find("link", rel=lambda v: v and "canonical" in v)
    return link.get("href", "") if link else ""


def hreflangs_from_text(text: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(text, "lxml")
    result = []
    for link in soup.find_all("link", rel=lambda v: v and "alternate" in v):
        code, href = link.get("hreflang"), link.get("href")
        if code and href:
            result.append((code, href))
    return result


def og_image_from_text(text: str) -> str:
    soup = BeautifulSoup(text, "lxml")
    meta = soup.find("meta", attrs={"property": "og:image"})
    return meta.get("content", "") if meta else ""


def build_sitemap() -> None:
    ET.register_namespace("", "http://www.sitemaps.org/schemas/sitemap/0.9")
    ET.register_namespace("xhtml", "http://www.w3.org/1999/xhtml")
    ET.register_namespace("image", "http://www.google.com/schemas/sitemap-image/1.1")
    root = ET.Element("{http://www.sitemaps.org/schemas/sitemap/0.9}urlset")
    pages = []
    for path in indexable_html_files():
        text = path.read_text(encoding="utf-8")
        canonical = canonical_from_text(text)
        if not canonical:
            continue
        soup = BeautifulSoup(text, "lxml")
        robots = soup.find("meta", attrs={"name": re.compile(r"^robots$", re.I)})
        if robots and "noindex" in robots.get("content", "").lower():
            continue
        data = article_data(text)
        date = ""
        if data:
            date = str(data.get("dateModified") or data.get("datePublished") or "")[:10]
        pages.append((canonical, path, text, date))
    pages.sort(key=lambda x: (0 if x[0] == BASE + "/" else 1, x[0]))
    for canonical, path, text, date in pages:
        u = ET.SubElement(root, "{http://www.sitemaps.org/schemas/sitemap/0.9}url")
        ET.SubElement(u, "{http://www.sitemaps.org/schemas/sitemap/0.9}loc").text = canonical
        if date:
            ET.SubElement(u, "{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod").text = date
        for code, href in hreflangs_from_text(text):
            ET.SubElement(u, "{http://www.w3.org/1999/xhtml}link", {
                "rel": "alternate", "hreflang": code, "href": href,
            })
        image = og_image_from_text(text)
        if image.startswith(BASE + "/"):
            img = ET.SubElement(u, "{http://www.google.com/schemas/sitemap-image/1.1}image")
            ET.SubElement(img, "{http://www.google.com/schemas/sitemap-image/1.1}loc").text = image
            ET.SubElement(img, "{http://www.google.com/schemas/sitemap-image/1.1}caption").text = visible_title(text)
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(ROOT / "sitemap.xml", encoding="utf-8", xml_declaration=True)


def cdata(value: str) -> str:
    return "<![CDATA[" + value.replace("]]>", "]]]]><![CDATA[>") + "]]>")


def rss_items(english: bool) -> list[dict]:
    directory = ROOT / ("en/insights" if english else "insights")
    items = []
    for path in directory.glob("*.html"):
        text = path.read_text(encoding="utf-8")
        data = article_data(text)
        if not data:
            continue
        soup = BeautifulSoup(text, "lxml")
        body = soup.select_one("article.ni-body")
        if not body:
            continue
        for selector in (".ni-report-actions", ".ni-disclaimer"):
            for node in body.select(selector):
                node.decompose()
        body_html = "".join(str(x) for x in body.contents).strip()
        description = data.get("description") or ""
        date_s = str(data.get("datePublished") or data.get("dateModified") or "")[:10]
        try:
            dt = datetime.combine(datetime.fromisoformat(date_s).date(), time(9, 0), tzinfo=KST)
        except Exception:
            dt = datetime.now(KST)
        items.append({
            "title": data.get("headline") or visible_title(text),
            "link": canonical_from_text(text),
            "description": description,
            "body": body_html,
            "date": dt,
        })
    items.sort(key=lambda x: x["date"], reverse=True)
    return items[:30]


def build_rss(english: bool) -> None:
    items = rss_items(english)
    feed_url = BASE + ("/en/rss.xml" if english else "/rss.xml")
    channel_url = BASE + ("/en/note" if english else "/note")
    title = "LAW NOAH Insights" if english else "법률사무소 노아 인사이트"
    description = (
        "Analysis of changes to Korean law and regulation by LAW OFFICE NOAH."
        if english else
        "법률사무소 노아가 법률·제도 변화와 실무적 의미를 분석합니다."
    )
    lang = "en" if english else "ko-KR"
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/">',
        '<channel>',
        f'<title>{html.escape(title)}</title>',
        f'<link>{html.escape(channel_url)}</link>',
        f'<description>{html.escape(description)}</description>',
        f'<language>{lang}</language>',
        f'<atom:link href="{html.escape(feed_url)}" rel="self" type="application/rss+xml"/>',
        f'<lastBuildDate>{format_datetime(datetime.now(timezone.utc))}</lastBuildDate>',
    ]
    for item in items:
        parts.extend([
            '<item>',
            f'<title>{html.escape(str(item["title"]))}</title>',
            f'<link>{html.escape(item["link"])}</link>',
            f'<guid isPermaLink="true">{html.escape(item["link"])}</guid>',
            f'<pubDate>{format_datetime(item["date"])}</pubDate>',
            f'<description>{cdata(str(item["description"]))}</description>',
            f'<content:encoded>{cdata(item["body"])}</content:encoded>',
            '</item>',
        ])
    parts.extend(['</channel>', '</rss>', ''])
    target = ROOT / ("en/rss.xml" if english else "rss.xml")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(parts), encoding="utf-8")


def validate() -> None:
    files = indexable_html_files()
    canonicals = []
    all_rel = {posix(p) for p in html_files()}
    issues = []
    for path in files:
        rel = posix(path)
        text = path.read_text(encoding="utf-8")
        canonical = canonical_from_text(text)
        expected = canonical_url_for_file(path)
        canonicals.append(canonical)
        if canonical != expected:
            issues.append(f"canonical mismatch {rel}: {canonical} != {expected}")
        if re.search(r'href=["\'][^"\']*\.html(?:[#?][^"\']*)?["\']', text, re.I):
            issues.append(f"internal .html href remains: {rel}")
        pair = pair_for_file(path, all_rel)
        if pair:
            langs = dict(hreflangs_from_text(text))
            if langs.get("ko-KR") != pair[0] or langs.get("en") != pair[1] or langs.get("x-default") != pair[0]:
                issues.append(f"hreflang mismatch: {rel} {langs} expected {pair}")
        if "application/rss+xml" not in text:
            issues.append(f"RSS discovery missing: {rel}")
    if len(canonicals) != len(set(canonicals)):
        issues.append("duplicate canonical URLs")
    sitemap_root = ET.parse(ROOT / "sitemap.xml").getroot()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    locs = [e.text for e in sitemap_root.findall("sm:url/sm:loc", ns)]
    if set(locs) != set(canonicals):
        issues.append(f"sitemap mismatch missing={set(canonicals)-set(locs)} extra={set(locs)-set(canonicals)}")
    for feed in (ROOT / "rss.xml", ROOT / "en/rss.xml"):
        ET.parse(feed)
        if feed.stat().st_size >= 10 * 1024 * 1024:
            issues.append(f"feed over 10MB: {feed}")
    if issues:
        raise SystemExit("\n".join(issues))
    print(json.dumps({
        "validation": "PASS",
        "canonical_urls": len(canonicals),
        "rss_items_ko": len(rss_items(False)),
        "rss_items_en": len(rss_items(True)),
    }, ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--normalize", action="store_true")
    parser.add_argument("--generate-only", action="store_true")
    args = parser.parse_args()
    if args.normalize:
        normalize_html()
    build_sitemap()
    build_rss(False)
    build_rss(True)
    validate()


if __name__ == "__main__":
    main()
