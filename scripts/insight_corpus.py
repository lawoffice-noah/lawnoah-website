"""Read the already approved article content, bind translations to it and preserve references."""
from __future__ import annotations

import hashlib
from html import escape
import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup, NavigableString

from intl_insights import BASE, LANGS, SLUG, _check, _date, _text, _read, digest

CODES = ('ko', 'en', *LANGS)
NAMES = dict(zip(CODES, ['김보경', 'Bo Gyeong Kim', '金宝京（キム・ボギョン）', 'Bo Gyeong Kim', '金宝京']))
TOPIC = {
    'corporate': dict(zip(CODES, ['기업·거래','Corporate & Commercial','企業法務・取引','Unternehmen und Handel','企业与交易'])),
    'technology': dict(zip(CODES, ['기술·개인정보','Technology & Privacy','技術・個人情報','Technologie und Datenschutz','技术与个人信息'])),
    'individuals': dict(zip(CODES, ['개인·가족·재산','Individuals, Family & Property','個人・家族・財産','Privatpersonen, Familie und Vermögen','个人、家庭与财产'])),
    'regulatory': dict(zip(CODES, ['규제·제도','Regulation & Institutions','規制・制度','Regulierung und Institutionen','监管与制度'])),
}
STRINGS = {
 'all': ['전체','All','すべて','Alle','全部'],
 'more': ['관련 인사이트','Related insights','関連する記事','Weitere Beiträge zum Thema','相关文章'],
 'table': ['표','Table','表','Tabelle','表格'],
 'slide': ['','', '表は横にスクロールできます。','Die Tabelle lässt sich seitlich scrollen.','可左右滑动查看表格。'],
 'origin': ['', '', '韓国語版の初回公開日','Koreanische Erstveröffentlichung','韩文原文首发'],
 'publication': ['', '', '日本語版公開日','Deutsche Fassung veröffentlicht','中文版发布'],
 'scope': ['', '', '韓国法', 'Südkoreanisches Recht', '韩国法律'],
 'source': ['근거자료','Source','出典','Quelle','来源'],
}
BLOCKS = ('li:has(p) > strong, li:has(p) > div > a, :is(aside,blockquote,div) > strong, '
          'h2,h3,th,td,li,p,pre')
CASE_ID = r'(?:[0-9○]{2,4})(?:다|두|도|나|모|므|재다|스|마|허|헌바|헌마|헌가|헌라|헌사|카합|라|구합|누|가단|가합|카단|아|후|고합|고단|고정|추|카기|감도|재도|그|타경|바|구단|후|구|수|카|자|다카|노|드단|르|허가|부)[0-9○]+'
KOREAN = re.compile(r'[가-힣]')
SAFE_TAGS = set('article aside h2 ul ol li p h3 td th table tbody thead tr section div strong code pre span br blockquote sup a em'.split())
SAFE_ATTRS = set('href id aria-label class target rel scope role tabindex align start'.split())


def label(code, key):
    return STRINGS[key][CODES.index(code)]


def name_path(root, code, slug):
    _check(isinstance(slug,str) and SLUG.fullmatch(slug) and slug not in ('index','topics'),slug)
    return (root if code == 'ko' else root/code) / 'insights' / (slug + '.html')


def text(node):
    return ' '.join(node.get_text().split())


def nodes(article):
    return [n for n in article.select(BLOCKS) if not n.select_one('p,li') and not "ni-table-hint" in n.get("class",()) and text(n)]


def _check_url(url):
    parsed = urlsplit(url)
    _check(parsed.scheme=='https' and parsed.hostname and parsed.username is None
           and parsed.password is None and parsed.port in (None,443)
           and not re.search(r'[\s\x00-\x1f<>"\\]|jsessionid|utm_source=chatgpt',url,re.I),'source URL')


# Only direct, same-edition links to individual Insights may use this form.
READING_PATH = re.compile(r'/insights/[a-z0-9]+(?:-[a-z0-9]+)*')

def _prepare(soup):
    body = soup.select_one('article.ni-body')
    _check(body is not None, 'missing original body')
    for node in body.select('.ni-article-bottom,.ni-report-actions'):
        node.decompose()
    for a in body.select('a[href]'):
        url = a['href']
        if READING_PATH.fullmatch(url.removeprefix('/en')) and a.parent.name == 'p' and 'ni-reading' in a.parent.get('class', []):
            continue
        if not url.startswith('#') and url.removeprefix('/en') not in ('/disclaimer','/contact','/note'):
            _check_url(url)
    for tag in body.find_all(True):
        _check(tag.name in SAFE_TAGS and tag.attrs.keys() <= SAFE_ATTRS,'unsupported source element')
    return body


@lru_cache(maxsize=150)
def _read_source(raw, slug, code):
    soup = BeautifulSoup(raw,'lxml')
    art = [json.loads(t.string) for t in soup.select('script[type="application/ld+json"]')]
    info = next(n for n in art if n.get('@type')=='Article')
    start, end = info['datePublished'][:10], info.get('dateModified', info['datePublished'])[:10]
    _check(_date(start) <= _date(end),slug)
    section = text(soup.select_one('.ni-breadcrumb li:last-child'))
    topic = next(t for t, names in TOPIC.items() if names[code] == section)
    body = _prepare(soup)
    hrefs = [x['href'] for x in body.select('a[href^="https://"]')]
    head = [text(soup.h1), text(soup.select_one('.ni-article-summary'))]
    # Bind the structure, ordered references, footnotes and the legal basis date, not navigation.
    revision = digest({'language':code, 'slug':slug, 'head':head, 'topic':topic,
                       'publication':start, 'modified':end, 'body':str(body),
                       'authorLine':text(soup.select_one('.ni-author-line'))})
    layout = str(body)
    summary_refs = [a["href"] for a in soup.select('.ni-article-summary sup a[href]')]
    _check(all(re.fullmatch(r'#source-\d+',h) for h in summary_refs), 'unexpected summary note')
    inline = {}
    for i,node in enumerate(nodes(body),3):
        supers = node.select("sup")
        if any(s.next_sibling and str(s.next_sibling).strip() and
               getattr(s.next_sibling, "name", "") != "sup" for s in supers):
            for j,sup in enumerate(supers,1):
                sup.replace_with("{{"+str(j)+"}}")
            inline[str(i)] = text(node)
    body = BeautifulSoup(layout,'lxml').article
    for tag in body.select('sup,.ni-table-hint'):
        tag.decompose()
    units = head + [text(n) for n in nodes(body)]
    return dict(slug=slug, language=code, topic=topic, date=start, modified=end,
                title=head[0], summary=head[1], summaryRefs=summary_refs, inline=inline, units=units, urls=hrefs, layout=layout, sha256=revision)


def source(root, slug, lang='ko'):
    path = name_path(root, lang, slug)
    _check(path.is_file() and not path.is_symlink() and path.resolve().is_relative_to(root.resolve()), path)
    return _read_source(path.read_text(encoding='utf-8'),slug,lang)


def index(root):
    slugs = {p.stem for p in (root/'insights').glob('*.html')}
    _check(slugs and slugs == {p.stem for p in (root/'en/insights').glob('*.html')}, 'KO/EN article mismatch')
    return {slug:(source(root,slug), source(root,slug,'en')) for slug in sorted(slugs)}


def changes(previous, new):
    """Mark only changed source segments as needing translation, preserving repetitions in order."""
    from difflib import SequenceMatcher
    old = previous.get('segments', [])
    new_hashes = segment_keys(new)
    matched = {}
    for i,j,n in SequenceMatcher(None,old,new_hashes,autojunk=False).get_matching_blocks():
        matched.update({j+k:i+k for k in range(n)})
    return matched


def segment_keys(article):
    return [hashlib.sha256(article.get("inline",{}).get(str(i),unit).encode()).hexdigest()
            for i,unit in enumerate(article['units'],1)]


def aligned(article, code, values):
    _check(code in LANGS and isinstance(values,list) and len(values)==len(article['units']),
           f'{code} {article["slug"]} alignment')
    for idx, (ko, dst) in enumerate(zip(article['units'],values,strict=True),1):
        ref=f'{code}/{article["slug"]} block {idx}'
        _text(dst,ref)
        markers = re.findall(r'\{\{\d+\}\}',dst)
        _check(markers==re.findall(r'\{\{\d+\}\}',article.get("inline",{}).get(str(idx),""))
               and dst.count("{{")==dst.count("}}")==len(markers), ref+' citation position')
        _check(not re.search(r'[\r\n]|<[/!]?[a-zA-Z][^>]*>|:chatgpt|utm_source=chatgpt',dst),ref)
        _check(not KOREAN.search(re.sub(CASE_ID,'',dst)),f'{ref} Korean residue')
        if len(ko)>32 and len(re.findall('[가-힣]',ko))>10:
            _check(re.search(r'[ぁ-ヿ一-鿿]' if code=='ja' else r'[一-鿿]' if code=='zh-cn' else r'[a-zA-ZäöüÄÖÜß]',dst),ref)
    return values


def _localized_body(article, code, values, nav):
    """Translate text only. The approved Korean DOM owns all URLs, anchors and table geometry."""
    soup = BeautifulSoup(article['layout'],'lxml')
    body = soup.article
    for i,table in enumerate(body.select('table'),1):
        if 'ni-table-wrap' not in table.parent.get('class', []):
            wrapper=soup.new_tag('div',attrs={'class':'ni-table-wrap','role':'region','tabindex':'0'})
            table.wrap(wrapper)
        for el in (table, table.parent):
            el['aria-label'] = label(code,'table')+' '+str(i)
    for hint in body.select('.ni-table-hint'):
        hint.string = label(code,'slide')
    for link in body.select('a[href="/disclaimer"]'):
        link['href'] = f'/{code}/disclaimer'
        link.string = nav['disclaimer']+' →'
    for sup in body.select('sup a[href^="#"]'):
        sup['aria-label'] = label(code,'source')+' '+sup.get_text(strip=True).strip('[]')
    for unit, dst in zip(nodes(body),values[2:],strict=True):
        notes = [x.extract() for x in unit.select('sup')]
        links = [x.extract() for x in unit.select('a[href]')]
        emphasized = unit.find('strong',recursive=False) is not None and len(unit.find_all(recursive=False))==1 and not unit.get_text(strip=True).strip()=='' and not unit.find_all(string=True,recursive=False)
        unit.clear()
        if "{{" in dst:
            chunks=re.split(r'\{\{\d+\}\}',dst)
            _check(not links and len(chunks)==len(notes)+1, 'inline citation drift')
            for chunk,sup in zip(chunks[:-1],notes,strict=True):
                unit.append(NavigableString(chunk))
                unit.append(sup)
            if chunks[-1]:
                unit.append(NavigableString(chunks[-1]))
            continue
        if (unit.name == 'p' and 'ni-reading' in unit.get('class', [])):
            _check(len(links) == 1 and READING_PATH.fullmatch(links[0]['href']), 'invalid related Insight')
            links[0]['href'] = '/' + code + links[0]['href']
            links[0].string = dst
            unit.append(links[0])
        elif len(links)==1 and (unit.name=='li' and unit.find_parent(class_='ni-sources') or
                             unit.name=='p' and unit.find_parent(class_='ni-sources')):
            links[0].string = dst
            unit.append(links[0])
        else:
            if emphasized:
                strong=soup.new_tag('strong')
                strong.string=dst
                unit.append(strong)
            else:
                unit.append(NavigableString(dst))
            for number,link in enumerate(links,1):
                link.string = '[' + label(code,'source')+' '+str(number)+']'
                unit.append(' ')
                unit.append(link)
        for sup in notes:
            unit.append(sup)
    for tag in body.select('[aria-label]'):
        if KOREAN.search(tag['aria-label']):
            tag['aria-label']=nav['sources'] if tag.find_parent(class_='ni-sources') else nav['contents']
    _check(Counter(a['href'] for a in body.select('a[href^="https://"]'))==Counter(article['urls']),
           'missing external reference '+article['slug'])
    _check(not KOREAN.search(re.sub(CASE_ID,'',body.get_text())), 'untranslated body '+article['slug'])
    contents = []
    for tag in body.select('h2'):
        holder=tag if tag.has_attr('id') else tag.parent
        if holder.get('id'):
            contents.append([holder['id'], text(tag)])
    _check(contents and len(contents)==len(set(x for x,_ in contents)), 'table of contents')
    return body.decode_contents(), contents


def localized(origin, record, nav):
    code=record['language']
    slug=record['slug']
    _check(set(record)=={'language','slug','date','modified','source','units'},slug)
    _check(slug==origin['slug'] and record['source']==origin['sha256'], 'stale translation '+slug)
    _check(_date(record['date']) <= _date(record['modified']), 'translation dates')
    values=aligned(origin,code,record['units'])
    body,toc=_localized_body(origin,code,values,nav)
    summary_html=escape(values[1])
    for link in origin["summaryRefs"]:
        number=link.removeprefix('#source-')
        note=f'[{number}]'
        _check(summary_html.count(note)==1 and f'id="{link[1:]}"' in body, 'summary citation')
        summary_html=summary_html.replace(note, f'<sup><a href="{link}" aria-label="{label(code,"source")} {number}">{note}</a></sup>')
    return dict(slug=slug, summaryHtml=summary_html, translation=slug, language=code, title=values[0], summary=values[1],
                category=TOPIC[origin['topic']][code], topic=origin['topic'],
                date=record['date'],modified=record['modified'],origDate=origin['date'],rich=body,toc=toc,
                sources=[{'url':url} for url in dict.fromkeys(origin['urls'])])


def abs_content(body, url):
    node=BeautifulSoup(body,'html.parser')
    for anchor in node.select('[href]'):
        anchor['href']=urljoin(url,anchor['href'])
    return node.decode_contents()
