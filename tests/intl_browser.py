"""Offline responsive and interaction smoke tests. No mail or analytics requests leave Chromium.

Install Playwright and Chromium once. From the project root, run:
  python tests/intl_browser.py --screens /tmp/noah-screens
  python tests/intl_browser.py --media-only --widths 320 390 820 821 1024 1440
A preinstalled binary can be selected with --chromium /path/to/chrome.
"""
from argparse import ArgumentParser
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
import json
import mimetypes

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://noah.test"
LANGS = {"ko": "한국어", "en": "English", "ja": "日本語", "de": "Deutsch", "zh-cn": "简体中文"}
COMMON = ("", "practice", "attorney", "contact", "privacy", "disclaimer", "note")
HAS_MEDIA = (ROOT / "media.html").is_file()
if HAS_MEDIA:
    COMMON += ("media",)
CSP = next(h.strip().split(": ", 1)[1] for h in (ROOT / "_headers").read_text().splitlines()
           if h.strip().startswith("Content-Security-Policy: "))
LAYOUT = """
() => {
  const w = window.innerWidth;
  const overflow = document.documentElement.scrollWidth - w;
  const nav = Array.from(document.querySelectorAll(
    '.sidebar nav a,.sidebar .brand,.sidebar .side-bottom,.mobile-header>.brand,.mobile-menu-button,.mobile-header>details'
  )).filter(el => el.offsetWidth).map(el=>el.getBoundingClientRect()).sort((a,b)=>a.left-b.left);
  const issues = [];
  if (overflow > 1) issues.push('page overflows by ' + overflow);
  if (nav.some((el,i) => el.right > w + 1 || el.left < -1 ||
       (i && nav[i-1].right > el.left + 1 && nav[i-1].bottom > el.top && nav[i-1].top < el.bottom)))
    issues.push('navigation overlaps');
  for (const el of document.querySelectorAll('main h1,main h2,main p,main a,main label,.footer p,.press-data,.press-title,.press-actions,.press-nav')) {
    if (el.clientWidth && !el.closest('table') &&
        (el.scrollWidth - el.clientWidth > 2 || el.getBoundingClientRect().right > w+2))
      issues.push('clipped ' + el.tagName + ': ' + el.innerText.slice(0, 38));
  }
  if (document.body.innerText.includes('�')) issues.push('character decoding');
  return issues;
}
"""


def path_for(lang, page):
    return ("/" if lang == "ko" else f"/{lang}/") + page


def check_language(page, lang, route, target, screen):
    menu = page.locator(".ln-language:visible")
    assert menu.count() == 1, "expected one usable language switch"
    menu.locator("summary").click()
    links = menu.locator("a")
    entries = links.evaluate_all("""els => els.map(a=>[a.innerText.trim(),a.pathname,
        a.getBoundingClientRect().right <= window.innerWidth+1 && a.getBoundingClientRect().left>=-1])""")
    assert len(entries) == len(LANGS) and all(v for _, _, v in entries), entries
    choices = dict((label, href) for label, href, _ in entries)
    assert set(choices) == set(LANGS.values()), entries
    if route in COMMON:
        assert all(choices[title] == path_for(code, route) for code, title in LANGS.items()), entries
    elif route.startswith("practice/"):
        for code, title in LANGS.items():
            exists = (ROOT / ("" if code == "ko" else code) / (route + ".html")).is_file()
            assert choices[title] == path_for(code, route if exists else "practice"), entries
    elif route == "about":
        assert all(choices[LANGS[code]] == path_for(code, route) for code in LANGS), entries
    if screen:
        page.screenshot(path=screen, animations="disabled")
    label = LANGS[target]
    menu.get_by_text(label, exact=True).click()
    page.wait_for_url(lambda url: urlsplit(url).path == choices[label])
    assert page.locator("html").get_attribute("lang").lower().startswith(target)
    assert page.locator("h1").is_visible()


def check_form(page, lang, calls):
    # Use browser validation first, then a simulated API error and success.
    form = page.locator("#contactForm")
    form.locator('[name=name]').fill("UI Test")
    form.locator('[name=email]').fill("ui@example.test")
    form.locator('[name=matter]').select_option(index=1)
    msg = "Synthetic browser test"
    form.locator('[name=message]').fill(msg)
    assert page.locator("#messageCount").inner_text() == str(len(msg))
    button = form.locator('button[type=submit]')
    form.locator('[name=consentPrivacy]').check()
    button.click()
    assert not calls and not form.evaluate("el => el.checkValidity()")
    form.locator('[name=consentTransfer]').check()
    button.click()
    page.locator("#formStatus.error").wait_for()
    assert len(calls) == 1 and calls[0]["lang"].lower() == lang
    assert calls[0]["consentPrivacy"] is True and calls[0]["consentTransfer"] is True
    assert form.locator('[name=message]').input_value() == msg
    button.click()
    page.locator("#formStatus.success").wait_for()
    assert len(calls) == 2 and page.locator("#messageCount").inner_text() == "0"
    assert form.locator('[name=message]').input_value() == ""
    assert button.is_enabled()
    if lang not in ("ko", "en"):
        copy = json.loads((ROOT / "locales" / f"{lang}.json").read_text())["contact"]
        assert page.locator("#formStatus").inner_text() == copy["success"]


def check_media(page, lang, mobile, counts, screen):
    """Click both home entry points. Keep third-party links offline."""
    labels = json.loads((ROOT / "locales/media.json").read_text(encoding="utf-8"))[lang]
    home, media = path_for(lang, ""), path_for(lang, "media")
    assert page.locator("#press-heading").inner_text().strip() == labels["title"]
    assert page.locator(".press-bar a").get_attribute("href") == media
    teasers = page.locator(".press-home .press-teaser")
    latest = teasers.evaluate_all("""els => els.map(a=>[a.getAttribute('href'),
      a.querySelector('.press-title').textContent, a.querySelector('time').dateTime])""")
    assert 0 < len(latest) <= 3, latest
    if screen:
        page.locator(".press-home").screenshot(path=screen, animations="disabled")
    if mobile:
        page.locator(".mobile-menu-button").click()
    nav = page.locator(".mobile-nav .press-nav" if mobile else ".sidebar .press-nav")
    assert nav.is_visible() and nav.get_attribute("href") == media
    assert nav.text_content().strip() == labels["title"]
    nav.click()
    page.wait_for_url(ORIGIN + media)
    assert page.locator(".press-list h1").inner_text().strip() == labels["title"]
    assert page.locator('.press-nav[aria-current="page"]').count() == 2
    assert page.locator(".press-crumb a").get_attribute("href") == home
    credits = page.locator(".press-credit a")
    assert credits.count() == 2
    assert credits.nth(0).get_attribute("href") == home
    assert credits.nth(1).get_attribute("href") == path_for(lang, "attorney")
    counts["media menu clicks"] += 1

    graph = json.loads(page.locator('script[type="application/ld+json"]').text_content())["@graph"]
    entries = next(x for x in graph if x["@type"] == "CollectionPage")["mainEntity"]["itemListElement"]
    cards = page.locator(".press-entry")
    assert cards.count() == len(entries) and len(latest) == min(3, len(entries))
    seen, related = set(), None
    for idx, entry in enumerate(entries):
        card = cards.nth(idx)
        key = card.get_attribute("id")
        assert key and key not in seen, key
        seen.add(key)
        headline = card.locator("h2").text_content()
        assert headline == entry["name"] and card.locator(".press-summary").inner_text().strip()
        if idx < len(latest):
            assert latest[idx] == [media + "#" + key, headline, card.locator("time").get_attribute("datetime")]
        kind = card.locator(".press-kind").inner_text()
        assert labels["types"][card.get_attribute("data-type")] in kind
        source = card.locator(".press-source")
        assert source.is_visible() and source.get_attribute("href") == entry["url"]
        url = urlsplit(entry["url"])
        assert url.scheme == "https" and url.hostname and url.hostname != "lawnoah.com"
        assert not url.hostname.endswith(".lawnoah.com")
        assert {"noopener", "noreferrer"} <= set((source.get_attribute("rel") or "").split())
        foreign = source.get_attribute("hreflang").lower() != lang
        assert foreign == (labels["translation"] in kind)
        assert card.locator(".press-original bdi").count() == int(foreign)
        counts["media source links"] += 1
        link = card.locator(".press-actions a:not(.press-source)")
        if card.get_attribute("data-type") == "citation" or link.count():
            path = link.get_attribute("href")
            assert link.is_visible() and path.startswith(path_for(lang, "insights/")), path
            assert (ROOT / (path[1:] + ".html")).is_file(), path
            if related is None:
                related = (idx, path)
            counts["media related links"] += 1

    page.locator(".press-crumb a").click()
    page.wait_for_url(ORIGIN + home)
    teasers.first.click()
    page.wait_for_url(ORIGIN + latest[0][0])
    assert page.locator(".press-entry:target").is_visible()
    counts["media teaser clicks"] += 1
    if related:
        idx, path = related
        cards.nth(idx).locator(".press-actions a:not(.press-source)").click()
        page.wait_for_url(ORIGIN + path)
        assert page.locator("h1").is_visible()
        assert page.locator("html").get_attribute("lang").lower() == lang
        counts["media related clicks"] += 1


def run(browser, width, screens, counts, failures, media_only=False):
    mobile = width <= 820
    context = browser.new_context(viewport={"width": width, "height": 850}, is_mobile=mobile,
                                  has_touch=mobile, service_workers="block", locale="en-US")
    calls, errors = [], []

    def serve(route):
        req = route.request
        url = urlsplit(req.url)
        if url.hostname != "noah.test":  # Maps and any third-party requests are never sent.
            return route.abort()
        if url.path == "/api/contact" and req.method == "POST":
            calls.append(req.post_data_json)
            if len(calls) == 1:
                return route.fulfill(status=400, json={"error": "Invalid form session"})
            return route.fulfill(json={"ok": True})
        if req.method != "GET":
            return route.abort()
        name = url.path.lstrip("/")
        if not name or name.endswith("/"):
            name += "index.html"
        elif "." not in name.rsplit("/", 1)[-1]:
            name += ".html"
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or not path.is_file():
            errors.append(f"missing {name}")
            return route.fulfill(status=404, body="not found")
        content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        return route.fulfill(path=path, content_type=content_type + "; charset=utf-8",
                             headers={"Content-Security-Policy": CSP})

    context.route("**/*", serve)
    page = context.new_page()
    page.set_default_timeout(4000)
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    for idx, lang in enumerate(LANGS):
        prefix = ROOT if lang == "ko" else ROOT / lang
        articles = sorted((prefix / "insights").glob("*.html"))
        routes = list(COMMON)
        if (prefix / "about.html").is_file():
            routes.append("about")
        routes += [f"practice/{f.stem}" for f in sorted((prefix / "practice").glob("*.html"))]
        if articles:
            routes.append("insights/" + articles[-1].stem)
        if media_only:
            routes = ["", "media"]
        for route in routes:
            calls.clear()
            errors.clear()
            url = path_for(lang, route)
            def screen(label):
                if screens and width in (390, 1440):
                    return screens / f"{width}-{lang}-{label.replace('/', '-')}.png"
            try:
                result = page.goto(ORIGIN + url)
                assert result.ok and page.url == ORIGIN + url
                assert page.locator("html").get_attribute("lang").lower().startswith(lang)
                assert page.locator("h1").is_visible()
                issues = page.evaluate(LAYOUT)
                if issues:
                    failures.append((width, url, issues))
                counts["layouts"] += 1
                if screens and screen("home") and route in ("", "contact", "practice", "attorney", "note", "practice/family", "media"):
                    page.screenshot(path=screen(route or "home"), animations="disabled", full_page=route == "media")
                if HAS_MEDIA:
                    assert page.locator(f'a.press-nav[href="{path_for(lang, "media")}"]').count() == 2
                else:
                    assert not page.locator(".press-nav,.press-home").count()
                if mobile and not route:
                    button = page.locator(".mobile-menu-button")
                    button.click()
                    assert page.locator(".mobile-nav").is_visible() and button.get_attribute("aria-expanded") == "true"
                    button.click()
                    assert not page.locator(".mobile-nav").is_visible()
                    counts["mobile menu"] += 1
                if width in (390, 1440) and route == "contact":
                    check_form(page, lang, calls)
                    counts["mock forms"] += 1
                if route in ("", "media") or (width in (390, 1440) and (
                    route in COMMON or route in ("about", "practice/family") or route.startswith("insights/")
                )):
                    target = list(LANGS)[(idx + 1) % len(LANGS)]
                    check_language(page, lang, route, target, screen("menu") if not route else None)
                    counts["language switch"] += 1
                    if route == "media":
                        assert page.locator(".press-entry").count()
                        counts["media language switches"] += 1
                if HAS_MEDIA and not route:
                    page.goto(ORIGIN + url)
                    check_media(page, lang, mobile, counts, screen("press-home"))
                if errors:
                    failures.append((width, url, errors[:3]))
            except Exception as exc:
                failures.append((width, url, str(exc)[:400] or repr(exc)))
    context.close()


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--chromium")
    parser.add_argument("--screens", type=Path)
    parser.add_argument("--media-only", action="store_true", help="Exercise home and media routes only")
    parser.add_argument("--widths", type=int, nargs="+", default=[320, 390, 820, 821, 1024, 1440])
    opts = parser.parse_args()
    if opts.media_only and not HAS_MEDIA:
        parser.error("Render media.html before running --media-only")
    if opts.screens:
        opts.screens.mkdir(exist_ok=True, parents=True)
    counts, failures = Counter(), []
    with sync_playwright() as pw:
        chrome = pw.chromium.launch(executable_path=opts.chromium, args=["--disable-gpu"])
        for width in opts.widths:
            run(chrome, width, opts.screens, counts, failures, opts.media_only)
            print(width, dict(counts), "issues", len(failures), flush=True)
        print(json.dumps({"chromium": chrome.version, "widths": opts.widths, "checked": counts,
                          "failures": failures}, ensure_ascii=False, indent=2))
        chrome.close()
    raise SystemExit(int(bool(failures)))
