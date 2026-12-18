"""Conservative independent comparison. Differences are review items, never an automatic legal signoff."""
from __future__ import annotations
import re
from collections import Counter
from decimal import Decimal as D
from functools import lru_cache
from unicodedata import normalize
from insight_corpus import CASE_ID


MONTHS = (
    'january januar jan', 'february februar feb', 'march märz mar mär', 'april apr', 'may mai', 'june juni jun',
    'july juli jul', 'august aug', 'september sept sep', 'october oktober oct okt', 'november nov',
    'december dezember dec dez'
)
MONTH = {s:i for i,month in enumerate(MONTHS,1) for s in month.split()}
CJK = {v:i for i,v in enumerate('〇一二三四五六七八九')}
UNITS = {'million':6,'mio':6,'billion':9,'mrd':9,'trillion':12,'billionen':12,'milliarden':9,
         'millionen':6,'milliarde':9,'thousand':3}
EXP = {'조':12,'兆':12,'亿':8,'億':8,'억':8,'万':4,'만':4,'千':3,'천':3,'백':2,'百':2,'십':1,'十':1}
VALUE = r'\d+(?:\.\d+)?'
MONEY = re.compile(r'((?:'+VALUE+r'\s*(?:[천백千百]?\s*(?:万亿|[조兆亿億억万만千천백百십十]))\s*)*(?:'+VALUE+r')?)\s*(?:韩元|韓元|ウォン|원)')
CUR = r'(?:(?:millionen|milliarden?|billionen|million|billion|trillion|thousand|mio|mrd)\.?)'
LATIN = re.compile(r'(?:KRW\s*('+VALUE+r')\s*('+CUR+r')?|('+VALUE+r')\s*('+CUR+r')?\s*(?:KRW|Won)\b)',re.I)
LANG_DATES = '|'.join(MONTH)
CASES = {'da':'다','do':'도','du':'두','na':'나','guhap':'구합','nu':'누','ma':'마','ka':'카','mo':'모',
         'heonga':'헌가','hunba':'헌바','hunga':'헌가','gahap':'가합','gadan':'가단','hu':'후'}

def subnumber(x):
    if x.isdigit(): return x
    if '十' in x:
        a,b=x.split('十',1)
        return str(CJK.get(a,1)*10+CJK.get(b,0))
    return ''.join(str(CJK.get(v,v)) for v in x)


def asian_won(expr):
    n=D(0)
    for v,u in re.findall(r'('+VALUE+r')\s*([조兆亿億억万만千천백百십十]*)',expr.replace(' ','')):
        n+=D(v)*10**sum(EXP[x] for x in u)
    return str(int(n))

def scalars(s,code):
    if code=='de':
        return re.sub(r'(?<=\d),(?=\d)','.',re.sub(r'(?<=\d)\.(?=\d{3}(?!\d))','',s))
    return re.sub(r'(?<=\d),(?=\d{3}(?!\d))','',s)

def money(s,code):
    if code in ('en','de'):
        for a,b,c,d in LATIN.findall(s):
            unit=(b or d).lower().strip('.')
            exponent=12 if unit=='billion' and code=='de' else UNITS.get(unit,0)
            yield str(int(D(a or c)*(10**exponent)))
    else:
        for raw in MONEY.findall(s):
            if raw.strip(): yield asian_won(raw)

@lru_cache(maxsize=36000)
def facts(line,code):
    raw=normalize('NFKC',line).replace('–','-').replace('‐','-').replace('‑','-')
    raw = raw.replace('-%-', '%-')
    s=scalars(raw,code)
    s=re.sub(r'100\s*(?:분의|分の)\s*(\d+)',r'\1%',s)
    if code=='de':
        s=re.sub('Zwei-Billionen-Won','2 Billionen Won',s)
    # A single amount unit at the end of a list often governs every item.
    if code in ('de','en'):
        if re.search(r'\b(?:Won|KRW)\b',s,re.I):
            s=re.sub(r'(\d+(?:\.\d+)?\s*'+CUR+r')(?!\s*(?:Won|KRW))(?=\s|[,+;/])',r'\1 Won',s,flags=re.I)
    else:
        curr={'ja':'ウォン','zh-cn':'韩元','ko':'원'}[code]
        if curr in s:
            s=re.sub(r'(\d[万億亿兆만억])(?=[・、和及·])',r'\1'+curr,s)

    f={}
    def save(k,values):
        values=sorted(set(values))
        if values:f[k]=values
    dates=[]
    for yr,month,day in re.findall(r'(?<!\d)((?:19|20)\d\d)\s*[년年./-]\s*(\d{1,2})\s*[월月./-]\s*(\d{1,2})(?!\d)',raw):
        dates.append(f'{yr}-{int(month):02}-{int(day):02}')
    if code in ('de','en'):
        for d,m,y in re.findall(r'(\d{1,2})\.?\s+('+LANG_DATES+r')\.?,?\s+((?:19|20)\d\d)',raw.lower()):
            dates.append(f'{y}-{MONTH[m]:02}-{int(d):02}')
        for m,d,y in re.findall(r'('+LANG_DATES+r')\.?\s+(\d{1,2}),?\s+((?:19|20)\d\d)',raw.lower()):
            dates.append(f'{y}-{MONTH[m]:02}-{int(d):02}')
        if code=='de':
            for d,m,y in re.findall(r'(?<!\d)(\d{1,2})\.\s*(\d{1,2})\.\s*((?:19|20)\d\d)',raw):
                dates.append(f'{y}-{int(m):02}-{int(d):02}')
    if code in ('en','de'):
        for d,m,y in re.findall(r'(\d{1,2})\.?\s+('+LANG_DATES+r')\.?\s*(?:-|bis|to|and|und)\s*\d{1,2}\.?\s+(?:'+LANG_DATES+r')\.?,?\s+((?:19|20)\d\d)',raw.lower()):
            dates.append(f'{y}-{MONTH[m]:02}-{int(d):02}')
    else:
        for y,m,d in re.findall(r'((?:19|20)\d\d)\s*[년年.]\s*\d{1,2}\s*[월月.]\s*\d{1,2}[일日.]?[^0-9]{0,20}(?<!\d)(\d{1,2})\s*[월月.]\s*(\d{1,2})[日일.]',raw):
            if 0<int(m)<=12 and 0<int(d)<=31:
                dates.append(f'{y}-{int(m):02}-{int(d):02}')
    save('date',dates)
    save('year',re.findall(r'(?<!\d)((?:19|20)\d{2})(?!\d|万|万人|ウォン|人|억|명|만|元|件)',s))
    save('article',[n+('-'+subnumber(x) if x else '') for n,x in re.findall(
        r'(?:제\s*|第\s*)(\d+)\s*[조条](?:\s*[의の之]\s*(\d+|[一二三四五六七八九十]+))?(?!\s*원)',s)] if code not in ('en','de')
        else re.findall(r'(?:§{1,2}|Art\.?|Artikeln?|Articles?)\s*(\d+(?:-\d+)?)',s))
    if code in ('en','de') and 'article' in f:
        article_text=re.sub(r'\d+(?:\.\d+)?\s*(?:'+CUR+r'\s*)?(?:KRW|Won)\b','_',s,flags=re.I)
        for group in re.findall(r'(?:§{1,2}|Art\.?|Artikeln?|Articles?)\s*\d+(?:-\d+)?((?:(?:, | und | and | bis | to | oder | or | sowie | u\. )\d+(?:-\d+)?)+)',article_text):
            f['article']=sorted(set(f['article']+re.findall(r'\d+(?:-\d+)?',group)))
    if code=='zh-cn' and '条' in s:
        for group in re.findall(r'第([0-9、及和至]+)条(?!之)',s):
            f['article']=sorted(set(f.get('article',[])+re.findall(r'\d+',group)))
    save('ratio', [format(D(x).normalize(),'f') for x in re.findall(r'('+VALUE+r')\s*(?:%|Prozent|percent)',s,re.I)])
    numbers=re.findall(r'(?<!\d)(\d{5})(?!\d)',raw)
    save('5digits',numbers)
    cases=re.findall(CASE_ID,s)
    if code=='en':
        for a,t,n in re.findall(r'((?:19|20)\d\d)\s*([a-zA-Z]{2,7})\s*(\d+)',s):
            if t.lower() in CASES: cases.append(a+CASES[t.lower()]+n)
    save('case',cases)
    save('won',money(s,code))
    return f

def compare(left,right):
    return {key:{'ko':sorted(set(left.get(key,()))-set(right.get(key,()))),
                 'target':sorted(set(right.get(key,()))-set(left.get(key,())))}
            for key in sorted(set(left)|set(right)) if set(left.get(key,()))!=set(right.get(key,()))}


def combined(lines,code):
    f={}
    for line in lines:
        for k,items in facts(line,code).items():
            f.setdefault(k,set()).update(items)
    return {k:sorted(v) for k,v in f.items()}


def item(ko, en, records):
    result={'koBlocks':len(ko['units']),'enBlocks':len(en['units']),'referenceCount':len(ko['urls']),
            'englishReferencesMatch':Counter(ko['urls'])==Counter(en['urls']),
            'englishArticleDifferences':compare(combined(ko['units'],'ko'), combined(en['units'],'en')),
            'review':{}}
    for code,rec in records.items():
        findings=[]
        for line,(source,dst) in enumerate(zip(ko['units'],rec['units'],strict=True),1):
            flags=compare(facts(source,'ko'),facts(re.sub(r'\{\{\d+\}\}','',dst),code))
            if flags: findings.append({'line':line,'flags':flags})
        result['review'][code]=findings
    return result


def audit(request,pairs,pending):
    return {'scope':'Numeric, citation and reference screening. Review each difference in context. No legal approval.',
            'request': request['sha256'],
            'articles':{slug:item(*pairs[slug],pending[slug]) for slug in request['changed']}}
