"""Build an offline review copy, distinct from article output and the approval records."""
from html import escape
from pathlib import Path
import re

from bs4 import BeautifulSoup
from insight_corpus import CODES,NAMES
from intl_insights import _check
from intl_site import NAMES as LANGUAGES

HEAD='''<!doctype html><html lang="ko"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>LAW NOAH | 인사이트 5개 언어 대조본</title>
<style>
*{box-sizing:border-box}body{color:#282323;background:#fcf9f5;margin:0 auto;padding:24px clamp(14px,5vw,64px) 60px;
max-width:1450px;font:16px/1.77 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;overflow-wrap:anywhere}
header{border-top:4px solid #782437;margin-bottom:30px;padding-top:20px}
h1{letter-spacing:-.03em;font-size:clamp(25px,4vw,40px);line-height:1.36}h2{margin-top:2.25em;line-height:1.5}
small,.note{color:#635857;font-size:.91rem}a,summary,h2{color:#782437}a{text-underline-offset:4px}strong{font-weight:650}
details{border-top:1px solid #d9cdc3}summary{cursor:pointer;font-weight:bold;line-height:1.6;padding:16px 4px}
summary:hover{background:#f6ece7}details[open]>summary{background:#f6ece7}details.book>summary{font-size:1.09rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,530px),1fr));gap:12px}
.grid details{background:#fff;min-width:0;border:1px solid #e3d9d4}.grid summary{padding:12px}.grid details[open]{grid-column:1/-1}
.grid:has(details[open]~details[open]) details[open]{grid-column:auto}
article{padding:0 clamp(12px,3vw,40px) 20px;max-height:77vh;overflow:auto;overscroll-behavior:contain;hyphens:auto}
article>h2:first-child{margin-top:20px;color:#272022}article h2{font-size:1.3rem}article h3{font-size:1.08rem}
table{border-collapse:collapse;width:100%;font-size:.92rem}td,th{text-align:left;vertical-align:top;border:1px solid #e6dcd4;padding:8px;min-width:5em}
th{background:#f4efeb}div.ni-table-wrap{overflow-x:auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}ol,ul{padding-left:1.5em}
aside,blockquote{border-left:3px solid #873147;background:#fbf5ef;padding:.7em 1em;margin:12px 0}
.small{font-size:.86rem;color:#665b55;line-height:1.55;padding:8px 0}.more{display:inline-block;margin:12px 0 18px}
@media print{article{max-height:none;overflow:visible}.grid{display:block}details:not([open]){display:none}}
</style></head>'''

def body_html(source, prefix):
    soup=BeautifulSoup(source,'lxml')
    for tag in soup.find_all(True):
        for attr in list(tag.attrs):
            if attr not in ('id','class','href','scope','colspan','rowspan','start'):
                del tag[attr]
        if tag.has_attr('id'): tag['id']=prefix+tag['id']
        if tag.has_attr('href'):
            link=tag['href']
            if link.startswith('#'): tag['href']='#'+prefix+link[1:]
            elif link.startswith('/'): tag['href']='https://lawnoah.com'+link
            else: _check(link.startswith('https://'),'review link')
            if not link.startswith('#'):
                tag['rel']='noreferrer noopener'
                tag['target']='_blank'
    return soup.body.decode_contents()


def build(request,pairs,editions,comparison):
    by_slug={key:{r['slug']:r for r in records} for key,records in editions.items()}
    out=[HEAD,'<body id="top"><header><strong>LAW NOAH　 /　 INSIGHTS</strong><h1>인사이트 5개 언어 본문 대조본</h1>',
         f'<p>공개 승인 전 · 검토 기준일 {request["date"]} · 대상 {len(request["changed"])}편</p>',
         '<p>한국어 제목을 열고 읽을 언어를 선택하세요. 넓은 화면에서 두 언어를 열면 나란히 볼 수 있습니다. '
         '기존 글은 최초 발행일, 새 번역은 예정일을 표시했습니다. 본문 속 법률 정보의 기준일은 원문에 따릅니다.</p>',
         '<p class="note">검토용 복사본입니다. 외부 원문 링크를 눌렀을 때만 해당 사이트로 이동합니다. '
         '검토본을 열거나 읽는 것으로 승인되지는 않습니다.</p>',
         '<div class="small">검토 묶음 SHA-256　'+request['sha256']+'</div></header>']
    for i,slug in enumerate(request['order'],1):
        if slug not in request['changed']: continue
        ko,en=pairs[slug]
        record=comparison['articles'][slug]
        out.append(f'<details class="book"><summary>{i:02}　{escape(ko["title"])}</summary>')
        out.append(f'<p class="small">{escape(slug)}　·　원문 {record["koBlocks"]:,}개 단위　·　외부 참조 {record["referenceCount"]}곳</p><div class="grid">')
        for code in CODES:
            r=ko if code=='ko' else en if code=='en' else by_slug[code][slug]
            html=r['layout'] if 'layout' in r else '<article>'+r['rich']+'</article>'
            clean=body_html(html,f'r{i}-{code}-')
            article=BeautifulSoup(clean,'lxml').article
            out.append(f'<details><summary>{LANGUAGES[code]}　<span class="note">{NAMES[code]}</span></summary>'
                       f'<article lang="{code}"><h2>{escape(r["title"])}</h2>'
                       f'<p class="small">{NAMES[code]} · {r["date"]}</p>'
                       f'<aside>{escape(r["summary"])}</aside>{article.decode_contents()}</article></details>')
        out.append('</div><a class="more" href="#top">처음으로 ↑</a></details>')
    out.append('</body></html>')
    return ''.join(out)
