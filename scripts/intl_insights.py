"""LAW NOAH translation renderer. Production requires a signed, complete five-edition release."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date, datetime, timedelta, timezone
from email.utils import format_datetime
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET


BASE = "https://lawnoah.com"
KST = timezone(timedelta(hours=9))
LANGS = {"ja": "ja", "de": "de", "zh-cn": "zh-CN"}
AUTHORS = {"ja": "金宝京（キム・ボギョン）", "de": "Bo Gyeong Kim", "zh-cn": "金宝京"}
PER_PAGE = 4
MARK = "<!-- LAW NOAH intl-insights -->"
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
XMLNS = {"atom": "http://www.w3.org/2005/Atom", "dc": "http://purl.org/dc/elements/1.1/",
         "media": "http://search.yahoo.com/mrss/", "content": "http://purl.org/rss/1.0/modules/content/"}


def _check(valid, context):
    if not valid:
        raise ValueError(f"Invalid or unapproved Insight: {context}")


def _unique(pairs):
    data = dict(pairs)
    _check(len(pairs) == len(data), "duplicate JSON keys")
    return data


def _read(path, *, limit=512_000):
    _check(path.is_file() and not path.is_symlink(), path)
    data = path.read_bytes()
    _check(0 < len(data) <= limit, path)
    return json.loads(data.decode("utf-8"), object_pairs_hook=_unique)


def _fields(data, required, optional=()):
    _check(isinstance(data, dict) and set(required) <= data.keys() <= set(required) | set(optional),
           f"required fields {required}, optional fields {optional}")


def _text(value, field):
    _check(isinstance(value, str) and value.strip() and not re.search(
        r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff\ufffd]", value), field)


def _date(value):
    _check(isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value), "date")
    result = date.fromisoformat(value)
    _check(result <= datetime.now(KST).date(), "future publication or approval")
    return result


def _source(path: Path, language: str) -> dict:
    a = _read(path)
    _fields(a, ("slug", "language", "title", "summary", "category", "date", "sections", "sources"),
            ("translation", "modified"))
    for key in ("slug", "language", "title", "summary", "category"):
        _text(a[key], key)
    _check(language in LANGS and a["language"] == language, "locale mismatch")
    _check(a["slug"] == path.stem, "slug and filename must match")
    for key in ("slug", "translation"):
        if key in a:
            _check(isinstance(a[key], str) and len(a[key]) <= 120 and SLUG.fullmatch(a[key])
                   and a[key] not in ("index", "topics"), key)
    a.setdefault("modified", a["date"])
    _check(_date(a["date"]) <= _date(a["modified"]), "modified before publication")
    for key in ("sections", "sources"):
        _check(isinstance(a[key], list) and a[key], key)
    for section in a["sections"]:
        _fields(section, ("heading", "paragraphs"))
        _text(section["heading"], "heading")
        _check(isinstance(section["paragraphs"], list) and section["paragraphs"], "paragraphs")
        for paragraph in section["paragraphs"]:
            _text(paragraph, "paragraph")
    for row in a["sources"]:
        _fields(row, ("label", "url"))
        _text(row["label"], "label")
        _text(row["url"], "url")
        parsed = urlsplit(row["url"])
        _check(parsed.scheme == "https" and parsed.hostname and parsed.username is None and
               parsed.password is None and parsed.port in (None, 443) and
               not re.search(r'[\s\x00-\x1f<>"\\]|jsessionid|utm_source=chatgpt', row["url"], re.I),
               "expected a public HTTPS source URL without a session ID")
    return a


def digest(article: dict) -> str:
    # Includes language, slug, dates, translation linkage, text, and ordered citations.
    raw = json.dumps(article, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def load_insights(root: Path) -> dict[str, list[dict]]:
    from insight_release import MANIFEST, published
    if (root/MANIFEST).is_file():
        return published(root)
    folder = root / ".github" / "insights"
    if (root/'scripts'/'insight_release.py').exists() and (root/'insights').is_dir():
        raise ValueError("A production repository requires the five-edition publication registry")
    editions = {code: [] for code in LANGS}
    _check(not folder.is_symlink() and not folder.parent.is_symlink(), folder)
    if not folder.exists():
        return editions
    for directory in folder.iterdir():
        code = directory.name
        _check(code in LANGS and directory.is_dir() and not directory.is_symlink(), directory)
        files = set(directory.iterdir())
        translations = set()
        for path in sorted(directory.glob("*.json")):
            if path.name.endswith(".approval.json"):
                continue
            a = _source(path, code)
            attestation = path.with_suffix(".approval.json")
            approval = _read(attestation)
            _fields(approval, ("approvedBy", "approvedOn", "sha256"))
            _date(approval["approvedOn"])
            _check(approval["approvedBy"] == "김보경" and approval["sha256"] == digest(a), attestation)
            if "translation" in a:
                _check(a["translation"] not in translations, "duplicate translation in one language")
                translations.add(a["translation"])
            editions[code].append(a)
            files.difference_update((path, attestation))
        _check(not files, f"orphan approval or unknown source file(s) in {directory}")
        editions[code].sort(key=lambda a: (a["date"], a["slug"]), reverse=True)
    return editions


def _body(a, labels):
    if "rich" in a:
        return a["rich"]
    chunks = []
    for i, section in enumerate(a["sections"], 1):
        chunks.append(f'<h2 id="section-{i}">{escape(section["heading"])}</h2>')
        chunks.extend(f'<p>{escape(p)}</p>' for p in section["paragraphs"])
    chunks.append(f'<h2 id="sources">{escape(labels["sources"])}</h2><ol class="ni-sources">')
    for row in a["sources"]:
        chunks.append(f'<li><a href="{escape(row["url"])}" rel="noopener noreferrer">{escape(row["label"])}</a></li>')
    return "\n".join(chunks) + "</ol>"


def _article(a, labels):
    lang = a["language"]
    sections = "".join(f'<li><a href="#section-{i}">{escape(s["heading"])}</a></li>'
                       for i, s in enumerate(a.get("sections", []), 1))
    t = {k: escape(v) for k, v in labels.items()}
    category, origin, published = escape(a["category"]), "", ""
    if "rich" in a:
        from insight_archive import controls
        from insight_corpus import label
        category, origin, published = controls(lang,a,labels)
        sections = "".join(f'<li><a href="#{escape(anchor)}">{escape(name)}</a></li>'
                           for anchor,name in a["toc"])
        published = f'<span>{label(lang,"scope")}</span>' + published
    else:
        sections += f'<li><a href="#sources">{t["sources"]}</a></li>'
    return f'''<header class="ni-article-head">
<ol class="ni-breadcrumb"><li><a href="/{lang}/">{t["home"]}</a></li><li><a href="/{lang}/note">{t["note"]}</a></li><li>{category}</li></ol>
<div class="ni-article-meta"><span>LAW NOAH INSIGHTS</span>{published}<time datetime="{a["date"]}">{a["date"]}</time></div>
<h1>{escape(a["title"])}</h1><p class="ni-article-summary">{a.get("summaryHtml",escape(a["summary"]))}</p>
<div class="ni-author-line"><span>{t["by"]} <a href="/{lang}/attorney">{AUTHORS[lang]}</a></span>
{origin}<span>{t["updated"]} <time datetime="{a["modified"]}">{a["modified"]}</time></span></div></header>
<div class="ni-layout"><details class="ni-toc" open><summary>{t["contents"]}</summary>
<nav aria-label="{t["contents"]}"><ol>{sections}</ol></nav></details>
<article class="ni-body">{_body(a, labels)}
<div class="ni-article-bottom"><a href="/{lang}/note">← {t["note"]}</a><a href="/{lang}/disclaimer">{t["disclaimer"]}</a></div></article></div>'''


def _page(n):
    return "note" if n == 1 else f"note-page-{n}"


def _listing(lang, copy, articles, page, pages, topic=None):
    n = {k: escape(v) for k, v in copy["note"].items()}
    t = {k: escape(v) for k, v in copy["nav"].items()}
    lead = f'<section class="ni-hero"><span class="ni-eyebrow">LAW NOAH INSIGHTS</span><h1>{n["title"]}</h1><p class="ni-deck">{n["lead"]}</p></section>'
    if not articles:
        return lead + f'''<section class="ni-list"><div class="ni-empty"><span class="ni-empty-mark" aria-hidden="true">§</span>
<div><h2>{n["empty"]}</h2><p>{n["readOther"]}</p><div class="ni-filters">
<a lang="ko" href="/note">한국어 →</a><a lang="en" href="/en/note">English →</a></div></div></div></section>'''
    tools = ""
    if "rich" in articles[0]:
        from insight_archive import filters, TOPIC
        tools = filters(lang, topic, articles, t["topics"])
        if topic:
            t["note"] = escape(TOPIC[topic][lang])
            articles = [a for a in articles if a["topic"]==topic]
    start = (page - 1) * PER_PAGE
    cards = []
    for i, a in enumerate(articles if topic else articles[start:start + PER_PAGE], start + 1):
        cards.append(f'''<a class="ni-card" href="/{lang}/insights/{a["slug"]}">
<div class="ni-card-meta"><span>{escape(a["category"])}</span><time datetime="{a["date"]}">{a["date"]}</time></div>
<h3>{escape(a["title"])}</h3><p>{escape(a["summary"])}</p>
<div class="ni-card-footer"><span>{t["read"]} →</span><span class="ni-card-number">{i:02d}</span></div></a>''')
    pager = ""
    if pages > 1:
        prev = f'<a rel="prev" href="/{lang}/{_page(page-1)}">← {t["previous"]}</a>' if page > 1 else ""
        nxt = f'<a rel="next" href="/{lang}/{_page(page+1)}">{t["next"]} →</a>' if page < pages else ""
        pager = f'<nav class="ni-pager" aria-label="{t["page"]}">{prev}<span>{page} / {pages}</span>{nxt}</nav>'
    return lead + f'''<section class="ni-list"><div class="ni-list-head"><h2>{t["note"]}</h2>
<a href="/{lang}/rss.xml">{t["rss"]}</a></div>{tools}<div class="ni-cards">{"".join(cards)}</div>{pager}</section>'''


def _feed(lang, copy, articles):
    def iso(day):
        return datetime.fromisoformat(day).replace(tzinfo=KST)

    root = ET.Element("rss", {"version": "2.0", **{f"xmlns:{k}": v for k, v in XMLNS.items()}})
    channel = ET.SubElement(root, "channel")
    title = "LAW NOAH · " + copy["note"]["title"]
    link = f"{BASE}/{lang}/note"
    for tag, value in (("title", title), ("description", copy["note"]["lead"]), ("link", link),
                       ("language", LANGS[lang]), ("lastBuildDate", format_datetime(max(iso(a["modified"]) for a in articles)))):
        ET.SubElement(channel, tag).text = value
    ET.SubElement(channel, "atom:link", href=f"{BASE}/{lang}/rss.xml", rel="self", type="application/rss+xml")
    image = ET.SubElement(channel, "image")
    for tag, value in (("url", BASE + "/assets/logo-burgundy-horizontal.png"), ("title", title), ("link", link)):
        ET.SubElement(image, tag).text = value
    for a in articles[:30]:
        address = f'{BASE}/{lang}/insights/{a["slug"]}'
        item = ET.SubElement(channel, "item")
        body = (f'<p><img src="{BASE}/assets/hero-profile.jpg" alt="{escape(a["title"])}"/></p>'
                f'<p>{a.get("summaryHtml",escape(a["summary"]))}</p>' + _body(a, copy["nav"]))
        if 'rich' in a:
            from insight_corpus import abs_content
            body = abs_content(body, address)
        for tag, value in (("title", a["title"]), ("link", address), ("category", a["category"]),
                           ("pubDate", format_datetime(iso(a["date"]))), ("dc:date", iso(a["modified"]).isoformat()),
                           ("dc:creator", AUTHORS[lang]), ("dc:publisher", "LAW NOAH"),
                           ("description", body), ("content:encoded", body)):
            ET.SubElement(item, tag).text = value
        ET.SubElement(item, "guid", isPermaLink="true").text = address
        ET.SubElement(item, "media:content", url=BASE + "/assets/hero-profile.jpg", medium="image", type="image/jpeg")
    ET.indent(root)
    output = '<?xml version="1.0" encoding="UTF-8"?>\n' + MARK + "\n" + ET.tostring(root, encoding="unicode") + "\n"
    _check(len(output.encode()) < 10 * 1024 * 1024, "RSS exceeds limit")
    return output


def build_insights(root: Path, language: str, copy: dict, articles: list, render) -> None:
    """Only consume the release set returned by load_insights, never raw drafts."""
    _check(language in LANGS and articles == load_insights(root)[language], "changed or unapproved release set")
    _render_insights(root,language,copy,articles,render)


def _render_insights(root, language, copy, articles, render, buffer=None):
    """Render the loaded release set, also used by the isolated offline preview."""
    base = root / language
    _check(not base.is_symlink() and not (base / "insights").is_symlink(), base)
    paths = {base / "note.html", base / "rss.xml", *base.glob("note-page-*.html"),
             *base.glob("insights/*.html"), *base.glob("insights/topics/*.html")}
    _check(not (base/"insights"/"topics").is_symlink(),base)
    for path in paths:
        _check(not path.is_symlink() and (not path.exists() or MARK in path.read_text(encoding="utf-8")), path)
    outputs = {}
    pages = max(1, (len(articles) + PER_PAGE - 1) // PER_PAGE)
    for page in range(1, pages + 1):
        route = _page(page)
        title, description = copy["meta"]["note"]
        if page > 1:
            title += f' · {copy["nav"]["page"]} {page}'
            description = title + " — " + description
        body = _listing(language, copy, articles, page, pages)
        outputs[base / (route + ".html")] = render(route, title, description, MARK + body)
    if articles and "rich" in articles[0]:
        from insight_archive import TOPIC, related
        for key in TOPIC:
            if any(a['topic']==key for a in articles):
                route="insights/topics/"+key
                title=TOPIC[key][language]+" · "+copy["note"]["title"]
                content=_listing(language,copy,articles,1,1,key)
                outputs[base/(route+".html")]=render(route,title,title+" — "+copy["note"]["lead"],MARK+content)
    for a in articles:
        route = "insights/" + a["slug"]
        links=related(language,articles,a,copy["services"]) if 'rich' in a else ''
        outputs[base / (route + ".html")] = render(route, a["title"], a["summary"],
                                                  MARK + _article(a, copy["nav"]) + links, article=a)
    if articles:
        outputs[base / "rss.xml"] = _feed(language, copy, articles)
    for target, text in outputs.items():
        if buffer is not None:
            buffer[target]=text
        else:
            from insight_release import write
            write(target,text)
    for stale in paths - outputs.keys():
        stale.unlink(missing_ok=True)


def main():
    cli = argparse.ArgumentParser(description="Review one unpublished local source. No approval is generated.")
    cli.add_argument("language", choices=LANGS)
    cli.add_argument("source", type=Path)
    cli.add_argument("--preview", type=Path, help="New HTML file outside the website")
    args = cli.parse_args()
    article = _source(args.source, args.language)
    root = Path(__file__).resolve().parents[1]
    _check(not args.source.resolve().is_relative_to(root), "keep drafts outside the public repository")
    if args.preview:
        _check(not args.preview.resolve().is_relative_to(root), "preview must be outside the public repository")
        copy = _read(root / "locales" / f"{args.language}.json")
        css = (root / "assets" / "insights.css").read_text(encoding="utf-8")
        with args.preview.open("x", encoding="utf-8") as preview:
            preview.write(f'<!doctype html><html lang="{LANGS[args.language]}"><head><meta charset="utf-8">'
                          f'<meta name="robots" content="noindex,nofollow"><title>{escape(article["title"])}</title>'
                          f'<style>{css}</style></head><body class="insights-page">'
                          + _article(article, copy["nav"]) + "</body></html>")
    print(f'{args.language}/{article["slug"]} sha256={digest(article)}')


if __name__ == "__main__":
    main()
