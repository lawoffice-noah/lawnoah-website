"""Private editorial workspaces and five-edition, hash-bound release manifests.

Usage is documented in docs/intl-insights.md. No routine infers an approval from a successful build.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path

from intl_insights import LANGS, KST, _read, _date, _check, digest
import insight_corpus as corpus
import insight_audit as audit

def catalog(root):
    return _read(root/MANIFEST,limit=16*1024*1024)


ROOT = Path(__file__).resolve().parents[1]
EDITOR = '김보경'
FOLDER = Path('.github/insights')
MANIFEST = FOLDER/'catalog.json'
REQUIRED = ('officialSources', 'legalMeaning', 'datesAndNumbers', 'scopeAndExceptions',
            'terminology', 'noOmissionsOrAdditions')


def write(path, value):
    content = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)+'\n'
    _check(not path.is_symlink(), path)
    path.parent.mkdir(parents=True,exist_ok=True)
    if not path.exists() or path.read_text(encoding='utf-8')!=content:
        path.write_text(content,encoding='utf-8')


def dictionary(root):
    d=_read(root/'locales'/'insight-glossary.json')
    _check(d['columns']==list(corpus.CODES) and d['person']==corpus.NAMES and d['brand']=='LAW NOAH'
           and d['officialHanja']=='金寶京' and d['jurisdiction']=='KR', 'glossary identification')
    _check(all(len(row)==5 and all(isinstance(k,str) and k.strip() for k in row) for row in d['terms'])
           and len({r[0] for r in d['terms']})==len(d['terms']), 'incomplete or repeated legal term')
    return d


def rank(root, pairs):
    # Published list order is editorial, including ties in publication date.
    from bs4 import BeautifulSoup
    order=[]
    for i in range(1,10001):
        f = root / ('note.html' if i==1 else f'note-page-{i}.html')
        if not f.exists():
            break
        soup=BeautifulSoup(f.read_text(encoding='utf-8'),'lxml')
        order.extend(a['href'].split('/')[-1] for a in soup.select('.ni-list a.ni-card[href]'))
    _check(len(order)==len(set(order)) and set(order)<=pairs.keys(), 'archive loses, repeats or refers to a missing article')
    additions=sorted(set(pairs)-set(order), key=lambda x:(pairs[x][0]['date'],x),reverse=True)
    return additions+order


def render_set(root, pairs, order, translations):
    _check(len(order)==len(set(order)) and set(order)==set(pairs)==set(translations), 'incomplete catalog')
    nav={c:_read(root/'locales'/f'{c}.json')['nav'] for c in LANGS}
    releases={c:[] for c in LANGS}
    for slug in order:
        ko,en=pairs[slug]
        _check(ko['topic']==en['topic'],slug+' category')
        rows=translations[slug]
        _check(set(rows)==set(LANGS),slug+' missing edition')
        for code in LANGS:
            rec=rows[code]
            _check(rec['language']==code and rec['slug']==slug, 'translation identity')
            releases[code].append(corpus.localized(ko,rec,nav[code]))
    return releases


def signature(pair, records):
    return {'ko':pair[0]['sha256'], 'en':pair[1]['sha256'],
            **{code:digest(records[code]) for code in LANGS}}


def approved(document, want, phase):
    _check(document.get('approvedBy')==EDITOR and document.get('sha256')==want and
           document.get('phase')==phase, 'missing or stale '+phase+' approval')
    _date(document['approvedOn'])


def source_approval(doc, ko):
    # Only the initial migration may refer to the already published revision.
    # Do not pretend a publication timestamp was the date of a fresh approval.
    if doc.get('phase')=='preapproved-korean':
        baseline = _read(Path(__file__).with_name('insight_migration.json'))
        _check(doc.get('sourceCommit')=='88fda8874025b66f23ff0e4abf254b0ee7e5a007'
               and baseline.get(ko['slug'])==ko['sha256'], 'not an authorized migration')
        _check(doc.get('sha256')==ko['sha256'] and doc.get('publishedOn')==ko['date'], 'preapproved Korean revision')
        return ko['date']
    approved(doc,ko['sha256'],'korean')
    return doc['approvedOn']


def review_checks(doc, want, findings):
    _check(doc.get('sha256')==want and isinstance(doc.get('reviewer'),str)
           and doc['reviewer'].strip() and set(doc.get('checks',{}))==set(REQUIRED)
           and all(b is True for b in doc['checks'].values()), 'incomplete independent review')
    _date(doc['reviewedOn'])
    _check(doc.get('comparison')==digest(findings) and isinstance(doc.get('resolution'),str)
           and doc['resolution'].strip(), 'review not bound to this comparison')


def published(root):
    """Validate both legacy editions, every translation, both approvals and sign-off evidence."""
    directory=root/FOLDER
    _check(not directory.is_symlink() and not directory.parent.is_symlink(),directory)
    dictionary(root)
    meta=catalog(root)
    pairs=corpus.index(root)
    _check(meta.get('version')==2 and set(meta['articles'])==set(pairs)
           and {f.name for f in directory.iterdir()}=={'catalog.json', *LANGS}, 'unexpected five-edition inventory')
    translations={s:{} for s in pairs}
    for code in LANGS:
        folder=directory/code
        _check(not folder.is_symlink() and {f.name for f in folder.iterdir()}==
               {s+ext for s in pairs for ext in ('.json','.approval.json')}, 'stale or missing '+code)
        for slug in pairs:
            translations[slug][code]=_read(folder/(slug+'.json'))
    for slug, pair in pairs.items():
        record=meta['articles'][slug]
        sig=signature(pair,translations[slug])
        _check(record['hashes']==sig, slug+' drift, re-review all affected editions')
        _check(record['segments']==corpus.segment_keys(pair[0]) and record['history']
               and record['history'][-1]['hashes']==sig,slug+' source revision mismatch')
        initial=source_approval(record['sourceApproval'],pair[0])
        if record['sourceApproval']['phase']=='preapproved-korean':
            _check(record['history'][0]['hashes']['ko']==sig['ko'],slug+' fresh KO approval required')
        review_checks(record['review'],digest(sig),audit.item(*pair,translations[slug]))
        approved(record['approval'],digest(sig),'publication')
        _check(initial<=record['review']['reviewedOn']<=
               record['approval']['approvedOn'], 'out of order approval')
        for code in LANGS:
            receipt=_read(directory/code/(slug+'.approval.json'))
            _check(receipt=={'approvedBy':EDITOR,'approvedOn':record['approval']['approvedOn'],
                             'sha256':sig[code]}, slug+' '+code)
    return render_set(root,pairs,meta['order'],translations)


def private(root, work):
    _check(not work.resolve().is_relative_to(root.resolve()) and
           not root.resolve().is_relative_to(work.resolve()),'use a separate private directory')


def prepare(root, work):
    """Do not overwrite private edits. Reuse only unchanged KO segments for a fresh revision."""
    private(root,work)
    _check(not work.exists(), 'use a fresh workspace')
    pairs=corpus.index(root)
    old=catalog(root)['articles'] if (root/MANIFEST).exists() else {}
    for slug,(ko,en) in pairs.items():
        path=work/slug
        prev=old.get(slug,{})
        same=corpus.changes(prev,ko)
        write(path/'ko.txt','\n'.join(ko['units'])+'\n')
        write(path/'en.txt','\n'.join(en['units'])+'\n')
        write(path/'basis.json',dict(ko=ko['sha256'],en=en['sha256'],topic=ko['topic'],
             links=ko['urls'],inlineCitations=ko['inline'],requiresTranslation=[i+1 for i in range(len(ko['units'])) if i not in same]))
        for code in LANGS:
            existing=_read(root/FOLDER/code/(slug+'.json'))['units'] if slug in old else []
            values=[existing[same[i]] if i in same else '' for i in range(len(ko['units']))]
            write(path/(code+'.txt'),'\n'.join(values)+'\n')
    print(f'Extracted {len(pairs)} KO/EN pairs for private review')


def collect(root,work,day):
    private(root,work)
    _date(day)
    pairs=corpus.index(root)
    old=catalog(root)['articles'] if (root/MANIFEST).exists() else {}
    pending={}
    errors=[]
    for slug,(ko,en) in pairs.items():
        path=work/slug
        basis=_read(path/'basis.json')
        for base in (ko,en):
            code=base['language']
            _check(basis[code]==base['sha256'] and
                   (path/(code+'.txt')).read_text(encoding='utf-8').splitlines()==base['units'],
                   slug+' changed source or legacy English')
        pending[slug]={}
        for code in LANGS:
            try:
                draft=path/(code+'.txt')
                lines=corpus.aligned(ko,code,draft.read_text(encoding='utf-8').splitlines())
                before=_read(root/FOLDER/code/(slug+'.json')) if slug in old else {}
                record=dict(language=code, slug=slug, source=ko['sha256'], units=lines,
                            date=before.get('date',day), modified=day)
                if before.get('units')==lines and before.get('source')==ko['sha256']:
                    record=before
                _check(record['date']<=record['modified']<=day and ko['date']<=day,'dates')
                pending[slug][code]=record
            except (OSError,ValueError) as exc:
                errors.append(f'{slug}/{code}: {exc}')
    if errors:
        raise ValueError(f'{len(errors)} unfinished editions\n'+'\n'.join(errors))
    order=rank(root,pairs)
    releases=render_set(root,pairs,order,pending)
    summaries={s:signature(pairs[s],pending[s]) for s in order}
    changed={s:digest(sig) for s,sig in summaries.items() if old.get(s,{}).get('hashes')!=sig}
    glossary=digest(dictionary(root))
    request={'version':2,'glossary':glossary,'date':day,'order':order,'changed':changed,
             'hashes':summaries,'sha256':digest({'order':order,'hashes':summaries,'glossary':glossary})}
    return request,pairs,pending,releases


def materialize(root,work,day,decision):
    """Validate the external operator record before writing a single publishable file."""
    private(root,work)
    _check(not decision.resolve().is_relative_to(root.resolve()),'keep decisions outside the checkout')
    request,pairs,pending,releases=collect(root,work,day)
    _check(request==_read(work/'request.json') and request['changed'], 'rebuild the preview')
    old=catalog(root) if (root/MANIFEST).exists() else {'articles':{}}
    signed=_read(decision,limit=4*1024*1024)
    approved(signed,request['sha256'],'publication')
    _check(signed['approvedOn']==day==datetime.now(KST).date().isoformat(), 'confirm publication date')
    _check(set(signed['articles'])==set(request['changed']), 'approval set')
    articles=dict(old['articles'])
    for slug, bundle in request['changed'].items():
        info=signed['articles'][slug]
        sig=request['hashes'][slug]
        initial=source_approval(info['sourceApproval'],pairs[slug][0])
        if info['sourceApproval']['phase']=='preapproved-korean' and old['articles']:
            _check(slug in old['articles'] and
                   old['articles'][slug]['sourceApproval']==info['sourceApproval'], 'renew Korean approval')
        review_checks(info['review'],bundle,audit.item(*pairs[slug],pending[slug]))
        _check(initial<=info['review']['reviewedOn']<=day,
               'out of order review')
        _check(isinstance(info.get('reason'),str) and info['reason'].strip(), 'revision reason')
        history=articles.get(slug,{}).get('history',[])
        articles[slug]=dict(hashes=sig,segments=corpus.segment_keys(pairs[slug][0]),
             sourceApproval=info['sourceApproval'], review=info['review'],
             approval=dict(approvedOn=day,approvedBy=EDITOR,sha256=bundle,phase='publication'),
             history=history+[dict(date=day,reason=info['reason'],hashes=sig)])
    folder=root/FOLDER
    for slug in request['changed']:
        for code in LANGS:
            write(folder/code/(slug+'.json'),pending[slug][code])
            write(folder/code/(slug+'.approval.json'),dict(approvedBy=EDITOR,approvedOn=day,
                  sha256=request['hashes'][slug][code]))
    write(root/MANIFEST,dict(version=2,order=request['order'],articles=articles))
    _check(published(root)==releases,'release verification')
    print('Approved set installed locally. Regenerate and verify before creating the publication PR.')


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('action',choices=['inventory','prepare','review','release','verify'])
    cli.add_argument('--work',type=Path)
    cli.add_argument('--day',default=datetime.now(KST).date().isoformat())
    cli.add_argument('--decision',type=Path)
    args=cli.parse_args()
    if args.action=='inventory':
        print(json.dumps({s:{a['language']:{k:a[k] for k in ('title','date','modified','sha256')}
                            for a in pair} for s,pair in corpus.index(ROOT).items()},ensure_ascii=False,indent=2))
    elif args.action=='verify':
        print({c:len(rows) for c,rows in published(ROOT).items()})
    elif args.work is None:
        cli.error('--work is required')
    elif args.action=='prepare':
        prepare(ROOT,args.work)
    elif args.action=='review':
        req,pairs,records,editions=collect(ROOT,args.work,args.day)
        from insight_review import build
        comparison=audit.audit(req,pairs,records)
        write(args.work/'comparison.json',comparison)
        write(args.work/'review.html',build(req,pairs,editions,comparison))
        from insight_preview import preview
        preview(ROOT,args.work,editions,pairs,req)
        write(args.work/'request.json',req)
        print(req['sha256'])
    elif not args.decision:
        cli.error('--decision is required to release')
    else:
        materialize(ROOT,args.work,args.day,args.decision)


if __name__=='__main__':
    main()
