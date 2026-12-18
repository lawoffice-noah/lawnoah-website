"""Create a local 30/60/90-day marketing review from aggregate data only."""
from __future__ import annotations

import argparse
import csv
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
LANGUAGES = ('ko', 'en', 'ja', 'de', 'zh-cn')
WINDOWS = (30, 60, 90)
ACTIONS = ('contact', 'submit', 'accepted')
COSTS = ('maintenance_krw', 'translation_krw', 'interpretation_krw')
TOTALS = ('visitors', 'inquiries', 'consultations', 'retained', 'fees_krw', *COSTS)
AREAS = {
    'family', 'inheritance', 'civil', 'real-estate', 'criminal', 'recovery', 'market-entry',
    'contracts', 'corporate-disputes', 'ma', 'school', 'labor', 'administrative',
    'rehabilitation', 'bankruptcy', 'other'
}
# Exact terms only. Do not reproduce clients' free-text queries in an internal report.
TERMS = """한국 변호사|국제이혼|국제상속|한국 채권추심|법률사무소 노아|LAW NOAH|Korean lawyer|Korean law firm|Korea divorce lawyer|Korea debt collection|Korea company formation|韓国 弁護士|韓国 法律事務所|韓国 国際離婚|韓国 相続|韓国 債権回収|韓国 企業法務|韓国 M&A|韓国 進出 法律相談|韓国 養育費|韓国 親権|Rechtsanwalt Südkorea|Anwaltskanzlei Südkorea|Koreanisches Recht|Unternehmensrecht Südkorea|Unternehmensgründung in Südkorea|M&A Südkorea|Forderungseinzug Südkorea|Internationales Familienrecht Korea|韩国律师|韩国律师事务所|中韩离婚|中韩国际离婚|韩国继承|韩国债务追讨|韩国债权回收|韩国公司设立|韩国投资|韩国并购|韩国合同纠纷""".split('|')
KEYWORDS = {term.casefold(): term for term in TERMS}
COUNTRIES = {
    'South Korea': 'KR', 'Japan': 'JP', 'Germany': 'DE', 'China': 'CN', 'Taiwan': 'TW',
    'Hong Kong': 'HK', 'Singapore': 'SG', 'United States': 'US', 'United Kingdom': 'GB',
    'Australia': 'AU', 'Austria': 'AT', 'Switzerland': 'CH', 'Canada': 'CA', 'France': 'FR',
}
NA = '—'


def csv_rows(path, required, exact=True):
    if not path.exists():
        return
    if not path.resolve().is_relative_to(path.parents[0].resolve()) or path.resolve().is_relative_to(ROOT):
        raise ValueError('입력 파일 위치를 확인하세요.')
    with path.open(encoding='utf-8-sig', newline='') as source:
        reader = csv.DictReader(source)
        fields = reader.fieldnames or []
        if (len(fields) != len(set(fields)) or not set(required) <= set(fields)
                or (exact and set(required) != set(fields))):
            raise ValueError('CSV의 헤더를 확인하세요.')
        for row in reader:
            if None in row or None in row.values():
                raise ValueError('CSV의 열 수가 맞지 않습니다.')
            yield row


def number(value):
    if value == '':
        return None
    if not re.fullmatch('[0-9]{1,16}', str(value)):
        raise ValueError('숫자는 쉼표 없는 0 이상의 정수로 입력하세요.')
    return int(value)


def day(start, n):
    return start + timedelta(days=n - 1)


def init(folder, start):
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (folder / 'totals.csv').open('x', encoding='utf-8-sig', newline='') as out:
        writer = csv.writer(out)
        writer.writerow(['start', 'through', 'language', *TOTALS])
        for n in WINDOWS:
            for lang in LANGUAGES:
                (folder / str(n) / lang).mkdir(parents=True, exist_ok=True)
                writer.writerow([start, day(start, n), lang, *[''] * len(TOTALS)])
    with (folder / 'areas.csv').open('x', encoding='utf-8-sig', newline='') as out:
        csv.writer(out).writerow(['through', 'language', 'area', 'inquiries'])


def levels(folder, start):
    summary, areas = {}, {}
    for row in csv_rows(folder / 'totals.csv', ['start', 'through', 'language', *TOTALS]):
        key = (date.fromisoformat(row['through']), row['language'])
        if (key in summary or row['start'] != str(start) or key[1] not in LANGUAGES
                or key[0] not in {day(start, n) for n in WINDOWS}):
            raise ValueError('집계 기간 또는 언어가 맞지 않거나 중복입니다.')
        values = {k: number(row[k]) for k in TOTALS}
        funnel = [values[k] for k in ('inquiries', 'consultations', 'retained') if values[k] is not None]
        if sorted(funnel, reverse=True) != funnel:
            raise ValueError('같은 문의 집단에서 문의 ≥ 상담 ≥ 수임인지 확인하세요.')
        summary[key] = values
    for row in csv_rows(folder / 'areas.csv', ['through', 'language', 'area', 'inquiries']):
        key = (date.fromisoformat(row['through']), row['language'])
        label, value = row['area'], number(row['inquiries'])
        group = areas.setdefault(key, {})
        if key not in summary or label not in AREAS or label in group or value is None:
            raise ValueError('분야별 집계 행을 확인하세요.')
        group[label] = value
        if sum(group.values()) > (summary[key]['inquiries'] or 0):
            raise ValueError('주요 분야 집계가 문의 수를 초과합니다.')
    return summary, areas


def search_data(folder, start, n):
    values = {}
    dates = folder / 'Dates.csv' if (folder / 'Dates.csv').exists() else folder / 'Chart.csv'
    for row in csv_rows(dates, ['Date', 'Clicks', 'Impressions'], False):
        current = date.fromisoformat(row['Date'])
        if current in values or not start <= current <= day(start, n):
            raise ValueError('GSC 집계일이 중복되거나 집계 기간을 벗어났습니다.')
        values[current] = (number(row['Impressions']), number(row['Clicks']))
    if len(values) != n or any(None in pair for pair in values.values()):
        return None, None
    return tuple(sum(series) for series in zip(*values.values()))


def popular(mapping):
    return ', '.join(f'{k} ({v:,})' for k, v in sorted(mapping.items(), key=lambda p: -p[1])[:5] if v) or NA


def search_top(folder, kind, column):
    selected = {}
    for row in csv_rows(folder / (kind + '.csv'), [column, 'Clicks'], False):
        raw = ' '.join(row[column].split())
        clicks = number(row['Clicks'])
        if kind == 'Queries':
            label = KEYWORDS.get(raw.casefold())
        else:
            label = raw if re.fullmatch('[A-Z]{2,3}', raw) else COUNTRIES.get(raw)
        if label and clicks and clicks >= 3:
            selected[label] = selected.get(label, 0) + clicks
    return popular(selected)


def traffic(folder, start, n):
    # Optional Cloudflare Analytics Engine JSONEachRow results. Missing rows stay unknown.
    file = folder / str(n) / 'events.ndjson'
    result = {}
    if not file.exists():
        return result
    if file.resolve().is_relative_to(ROOT):
        raise ValueError('집계 데이터는 소스 디렉터리 외부에 두세요.')
    for line in file.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        if (not isinstance(row, dict) or set(row) != {'locale', 'action', 'total', 'start_day', 'end_day'}
                or row['start_day'] != str(start) or row['end_day'] != str(day(start, n))
                or row['locale'] not in LANGUAGES or row['action'] not in ACTIONS):
            raise ValueError('Cloudflare 집계 기간이나 이벤트가 다릅니다.')
        key = row['locale'], row['action']
        if key in result:
            raise ValueError('이벤트 행이 중복되었습니다.')
        result[key] = number(row['total'])
    return result


def show(value):
    return NA if value is None else f'{value:,}' if isinstance(value, int) else value


def ratio(a, b):
    return NA if a is None or not b else f'{100 * a / b:.1f}%'


def report(folder, start, as_of):
    summary, areas = levels(folder, start)
    lines = ['# LAW NOAH 언어별 누적 성과', '',
             f'시작일 {start} · 집계 기준일 {as_of} · 금액 단위 원 · — 는 미확인 또는 산출 불가', '']
    for n in WINDOWS:
        until = day(start, n)
        lines += [f'## {n}일 누적 · {start} ~ {until}', '']
        if until > as_of:
            lines += ['집계 기간이 끝나지 않았습니다.', '']
            continue
        counts = traffic(folder, start, n)
        rows = []
        for lang in LANGUAGES:
            profile = folder / str(n) / lang
            impressions, clicks = search_data(profile, start, n)
            group = summary.get((until, lang), {})
            people, inquiries, consults, retained, fees = (group.get(k) for k in TOTALS[:5])
            costs = [group.get(k) for k in COSTS]
            cost = sum(costs) if None not in costs else None
            margin = fees - cost if fees is not None and cost is not None else None
            rows.append([
                lang, impressions, clicks, ratio(clicks, impressions), people,
                *(counts.get((lang, action)) for action in ACTIONS), inquiries, consults, retained,
                ratio(retained, consults), fees, *costs, cost, margin, ratio(margin, cost),
                search_top(profile, 'Countries', 'Country'), search_top(profile, 'Queries', 'Top queries'),
                popular(areas.get((until, lang), {}))
            ])
        labels = ['지표', '검색 노출', '검색 클릭', '검색 클릭률', '방문자', '문의 링크 클릭', '제출 버튼 클릭',
                  '메일 API 접수', '확인한 문의', '상담', '수임', '상담 → 수임', '수납 보수', '유지비', '번역비',
                  '통역비', '비용 합계', '수납 보수 − 비용', '비용 대비 차액률', '검색 국가(클릭)', '지정 검색어(클릭)', '분야(문의)']
        for i, column in enumerate(zip(*rows)):
            lines.append('| ' + ' | '.join([labels[i], *map(show, column)]) + ' |')
            if i == 0:
                lines.append('|---|' + '---:|' * len(LANGUAGES))
        lines += ['']
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('--launch', required=True, type=date.fromisoformat)
    parser.add_argument('--as-of', type=date.fromisoformat,
                        default=datetime.now(timezone(timedelta(hours=9))).date() - timedelta(days=1))
    options_group = parser.add_mutually_exclusive_group()
    options_group.add_argument('--init', action='store_true')
    options_group.add_argument('--sql', type=int, choices=WINDOWS)
    options = parser.parse_args()
    folder = options.folder.resolve()
    if folder.is_relative_to(ROOT):
        parser.error('운영 데이터는 저장소 밖에 보관하세요.')
    try:
        if options.sql:
            start, end = options.launch, day(options.launch, options.sql)
            print(f"""SELECT blob1 AS locale, blob2 AS action, SUM(_sample_interval) AS total,
       '{start}' AS start_day, '{end}' AS end_day
FROM lawnoah_metrics
WHERE blob3 >= '{start}' AND blob3 <= '{end}'
GROUP BY blob1, blob2
FORMAT JSONEachRow""")
        elif options.init:
            init(folder, options.launch)
        elif not (folder / 'totals.csv').is_file():
            parser.error('먼저 --init으로 입력 양식을 생성하세요.')
        else:
            print(report(folder, options.launch, options.as_of))
    except (ValueError, OSError, KeyError, TypeError, csv.Error):
        parser.error('집계 파일·열·날짜·중복·숫자 및 폴더 권한을 확인하세요. 기존 양식은 덮어쓰지 않습니다.')


if __name__ == '__main__':
    main()
