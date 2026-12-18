"""Private press review log. Only approved article metadata travels to .github/media.json."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
from datetime import date, datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from intl_insights import KST, _date, _read, digest as event_digest
from intl_metrics import LANGUAGES, WINDOWS, day, csv_rows, number, show
from media_site import validate_item, validate, digest

ROOT = Path(__file__).resolve().parents[1]
CATALOG = Path('.github/media.json')
CHECKS = ('original', 'identity', 'role', 'rights', 'translations', 'advertising')
BRANDS = ('법률사무소 노아', '김보경 변호사', 'LAW NOAH')
MEASURES = ('impressions', 'clicks', 'referrals', 'inquiries', 'consultations', 'retained')
FIELDS = ('start', 'through', 'language', *MEASURES,
          *(f'{key}_{name}' for key in ('office', 'attorney', 'brand') for name in MEASURES[:2]))


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def private(folder, root):
    directory = folder.resolve()
    require(not directory.is_relative_to(root.resolve()) and
            not any((p / '.git').exists() for p in (directory, *directory.parents)),
            'Keep working files outside all repositories and public paths')
    if directory.exists() and os.name == 'posix':
        require(directory.stat().st_uid == os.geteuid() and directory.stat().st_mode & 0o077 == 0,
                'Use a private directory owned by this user (chmod 700)')
    return directory


def inside(folder, name):
    path = folder / name
    require(path.resolve().is_relative_to(folder) and not path.is_symlink()
            and path.is_file() and path.stat().st_nlink == 1, 'Unsafe private input')
    return path


def save(path, value, public=False):
    require(not path.is_symlink(), 'Refusing symlink')
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as f:
        json.dump(value, f, indent=2, ensure_ascii=False)
        f.write('\n')
    temp = Path(f.name)
    try:
        if public:
            temp.chmod(0o644)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def init(folder, launch):
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    save(folder / 'ledger.json', {'launch': launch.isoformat(), 'events': []})
    with (folder / 'metrics.csv').open('x', encoding='utf-8-sig', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(FIELDS)
        for duration in WINDOWS:
            for lang in LANGUAGES:
                writer.writerow([launch, day(launch, duration), lang] + [''] * (len(FIELDS)-3))


def metrics(folder, ledger, today):
    start = date.fromisoformat(ledger['launch'])
    rows = {}
    for row in csv_rows(inside(folder, 'metrics.csv'), FIELDS):
        end = date.fromisoformat(row['through'])
        key = end, row['language']
        require(row['start'] == str(start) and end in {day(start, n) for n in WINDOWS}
                and key[1] in LANGUAGES and key not in rows, 'Invalid/duplicate reporting period')
        vals = [number(row[f]) for f in FIELDS[3:]]
        funnel = [v for v in vals[3:6] if v is not None]
        require(funnel == sorted(funnel, reverse=True), 'Invalid conversion counts')
        if end <= today:
            rows[key] = vals
        else:
            require(all(v is None for v in vals), 'Incomplete reporting period')
            rows[key] = None
    confirmed = {e['id']:e['item'] for e in ledger['events']
                 if e['action'] == 'live' and e['date'] <= str(today)}
    total = len(confirmed)
    citations = sum(a['type'] == 'citation' and a['placement'] == 'independent'
                    for a in confirmed.values())
    out = ['# 언론보도 성과', '',
           f'{today}까지 운영 확인 누적 {total}건 · 독립적인 인용 {citations}건',
           '기간별 실적은 실제 보도일 기준이며 미확인 값은 —로 표시합니다.', '']
    for n in WINDOWS:
        end = day(start, n)
        out += [f'## {start} ~ {end} ({n}일)', '']
        if end > today:
            out += ['집계 기간이 끝나지 않았습니다.', '']
            continue
        # Count each external article once. Changes and translations are not new placements.
        records = {}
        for e in ledger['events']:
            if e['action'] == 'live' and e['date'] <= str(end):
                records[e['id']] = e['item']
        articles = [a for a in records.values() if str(start) <= a['published'] <= str(end)]
        cited = sum(a['type'] == 'citation' and a['placement'] == 'independent' for a in articles)
        out += [f'운영 확인 기록 중 실제 보도일 기준 {len(articles)}건 · 독립적인 인용 {cited}건', '',
                '|지표|' + '|'.join(LANGUAGES) + '|', '|---|' + '---:|'*len(LANGUAGES)]
        labels = ['언론보도 노출', '언론보도 클릭', '외부 기사 유입', '문의', '상담', '수임']
        labels += [f'{term} {label}' for term in BRANDS for label in ('노출', '클릭')]
        for i, label in enumerate(labels):
            out.append('|' + label + '|' + '|'.join(show(rows[(end, lang)][i])
                       if (end, lang) in rows else '—' for lang in LANGUAGES) + '|')
        out.append('')
    return '\n'.join(out)


def verify_proof(folder, proof, key, sha):
    require(proof['id'] == key and proof['sha256'] == sha, 'Stale proof')
    require(set(proof) - {'evidence'} == {'id', 'sha256', 'reviewer', 'brand', 'basis', 'checks'}
            and set(proof['checks']) == set(CHECKS)
            and all(proof['checks'][k] is True for k in CHECKS)
            and all(isinstance(proof[k], str) and proof[k].strip() for k in ('basis', 'brand', 'reviewer')),
            'Review incomplete')
    if 'evidence' in proof:
        h = hashlib.sha256()
        with inside(folder, proof['evidence']).open('rb') as f:
            for chunk in iter(lambda: f.read(65536), b''):
                h.update(chunk)
        return h.hexdigest()
    return None


def process(folder, root, args, ledger):
    action = args.action
    events = ledger['events']
    info = {}
    if action in ('draft', 'review'):
        info = _read(inside(folder, args.file))
        key = info['id']
    else:
        key = args.id
    history = [e for e in events if e['id'] == key]
    if action == 'history':
        return history
    event = {'id': key, 'action': action, 'at': datetime.now(KST).isoformat(timespec='seconds')}
    previous = history[-1] if history else {}
    if action == 'draft':
        require('approval' not in info, 'Submit unapproved fields only')
        validate_item(info, root, approved=False)
        event.update(item=info, sha256=digest(info))
    else:
        require(history, 'Unknown item')
        entry = next(e for e in reversed(history) if e['action'] == 'draft')
        item, sha = entry['item'], entry['sha256']
        require(digest(item) == sha, 'Modified draft')
        event['sha256'] = sha
        if action == 'review':
            require(previous['action'] == 'draft' and info['sha256'] == sha, 'Stale draft')
            event.update(evidenceSha256=verify_proof(folder, info, key, sha), review=info, item=item)
        elif action == 'approve':
            require(previous['action'] == 'review' and previous['sha256'] == args.hash == sha
                    and args.by == '김보경', 'Review and matching representative authorization required')
            require(previous['item'] == item
                    and previous['evidenceSha256'] == verify_proof(folder, previous['review'], key, sha),
                    'Reviewed content or evidence changed')
            _date(args.date)
            item = dict(item, approval={'by': args.by, 'date': args.date, 'sha256': sha, 'verified': True})
            validate({'version': 1, 'items': [item]}, root)
            event.update(item=item)
        elif action == 'check':
            _date(args.date)
            event.update(date=args.date, status=args.status, url=item['url'])
        elif action in ('export', 'withdraw', 'live'):
            target = root / CATALOG
            require(target.resolve() == root.resolve() / CATALOG, 'Unsafe catalog destination')
            catalog = _read(target, limit=16*1024*1024)
            validate(catalog, root)
            current = next((a for a in catalog['items'] if a['id'] == key), None)
            if action == 'live':
                _date(args.date)
                require(previous['action'] == 'export' and current and digest(current) == sha
                        and args.date >= current['approval']['date']
                        and re.fullmatch('[0-9a-f]{40}', args.commit), 'Confirm the exported production version')
                event.update(item=current, date=args.date, commit=args.commit)
            else:
                keep = [a for a in catalog['items'] if a['id'] != key]
                if action == 'withdraw':
                    _date(args.date)
                    require(current and args.by == '김보경' and args.hash == digest(current)
                            and args.date >= current['approval']['date'], 'Withdrawal not authorized')
                    event.update(by=args.by, date=args.date, sha256=args.hash)
                else:
                    require(previous['action'] == 'approve' and digest(previous['item']) == sha,
                            'No fresh approval for this version')
                    approved = previous['item']
                    if current:
                        require(approved['registered'] == current['registered']
                                and approved['modified'] >= current['modified'], 'Invalid revision dates')
                    keep.append(approved)
                catalog['items'] = sorted(keep, key=lambda a: (a['published'], a['id']), reverse=True)
                validate(catalog, root)
                save(target, catalog, public=True)
    event['previous'] = events[-1]['eventSha256'] if events else None
    event['eventSha256'] = event_digest(event)
    events.append(event)
    return event if action == 'review' else {k:event[k] for k in ('id','action','sha256')}


def run(argv=None, root=ROOT):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('folder', type=Path)
    sub = cli.add_subparsers(dest='action', required=True)
    today = datetime.now(KST).date()
    sub.add_parser('init').add_argument('--launch', type=date.fromisoformat, default=today)
    sub.add_parser('report')
    for name in ('draft', 'review'):
        sub.add_parser(name).add_argument('file')
    for name in ('approve','export','live','check','withdraw','history'):
        p = sub.add_parser(name)
        p.add_argument('id')
        if name in ('approve','withdraw'):
            p.add_argument('hash')
            p.add_argument('--by', required=True)
        if name in ('approve','withdraw','live','check'):
            p.add_argument('--date', required=True)
        if name == 'live':
            p.add_argument('--commit', required=True)
        if name == 'check':
            p.add_argument('--status', choices=('unchanged','changed','missing','unavailable'), required=True)
    a = cli.parse_args(argv)
    folder = private(a.folder, root)
    if a.action == 'init':
        init(folder, a.launch)
        return {'initialized': True}
    lock = folder / '.lock'
    lock.touch(mode=0o600, exist_ok=False)
    try:
        path = inside(folder, 'ledger.json')
        data = _read(path, limit=100*1024*1024)
        previous = None
        for e in data['events']:
            require(e['previous'] == previous and e['eventSha256'] == event_digest(
                {k:v for k,v in e.items() if k != 'eventSha256'}), 'Private ledger integrity failure')
            previous = e['eventSha256']
        if a.action == 'report':
            return metrics(folder, data, today)
        result = process(folder, root, a, data)
        if a.action != 'history':
            save(path, data)
        return result
    finally:
        lock.unlink(missing_ok=True)


if __name__ == '__main__':
    try:
        result = run()
        print(result if isinstance(result, str) else json.dumps(result, ensure_ascii=False, indent=2))
    except (ValueError, TypeError, KeyError, OSError, csv.Error) as e:
        raise SystemExit(f'Check private paths, status, schema, approval and dates: {e}') from None
