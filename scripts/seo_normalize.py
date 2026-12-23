#!/usr/bin/env python3
from __future__ import annotations

import argparse
import html
import json
import re
import xml.etree.ElementTree as ET
from datetime import datetime, time, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse, urlunparse

from bs4 import BeautifulSoup

import intl_site as intl
import media_site

BASE = "https://lawnoah.com"
ROOT = Path(__file__).resolve().parents[1]
KST = timezone(timedelta(hours=9))
EXCLUDED_HTML = {
    "404.html",
    "en/404.html",
    "google7d598adf83393e38.html",
    "naver1e5d8d3348763c6758fed7d9841740bc.html",
}
KO_HOME_DESCRIPTION = (
    "법률사무소 노아의 김보경 대표변호사가 민사·부동산, 이혼·가사, 형사, 상속 사건과 기업 법률자문을 직접 맡습니다. "
    "경기도 여주시 현암로 21-9, 401호. 상담 예약 031-885-4255."
)
EN_HOME_DESCRIPTION = (
    "At Law Office Noah, managing attorney Bo Gyeong Kim advises clients on Korean law and handles civil, "
    "family, criminal, inheritance and commercial disputes."
)
OFFICE_MAP = (
    "https://www.google.com/maps/search/?api=1&query="
    "%EB%B2%95%EB%A5%A0%EC%82%AC%EB%AC%B4%EC%86%8C+%EB%85%B8%EC%95%84"
    "&query_place_id=ChIJed5ofQFdYzURWTODJhjGvgE"
)


def relpath(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def all_html_files() -> list[Path]:
    return sorted(
        p for p in ROOT.rglob("*.html")
        if ".git" not in p.parts and ".github" not in p.parts and "seo-audit" not in p.parts
    )


def canonical_path(path: Path) -> str | None:
    rel = relpath(path)
    if rel in EXCLUDED_HTML:
        return None
    if rel == "index.html":
        return "/"
    if rel in {code + "/index.html" for code in intl.CODES if code != "ko"}:
        return "/" + rel.split("/")[0] + "/"
    if not rel.endswith(".html"):
        return None
    return "/" + rel[:-5]


def canonical_url(path: Path) -> str | None:
    value = canonical_path(path)
    return BASE + value if value else None


def is_english(path: Path) -> bool:
    return relpath(path).startswith("en/")


def replace_attr(tag: str, attr: str, value: str) -> str:
    pattern = re.compile(rf"(\b{re.escape(attr)}\s*=\s*)([\"'])(.*?)(\2)", re.I | re.S)
    if pattern.search(tag):
        return pattern.sub(lambda m: m.group(1) + m.group(2) + value + m.group(4), tag, count=1)
    return tag[:-1] + f' {attr}="{value}">' if tag.endswith(">") else tag


def set_link(text: str, rel_name: str, href: str) -> str:
    for match in re.finditer(r"<link\b[^>]*>", text, re.I):
        tag = match.group(0)
        rel = re.search(r"\brel\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
        if rel and rel_name.lower() in rel.group(1).lower().split():
            return text[:match.start()] + replace_attr(tag, "href", href) + text[match.end():]
    return text.replace("</head>", f'<link rel="{rel_name}" href="{href}"/>\n</head>', 1)


def set_meta(text: str, key_attr: str, key_value: str, content: str) -> str:
    for match in re.finditer(r"<meta\b[^>]*>", text, re.I):
        tag = match.group(0)
        key = re.search(rf"\b{re.escape(key_attr)}\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
        if key and key.group(1).lower() == key_value.lower():
            return text[:match.start()] + replace_attr(tag, "content", content) + text[match.end():]
    tag = f'<meta {key_attr}="{key_value}" content="{html.escape(content, quote=True)}"/>\n'
    return text.replace("</head>", tag + "</head>", 1)


def clean_absolute_site_url(url: str) -> str:
    parsed = urlparse(url)
    if parsed.netloc.lower() not in {"lawnoah.com", "www.lawnoah.com"}:
        return url
    path = parsed.path or "/"
    if path == "/index.html":
        path = "/"
    elif path in {"/" + code + "/index.html" for code in intl.CODES if code != "ko"}:
        path = path.removesuffix("index.html")
    elif path.endswith(".html"):
        path = path[:-5]
    return urlunparse(("https", "lawnoah.com", path, "", parsed.query, parsed.fragment))


def rewrite_site_hrefs(text: str, page_url: str, html_to_clean: dict[str, str], clean_paths: set[str]) -> str:
    pattern = re.compile(
        r"(?P<prefix><a\b[^>]*?\bhref\s*=\s*)(?P<quote>[\"'])(?P<value>.*?)(?P=quote)",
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


def set_hreflang(text: str, cluster: dict) -> str:
    text = re.sub(
        r"<link\b(?=[^>]*\bhreflang\s*=)[^>]*>\s*",
        "",
        text,
        flags=re.I,
    )
    block = intl.tags(cluster) + "\n"
    canonical = re.search(
        r"<link\b(?=[^>]*\brel\s*=\s*[\"'][^\"']*canonical)[^>]*>",
        text,
        re.I,
    )
    if canonical:
        tail = text[canonical.end():].lstrip(" \t\r\n")
        return text[:canonical.end()] + "\n" + block + tail
    return text.replace("</head>", block + "</head>", 1)


def set_rss_discovery(text: str, english: bool) -> str:
    text = re.sub(r"\s*<link\b(?=[^>]*type=[\"']application/rss\+xml[\"'])[^>]*>\s*", "\n", text, flags=re.I)
    href = BASE + ("/en/rss.xml" if english else "/rss.xml")
    title = "LAW NOAH Insights RSS" if english else "법률사무소 노아 인사이트 RSS"
    return text.replace(
        "</head>",
        f'<link rel="alternate" type="application/rss+xml" title="{title}" href="{href}"/>\n</head>',
        1,
    )


def office_entities(english: bool) -> tuple[dict, dict]:
    office = {
        "@type": ["LegalService", "Organization"],
        "@id": f"{BASE}/#organization",
        "name": "법률사무소 노아",
        "alternateName": ["LAW OFFICE NOAH", "LAW NOAH"],
        "legalName": "법률사무소 노아",
        "url": f"{BASE}/",
        "telephone": "+82-31-885-4255",
        "email": "info@lawnoah.com",
        "hasMap": OFFICE_MAP,
        "identifier": {
            "@type": "PropertyValue",
            "propertyID": "사업자등록번호",
            "value": "558-24-02459",
        },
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
            intl.NAVER_PLACE,
            "https://blog.naver.com/lawoffice_noah",
            "https://www.youtube.com/@lawoffice_noah",
            "https://www.instagram.com/lawoffice_noah/",
        ],
    }
    person = {
        "@type": "Person",
        "@id": f"{BASE}/#attorney",
        "name": "Bo Gyeong Kim" if english else "김보경",
        "alternateName": [a for a in intl.ALIASES if a != intl.PERSON["en" if english else "ko"]],
        "jobTitle": "Managing Attorney" if english else "대표변호사",
        "url": f"{BASE}/en/attorney" if english else f"{BASE}/attorney",
        "image": f"{BASE}/assets/attorney-profile.jpg",
        "worksFor": {"@id": f"{BASE}/#organization"},
    }
    return office, person


def organization_graph(english: bool, title: str) -> dict:
    office, person = office_entities(english)
    home = f"{BASE}/en/" if english else f"{BASE}/"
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
                "inLanguage": list(intl.CODES.values()),
            },
            office,
            person,
            {
                "@type": "WebPage",
                "@id": home + "#webpage",
                "url": home,
                "name": title,
                "inLanguage": "en" if english else "ko-KR",
                "isPartOf": {"@id": f"{BASE}/#website"},
                "mainEntity": {"@id": f"{BASE}/#organization"},
            },
        ],
    }


def replace_first_jsonld(text: str, data: dict) -> str:
    payload = '<script type="application/ld+json">\n' + json.dumps(data, ensure_ascii=False, indent=2) + '\n</script>'
    pattern = re.compile(r"<script\s+type=[\"']application/ld\+json[\"']>.*?</script>", re.I | re.S)
    if pattern.search(text):
        return pattern.sub(payload, text, count=1)
    return text.replace("</head>", payload + "\n</head>", 1)


def update_article_jsonld(text: str, english: bool) -> str:
    pattern = re.compile(r"<script\s+type=[\"']application/ld\+json[\"']>(.*?)</script>", re.I | re.S)
    for match in pattern.finditer(text):
        try:
            data = json.loads(match.group(1))
        except Exception:
            continue
        if isinstance(data, dict) and data.get("@type") == "Article":
            name = intl.PERSON["en" if english else "ko"]
            data["author"] = {
                "@type": "Person",
                "@id": f"{BASE}/#attorney",
                "name": name,
                "url": f"{BASE}/en/attorney" if english else f"{BASE}/attorney",
            }
            data["publisher"] = {
                "@type": "Organization",
                "@id": f"{BASE}/#organization",
                "name": "법률사무소 노아",
                "alternateName": ["LAW OFFICE NOAH", "LAW NOAH"],
                "url": f"{BASE}/",
                "logo": {"@type": "ImageObject", "url": f"{BASE}/assets/logo-burgundy-horizontal.png"},
            }
            data["author"]["alternateName"] = [a for a in intl.ALIASES if a != name]
            data["isPartOf"] = {"@id": f"{BASE}/#website"}
            payload = '<script type="application/ld+json">\n' + json.dumps(data, ensure_ascii=False, indent=2) + '\n</script>'
            return text[:match.start()] + payload + text[match.end():]
    return text


def page_title(text: str) -> str:
    soup = BeautifulSoup(text, "lxml")
    h1 = soup.find("h1")
    if h1:
        return re.sub(r"\s+", " ", h1.get_text(" ", strip=True))
    return soup.title.get_text(" ", strip=True) if soup.title else ""


def set_page_jsonld(text: str, path: Path, canonical: str, english: bool) -> str:
    text = re.sub(r"\s*<script\s+id=[\"']lawnoah-page-jsonld[\"'][^>]*>.*?</script>\s*", "\n", text, flags=re.I | re.S)
    rel = relpath(path)
    title = page_title(text)
    home = f"{BASE}/en/" if english else f"{BASE}/"
    insight_index = f"{BASE}/en/note" if english else f"{BASE}/note"
    if rel.startswith(("insights/", "en/insights/")):
        crumbs = [
            ("Home" if english else "홈", home),
            ("Insights" if english else "인사이트", insight_index),
            (title, canonical),
        ]
    elif Path(rel).name.startswith("note"):
        crumbs = [
            ("Home" if english else "홈", home),
            ("Insights" if english else "인사이트", canonical),
        ]
    else:
        crumbs = [("Home" if english else "홈", home), (title, canonical)]
    graph: list[dict] = [{
        "@type": "BreadcrumbList",
        "@id": canonical + "#breadcrumb",
        "itemListElement": [
            {"@type": "ListItem", "position": index, "name": name, "item": url}
            for index, (name, url) in enumerate(crumbs, 1)
        ],
    }]
    office, person = office_entities(english)
    graph.append(office)
    if rel in {"attorney.html", "en/attorney.html", "contact.html", "en/contact.html"}:
        profile = path.name == "attorney.html"
        graph.extend([person, {
            "@type": "ProfilePage" if profile else "ContactPage",
            "@id": canonical + "#webpage",
            "url": canonical,
            "name": title,
            "inLanguage": "en" if english else "ko-KR",
            "isPartOf": {"@id": f"{BASE}/#website"},
            "breadcrumb": {"@id": canonical + "#breadcrumb"},
            "mainEntity": {"@id": person["@id"] if profile else office["@id"]},
        }])
    data = {"@context": "https://schema.org", "@graph": graph}
    script = '<script id="lawnoah-page-jsonld" type="application/ld+json">\n' + json.dumps(data, ensure_ascii=False, indent=2) + '\n</script>\n'
    return text.replace("</head>", script + "</head>", 1)


def normalize_note_title(text: str, rel: str, english: bool) -> str:
    match = re.fullmatch(r"(?:en/)?note-page-(\d+)\.html", rel)
    if not match:
        return text
    number = match.group(1)
    title = f"Insights | LAW OFFICE NOAH · {number}" if english else f"인사이트 | 법률사무소 노아 · {number}"
    text = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", text, count=1, flags=re.S)
    return set_meta(text, "property", "og:title", title)


def normalize_html(clusters) -> None:
    from insight_release import write
    files = all_html_files()
    html_to_clean: dict[str, str] = {}
    clean_paths: set[str] = set()
    for path in files:
        clean = canonical_path(path)
        if clean:
            html_to_clean["/" + relpath(path)] = clean
            clean_paths.add(clean)

    for path in files:
        rel = relpath(path)
        text = path.read_text(encoding="utf-8")
        lang, route = intl.split_rel(rel)
        if lang in intl.LANGS or route in ("about", "practice", "media") or route.startswith("practice/"):
            continue
        if rel in {"404.html", "en/404.html"}:
            text = intl.enhance_legacy(text, rel, {})
            text = rewrite_site_hrefs(text, BASE + "/" + rel, html_to_clean, clean_paths)
            if not re.search(r'<meta\b[^>]*name=["\']robots["\']', text, re.I):
                text = text.replace("</head>", '<meta name="robots" content="noindex,follow"/>\n</head>', 1)
            write(path,text)
            continue
        canonical = canonical_url(path)
        if canonical is None:
            continue
        english = is_english(path)
        text = re.sub(
            r"https?://(?:www\.)?lawnoah\.com(?:/[A-Za-z0-9_./%~:+-]*)?(?:\?[A-Za-z0-9_=&;%~:+-]*)?(?:#[A-Za-z0-9_.:%~+-]*)?",
            lambda m: clean_absolute_site_url(m.group(0)),
            text,
        )
        text = set_link(text, "canonical", canonical)
        text = set_meta(text, "property", "og:url", canonical)
        text = set_meta(text, "property", "og:site_name", "LAW OFFICE NOAH" if english else "법률사무소 노아")
        text = intl.enhance_legacy(text, rel, clusters[rel])
        text = set_hreflang(text, clusters[rel])
        if rel.startswith(("insights/", "en/insights/")) and "/topics/" not in rel:
            text = set_meta(text, "name", "author", intl.PERSON["en" if english else "ko"])
        text = set_rss_discovery(text, english)
        text = rewrite_site_hrefs(text, canonical, html_to_clean, clean_paths)
        text = normalize_note_title(text, rel, english)
        if rel in {"index.html", "en/index.html"}:
            description = EN_HOME_DESCRIPTION if english else KO_HOME_DESCRIPTION
            text = set_meta(text, "name", "description", description)
            text = set_meta(text, "property", "og:description", description)
            title = BeautifulSoup(text, "lxml").title.get_text(strip=True)
            text = replace_first_jsonld(text, organization_graph(english, title))
        else:
            if rel.startswith(("insights/", "en/insights/")) and "/topics/" not in rel:
                text = update_article_jsonld(text, english)
            text = set_page_jsonld(text, path, canonical, english)
        write(path,text)


def jsonld_objects(text: str) -> list[dict]:
    soup = BeautifulSoup(text, "lxml")
    output = []
    for script in soup.find_all("script", attrs={"type": "application/ld+json"}):
        try:
            data = json.loads(script.string or script.get_text())
        except Exception:
            continue
        if isinstance(data, dict):
            output.append(data)
    return output


def article_jsonld(text: str) -> dict | None:
    for data in jsonld_objects(text):
        if data.get("@type") == "Article":
            return data
        graph = data.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                if isinstance(item, dict) and item.get("@type") == "Article":
                    return item
    return None


def canonical_from_html(text: str) -> str:
    soup = BeautifulSoup(text, "lxml")
    tag = soup.find("link", rel=lambda value: value and "canonical" in value)
    return tag.get("href", "") if tag else ""


def hreflangs_from_html(text: str) -> list[tuple[str, str]]:
    soup = BeautifulSoup(text, "lxml")
    values = []
    for tag in soup.find_all("link", rel=lambda value: value and "alternate" in value):
        code, href = tag.get("hreflang"), tag.get("href")
        if code and href:
            values.append((code, href))
    return values


def og_image(text: str) -> str:
    soup = BeautifulSoup(text, "lxml")
    tag = soup.find("meta", attrs={"property": "og:image"})
    return tag.get("content", "") if tag else ""


def is_insight(rel: str) -> bool:
    _, route = intl.split_rel(rel)
    return route.startswith("insights/") or bool(re.fullmatch(r"note(?:-page-\d+)?",route))


def build_manifest() -> None:
    path = ROOT / ".insights-manifest.json"
    data = {"version": 1, "preview": False, "paths": []}
    if path.exists():
        try:
            previous = json.loads(path.read_text(encoding="utf-8"))
            for key in ("version", "preview"):
                if key in previous:
                    data[key] = previous[key]
        except Exception:
            pass
    entries = []
    for item in all_html_files():
        rel = relpath(item)
        if is_insight(rel):
            entries.append(rel)
    data["paths"] = sorted(set(entries))
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build_sitemap() -> None:
    ET.register_namespace("", "http://www.sitemaps.org/schemas/sitemap/0.9")
    ET.register_namespace("xhtml", "http://www.w3.org/1999/xhtml")
    ET.register_namespace("image", "http://www.google.com/schemas/sitemap-image/1.1")
    root = ET.Element("{http://www.sitemaps.org/schemas/sitemap/0.9}urlset")
    rows = []
    for path in all_html_files():
        canonical = canonical_url(path)
        if canonical is None:
            continue
        text = path.read_text(encoding="utf-8")
        soup = BeautifulSoup(text, "lxml")
        robots = soup.find("meta", attrs={"name": re.compile(r"^robots$", re.I)})
        if robots and "noindex" in robots.get("content", "").lower():
            continue
        data = article_jsonld(text)
        lastmod = str((data or {}).get("dateModified") or (data or {}).get("datePublished") or "")[:10]
        rows.append((canonical, text, lastmod))
    rows.sort(key=lambda row: (0 if row[0] == BASE + "/" else 1, row[0]))
    for canonical, text, lastmod in rows:
        node = ET.SubElement(root, "{http://www.sitemaps.org/schemas/sitemap/0.9}url")
        ET.SubElement(node, "{http://www.sitemaps.org/schemas/sitemap/0.9}loc").text = canonical
        if lastmod:
            ET.SubElement(node, "{http://www.sitemaps.org/schemas/sitemap/0.9}lastmod").text = lastmod
        for code, href in hreflangs_from_html(text):
            ET.SubElement(node, "{http://www.w3.org/1999/xhtml}link", {
                "rel": "alternate", "hreflang": code, "href": href,
            })
        image = og_image(text)
        if image.startswith(BASE + "/"):
            image_node = ET.SubElement(node, "{http://www.google.com/schemas/sitemap-image/1.1}image")
            ET.SubElement(image_node, "{http://www.google.com/schemas/sitemap-image/1.1}loc").text = image
            ET.SubElement(image_node, "{http://www.google.com/schemas/sitemap-image/1.1}caption").text = page_title(text)
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    tree.write(ROOT / "sitemap.xml", encoding="utf-8", xml_declaration=True)


def cdata(value: str) -> str:
    return "<![CDATA[" + value.replace("]]>", "]]]]><![CDATA[>") + "]]>"


def absolutize_fragment(fragment: BeautifulSoup, base_url: str) -> str:
    for tag in fragment.find_all(href=True):
        tag["href"] = clean_absolute_site_url(urljoin(base_url, tag["href"]))
    for tag in fragment.find_all(src=True):
        tag["src"] = clean_absolute_site_url(urljoin(base_url, tag["src"]))
    return "".join(str(child) for child in fragment.contents).strip()


def rss_items(english: bool) -> list[dict]:
    directory = ROOT / ("en/insights" if english else "insights")
    items = []
    for path in sorted(directory.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        data = article_jsonld(text)
        if not data:
            continue
        canonical = canonical_from_html(text)
        soup = BeautifulSoup(text, "lxml")
        author_data = data.get("author") if isinstance(data.get("author"), dict) else {}
        publisher_data = data.get("publisher") if isinstance(data.get("publisher"), dict) else {}
        author = str(author_data.get("name") or office_entities(english)[1]["name"])
        publisher = str(publisher_data.get("name") or ("LAW OFFICE NOAH" if english else "법률사무소 노아"))
        meta_spans = soup.select(".ni-article-meta span")
        category = str(
            data.get("articleSection")
            or (meta_spans[1].get_text(" ", strip=True) if len(meta_spans) >= 2 else "")
            or ("Legal Insights" if english else "법률 인사이트")
        )
        body = soup.select_one("article.ni-body")
        if body is None:
            continue
        for selector in (".ni-report-actions", ".ni-disclaimer"):
            for node in body.select(selector):
                node.decompose()
        image = og_image(text)
        body_html = absolutize_fragment(body, canonical)
        title = str(data.get("headline") or page_title(text))
        if image:
            body_html = f'<p><img src="{html.escape(image, quote=True)}" alt="{html.escape(title, quote=True)}"/></p>' + body_html
        published = str(data.get("datePublished") or data.get("dateModified") or "")[:10]
        modified = str(data.get("dateModified") or data.get("datePublished") or "")[:10]
        try:
            pub_dt = datetime.combine(datetime.fromisoformat(published).date(), time(9, 0), tzinfo=KST)
        except Exception:
            pub_dt = datetime.now(KST)
        try:
            mod_dt = datetime.combine(datetime.fromisoformat(modified).date(), time(9, 0), tzinfo=KST)
        except Exception:
            mod_dt = pub_dt
        items.append({
            "title": title,
            "link": canonical,
            "body": body_html,
            "image": image,
            "author": author,
            "publisher": publisher,
            "category": category,
            "published": pub_dt,
            "modified": mod_dt,
        })
    items.sort(key=lambda item: (item["modified"], item["published"]), reverse=True)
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
    language = "en" if english else "ko-KR"
    last_build = max((item["modified"] for item in items), default=datetime.now(KST))
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:media="http://search.yahoo.com/mrss/" xmlns:dc="http://purl.org/dc/elements/1.1/">',
        '<channel>',
        f'<title>{html.escape(title)}</title>',
        f'<link>{html.escape(channel_url)}</link>',
        f'<description>{html.escape(description)}</description>',
        f'<language>{language}</language>',
        f'<atom:link href="{html.escape(feed_url)}" rel="self" type="application/rss+xml"/>',
        f'<lastBuildDate>{format_datetime(last_build)}</lastBuildDate>',
        '<image>',
        f'<url>{BASE}/assets/logo-burgundy-horizontal.png</url>',
        f'<title>{html.escape(title)}</title>',
        f'<link>{html.escape(channel_url)}</link>',
        '</image>',
    ]
    for item in items:
        parts.extend([
            '<item>',
            f'<title>{html.escape(item["title"])}</title>',
            f'<link>{html.escape(item["link"])}</link>',
            f'<guid isPermaLink="true">{html.escape(item["link"])}</guid>',
            f'<pubDate>{format_datetime(item["published"])}</pubDate>',
            f'<dc:date>{item["modified"].isoformat()}</dc:date>',
            f'<dc:creator>{html.escape(item["author"])}</dc:creator>',
            f'<dc:publisher>{html.escape(item["publisher"])}</dc:publisher>',
            f'<category>{html.escape(item["category"])}</category>',
            f'<description>{cdata(item["body"])}</description>',
            f'<content:encoded>{cdata(item["body"])}</content:encoded>',
        ])
        if item["image"]:
            escaped = html.escape(item["image"], quote=True)
            mime = "image/webp" if item["image"].lower().endswith(".webp") else "image/jpeg"
            parts.extend([
                f'<media:content url="{escaped}" medium="image" type="{mime}"/>',
                f'<media:thumbnail url="{escaped}"/>',
                f'<media:title>{html.escape(item["title"])}</media:title>',
            ])
        parts.append('</item>')
    parts.extend(['</channel>', '</rss>', ''])
    target = ROOT / ("en/rss.xml" if english else "rss.xml")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("\n".join(parts), encoding="utf-8")


def validate(releases=None) -> None:
    issues = []
    files = [path for path in all_html_files() if canonical_url(path)]
    available = {relpath(path) for path in all_html_files()}
    if releases is None:
        releases = intl.load_insights(ROOT)
    clusters = intl.groups(available, releases)
    canonicals = []
    for path in files:
        rel = relpath(path)
        text = path.read_text(encoding="utf-8")
        expected = canonical_url(path)
        actual = canonical_from_html(text)
        canonicals.append(actual)
        if actual != expected:
            issues.append(f"canonical mismatch: {rel} -> {actual} expected {expected}")
        soup = BeautifulSoup(text, "lxml")
        if rel in {"index.html", "en/index.html", "attorney.html", "en/attorney.html", "contact.html", "en/contact.html"}:
            office, person = office_entities(is_english(path))
            nodes = [node for data in jsonld_objects(text) for node in data.get("@graph", [])]
            if office not in nodes or person not in nodes:
                issues.append(f"missing or inconsistent office or attorney data: {rel}")
            phone = "tel:" + office["telephone"].replace("-", "")
            if not soup.find("a", href=phone):
                issues.append(f"missing office telephone link: {rel}")
            if path.name == "contact.html" and not soup.find("a", href=office["hasMap"]):
                issues.append(f"missing office map link: {rel}")
        for tag in soup.find_all(href=True):
            href = tag.get("href", "").strip()
            if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
                continue
            parsed = urlparse(urljoin(actual, href))
            if parsed.netloc in {"lawnoah.com", "www.lawnoah.com"} and parsed.path.endswith(".html"):
                issues.append(f"internal .html link: {rel} -> {href}")
        lang, route = intl.split_rel(rel)
        expected_links = intl.alternates(clusters[rel])
        links = hreflangs_from_html(text)
        if len(links) != len(expected_links) or dict(links) != expected_links:
            issues.append(f"hreflang mismatch: {rel}")
        feed = intl.local_url(lang, "rss.xml")
        should_feed = lang not in intl.LANGS or bool(releases[lang])
        discovery = [node["href"] for node in soup.select('link[type="application/rss+xml"]')]
        if discovery != ([BASE + feed] if should_feed else []) or (ROOT / feed[1:]).exists() != should_feed:
            issues.append(f"Invalid RSS availability: {rel}")
        if soup.html.get("lang") != intl.CODES[lang] or len(soup.select(".ln-language a")) != 2*len(intl.CODES):
            issues.append(f"Invalid language or controls: {rel}")
    if len(canonicals) != len(set(canonicals)):
        issues.append("duplicate canonical URLs")

    sitemap = ET.parse(ROOT / "sitemap.xml").getroot()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    sitemap_urls = [node.text for node in sitemap.findall("sm:url/sm:loc", ns)]
    if set(sitemap_urls) != set(canonicals):
        issues.append(f"sitemap mismatch missing={set(canonicals)-set(sitemap_urls)} extra={set(sitemap_urls)-set(canonicals)}")

    manifest = json.loads((ROOT / ".insights-manifest.json").read_text(encoding="utf-8"))
    expected_manifest = sorted(
        relpath(path) for path in all_html_files()
        if is_insight(relpath(path))
    )
    if manifest.get("paths") != expected_manifest:
        issues.append("Insight manifest is not synchronized")

    media_ns = {"media": "http://search.yahoo.com/mrss/"}
    for feed in (ROOT / "rss.xml", ROOT / "en/rss.xml", *(ROOT / lang / "rss.xml" for lang in intl.LANGS if releases[lang])):
        if feed.stat().st_size >= 10 * 1024 * 1024:
            issues.append(f"RSS exceeds 10MB: {feed}")
        root = ET.parse(feed).getroot()
        if root.tag != "rss" or root.get("version") != "2.0":
            issues.append(f"invalid RSS 2.0 root: {feed}")
        items = root.findall("./channel/item")
        if not items:
            issues.append(f"RSS has no items: {feed}")
        for item in items:
            link = (item.findtext("link") or "").strip()
            guid = (item.findtext("guid") or "").strip()
            description = item.findtext("description") or ""
            if urlparse(link).netloc != "lawnoah.com" or link.endswith(".html"):
                issues.append(f"RSS noncanonical URL: {feed} {link}")
            if guid != link:
                issues.append(f"RSS GUID mismatch: {feed} {link}")
            if len(description) < 500 and feed.parent.name not in intl.LANGS:
                issues.append(f"RSS lacks full body: {feed} {link}")
            if item.find("media:content", media_ns) is None:
                issues.append(f"RSS image missing: {feed} {link}")
            creator = (item.findtext("{http://purl.org/dc/elements/1.1/}creator") or "").strip()
            publisher = (item.findtext("{http://purl.org/dc/elements/1.1/}publisher") or "").strip()
            category = (item.findtext("category") or "").strip()
            if not creator:
                issues.append(f"RSS creator missing: {feed} {link}")
            if not publisher:
                issues.append(f"RSS publisher missing: {feed} {link}")
            if not category:
                issues.append(f"RSS category missing: {feed} {link}")
            for required in ("title", "link", "guid", "pubDate", "description"):
                if not (item.findtext(required) or "").strip():
                    issues.append(f"RSS missing {required}: {feed} {link}")
    if issues:
        raise SystemExit("\n".join(issues))
    print(json.dumps({
        "validation": "PASS",
        "canonical_urls": len(canonicals),
        "rss_items_ko": len(rss_items(False)),
        "rss_items_en": len(rss_items(True)),
        "sitemap_urls": len(sitemap_urls),
    }, ensure_ascii=False, indent=2))


def render_media(items) -> None:
    pages = [p for p in all_html_files() if canonical_url(p) or p.name == '404.html']
    media_site.build(ROOT, pages, items)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--normalize", action="store_true")
    args = parser.parse_args()
    if args.normalize:
        from insight_archive import legacy as refresh_archive
        releases = intl.load_insights(ROOT)
        items = media_site.load(ROOT)
        refresh_archive(ROOT,releases)
        legacy = [relpath(f) for f in all_html_files() if canonical_url(f) and intl.split_rel(relpath(f))[0] not in intl.LANGS]
        normalize_html(intl.render_editions(ROOT, office_entities, legacy, releases))
        render_media(items)
    build_manifest()
    build_sitemap()
    build_rss(False)
    build_rss(True)
    validate(releases if args.normalize else None)


if __name__ == "__main__":
    main()
