"""Render language editions without cloning unapproved Korean reports."""
from __future__ import annotations

import html
import json
import re
from html import escape as esc
from pathlib import Path
from urllib.parse import urlparse

from bs4 import BeautifulSoup

import practice_site

from intl_insights import AUTHORS, BASE, LANGS, _render_insights, load_insights

CODES = {"ko": "ko", "en": "en", **LANGS}
NAMES = {"ko": "한국어", "en": "English", "ja": "日本語", "de": "Deutsch", "zh-cn": "简体中文"}
CAPTION = {"ko": "언어 선택", "en": "Language", "ja": "言語", "de": "Sprache", "zh-cn": "选择语言"}
OG = dict(ko="ko_KR", en="en_US", ja="ja_JP", de="de_DE", **{"zh-cn": "zh_CN"})
PERSON = {"ko": "김보경", "en": "Bo Gyeong Kim", **AUTHORS}
ALIASES = ["김보경", "金寶京", "Bo Gyeong Kim", "キム・ボギョン", "金宝京"]
PRIMARY = ["home", "practice", "attorney", "note", "contact"]
# Keep direct links to the office pages working independently of the main menu.
REGULAR = PRIMARY + ["about", "privacy", "disclaimer"]
INTL_CSS = '<link rel="stylesheet" href="/assets/languages.css?v=1"/>'
MEASURE = '<script src="/assets/noah-metrics.js?v=1" defer></script>'
NAVER_PLACE = "https://map.naver.com/p/entry/place/2043112605"


# The Korean intake list determines both order and the values delivered to the office.
# Practice pages have their own market-specific topics and must not drive these options.
MATTERS = {
    "이혼·가사": {"en": "Divorce and family law", "ja": "離婚・家事事件",
                "de": "Scheidung und Familienrecht", "zh-cn": "离婚与家事"},
    "민사·부동산": {"en": "Civil and real estate matters", "ja": "民事・不動産",
                  "de": "Zivil- und Immobilienrecht", "zh-cn": "民事与房地产"},
    "형사": {"en": "Criminal matters", "ja": "刑事事件", "de": "Strafrecht", "zh-cn": "刑事案件"},
    "학교폭력": {"en": "School violence and bullying", "ja": "学校暴力・いじめ",
               "de": "Gewalt und Mobbing an Schulen", "zh-cn": "校园暴力与欺凌"},
    "상속": {"en": "Inheritance", "ja": "相続", "de": "Erbrecht", "zh-cn": "继承"},
    "노동": {"en": "Employment and labor law", "ja": "労働問題", "de": "Arbeitsrecht", "zh-cn": "劳动法律事务"},
    "기업법무·계약": {"en": "Corporate law and contracts", "ja": "企業法務・契約",
                    "de": "Unternehmensrecht und Verträge", "zh-cn": "企业法务与合同"},
    "행정": {"en": "Administrative law", "ja": "行政事件", "de": "Verwaltungsrecht", "zh-cn": "行政案件"},
    "개인회생": {"en": "Individual rehabilitation", "ja": "韓国の個人回生",
               "de": "Private Schuldensanierung", "zh-cn": "韩国个人债务重整（个人回生）"},
    "개인파산": {"en": "Personal bankruptcy", "ja": "韓国の個人破産",
               "de": "Privatinsolvenz", "zh-cn": "韩国个人破产"},
    "기타": {"en": "Other", "ja": "その他", "de": "Sonstiges", "zh-cn": "其他"},
}


def matter_labels(lang):
    return {key: key if lang == "ko" else labels[lang] for key, labels in MATTERS.items()}


def matter_options(lang):
    return "".join(f'<option value="{esc(value)}">{esc(label)}</option>'
                   for value, label in matter_labels(lang).items())


def prefix(lang):
    return "" if lang == "ko" else "/" + lang


def local_url(lang, route=""):
    return prefix(lang) + "/" + ("" if route in ("home", "index") else route)


def split_rel(rel):
    part, _, rest = rel.partition("/")
    lang, stem = (part, rest) if part in CODES and part != "ko" else ("ko", rel)
    return lang, stem.removesuffix(".html")


def groups(available, releases):
    """Cluster only equivalent destinations. A translation is an explicit editorial choice."""
    mapping = {}
    for lang, articles in releases.items():
        for a in articles:
            key = a.get("translation")
            mapping[(lang, 'insights/' + a['slug'])] = "insights/" + key if key else lang + "/" + a["slug"]
    clusters = {}
    synced = {code for code,items in releases.items() if items and "rich" in items[0]}
    routes = {}
    for rel in sorted(available):
        lang, route = split_rel(rel)
        if route == "404" or not rel.endswith(".html"):
            continue
        # Only synchronized archives have identical page boundaries and topic membership.
        if lang in LANGS and lang not in synced and route.startswith(("insights/", "note-page-")):
            key = mapping.get((lang, route), lang + "/" + route)
        else:
            key = route
        cluster = clusters.setdefault(key, {})
        if lang in cluster:
            raise ValueError(f"Ambiguous translation in {lang}: {key}")
        cluster[lang] = local_url(lang, route)
        routes[rel] = cluster
    return routes


def alternates(cluster):
    if not cluster:
        return {}
    active = {CODES[lang]: BASE + cluster[lang] for lang in CODES if lang in cluster}
    active["x-default"] = next(iter(active.values()))
    return active


def tags(cluster):
    return "\n".join(f'<link rel="alternate" hreflang="{k}" href="{v}"/>' for k, v in alternates(cluster).items())


def fallback(lang, route):
    if route.startswith(("insights/", "note-page-")):
        return local_url(lang, "note")
    if route.startswith("practice/"):
        # No fabricated alternate URLs for areas without a translation.
        return local_url(lang, "practice")
    return local_url(lang)


def picker(lang, route, cluster):
    anchors = []
    for key, name in NAMES.items():
        url = cluster.get(key) or fallback(key, route)
        current = ' aria-current="page"' if key == lang and key in cluster else ""
        anchors.append(f'<a href="{esc(url)}" lang="{CODES[key]}"{current}>{name}</a>')
    return (f'<details class="ln-language"><summary aria-label="{CAPTION[lang]} · {NAMES[lang]}">'
            '<svg aria-hidden="true" width="17" height="17" viewBox="0 0 24 24" stroke="currentColor" '
            'fill="none" stroke-width="1.5"><circle cx="12" cy="12" r="10"/>'
            '<ellipse cx="12" cy="12" rx="4.4" ry="10"/><path d="M2 12h20"/></svg>'
            f'<span>{NAMES[lang]}</span></summary><div>{"".join(anchors)}</div></details>')


def primary_links(lang, route):
    labels = (("홈", "업무분야", "대표변호사", "인사이트", "상담문의")
              if lang == "ko" else ("Home", "Practice", "Attorney", "Insights", "Contact"))
    links = []
    for key, label in zip(PRIMARY, labels, strict=True):
        active = key == route and key != "home"
        attrs = ' aria-current="page" class="active"' if active else ""
        links.append(f'<a href="{local_url(lang, key)}"{attrs}>{label}</a>')
    return "".join(links)


def enhance_legacy(text, rel, cluster):
    """Limit legacy edits to head, header and scripts, retaining article markup byte for byte."""
    lang, route = split_rel(rel)
    if route == 'attorney':
        text = re.sub(r'[ \t]*<section>\s*<h3>(?:언어|Languages)</h3>\s*<ul>.*?</ul>\s*</section>', '', text, flags=re.S)
    if route == 'contact':
        # Keep the Korean and English directions on the same listing as the generated editions.
        text, count = re.subn(r'(<a\b[^>]*\bhref=")https://map\.naver\.com/p/(?:search|entry/place)/[^"]+"',
                              lambda m: m[1] + NAVER_PLACE + '"', text)
        if count != 1:
            raise ValueError(f"Expected one Naver Map link in {rel}")
        # Keep the localized placeholder and replace only the matter choices.
        text, count = re.subn(
            r'(<select\b[^>]*\bname="matter"[^>]*>\s*<option value="">[^<]*</option>).*?(</select>)',
            lambda m: m[1] + matter_options(lang) + m[2], text, flags=re.S)
        if count != 1:
            raise ValueError(f"Expected one matter selector in {rel}")
        # Avoid submitting personal details in the URL if JS fails or is disabled.
        text = re.sub(r'<form\b(?![^>]*\bmethod=)(?=[^>]*\bid="contactForm")',
                      '<form method="post" action="/api/contact"',text)
        if 'class="ln-disclosure"' not in text:
            if lang=='ko':
                brief = '상담 문의를 검토하고 답변하기 위해 이름, 이메일, 상담 분야, 문의 내용과 양식 언어를 수집합니다. 회신한 문의는 사무소의 최종 회신일부터 1년, 회신하지 않은 문의는 접수일부터 30일간 보관합니다. 그 전에라도 개인정보가 불필요해지면 지체 없이 파기합니다.'
                refuse = '동의하지 않으려면 해당 항목을 선택하지 마세요. 하나라도 동의하지 않으면 온라인 신청이 어렵습니다. 전화 문의도 가능합니다.'
                items, transfer = '수집·이용 안내', '국외 이전 대상과 보유기간'
            else:
                brief = 'We use your name, email, type of matter, message and form language to review and respond to your inquiry. Organization, position and country are optional. We keep inquiries we answer for one year from our last reply and unanswered inquiries for 30 days from receipt. We destroy personal information without delay if we no longer need it before then.'
                refuse = ('You can decline either consent by leaving its box unchecked. Both are required to send the form. '
                          'You can also call the office.')
                items, transfer = 'Collection and use', 'Recipients abroad and retention'
            policy = local_url(lang, 'privacy')
            block = (f'<div class="ln-disclosure"><p><strong>{brief}</strong></p><p>{refuse}</p>'
                     f'<a href="{policy}#p2" target="_blank" rel="noopener">{items} ↗</a> · '
                     f'<a href="{policy}#p5" target="_blank" rel="noopener">{transfer} ↗</a></div>')
            text = text.replace('<div class="consent-box">', block+'<div class="consent-box">',1)
        # This is a distribution list. Keep member addresses out of web content and API payloads.
        if 'class="ln-routing"' not in text:
            routing = '상담폼을 제출하면 Resend가 네이버웍스(NAVER WORKS) 그룹 주소인 info@lawnoah.com으로 문의를 발송합니다. 메일은 그룹에 등록된 사무소 구성원의 메일함으로 전달됩니다.' if lang == 'ko' else 'Resend sends your inquiry to info@lawnoah.com, our NAVER WORKS mailing list. Each member of the list receives a copy in their office mailbox.'
            pos = text.index('</p>', text.index('class="ln-disclosure"')) + 4
            text = text[:pos] + f'<p class="ln-routing">{routing}</p>' + text[pos:]
        if 'class="ln-mail-transfer"' not in text:
            notice = {'ko': 'Resend는 상담 메일을 일본 도쿄에서 발송하고, 미국에 메일 본문과 전송 로그를 30일간 보관합니다. 백업 보관기간은 7일입니다.', 'en': 'Resend sends your inquiry from Tokyo, Japan, and stores the email content and delivery logs in the United States for 30 days. It retains backups for 7 days.'}[lang]
            pos = text.index('</p>', text.index('class="ln-routing"')) + 4
            text = text[:pos] + f'<p class="ln-mail-transfer">{notice}</p>' + text[pos:]
    text=text.replace("/assets/insight-editions.css?v=1\"", "/assets/insight-editions.css?v=2\"")
    if route.startswith(("insights/", "note")) and "/assets/insight-editions.css?" not in text:
        text=text.replace("</head>", '<link rel="stylesheet" href="/assets/insight-editions.css?v=2"/>\n</head>', 1)
    control = picker(lang, route, cluster)
    text = text.replace("Bokyung Kim", "Bo Gyeong Kim").replace("Bo-Gyeong Kim", "Bo Gyeong Kim")
    text = re.sub(r'<details class="ln-language">.*?</details>', '', text, flags=re.S)
    text, n = re.subn(r'(<div class="side-bottom">)\s*(?:<div>.*?</div>)?\s*(?=<small>)',
                      lambda m: m[1] + control, text, count=1, flags=re.S)
    if n != 1:
        raise ValueError(f"Missing site navigation {rel}")
    text, n = re.subn(r'(<button\b[^>]*class="mobile-menu-button")', lambda m: control + m[1], text, count=1)
    if n != 1:
        raise ValueError(f"Missing mobile header {rel}")
    # The media decorator re-inserts its link after Insights when the catalogue is active.
    links = primary_links(lang, route)
    for marker in ('aside', 'header'):
        region = 'sidebar' if marker == 'aside' else 'mobile-header'
        pattern = rf'(<{marker}\b[^>]*class="{region}"[^>]*>(?:(?!</{marker}>).)*?<nav\b[^>]*>).*?</nav>'
        text, count = re.subn(pattern, lambda m: m[1] + links + "</nav>", text, count=1, flags=re.S)
        if count != 1:
            raise ValueError(f"Missing {region} navigation in {rel}")
    if INTL_CSS not in text:
        text = text.replace("</head>", INTL_CSS + "\n</head>", 1)
    text = re.sub(r'<script src="/assets/noah-metrics.js[^"]*"[^>]*></script>',MEASURE,text)
    if '/assets/noah-metrics.js' not in text and route != '404':
        text = text.replace("</body>", MEASURE + "\n</body>", 1)
    return re.sub(r'(<script src="(?:\.\./|/)?script\.js)\?v=[0-9.]+', r'\1?v=16.1', text)


def language_copy(root, lang):
    data = json.loads((root / "locales" / (lang + ".json")).read_text(encoding="utf-8"),
                      object_pairs_hook=practice_site.unique)
    practice_site.validate(data, lang)
    if set(data["meta"]) != set(REGULAR):
        raise ValueError("Incomplete translated content " + lang)
    for key in ("privacy", "disclaimer"):
        doc = BeautifulSoup(data[key], "html.parser")
        allowed = {"section","h2","h3","p","div","ol","ul","li","table","thead","tbody","th","tr","td",
                   "b","strong","br","small","em","span","a","address"}
        for node in doc.find_all():
            if node.name not in allowed or set(node.attrs) - {"class","id","href","scope","lang"}:
                raise ValueError(f"Unsupported policy element {lang}: {node.name} {node.attrs}")
            if (node.has_attr("href") and not node["href"].startswith("mailto:")
                    and node["href"] not in {"https://www.cloudflare.com/gdpr/subprocessors/",
                                             "https://resend.com/legal/subprocessors"}):
                raise ValueError("Unexpected policy link")
    return data


def facts(rows):
    return ''.join(f'<li>{esc(v)}</li>' for v in rows)


class Edition:
    def __init__(self, root, lang, copy, articles, entities):
        self.root = root
        self.lang = lang
        self.copy = copy
        self.items = articles
        self.nav = {k: esc(v) for k, v in copy["nav"].items()}
        self.labels = {k: esc(v) for k, v in copy["labels"].items()}
        self.name = PERSON[lang]
        self.office, self.person = entities
        self.person.pop("knowsLanguage", None)
        self.person.update(name=self.name, alternateName=[a for a in ALIASES if a != self.name],
                           url=BASE + self.url("attorney"), jobTitle=copy["labels"]["representative"])

    def url(self, route=""):
        return local_url(self.lang, route)

    def schema(self, route, title, desc, article, image):
        here = BASE + self.url(route)
        home = BASE + self.url()
        profile = {"@id": BASE + "/#attorney"}
        firm = {"@id": BASE + "/#organization"}
        kind = {"home":"WebPage", "contact":"ContactPage", "attorney":"ProfilePage", "about":"AboutPage",
                "practice":"CollectionPage", "note":"CollectionPage"}.get(route, "WebPage")
        page = {"@type":kind, "@id":here+"#webpage", "url":here, "name":title,
                "inLanguage":CODES[self.lang], "description":desc, "isPartOf":{"@id":BASE+"/#website"},
                "publisher":firm}
        person = self.person.copy()
        if route == "about":
            person.pop("image", None)
        graph = [page, self.office, person]
        if route == "home":
            graph.append({"@type":"WebSite","@id":BASE+"/#website","name":self.office["name"],"url":BASE+"/",
                          "alternateName":self.office["alternateName"],
                          "publisher":firm,"inLanguage":list(CODES.values())})
        elif route == "about":
            page["mainEntity"] = firm
        elif route == "attorney":
            page["mainEntity"] = profile
        elif route.startswith("practice/"):
            graph.append({"@type":"Service","@id":here+"#service","name":title,"description":desc,
                          "areaServed":{"@type":"Country","name":"KR"},"provider":firm,"url":here})
            page["mainEntity"] = {"@id":here+"#service"}
        elif route.startswith(("note-page-", "insights/topics/")):
            page["@type"]="CollectionPage"
        elif article:
            graph.append({"@type":"Article","@id":here+"#article","headline":title,"url":here,
                          "datePublished":article["date"],"dateModified":article["modified"],"image":image,
                          "description":desc, "mainEntityOfPage":{"@id":here+"#webpage"},
                          "articleSection":article["category"], "inLanguage":CODES[self.lang],
                          "publisher":firm,"author":{**profile,"@type":"Person","name":self.name,
                           "alternateName":self.person["alternateName"],"url":self.person["url"]},
                          "citation":[a["url"] for a in article["sources"]]})
        if route != 'home':
            crumbs = [(self.copy["nav"]["home"], home)]
            if article or route.startswith(("practice/", "insights/topics/")):
                parent = "practice" if route.startswith("practice/") else "note"
                crumbs.append((self.copy["nav"][parent], BASE + self.url(parent)))
            crumbs.append((title, here))
            graph.append({"@type":"BreadcrumbList","itemListElement":[
                {"@type":"ListItem","position":i,"name":k,"item":v} for i,(k,v) in enumerate(crumbs,1)]})
        return json.dumps({"@context":"https://schema.org","@graph":graph}, ensure_ascii=False, indent=2).replace("<", "\\u003c")

    def render(self, route, title, description, body, article=None):
        n, l, url, lang = self.nav, self.labels, self.url, self.lang
        current = "practice" if route.startswith("practice/") else "note" if article or route.startswith(("note-page","insights/topics/")) else route
        nav = ""
        for key in PRIMARY:
            here = ' aria-current="page" class="active"' if key == current else ""
            nav += f'<a href="{url(key)}"{here}>{n[key]}</a>'
        logo = f'<a class="brand" aria-label="LAW NOAH" href="{url()}"><img src="/assets/logo-burgundy-horizontal.png" width="218" height="42" alt="LAW NOAH"></a>'
        image = BASE + "/assets/" + ("home-hero-stone.webp" if route in ("home", "about") else "hero-profile.jpg")
        brand = l.get("brand", "LAW NOAH")
        title_tag = esc(title) + " | " + brand
        article_meta = ""
        if article:
            article_meta = (f'<meta name="author" content="{esc(self.name)}">\n'
                            f'<meta property="article:published_time" content="{article["date"]}">\n'
                            f'<meta property="article:modified_time" content="{article["modified"]}">\n')
        styles = ["styles.css?v=14.9", "assets/top-navigation.css?v=1.2"]
        if current in ("practice", "about"):
            styles.append("assets/practice-sections.css?v=3")
        if current == "home":
            styles.extend(["assets/home-hero.css?v=1.0","assets/home-editorial.css?v=1.0","assets/home-classic-polish.css?v=1.1"])
        if current == "note":
            styles += ["assets/insights.css?v=15.0","assets/insight-editions.css?v=2"]
        css = "\n".join(f'<link rel="stylesheet" href="/{p}">' for p in styles)
        feed = f'<link rel="alternate" type="application/rss+xml" title="{n["rss"]}" href="{BASE}{url("rss.xml")}">' if self.items or lang in ("ko", "en") else ""
        extra = '<script src="/assets/insights.js?v=15.0"></script>' if current == "note" else ""
        if article and article.get("slug") == '2027-living-expenses-account-split-deposits':
            body = body.replace("<span>LAW NOAH INSIGHTS</span>", "<span>LAW NOAH INSIGHTS #39</span>", 1)
            css += '\n<link rel="stylesheet" href="/assets/living-expenses.css?v=1">'
            extra += '\n<script src="/assets/living-expenses.js?v=1"></script>'
        cls = "ln-local" + (" insights-page" if current == "note" else "")
        return f'''<!doctype html>
<html lang="{CODES[lang]}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title_tag}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{BASE}{url(route)}">
<!--alternates-->
{article_meta}<meta property="og:type" content="{'article' if article else 'website'}">
<meta property="og:locale" content="{OG[lang]}">
<meta property="og:title" content="{title_tag}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:site_name" content="{brand}">
<meta property="og:url" content="{BASE}{url(route)}">
<meta property="og:image" content="{image}">
<meta property="og:image:alt" content="LAW NOAH">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#ece8e2">
<link rel="icon" href="/assets/logo-burgundy-stacked.png">
{feed}
{css}
{INTL_CSS}
<script type="application/ld+json">
{self.schema(route,title,description,article,image)}
</script>
</head>
<body class="{cls}" data-page="{current}.html">
<a class="ln-skip" href="#main-content">{n["skip"]}</a>
<aside class="sidebar" aria-label="LAW NOAH">
{logo}<nav>{nav}</nav><div class="side-bottom"><!--picker--></div>
</aside>
<header class="mobile-header">{logo}<!--picker--><button class="mobile-menu-button" type="button" aria-expanded="false" aria-controls="mobileNav">{n["menu"]}</button>
<nav id="mobileNav" class="mobile-nav" aria-label="LAW NOAH">{nav}</nav></header>
<div class="page"><main id="main-content">
{body}
</main>
<footer class="footer">
<div class="footer-brand"><strong>LAW NOAH</strong><p lang="ko">법률사무소 노아</p><p class="footer-tagline">{l["tagline"]}</p></div>
<div><p><b>{l["representative"]}</b> {self.name}</p><p><b>{l["registration"]}</b> 558-24-02459</p><p><b>{l["address"]}</b> {l["addressValue"]}</p></div>
<div><p><a href="tel:+82318854255">+82 31 885 4255</a></p><p><a href="mailto:info@lawnoah.com">info@lawnoah.com</a></p><p>{l["appointment"]}</p><p><a href="{url("contact")}">{l["inquire"]} →</a></p></div>
<div class="footer-links"><a href="{url("privacy")}">{n["privacy"]}</a><a href="{url("disclaimer")}">{n["disclaimer"]}</a></div>
</footer></div>
<script src="/script.js?v=16.1"></script>
{extra}
{MEASURE}
</body></html>
'''

    def hero(self, title, lead, tag="LAW NOAH"):
        return f'<section class="subhero"><span class="eyebrow">{esc(tag)}</span><h1>{esc(title)}</h1><p>{esc(lead)}</p></section>'

    def action(self):
        return f'<a class="button button-dark" href="{self.url("contact")}">{self.labels["inquire"]} →</a>'

    def service_links(self, keys):
        return ''.join(f'''<a class="home-practice-link" href="{self.url("practice/"+key)}">
<span class="num">{i:02d}</span><div><h3>{esc(self.copy["services"][key]["name"])}</h3></div>
<span class="arrow" aria-hidden="true">→</span></a>''' for i, key in enumerate(keys, 1))

    def home(self):
        h = {k:esc(v) for k,v in self.copy['home'].items()}
        url, n, l = self.url, self.nav, self.labels
        news = ''
        if self.items:
            links = ''.join(f'<a href="{url("insights/"+a["slug"])}"><time>{a["date"]}</time>{esc(a["title"])} →</a>'
                            for a in self.items[:3])
            news = f'<section class="ln-news"><h2>{n["note"]}</h2>{links}<a class="text-link" href="{url("note")}">{n["more"]} →</a></section>'
        return f'''<section class="hero hero-home"><div class="hero-copy reveal">
<picture class="hero-logo"><img src="/assets/logo-burgundy-horizontal.png" alt="LAW NOAH" decoding="async"></picture>
<h1>{h["title"].replace("|","<br>")}</h1><p>{h["lead"]}</p>
<div class="hero-actions">{self.action()}<a class="text-link" href="{url("attorney")}">{n["attorney"]} →</a></div></div></section>
<section class="home-practice-editorial">
<header class="home-editorial-heading"><span class="eyebrow">LAW NOAH</span><h2>{n["practice"]}</h2><p>{h["serviceLead"]}</p></header>
<div class="home-practice-layout"><figure class="home-practice-visual"><img src="/assets/lawnoah-practice-editorial.webp" alt="" width="640" height="480" loading="lazy"><figcaption>{l["tagline"]}</figcaption></figure>
<div><nav class="home-practice-list" aria-label="{n["practice"]}">{self.service_links(practice_site.FEATURED)}</nav>
<a href="{url("practice")}" class="text-link">{esc(self.copy["practice"]["all"])} →</a></div></div></section>
<section class="home-attorney-editorial">
<figure class="home-attorney-photo"><img src="/assets/attorney-profile.jpg" alt="{self.name}" loading="lazy"></figure>
<div class="home-attorney-copy"><span class="eyebrow">{l["representative"]} · {self.name}</span><h2>{h["introTitle"]}</h2>
<p class="home-attorney-quote">{h["intro"]}</p><a class="text-link" href="{url("attorney")}">{n["attorney"]} →</a></div></section>
{news}
<section class="home-contact-editorial"><div class="home-contact-copy"><span class="eyebrow">LAW NOAH</span>
<h2>{n["contact"]}</h2><p>{h["contactLead"]}</p><a class="home-contact-button" href="{url("contact")}">{l["inquire"]} →</a></div>
<img class="home-contact-mark" src="/assets/logo-burgundy-stacked.png" alt="" aria-hidden="true"></section>'''

    def attorney(self):
        a, l = self.copy["attorney"], self.labels
        sections = ''.join(f'<section><h3>{l[k]}</h3><ul>{facts(a[k])}</ul></section>' for k in ("experience","practice","education"))
        paragraphs = ''.join(f'<p>{esc(p)}</p>' for p in a["paragraphs"])
        return f'''<section class="profile-hero">
<figure class="profile-photo"><img src="/assets/attorney-profile.jpg" alt="{self.name}"></figure>
<div class="profile-intro"><span class="eyebrow">{l["representative"]}</span><h1>{self.name}</h1>
<p class="profile-quote">{esc(a["quote"])}</p></div></section>
<section class="profile-content"><div class="profile-story"><span class="eyebrow">LAW NOAH</span>
<h2>{esc(a["title"])}</h2>{paragraphs}{self.action()}</div><aside class="profile-facts">{sections}</aside></section>'''

    def prose(self, title, lead, rows, service=None):
        copy = self.copy
        tag = copy["nav"]["practice" if service else "about"]
        out = self.hero(title, lead, tag)
        side = ""
        if service:
            data = copy["services"][service]
            out += f'<div class="ln-content"><div><h2>{self.labels["keyIssues"]}</h2>'
            side = f'<h2>{self.labels["prepare"]}</h2><ul>{facts(data["prepare"])}</ul>'
            back = f'<a class="text-link" href="{self.url("practice")}">← {self.nav["all"]}</a>'
        else:
            out += '<div class="ln-content"><div>'
            labels = self.labels
            side = (f'<h2>{labels["address"]}</h2><p>{labels["addressValue"]}</p>'
                    f'<p>{labels["appointment"]}</p>'
                    f'<p>{labels["representative"]} · {esc(self.name)}</p>')
            back = f'<a class="text-link" href="{self.url("attorney")}">{self.nav["attorney"]} →</a>'
        extended = service in practice_site.EXPANDED
        if extended:
            links = "".join(f'<a href="#issue-{i}">{esc(h)}</a>' for i, (h, _) in enumerate(rows, 1))
            out += f'<nav class="practice-jump" aria-label="{self.labels["keyIssues"]}">{links}</nav>'
        if service in practice_site.RELATED:
            related = "".join(f'<a href="{self.url("practice/"+k)}">{esc(copy["services"][k]["name"])} →</a>'
                              for k in practice_site.RELATED if k != service)
            side += f'<nav class="practice-related"><h3>{self.labels["related"]}</h3>{related}</nav>'
        if service:
            side += practice_site.reading_links(self, service)
        level = "h3" if service else "h2"
        for i, (heading, text) in enumerate(rows,1):
            anchor = f' id="issue-{i}" tabindex="-1"' if extended else ""
            out += f'<section{anchor}><span class="ln-seq">{i:02d}</span><{level}>{esc(heading)}</{level}><p>{esc(text)}</p></section>'
        return out + f'</div><aside>{side}{back}{self.action()}</aside></div>'

    def policy(self, page):
        body = self.copy[page]
        toc = ''
        doc = BeautifulSoup(body,"html.parser")
        for section in doc.select('section[id]'):
            heading = section.find("h2")
            if heading:
                toc += f'<a href="#{esc(section["id"])}">{esc(heading.get_text(" ",strip=True))}</a>'
        return f'''<section class="policy-hero"><span class="eyebrow">LAW NOAH</span><h1>{self.nav[page]}</h1></section>
<div class="policy-layout"><nav class="policy-toc" aria-label="{self.nav["contents"]}">{toc}</nav>
<article class="policy-document">{body}</article></div>'''

    def contact(self):
        c = {k:esc(v) for k,v in self.copy["contact"].items()}
        n, l, url = self.nav, self.labels, self.url
        options = matter_options(self.lang)
        policy = BeautifulSoup(self.copy["privacy"], "html.parser")
        providers = []
        rows = policy.select("#p5 tr")
        titles = [t.get_text(strip=True) for t in rows[0].select("th")]
        if len(titles) != 6 or len(rows) != 3:
            raise ValueError("Expected two transfer disclosures")
        for row in rows[1:]:
            parts = ''.join('<dt>'+esc(t)+'</dt><dd>'+esc(td.get_text(' ',strip=True))+'</dd>'
                            for t,td in zip(titles,row.select('td'),strict=True))
            providers.append('<dl>'+parts+'</dl>')
        summary = esc(policy.select_one("#p5 p").get_text(strip=True))
        public_key = BeautifulSoup((self.root/'contact.html').read_text(encoding='utf-8'),
                                   'html.parser').select_one('#turnstileMount')['data-sitekey']
        attrs = " ".join(f'data-{key}="{c[key]}"' for key in ("session","invalid","error","consent","sending","success","bot"))
        return f'''<section class="subhero contact-subhero"><span class="eyebrow">LAW NOAH</span><h1>{c["title"]}</h1><p>{c["lead"]}</p></section>
<section class="contact-wrap">
<form class="contact-form" id="contactForm" method="post" action="/api/contact" {attrs} novalidate>
<input aria-hidden="true" autocomplete="off" class="honeypot" name="website" tabindex="-1" type="text">
<input id="startedAt" name="startedAt" type="hidden"><input name="lang" type="hidden" value="{self.lang}">
<div class="form-row">
<label>{c["name"]} <em>*</em><input autocomplete="name" maxlength="100" name="name" required type="text"></label>
<label>{c["email"]} <em>*</em><input autocomplete="email" maxlength="254" name="email" required type="email"></label></div>
<label>{c["matter"]} <em>*</em><select name="matter" required><option value="">{c["choose"]}</option>{options}</select></label>
<label>{c["message"]} <em>*</em><textarea name="message" minlength="10" maxlength="3000" required rows="8" placeholder="{c["placeholder"]}"></textarea>
<small class="field-help"><span id="messageCount">0</span>/3000</small></label>
<div class="privacy-alert"><strong>{c["warningTitle"]}</strong><p>{c["warning"]}</p></div>
<p class="policy-inline-links"><a href="{url("privacy")}" target="_blank" rel="noopener">{n["privacy"]} ↗</a> · <a href="{url("disclaimer")}" target="_blank" rel="noopener">{n["disclaimer"]} ↗</a></p>
<div class="ln-disclosure">
<p><strong>{c["notice"]}</strong> <a href="{url("privacy")}#p2" target="_blank" rel="noopener">§ 2 ↗</a></p>
<p class="ln-routing">{c["routing"]}</p>
<p class="ln-mail-transfer">{c["mailTransfer"]}</p>
<p>{c["refuse"]}</p>
<details><summary>{c["details"]}</summary><p>{summary}</p>{"".join(providers)}
<a href="{url("privacy")}#p5" target="_blank" rel="noopener">{n["privacy"]} § 5 ↗</a></details></div>
<div class="consent-box"><label class="check-label"><input name="consentPrivacy" required type="checkbox"><span><b>{c["required"]}</b> {c["privacy"]}</span></label>
<label class="check-label"><input name="consentTransfer" required type="checkbox"><span><b>{c["required"]}</b> {c["transfer"]}</span></label></div>
<div aria-label="{c["captcha"]}" class="turnstile-mount" data-sitekey="{esc(public_key)}" id="turnstileMount"></div>
<button class="button button-dark form-submit" type="submit">{c["submit"]}</button><p aria-live="polite" class="form-status" id="formStatus" role="status">{c["status"]}</p>
</form><aside class="contact-side" id="location"><span class="eyebrow">LAW NOAH</span><h2>{l["location"]}</h2>
<p>{l["addressValue"]}</p><p lang="ko">경기도 여주시 현암로 21-9, 401호</p>
<a class="text-link" href="{NAVER_PLACE}" rel="noopener noreferrer" target="_blank">Naver Map ↗</a><br>
<a class="text-link" href="{esc(self.office["hasMap"])}" rel="noopener noreferrer" target="_blank">Google Maps ↗</a>
<div class="contact-direct"><a href="tel:+82318854255">+82 31 885 4255</a><br><a href="mailto:info@lawnoah.com">info@lawnoah.com</a><p>{l["appointment"]}</p></div></aside></section>'''

    def generate(self, outputs):
        dest = self.root / self.lang
        (dest / "practice").mkdir(parents=True, exist_ok=True)
        about = self.copy["about"]
        pages = {"home": self.home(), "practice": practice_site.listing(self), "attorney": self.attorney(),
                 "about":self.prose(about["title"], about["lead"], about["sections"]),
                 "privacy":self.policy("privacy"),"disclaimer":self.policy("disclaimer"), "contact":self.contact()}
        for route, body in pages.items():
            target = dest / ("index.html" if route == "home" else route + ".html")
            outputs[target]=self.render(route,*self.copy["meta"][route],body)
        for key, row in self.copy["services"].items():
            route = "practice/" + key
            body = self.prose(row["title"],row["intro"],row["issues"],key)
            outputs[dest/(route+".html")]=self.render(route,row["title"],row["summary"],body)
        _render_insights(self.root,self.lang,self.copy,self.items,self.render,outputs)


def build(root, entities, legacy_paths):
    releases = load_insights(root)
    return render_editions(root, entities, legacy_paths, releases)


def render_editions(root, entities, legacy_paths, releases):
    from insight_release import write
    outputs={}
    for lang in LANGS:
        Edition(root,lang,language_copy(root,lang),releases[lang],entities(True)).generate(outputs)
    from insight_corpus import source
    for lang in ("ko", "en"):
        articles = [source(root, row["slug"], lang) for row in releases["ja"] if "rich" in row]
        practice = Edition(root, lang, practice_site.copy_for(root, lang), articles, entities(lang == "en"))
        practice_site.generate(practice, outputs)
    files={p for p in outputs if p.suffix=='.html'}
    extra={p for lang in LANGS for p in (root/lang).rglob("*.html")} - files
    # Media collections are rendered separately after the five homepages.
    from media_site import MARK
    extra -= {root/lang/'media.html' for lang in LANGS if root/lang/'media.html' in extra
              and MARK in (root/lang/'media.html').read_text(encoding='utf-8')}
    if extra:
        raise ValueError(f"Unmanaged pages {extra}")
    clusters = groups(set(legacy_paths) | {p.relative_to(root).as_posix() for p in files}, releases)
    for p in files:
        rel = p.relative_to(root).as_posix()
        lang, route = split_rel(rel)
        text = outputs[p]
        if text.count("<!--picker-->") != 2 or text.count("<!--alternates-->") != 1:
            raise ValueError(f"Unmanaged page {rel}")
        text = text.replace('<!--alternates-->', tags(clusters[rel]))
        outputs[p] = text.replace('<!--picker-->',picker(lang,route,clusters[rel]))
    for p,body in outputs.items():
        write(p,body)
    return clusters
