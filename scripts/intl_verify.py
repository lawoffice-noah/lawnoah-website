"""Check rendered pages, or exercise them on the live production domain after deployment."""
from __future__ import annotations

import argparse
import concurrent.futures
import json
from pathlib import Path
import re
import time
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser
import xml.etree.ElementTree as ET

from bs4 import BeautifulSoup

from intl_site import BASE, CODES, LANGS, NAMES, NAVER_PLACE, PERSON, groups, alternates, split_rel, local_url, matter_labels
from intl_insights import load_insights
from indexnow_notify import canonical_url_for_path
import media_site

ROOT = Path(__file__).resolve().parents[1]
NS = {'sm':'http://www.sitemaps.org/schemas/sitemap/0.9','x':'http://www.w3.org/1999/xhtml'}
RETENTION = {
    'ko': ('최종 회신일부터 1년', '접수일부터 30일'),
    'en': ('one year from our last reply', '30 days from receipt'),
    'ja': ('最終返信日から1年', '受付日から30日'),
    'de': ('ein Jahr ab unserer letzten Antwort', '30 Tage ab Eingang'),
    'zh-cn': ('最后一次回复之日起保存一年', '收到之日起保存30天'),
}


def ensure(ok, message):
    if not ok:
        raise ValueError(message)


def table(root):
    return parse_table(ET.parse(root/'sitemap.xml').getroot())


def parse_table(tree):
    result = {}
    for row in tree.findall('sm:url',NS):
        url = row.findtext('sm:loc',namespaces=NS)
        route = urlsplit(url).path
        path = route.lstrip('/') + ('index.html' if route.endswith('/') else '.html')
        ensure(url == BASE + route and path not in result and canonical_url_for_path(path) == url, path)
        links = row.findall('x:link', NS)
        variants = {l.get('hreflang'):l.get('href') for l in links}
        ensure(len(variants)==len(links), path)
        result[path] = (url, variants)
    return result


def check_delivery_region(block, lang, rel):
    labels = {'ko': ('일본', '도쿄', '미국'), 'en': ('Japan', 'Tokyo', 'United States'),
              'ja': ('日本', '東京', '米国'), 'de': ('Japan', 'Tokio', 'USA'), 'zh-cn': ('日本', '东京', '美国')}
    ensure(block is not None, f'{rel}: missing delivery notice')
    notes = block.select('.ln-mail-transfer')
    ensure(len(notes) == 1 and all(t in notes[0].get_text() for t in (*labels[lang], 'Resend', '30', '7')),
           f'{rel}: expected sending, storage and retention notice')


def check_matters(soup, lang, rel):
    selectors = soup.select('form#contactForm select[name="matter"]')
    ensure(len(selectors) == 1 and selectors[0].has_attr('required'), f'{rel}: matter selector')
    options = selectors[0].select('option')
    ensure(options and options[0].get('value') == '' and options[0].get_text(strip=True),
           f'{rel}: matter placeholder')
    actual = [(opt.get('value'), opt.get_text(strip=True)) for opt in options[1:]]
    ensure(actual == list(matter_labels(lang).items()), f'{rel}: matter values, order or labels')


def check_document(soup, rel, url, expected):
    lang, route = split_rel(rel)
    ensure(soup.html.get('lang')==CODES[lang], rel)
    ensure(len(soup.select('h1')) == 1 and soup.title and soup.title.get_text(strip=True), rel)
    for node,attr,val in [('link[rel=canonical]','href',url),('meta[property="og:url"]','content',url),
                          ('meta[name=description]','content',None),('meta[property="og:title"]','content',None)]:
        tags = soup.select(node)
        ensure(len(tags)==1 and tags[0].get(attr) and (not val or val==tags[0][attr]),f'{rel} {node}')
    ensure(not any('noindex' in tag.get('content','').lower() for tag in soup.select('meta[name=robots]')), rel)
    links = soup.select('link[hreflang]')
    ensure(len(links)==len(expected) and {t['hreflang']: t['href'] for t in links}==expected, rel)
    switches = soup.select('.ln-language')
    ensure(len(switches)==2,rel)
    for switch in switches:
        links = switch.select('a')
        ensure([t.get_text(strip=True) for t in links]==list(NAMES.values()),rel)
        ensure(sum(t.has_attr('aria-current') for t in links)==1,rel)
        for anchor in links:
            code=anchor['lang']
            if code in expected:
                ensure(urljoin(url,anchor['href'])==expected[code],(rel,code))
    graph = []
    for tag in soup.select('script[type="application/ld+json"]'):
        data=json.loads(tag.string)
        graph.extend(data.get('@graph',[data]))
    ensure("knowsLanguage" not in json.dumps(graph), rel)
    offices = [item for item in graph if item.get('@id') == BASE + '/#organization']
    ensure(len(offices) == 1 and offices[0].get('sameAs', []).count(NAVER_PLACE) == 1,
           f'{rel}: Naver Place missing or duplicated in office sameAs')
    ensure(offices[0]['name'] == offices[0]['legalName'] == '법률사무소 노아',
           f'{rel}: inconsistent organization name')
    for item in graph:
        publisher = item.get('publisher', {})
        if publisher.get('@id') == BASE + '/#organization' and 'name' in publisher:
            ensure(publisher['name'] == offices[0]['name'], f'{rel}: conflicting publisher')
    if route == 'media':
        ensure(expected == alternates({c: local_url(c, 'media') for c in CODES}),
               f'{rel}: missing media translations')
        for switch in switches:
            ensure([(a.get('lang'), a.get('aria-current')) for a in switch.select('a')] ==
                   [(code, 'page' if key == lang else None) for key, code in CODES.items()],
                   f'{rel}: invalid media language switch')
        ensure(not any(node.get('@type') in ('Article', 'NewsArticle') for node in graph),
               f'{rel}: external reports cannot be published as LAW NOAH articles')
        listings = [node for node in graph if node.get('@type') == 'CollectionPage']
        ensure(len(listings) == 1 and listings[0].get('url') == url and
               listings[0].get('inLanguage') == CODES[lang] and
               any(node.get('@type') == 'BreadcrumbList' for node in graph),
               f'{rel}: media schema')
        entries = soup.select('.press-list article.press-entry')
        listing = listings[0].get('mainEntity', {})
        ensure(entries and listing.get('@type') == 'ItemList' and
               listing.get('numberOfItems') == len(entries) and
               listing.get('itemListElement') == [
                   {'@type': 'ListItem', 'position': i, 'name': entry.h2.get_text(strip=True),
                    'url': entry.select_one('a.press-source')['href']}
                   for i, entry in enumerate(entries, 1)], f'{rel}: external source list mismatch')
    if re.fullmatch(r'insights/[^/]+', route):
        from insight_corpus import CODES as editions
        ensure(set(expected)=={*[CODES[c] for c in editions], 'x-default'}, f'{rel}: missing translation')
        ensure(expected['x-default']==BASE+'/'+route and expected['ko']==expected['x-default'],rel)
        ensure(all(expected[CODES[c]]==BASE+local_url(c,route) for c in editions),f'{rel}: mismatched language switch')
        articles=[x for x in graph if x.get('@type')=='Article']
        ensure(len(articles)==1 and articles[0].get('inLanguage','').lower().split('-')[0]==lang.split('-')[0],rel)
        ensure(articles[0]['datePublished']<=articles[0]['dateModified'],rel)
        ensure(soup.select_one('meta[property="og:type"][content=article]') and
               soup.select_one('meta[property="og:description"][content]') and
               soup.select_one('meta[name=author]')['content']==PERSON[lang],f'{rel}: article metadata')
        ensure(any(x.get('@type')=='BreadcrumbList' for x in graph), f'{rel}: breadcrumbs')
        ensure(soup.select_one('article.ni-body') and soup.select_one('.ni-toc a'),rel)
        ensure('金寶京' in articles[0]['author']['alternateName'],rel)
        ensure(all(a['href'].startswith(local_url(lang,'insights/')) and a['href']!=local_url(lang,route)
                   for a in soup.select('.ni-related a[href]')), f'{rel}: incorrect related links')
    if route == "attorney":
        if lang in ("ja", "zh-cn"):
            ensure(soup.h1.get_text(strip=True) == PERSON[lang], f'{rel}: attorney heading')
        ensure(not any(h.get_text(strip=True) in ("언어","Languages","Sprachen","対応言語","语言能力") for h in soup.select(".profile-facts h3")),rel)
    if route in {"contact", "privacy"}:
        ensure(not soup.select_one('.ln-form-scope'), f'{rel}: stale form scope')
        anchor = 'form#contactForm .ln-disclosure' if route == 'contact' else 'section#p4'
        check_delivery_region(soup.select_one('#p5' if route=='privacy' else '.ln-disclosure'), lang, rel)
        notices = soup.select(anchor + " .ln-routing")
        ensure(len(notices) == 1 and all(term in notices[0].get_text()
               for term in ("NAVER WORKS", "Resend", "info@lawnoah.com")), f'{rel}: delivery notice')
        if route == 'privacy':
            ensure(len([c for c in soup.select("#p4 tbody tr td:first-child")
                        if "NAVER WORKS" in c.get_text(strip=True)]) == 1, f'{rel}: receiving service')
            ensure(len(soup.select("#p4 .ln-mail-settings")) == 1, f'{rel}: group forwarding policy')
            periods = soup.select("#p2 td.ln-replied-period")
            ensure(len(periods) == 1 and all(t in periods[0].get_text() for t in RETENTION[lang]),
                   f'{rel}: retention period')
            ensure(len(soup.select("#p6 p")) >= 2, f'{rel}: disposal procedure')
    if route == "contact":
        maps = [a['href'] for a in soup.select('a[href]') if urlsplit(a['href']).hostname == 'map.naver.com']
        ensure(maps == [NAVER_PLACE], f'{rel}: expected the direct Naver Place link')
        ensure(offices[0].get('hasMap') and soup.find('a', href=offices[0]['hasMap']),
               f'{rel}: missing office map link')
        check_matters(soup, lang, rel)
        ensure(not soup.select_one('.ln-phone-only'), f'{rel}: unexpected telephone-only mode')
        ensure(len(soup.select('form'))==1 and soup.select_one('form#contactForm[method=post][action="/api/contact"]'), f'{rel}: intake form')
        locale = soup.select('form#contactForm input[type=hidden][name=lang]')
        ensure(len(locale)==1 and locale[0].get('value') == lang, f'{rel}: form language')
        ensure(len(soup.select('form#contactForm input[type=checkbox][required]'))==2, rel)
        if lang in LANGS:
            ensure(soup.select_one('#location a[href="tel:+82318854255"]'), f'{rel}: office telephone')
            ensure('현암로 21-9' in soup.select_one('#location').get_text(), f'{rel}: missing office address')
        for name in ("consentPrivacy","consentTransfer"):
            boxes=soup.select(f'form input[type=checkbox][name="{name}"][required]')
            ensure(len(boxes)==1 and not boxes[0].has_attr("checked"),rel)
    for item in graph:
        if item.get('@type')=='Person' and item.get('@id')==BASE+'/#attorney':
            ensure(item.get("name")==PERSON[lang],rel)
            ensure("金寶京" in item.get("alternateName", []), f'{rel}: official name')
        if item.get('@type')=='Article':
            ensure(item["author"]["name"]==PERSON[lang],rel)
    if lang in LANGS:
        ensure(any(x.get('@id')==BASE+'/#attorney' for x in graph),rel)
        ensure(all(x.get('knowsLanguage') is None for x in graph),rel)
        ensure(soup.select_one('meta[property="og:locale"]'),rel)
    ensure('\ufffd' not in soup.get_text() and not re.search('Bokyung Kim|Bo-Gyeong Kim',soup.get_text()),rel)


def crawl_check(body, pages, *, deployed=False):
    parser = RobotFileParser()
    parser.parse(body.splitlines())
    ensure(BASE + '/sitemap.xml' in (parser.site_maps() or []), 'robots sitemap')
    allowed = ['Googlebot', 'Bingbot', 'Yeti']
    if deployed:
        # The account's Managed Content policy explicitly excludes Baiduspider.
        # Check the actual policy, do not create an override for Chinese pages.
        managed = body.partition('# END Cloudflare Managed Content')
        ensure(managed[1] and 'ai-train=no' in managed[0], 'Expected Cloudflare AI training policy')
        ensure(re.search(r'(?im)^User-agent:[ \t]*Baiduspider[ \t]*\r?\nDisallow:[ \t]*/[ \t]*\r?$', managed[0]),
               'Expected Cloudflare Baiduspider exclusion')
    else:
        allowed.append('Baiduspider')
    for url, _ in pages.values():
        for bot in allowed:
            ensure(parser.can_fetch(bot, url), f'Disallowed {bot}: {url}')
        if deployed:
            ensure(not parser.can_fetch('Baiduspider', url), f'Unexpected change in Baiduspider policy: {url}')
    if deployed:
        print('::warning::Robots permits Googlebot, Bingbot and Yeti. Cloudflare blocks Baiduspider on every page.')


def _verify_public_payload(payload, error):
    address = 'info@lawnoah.com'
    ensure(len(payload) == 2 * (1 + len(address)) and re.fullmatch(r'[0-9a-fA-F]+', payload), error)
    key = int(payload[:2], 16)
    ensure(payload[2:].lower() == bytes(b ^ key for b in address.encode('ascii')).hex(), error)
    return address


def _verify_delivery_address(notice, rel):
    """Recognize the site's published address only in an edge-transformed notice."""
    protected = notice.select('.__cf_email__, [data-cfemail]')
    if not protected:
        return
    error = f'{rel}: invalid protected delivery address'
    ensure(len(protected) == 1, error)
    tag = protected[0]
    payload = tag.get('data-cfemail', '')
    ensure(tag.name in ('a', 'span') and '__cf_email__' in tag.get('class', [])
           and not tag.find(True) and not tag.has_attr('hidden')
           and ' '.join(tag.get_text().split()) == '[email protected]', error)
    # Compare against a known public value. Never accept a placeholder by itself.
    address = _verify_public_payload(payload, error)
    if tag.name == 'a':
        endpoint = '/cdn-cgi/l/email-protection'
        ensure(tag.get('href') in (endpoint, endpoint + '#' + payload), error)
    tag.replace_with(address)
    notice.smooth()


def verify_live_disclosures(soup, wanted, rel):
    """Check the live notices against the exact release, without relaxing local validation."""
    lang, route = split_rel(rel)
    if route not in ('privacy', 'contact'):
        return
    if route == 'privacy':
        selectors = ('#p2', '#p4', '#p5 .ln-mail-transfer', '#p5 .ln-edge-routing',
                     '#p5 tbody tr:last-child td:nth-child(2)', '#p5 tbody tr:last-child td:last-child', '#p6')
        if lang in ('ja', 'de', 'zh-cn'):
            selectors += ('.ln-policy-effective',)
    else:
        selectors = ('form#contactForm .ln-disclosure .ln-routing', 'form#contactForm .ln-disclosure > p:first-child', '.ln-disclosure .ln-mail-transfer')
    if route == 'contact' and lang in LANGS:
        selectors += ('#location',)
        # The office address in the location block can also have a protected mailto link.
        for block in soup.select('#location'):
            for link in block.select('a[href^="/cdn-cgi/l/email-protection#"]'):
                address = _verify_public_payload(link['href'].split('#', 1)[1],
                                                 f'{rel}: invalid protected office email')
                link['href'] = 'mailto:' + address
            _verify_delivery_address(block, rel)
    for notice in soup.select('.ln-routing'):
        _verify_delivery_address(notice, rel)

    def signature(block):
        def text(node):
            return ' '.join(node.get_text(' ', strip=True).split())
        # Retain field boundaries, ordering and link destinations in addition to prose.
        return (text(block), [(e.name, text(e), e.get('href')) for e in
                              block.select('h2, p, th, td, a')])

    for selector in selectors:
        current = soup.select(selector)
        approved = wanted.select(selector)
        ensure(len(current) == len(approved) == 1 and signature(current[0]) == signature(approved[0]),
               f'{rel}: deployed disclosure differs at {selector}')


MEDIA_CSS = BeautifulSoup(media_site.CSS, 'lxml').link['href']


def _media_inventory(root, pages, media_items):
    if media_items is None:
        items = media_site.load(root)
    else:
        # Unsigned review data is valid only in the isolated static preview tree.
        path = root.resolve()
        ensure(not path.is_relative_to(ROOT.resolve()) and
               not any((p / '.git').exists() for p in (path, *path.parents)) and
               not (root / media_site.CATALOG).exists(), 'Media preview requires an isolated directory')
        items = media_items
        for item in items:
            media_site.validate_item(item, root, approved='approval' in item)
    strings = media_site.labels(root)
    for lang in CODES:
        rel = local_url(lang, 'media.html').lstrip('/')
        ensure((rel in pages) == (root / rel).exists() == bool(items), f'{rel}: stale or missing coverage')
        if items:
            home = (root / rel).with_name('index.html').read_text(encoding='utf-8')
            expected = media_site.collection(home, lang, strings[lang], items)
            ensure((root / rel).read_text(encoding='utf-8') == expected,
                   f'{rel}: media page differs from catalog')
    return items, strings


def check_media_links(soup, rel, items, strings):
    lang, route = split_rel(rel)
    active = bool(items)
    styles = soup.select('link[rel=stylesheet][href^="/assets/media.css"]')
    ensure([t['href'] for t in styles] == ([MEDIA_CSS] if active else []), f'{rel}: media CSS')
    for selector in ('aside.sidebar nav', 'header.mobile-header nav'):
        links = soup.select(selector + ' a.press-nav')
        ensure(len(links) == int(active), f'{rel}: missing or extra {selector} media link')
        if active:
            anchor = links[0]
            ensure(anchor.get('href') == local_url(lang, 'media') and
                   anchor.get_text(strip=True) == strings[lang]['title'] and
                   (anchor.get('aria-current') == 'page') == (route == 'media'),
                   f'{rel}: wrong media navigation')
    ensure(len(soup.select('.press-list')) == int(route == 'media'), f'{rel}: media list')
    shown = soup.select('.press-home')
    ensure(len(shown) == int(active and route == 'index'), f'{rel}: media teaser visibility')
    if shown:
        block = media_site.home_block(items, lang, strings[lang])
        ensure(shown[0] == BeautifulSoup(block, 'lxml').section, f'{rel}: stale media teaser')


def verify_live_media(soup, wanted, rel):
    # Check omissions and additions, including stale cards left after withdrawal.
    for selector in ('aside.sidebar nav a', 'header.mobile-header nav a', '.press-home',
                     '.press-list', 'link[rel=stylesheet][href^="/assets/media.css"]'):
        ensure(soup.select(selector) == wanted.select(selector), f'{rel}: deployed mismatch {selector}')
    if split_rel(rel)[1] == 'media':
        for selector in ('meta[name=description]', 'meta[property^="og:"]', '.ln-language a'):
            ensure(soup.select(selector) == wanted.select(selector), f'{rel}: deployed mismatch {selector}')
        def schemas(doc):
            return [json.loads(tag.string) for tag in doc.select('script[type="application/ld+json"]')]
        ensure(schemas(soup) == schemas(wanted), f'{rel}: deployed media schema')


def local(root, releases=None, *, media_items=None):
    pages=table(root)
    coverage, strings = _media_inventory(root, pages, media_items)
    crawl_check((root/'robots.txt').read_text(encoding='utf-8'),pages)
    keys=set()
    if releases is None:
        releases=load_insights(root)
    grouped=groups(pages.keys(), releases)
    known={urlsplit(u).path:rel for rel,(u,_) in pages.items()}
    anchors={}
    ids={}
    archives={lang:[] for lang in CODES}
    categories={lang:[] for lang in CODES}
    titles=set()
    descriptions=set()
    for rel,(url,variants) in pages.items():
        expected=alternates(grouped[rel])
        ensure(variants==expected, f'Sitemap alternates mismatch {rel}')
        raw=(root/rel).read_text(encoding='utf-8')
        soup=BeautifulSoup(raw,"lxml")
        check_document(soup,rel,url,expected)
        check_media_links(soup, rel, coverage, strings)
        lang, route = split_rel(rel)
        if route == "note" or route.startswith(("note-page-","insights/topics/")):
            ensure(len(variants)==6, f'{rel}: incomplete navigation')
            links=[a['href'] for a in soup.select('.ni-list a.ni-card')]
            ensure(all(path.startswith(local_url(lang,'insights/')) for path in links),rel)
            (categories if route.startswith('insights/') else archives)[lang].extend(links)
            ensure(links and len(soup.select('.ni-filters a'))==5,f'{rel}: category list')
        if re.fullmatch(r'insights/[^/]+',route):
            title=soup.title.get_text(strip=True)
            desc=soup.select_one('meta[name=description]')['content']
            ensure(title not in titles and desc not in descriptions,f'{rel}: duplicate article metadata')
            titles.add(title)
            descriptions.add(desc)
            ensure(soup.select_one('.ni-related a'),f'{rel}: related articles')
        if route == 'contact':
            policy = BeautifulSoup((root/rel).with_name('privacy.html').read_text(encoding="utf-8"), "lxml")
            ensure(policy.select_one('#p5 .ln-mail-transfer').get_text() == soup.select_one('.ln-disclosure .ln-mail-transfer').get_text(),
                   f'{rel}: mail transfer mismatch')
            period = policy.select_one('#p2 .ln-replied-period').get_text(strip=True)
            ensure(period and period in soup.select_one('.ln-disclosure strong').get_text(), f'{rel}: retention mismatch')
            ensure(policy.select_one('#p4 .ln-routing').get_text() == soup.select_one('.ln-disclosure .ln-routing').get_text(),
                   f'{rel}: delivery mismatch')
            keys.add(soup.select_one('#turnstileMount')['data-sitekey'])
        ids[rel]={t['id'] for t in soup.select('[id]')}
        for t in soup.select('a[href],link[href],img[src],script[src]'):
            link=t.get('href') or t.get('src')
            if not link:
                continue
            ref=urlsplit(urljoin(url,link))
            if ref.hostname!='lawnoah.com':
                continue
            path=unquote(ref.path)
            if path in known:
                if ref.fragment:
                    anchors[(rel,link)]=(known[path],unquote(ref.fragment))
                continue
            ensure(path.startswith('/') and '..' not in path.split('/') and
                   (root / path.lstrip('/')).is_file(),f'Broken link {rel} → {link}')
    ensure(len(keys)==1 and all(keys), 'Contact form Turnstile site key mismatch')
    for source,(target,anchor) in anchors.items():
        ensure(anchor in ids[target],f'Broken id {source} → {target}#{anchor}')
    for lang in CODES:
        directory=root if lang=='ko' else root/lang
        slugs=[a['slug'] for a in releases['ja']]
        expect=sorted(local_url(lang,'insights/'+s) for s in slugs)
        ensure(sorted(archives[lang])==sorted(categories[lang])==expect,lang+' incomplete index')
        ensure(sorted(p.stem for p in (directory/'insights').glob('*.html'))==sorted(slugs),lang+' orphan article')
        feed=directory/'rss.xml'
        if lang in LANGS and not releases[lang]:
            ensure(not feed.exists(),f'Empty or old feed {lang}')
            continue
        items=ET.parse(feed).findall('channel/item')
        ensure(0<len(items)<=30,lang)
        for item in items:
            link=item.findtext('link')
            ensure(urlsplit(link).path in known and item.findtext('guid')==link,link)
            ensure(item.findtext('{http://purl.org/dc/elements/1.1/}creator')==PERSON[lang],link)
        if lang in LANGS:
            ensure([x.findtext("link") for x in items]==[BASE+local_url(lang,'insights/'+a['slug']) for a in releases[lang][:30]], lang)
    print(json.dumps(dict(pages=len(pages),media_items=len(coverage),fragment_links=len(anchors),locales=list(CODES),validation="PASS")))


def production_request(url):
    # Always identify the verifier, including for robots, sitemap and feeds.
    return Request(url, headers={"User-Agent": "LAW-NOAH-Production-Verify/1.0",
                                 "Cache-Control": "no-cache",
                                 "Accept": "text/html,application/xml,application/rss+xml,text/plain,*/*;q=0.8"})


def verify_feed(remote, expected, rel):
    """An unchanged URL does not mean the legal text or its effective date is current."""
    def fields(node):
        # Ignore XML indentation and attribute order, retaining all article text and metadata.
        text = node.text or ''
        return (node.tag, sorted(node.attrib.items()), text if text.strip() else '',
                tuple(fields(child) for child in node))
    ensure(remote.findall('channel/item') and fields(remote) == fields(expected),
           f'{rel}: deployed RSS contents differ from the approved feed')


def live(root):
    # A deployed checkout must also pass the local publication and approval checks.
    local(root)
    pages=table(root)
    def page_read(item):
        rel, (url,expected)=item
        req=production_request(url)
        with urlopen(req,timeout=15) as response:
            ensure(response.status==200 and response.url==url and 'noindex' not in response.headers.get('X-Robots-Tag','').lower(),rel)
            soup=BeautifulSoup(response.read().decode("utf-8"),"lxml")
        wanted=BeautifulSoup((root/rel).read_text(encoding='utf-8'),"lxml")
        verify_live_disclosures(soup, wanted, rel)
        verify_live_media(soup, wanted, rel)
        for selector in ('.ni-article-head', 'article.ni-body', '.ni-related', '.ni-practice', '.practice-reading', '.ni-list'):
            if wanted.select_one(selector):
                def value(s):
                    el=s.select_one(selector)
                    return (' '.join(el.stripped_strings), [a['href'] for a in el.select('a[href]')])
                ensure(value(soup)==value(wanted),f'{rel}: deployed content mismatch {selector}')
        check_document(soup,rel,url,expected)
        ensure(wanted.title.get_text()==soup.title.get_text(),rel)
        ensure([e.get("href") for e in soup.select('link[type="application/rss+xml"]')]==
               [e.get("href") for e in wanted.select('link[type="application/rss+xml"]')],rel)
    def feed_read(lang):
        rel=local_url(lang,'rss.xml').lstrip('/')
        with urlopen(production_request(BASE+'/'+rel),timeout=15) as response:
            ensure(response.status==200 and response.url==BASE+'/'+rel and
                   'application/rss+xml' in response.headers.get('Content-Type','').lower(),rel)
            remote=ET.fromstring(response.read())
        verify_feed(remote,ET.parse(root/rel).getroot(),rel)
    pending = dict(pages)
    initial=len(pending)
    feeds=set(CODES)
    checked_map=False
    for attempt in range(10):
        issues=[]
        if not checked_map:
            try:
                resource = 'sitemap.xml'
                with urlopen(production_request(BASE+'/sitemap.xml'),timeout=15) as response:
                    ensure(parse_table(ET.fromstring(response.read()))==pages,'Live alternate links differ from checkout')
                resource = 'robots.txt'
                with urlopen(production_request(BASE+'/robots.txt'),timeout=15) as response:
                    crawl_check(response.read().decode('utf-8-sig'),pages,deployed=True)
                if 'media.html' in pages:
                    resource = 'assets/media.css'
                    with urlopen(production_request(BASE + MEDIA_CSS), timeout=15) as response:
                        ensure(response.status == 200 and response.url == BASE + MEDIA_CSS and
                               'text/css' in response.headers.get('Content-Type', '').lower() and
                               response.read() == (root / resource).read_bytes(),
                               'Deployed media stylesheet differs from release')
                checked_map=True
            except Exception as exc:
                issues.append(f'{resource}: {exc}')
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            tasks={pool.submit(page_read,item):item[0] for item in pending.items()}
            for task,rel in tasks.items():
                try:
                    task.result()
                    del pending[rel]
                except Exception as e:
                    issues.append(f'{rel} {e}')
        for lang in list(feeds):
            try:
                feed_read(lang)
                feeds.remove(lang)
            except Exception as e:
                issues.append(f'{lang} {e}')
        if not issues:
            print(json.dumps({'international_gate':'PASS','live_pages':initial,'x_robots':'no noindex directive', 'Baiduspider':'blocked by Cloudflare robots.txt'}))
            return
        print('Waiting for publication',len(issues),issues[:4],flush=True)
        if attempt<9:
            time.sleep(20)
    raise SystemExit(str(issues))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--live",action="store_true")
    args=parser.parse_args()
    (live if args.live else local)(ROOT)
