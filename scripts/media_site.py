"""Render external coverage from the approved five-language public subset only."""
from __future__ import annotations

import hashlib
import json
import re
from html import escape as esc
from pathlib import Path
from urllib.parse import urlsplit

from intl_insights import BASE, SLUG, _date, _read
from intl_site import CODES, PERSON, OG, local_url, picker, split_rel, tags

CATALOG = Path('.github/media.json')
ROLES = {'interview': {'interview'}, 'column': {'author'}, 'citation': {'cited'},
         'mention': {'mentioned', 'release'}, 'appearance': {'guest'}}
ITEM_KEYS = set('id type outlet originalTitle originalLanguage published registered modified checked author url insight participation placement translations'.split())
CSS = '<link rel="stylesheet" href="/assets/media.css?v=1">'
MARK = '<!-- LAW NOAH media collection -->'


def require(ok, why):
    if not ok:
        raise ValueError('Media: ' + why)


def digest(item):
    fields = {k: v for k, v in item.items() if k != 'approval'}
    raw = json.dumps(fields, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()


def plain(value, limit):
    require(isinstance(value, str) and value.strip() == value and 0 < len(value) <= limit
            and not re.search(r'[\x00-\x1f<>\u202a-\u202e\ufffd]', value), 'invalid plain text')


def validate_item(item, root, approved=True):
    require(isinstance(item, dict) and set(item) == ITEM_KEYS | ({'approval'} if approved else set()),
            'unexpected or missing fields')
    for key in ('id','type','outlet','originalLanguage','participation','placement'):
        plain(item[key], 150)
    plain(item['originalTitle'], 600)
    if item['author'] is not None:
        plain(item['author'], 150)
    require(SLUG.fullmatch(item['id']) and item['participation'] in ROLES.get(item['type'], set()),
            'invalid id or type/role mismatch')
    require(item['placement'] in ('paid','independent','press-release','unknown'), 'placement')
    if item['participation'] == 'release':
        require(item['placement'] in ('press-release','paid'), 'release disclosure')
    require(re.fullmatch('[a-z]{2,3}(?:-[A-Za-z]{2,4})?', item['originalLanguage']), 'language tag')
    require(_date(item['published']) <= _date(item['registered']) <= _date(item['modified']), 'dates')
    require(_date(item['published']) <= _date(item['checked']), 'source check date')
    plain(item['url'], 2048)
    source = urlsplit(item['url'])
    host = (source.hostname or '').rstrip('.')
    require(source.scheme == 'https' and source.port in (None,443)
            and source.username is None and source.password is None
            and re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}',host)
            and not host.endswith(('.local','.localhost','.internal'))
            and not re.search(r'["\x27]|%(?:0[0-9a-f]|1[0-9a-f]|7f)',item['url'],re.I)
            and not (host == 'lawnoah.com' or host.endswith('.lawnoah.com'))
            and not re.search(r'\s|\\|utm_|jsessionid|[?&](?:token|key|auth|signature)=', item['url'], re.I),
            'expected a stable external HTTPS source')
    slug = item['insight']
    if slug is not None or item['type'] == 'citation':
        require(isinstance(slug,str) and SLUG.fullmatch(slug), 'Insight slug required')
        for lang in CODES:
            path = root / local_url(lang,'insights/'+slug+'.html').lstrip('/')
            require(path.is_file(), f'missing Insight {lang}/{slug}')
    editions = item['translations']
    require(isinstance(editions, dict) and editions.keys() == CODES.keys(), 'five languages required')
    for lang, row in editions.items():
        require(isinstance(row,dict) and set(row) == {'title','summary'}, 'translation fields')
        plain(row['title'], 600)
        plain(row['summary'], 1200)
        require('법무법인 노아' not in row['summary'], 'firm designation')
        if CODES[lang].lower() == item['originalLanguage'].lower():
            require(row['title'] == item['originalTitle'], 'original headline changed')
    require(len(set(v['summary'] for v in editions.values())) == 5, 'repeated translation')
    if approved:
        a = item['approval']
        require(isinstance(a,dict) and set(a) == {'by','date','sha256','verified'}
                and a['by'] == '김보경' and a['verified'] is True
                and a['sha256'] == digest(item)
                and _date(a['date']) >= max(_date(item['modified']), _date(item['checked'])),
                'unverified or stale publication decision')


def validate(data, root):
    require(isinstance(data,dict) and set(data) == {'version','items'} and data['version'] == 1
            and isinstance(data['items'],list), 'catalog format')
    ids, urls = set(), set()
    for item in data['items']:
        validate_item(item, root)
        url = item['url'].split('#')[0]
        require(item['id'] not in ids and url not in urls, 'duplicate ID or source')
        ids.add(item['id'])
        urls.add(url)


def load(root):
    data = _read(root / CATALOG, limit=16*1024*1024)
    validate(data, root)
    return sorted(data['items'], key=lambda i: (i['published'],i['id']), reverse=True)


def labels(root):
    data = _read(root/'locales/media.json')
    require(data.keys() == CODES.keys(), 'labels missing')
    for l in data.values():
        require(l['types'].keys() == ROLES.keys(), 'category labels')
        for k, v in l.items():
            for label in (v.values() if k == 'types' else [v]):
                plain(label, 400)
    return data


def card(item, lang, l, compact=False):
    name = item['id']
    row = item['translations'][lang]
    native = esc(item['originalLanguage'])
    translated = native.lower() != CODES[lang].lower()
    kind = [l['types'][item['type']]]
    if item['placement'] == 'paid':
        kind.insert(0,l['paid'])
    if item['placement'] == 'press-release' or item['participation'] == 'release':
        kind.insert(0,l['release'])
    if translated:
        kind.append(l['translation'])
    meta = ' · '.join(kind)
    published = item['published']
    mast = (f'<time datetime="{published}">{published.replace("-", ".")}</time>'
            f'<strong lang="{native}">{esc(item["outlet"])}</strong>')
    title = esc(row['title'])
    if compact:
        return (f'<a class="press-teaser" href="{local_url(lang,"media")}#{name}">'
                f'<span class="press-data">{mast}</span><span><span class="press-kind">{meta}</span>'
                f'<span class="press-title">{title}</span></span><span aria-hidden="true">→</span></a>')
    if item['author']:
        mast += f'<span>{l["by"]} <bdi lang="{native}">{esc(item["author"])}</bdi></span>'
    caption = (f'<p class="press-original">{l["original"]} · <bdi lang="{native}">'
               f'{esc(item["originalTitle"])}</bdi></p>') if translated else ''
    rel = 'noopener noreferrer' + (' sponsored' if item['placement']=='paid' else '')
    links = (f'<a class="press-source" rel="{rel}" href="{esc(item["url"])}" '
             f'hreflang="{native}">{l["source"]} <span aria-hidden="true">↗</span></a>')
    if item['insight']:
        route = local_url(lang,'insights/'+item['insight'])
        links += f'<a href="{route}">{l["related"]} <span aria-hidden="true">→</span></a>'
    return f'''<article class="press-entry" id="{name}" data-type="{item['type']}">
<div class="press-data">{mast}</div>
<div class="press-detail"><span class="press-kind">{meta}</span>
<h2>{title}</h2>{caption}
<p class="press-summary">{esc(row["summary"])}</p>
<div class="press-actions">{links}</div></div></article>'''


def home_block(items, lang, l):
    if not items:
        return ''
    rows = ''.join(card(item, lang, l, True) for item in items[:3])
    return (f'<section class="press-home" aria-labelledby="press-heading">'
            f'<div class="press-bar"><h2 id="press-heading">{l["title"]}</h2>'
            f'<a class="text-link" href="{local_url(lang,"media")}">{l["all"]} →</a></div>'
            f'{rows}</section>')


def decorate(text, lang, l, active, latest=None):
    # Edit only the two primary navigation regions, never the approved Insight body.
    text = text.replace(CSS+'\n','')
    if active:
        text = text.replace('</head>',CSS+'\n</head>',1)
    def menu(m):
        nav = re.sub(r'<a class="press-nav"[^>]*>.*?</a>', '', m[0])
        if not active:
            return nav
        anchor = '<a class="press-nav" href="'+local_url(lang,'media')+'">'+l['title']+'</a>'
        primary = re.search(r'<nav\b[^>]*>.*?</nav>', nav, re.S)
        require(primary, 'missing primary nav')
        result, count = re.subn(r'<a\b[^>]*href="'+local_url(lang,'note')+r'"[^>]*>[^<]*</a>',
                                lambda a:a[0]+anchor, primary[0], count=1)
        require(count==1, 'missing Insight menu')
        return nav[:primary.start()] + result + nav[primary.end():]
    text, count = re.subn(r'(?:<aside\b[^>]*class="sidebar"[^>]*>.*?</aside>|<header\b[^>]*class="mobile-header"[^>]*>.*?</header>)',
                          menu, text, flags=re.S)
    require(count == 2, 'missing site navigation')
    if latest is not None:
        text = re.sub(r'<section class="press-home".*?</section>', '', text, flags=re.S)
        start = '<section class="home-contact-editorial"'
        require(text.count(start)==1, 'home insertion point')
        text = text.replace(start,latest+start,1)
    return text


def collection(home, lang, l, items):
    cluster = {k:local_url(k,'media') for k in CODES}
    page_url = BASE + cluster[lang]
    home_url = BASE + local_url(lang)
    title = l['title']
    brand = {'ko':'법률사무소 노아','en':'Law Office Noah'}.get(lang,'LAW NOAH')
    full = title+' | '+brand
    description = esc(l['description'])
    graph = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>',home,re.S)[1])['@graph']
    graph = [node for node in graph if node['@id'] in [BASE+'/#attorney', BASE+'/#organization', BASE+'/#website']]
    crumbs = [{'@type':'ListItem','position':i,'name':v,'item':url}
              for i,(v,url) in enumerate(((l['home'],home_url),(title,page_url)),1)]
    graph.append({'@type':'BreadcrumbList','@id':page_url+'#breadcrumbs','itemListElement':crumbs})
    graph.append({'@type':'CollectionPage','@id':page_url+'#webpage','name':title,
                  'description':l['description'],'url':page_url,'inLanguage':CODES[lang],
                  'isPartOf':{'@id':BASE+'/#website'},'publisher':{'@id':BASE+'/#organization'},
                  'breadcrumb':{'@id':page_url+'#breadcrumbs'},
                  'mainEntity':{'@type':'ItemList','numberOfItems':len(items),
                                'itemListElement':[{'@type':'ListItem','position':i,'url':v['url'],
                                                    'name':v['translations'][lang]['title']}
                                                   for i,v in enumerate(items,1)]}})
    schema = json.dumps({'@context':'https://schema.org','@graph':graph},ensure_ascii=False,indent=2).replace('<','\\u003c')
    # Reuse the current language's actual header, identity, footer and Insight feed.
    shell = re.search(r'<body\b.*?<main\b[^>]*>',home,re.S)[0]
    shell = re.sub(r'data-page="[^"]+"','data-page="media.html"',shell)
    shell = shell.replace(' aria-current="page" class="active"','')
    shell = re.sub(r'<details class="ln-language">.*?</details>',picker(lang,'media',cluster),shell,flags=re.S)
    shell = shell.replace('class="press-nav"', 'class="press-nav active" aria-current="page"')
    footer = home[home.index('</main>'):].replace('footer home-footer-editorial','footer')
    footer = re.sub(r'<img class="home-footer-logo"[^>]+>', '<strong>LAW NOAH</strong>',footer)
    rss = re.search(r'<link\b[^>]*type="application/rss\+xml"[^>]*>', home)[0]
    entries = '\n'.join(card(item, lang, l) for item in items)
    return f'''<!doctype html>
<html lang="{CODES[lang]}"><head>
{MARK}
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{full}</title>
<meta name="description" content="{description}">
<link rel="canonical" href="{page_url}">
{tags(cluster)}
<meta property="og:title" content="{full}">
<meta property="og:description" content="{description}">
<meta property="og:locale" content="{OG[lang]}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{brand}">
<meta property="og:url" content="{page_url}">
<meta property="og:image" content="{BASE}/assets/logo-burgundy-horizontal.png">
<link rel="icon" href="/assets/logo-burgundy-stacked.png">
{rss}
<link rel="stylesheet" href="/styles.css?v=14.9">
<link rel="stylesheet" href="/assets/top-navigation.css?v=1.2">
<link rel="stylesheet" href="/assets/languages.css?v=1">
{CSS}
<script type="application/ld+json">{schema}</script>
</head>
{shell}
<div class="press-list">
<nav class="press-crumb" aria-label="{l['home']} / {title}"><a href="{local_url(lang)}">{l['home']}</a> <span aria-hidden="true">/</span> {title}</nav>
<h1>{title}</h1>
{entries}
<p class="press-credit"><a href="{local_url(lang)}">{esc(brand)}</a> · {l["credit"]} <a href="{local_url(lang,'attorney')}">{esc(PERSON[lang])}</a></p>
</div>
{footer}'''


def build(root, paths, items):
    from insight_release import write
    strings = labels(root)
    for lang in CODES:
        target = root / local_url(lang,'media.html').lstrip('/')
        require(not target.is_symlink() and (not target.exists() or MARK in target.read_text(encoding='utf-8')),
                'refusing to overwrite unrelated page')
    for p in paths:
        lang, route = split_rel(p.relative_to(root).as_posix())
        if route == 'media':
            continue
        latest = home_block(items,lang,strings[lang]) if route == 'index' else None
        raw = p.read_text(encoding='utf-8')
        updated = decorate(raw,lang,strings[lang],bool(items),latest)
        if raw != updated:
            write(p,updated)
    for lang in CODES:
        target = root / local_url(lang,'media.html').lstrip('/')
        if items:
            home = target.with_name('index.html').read_text(encoding='utf-8')
            write(target,collection(home,lang,strings[lang],items))
        elif target.exists():
            target.unlink()
