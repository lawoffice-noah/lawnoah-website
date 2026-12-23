"""Bind synchronized topic, pagination and related links to the existing LAW NOAH layout."""
from __future__ import annotations
import re
from html import escape as esc
from pathlib import Path
from bs4 import BeautifulSoup

import practice_site
from insight_corpus import TOPIC, NAMES, label, source
from intl_insights import PER_PAGE, MARK, _check


def url(code, path):
    return ('' if code=='ko' else '/'+code)+'/'+path


def filters(code, selected, items, description):
    facets = [(None,'note',label(code,'all'))] + [(k,'insights/topics/'+k,v[code])
        for k,v in TOPIC.items() if any(item['topic']==k for item in items)]
    parts = []
    for topic, route, title in facets:
        active=' aria-current="page"' if selected==topic else ''
        parts.append(f'<a{active} href="{url(code,route)}">{esc(title)}</a>')
    return f'<nav aria-label="{esc(description)}" class="ni-filters">'+''.join(parts)+'</nav>'


def link_set(items, article):
    siblings = [r for r in items if r['topic']==article['topic'] and r['slug']!=article['slug']]
    # Keep existing recommendations stable when an unrelated report is added.
    key=lambda r: r.get('origDate',r['date'])
    before=sorted((r for r in siblings if key(r)<=key(article)),key=key,reverse=True)
    after=sorted((r for r in siblings if key(r)>key(article)),key=key)
    return (before+after)[:3]


def related(code, items, article, services):
    practice=practice_site.service_links(code,article["slug"],services,url)
    rows=link_set(items,article)
    if not rows:
        return practice
    links=''.join(f'<li><a href="{url(code,"insights/"+r["slug"])}">{esc(r["title"])}</a></li>'
                  for r in rows)
    return practice+f'<nav class="ni-related" aria-labelledby="ni-related-title"><h2 id="ni-related-title">{label(code,"more")}</h2><ul>{links}</ul></nav>'


def controls(code, article, labels):
    topic=url(code,'insights/topics/'+article['topic'])
    return (f'<a href="{topic}">{esc(article["category"])}</a>',
            f'<span>{label(code,"origin")} <time datetime="{article["origDate"]}">{article["origDate"]}</time></span>',
            f'<span>{label(code,"publication")}</span>')


def replace_section(markup, cls, new):
    pat=r'<section class="'+re.escape(cls)+r'">.*?</section>'
    result,n=re.subn(pat,lambda m:new,markup,flags=re.S)
    _check(n==1,cls+' missing or repeated')
    return result


def write_changed(path, html):
    if not path.exists() or path.read_text(encoding='utf-8')!=html:
        path.write_text(html,encoding='utf-8')


def legacy(root, releases):
    """Use existing KO/EN page shells and card text. Do not rewrite approved article bodies."""
    if not releases['ja'] or 'rich' not in releases['ja'][0]:
        return
    order=[r['slug'] for r in releases['ja']]
    for code in ('ko','en'):
        ko=code=='ko'
        base=root if ko else root/'en'
        items=[source(root,s,code) for s in order]
        services=practice_site.copy_for(root,code)['services']
        cards={}
        top=base/'note.html'
        for path in [top,*sorted(base.glob('note-page-*.html'))]:
            for a in BeautifulSoup(path.read_text(encoding='utf-8'),'lxml').select('a.ni-card[href]'):
                cards[a['href'].rsplit('/',1)[-1]]=a
        for a in items:
            slug=a['slug']
            path=base/'insights'/(slug+'.html')
            old=path.read_text(encoding='utf-8')
            cleaned=re.sub(r'<nav class="ni-(?:related|practice)".*?</nav>', '', old, flags=re.S)
            _check(cleaned.count('</main>')==1,slug)
            updated=cleaned.replace('</main>',related(code,items,a,services)+'</main>')
            body=lambda s:re.search(r'<article\b[^>]*class="ni-body".*?</article>',s,re.S)[0]
            _check(body(old)==body(updated),slug+' protected body')
            write_changed(path,updated)
        def render_list(path, rows, topic=None, number=1, pages=1):
            shell=(path if path.exists() else top).read_text(encoding='utf-8')
            n=len(rows) if topic else len(items)
            count=str(n)+'개 리포트' if ko else f'{n} report'+('s' if n!=1 else '')
            heading=TOPIC[topic][code] if topic else ('전체 인사이트' if ko else 'All insights')
            title='인사이트' if ko else 'Insights'
            html=[f'<section class="ni-list"><div class="ni-list-head"><h2>{esc(heading)}</h2><p>{count}</p></div>',
                  filters(code,topic,items,title),'<div class="ni-cards">']
            for i,a in enumerate(rows,1):
                slug=a['slug']
                card=cards.get(slug)
                if card is None:
                    card=BeautifulSoup(str(next(iter(cards.values()))),'lxml').select_one('a.ni-card')
                    card['href']=url(code,'insights/'+slug)
                    card.p.string=a['summary']
                card.h3.string=a['title']
                meta=card.select('.ni-card-meta span')
                meta[0].string=TOPIC[a['topic']][code]
                meta[1].string=a['date']
                card.select_one('.ni-card-number').string=f'{i+(number-1)*PER_PAGE:02}'
                html.append(str(card))
            html.append('</div>')
            if pages>1:
                prev,next_ = ('이전','다음') if ko else ('Previous','Next')
                html.append('<nav aria-label="Pagination" class="ni-pager">')
                if number>1:
                    href=url(code,'note' if number==2 else f'note-page-{number-1}')
                    html.append(f'<a href="{href}">← {prev}</a>')
                html.append(f'<span>{number} / {pages}</span>')
                if number<pages:
                    html.append(f'<a href="{url(code,"note-page-"+str(number+1))}">{next_} →</a>')
                html.append('</nav>')
            html.append('</section>')
            write_changed(path,replace_section(shell,'ni-list',''.join(html)))
        pages=(len(items)+PER_PAGE-1)//PER_PAGE
        for i in range(pages):
            render_list(top if i==0 else base/f'note-page-{i+1}.html',
                        items[i*PER_PAGE:(i+1)*PER_PAGE],number=i+1,pages=pages)
        for topic in TOPIC:
            rows=[a for a in items if a['topic']==topic]
            if rows:
                render_list(base/'insights'/'topics'/(topic+'.html'),rows,topic)
