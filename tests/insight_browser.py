"""Measure responsive overflows on all Insight URLs. All requests served from local files."""
import argparse
import json
import mimetypes
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright
from intl_browser import ORIGIN, ROOT, LANGS, CSP, LAYOUT, path_for, check_language


def exercise(chrome, root, width, screens, counts, failures, sample):
    mobile=width<=820
    ctx=chrome.new_context(viewport={'width':width,'height':900}, is_mobile=mobile, has_touch=mobile,
                           service_workers='block',reduced_motion='reduce')
    errors=[]
    def handle(route):
        request=route.request
        url=urlsplit(request.url)
        if url.hostname!='noah.test' or request.method!='GET':
            return route.abort()
        path=(root/url.path.lstrip('/')).resolve()
        if not path.suffix:
            path=path.with_suffix('.html')
        if not path.is_relative_to(root) or not path.is_file():
            errors.append('missing '+url.path)
            return route.fulfill(status=404,body='Missing')
        kind=mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
        return route.fulfill(path=path,content_type=kind+'; charset=utf-8',
                             headers={'Content-Security-Policy': CSP})
    ctx.route('**/*',handle)
    page=ctx.new_page()
    page.set_default_timeout(4000)
    page.on('pageerror',lambda err:errors.append(str(err)))
    for idx,lang in enumerate(LANGS):
        locale=root if lang=='ko' else root/lang
        files=[*sorted(locale.glob('note*.html')),*sorted((locale/'insights').rglob('*.html'))]
        for path in files:
            name=str(path.relative_to(locale).with_suffix(''))
            if sample and name not in ('note','note-page-10','insights/topics/corporate','insights/electronic-shareholders-meeting-2027','insights/2026-supreme-court-litigation-enforcement-costs-default-interest'):
                continue
            route=path_for(lang,name)
            errors.clear()
            try:
                result=page.goto(ORIGIN+route)
                assert result.ok and page.url==ORIGIN+route
                assert page.locator('h1').is_visible()
                errors+=page.evaluate(LAYOUT)
                issues=page.evaluate("""() => {
                    const m=[...document.querySelectorAll('.ln-language')].find(n=>n.offsetWidth);
                    const paths=[...m.querySelectorAll('a')].map(a=>a.pathname);
                    const overflow=[...document.querySelectorAll('.ni-body table')].filter(t=>{
                        if(t.getBoundingClientRect().right<=innerWidth+2)return false;
                        for(let p=t.parentElement;p&&p!==document.body;p=p.parentElement){
                            if(['auto','scroll'].includes(getComputedStyle(p).overflowX))return false;
                        }
                        return true
                    });
                    return [paths,overflow.length]
                }""")
                assert set(issues[0])=={path_for(t,name) for t in LANGS},issues[0]
                assert not issues[1], 'table overflows'
                counts['screens']+=1
                counts['menu destinations']+=5
                highlight=name in ('note','insights/electronic-shareholders-meeting-2027')
                if screens and highlight:
                    page.screenshot(path=screens/f'{lang}-{width}-{path.stem}.png',animations='disabled')
                if highlight or name in ('note-page-10','insights/topics/corporate'):
                    target=list(LANGS)[(idx+1)%len(LANGS)]
                    check_language(page,lang,name,target,None)
                    assert urlsplit(page.url).path==path_for(target,name)
                    counts['navigation']+=1
            except Exception as exc:
                errors.append(repr(exc)[:300])
            if errors: failures.append([width,route,list(errors[:4])])
    ctx.close()


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--root',type=Path,default=ROOT)
    cli.add_argument('--screens',type=Path)
    cli.add_argument('--chromium')
    cli.add_argument('--widths',type=int,nargs='+',default=[390,1440])
    cli.add_argument('--sample',action='store_true')
    args=cli.parse_args()
    if args.screens: args.screens.mkdir(parents=True,exist_ok=True)
    counts,failures=Counter(),[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=args.chromium,args=['--disable-gpu'])
        for w in args.widths:
            exercise(browser,args.root.resolve(),w,args.screens,counts,failures,args.sample)
        print(json.dumps(dict(browser=browser.version,widths=args.widths,counts=counts,errors=failures),ensure_ascii=False,indent=2))
        browser.close()
    raise SystemExit(int(bool(failures)))
