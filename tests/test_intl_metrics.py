import csv
from datetime import date, timedelta
import importlib.util
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('intl_metrics', ROOT / 'scripts' / 'intl_metrics.py')
metric = importlib.util.module_from_spec(spec)
spec.loader.exec_module(metric)


class MetricsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.start = date(2027, 1, 1)
        metric.init(self.folder, self.start)

    def test_calendar(self):
        self.assertEqual(metric.day(self.start, 90), date(2027, 3, 31))
        review = metric.report(self.folder, self.start, date(2027, 2, 1))
        self.assertEqual(review.count('집계 기간이 끝나지'), 2)
        self.assertIn('| 검색 클릭률 | — | — | — | — | — |', review)
        with self.assertRaises(FileExistsError):
            metric.init(self.folder, self.start)

    def test_aggregate(self):
        with (self.folder / 'totals.csv').open('w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(['start', 'through', 'language', *metric.TOTALS])
            writer.writerow([self.start, '2027-01-30', 'ja', 320, 10, 8, 2, 4000, 50, 750, 200])
            writer.writerow([self.start, '2027-01-30', 'de', 0, 0, 0, 0, 0, 0, 0, 0])
        with (self.folder / 'areas.csv').open('a') as f:
            f.write('2027-01-30,ja,family,4\n')
        month = self.folder / '30'
        (month / 'events.ndjson').write_text(
            '{"start_day":"2027-01-01","end_day":"2027-01-30","locale":"ja","action":"accepted","total":"12"}\n')
        ja = month / 'ja'
        (ja / 'Chart.csv').write_text('Date,Clicks,Impressions,CTR\n' + ''.join(
            f'{self.start + timedelta(days=i)},1,10,10%\n' for i in range(30)))
        (ja / 'Countries.csv').write_text('Country,Clicks\nJapan,14\nfoo@x.net,3\n')
        (ja / 'Queries.csv').write_text('Top queries,Clicks\n韓国 相続,5\n韓国 弁護士,2\nfoo@x.net,40\n')
        result = metric.report(self.folder, self.start, date(2027, 1, 30))
        for phrase in ('| 검색 클릭률 | — | — | 10.0%', 'JP (14)', '韓国 相続 (5)', 'family (4)',
                       '상담 → 수임 | — | — | 25.0% | — |', '메일 API 접수 | — | — | 12 |',
                       '수납 보수 − 비용 | — | — | 3,000 | 0 |', '비용 대비 차액률 | — | — | 300.0% | — |'):
            self.assertIn(phrase, result)
        self.assertNotIn('foo@x.net', result)
        self.assertNotIn('韓国 弁護士', result)

    def test_fail_closed(self):
        (self.folder / 'totals.csv').write_text('language,email\nko,test@example.org')
        with self.assertRaises(ValueError):
            metric.levels(self.folder, self.start)
        with self.assertRaises(ValueError):
            metric.number('=1+1')
        with self.assertRaises(ValueError):
            metric.number('-1')
        (self.folder / '30/events.ndjson').write_text('{"locale":"ja","action":"accepted","total":7}')
        with self.assertRaises(ValueError):
            metric.traffic(self.folder, self.start, 30)

    @unittest.skipUnless(shutil.which('node'), 'Node 20+ needed')
    def test_metrics_boundary(self):
        subprocess.run(['node', '--input-type=module', '-e', r"""
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
const mod = readFileSync('functions/api/measure.js', 'utf8');
const {onRequest, recordAccepted} = await import('data:text/javascript;base64,' + Buffer.from(mod).toString('base64'));
const client = readFileSync('assets/noah-metrics.js', 'utf8');
const points = [], sent = [];
const env = { NOAH_MEASURE_ENABLED:'true', NOAH_METRICS:{ writeDataPoint: x => points.push(x) } };
const origin = 'https://lawnoah.com';
const emit = (action, extra={}, url='', config=env, body=null) => onRequest({env:config,
  request: new Request(origin+'/api/measure'+url,{method:'POST',body,headers:{
    'X-Noah-Click':action,'Sec-Fetch-Site':'same-origin',...extra}})}).status;
assert.equal(emit('ja/contact', {}, '', {}),404);
assert.equal(emit('ja/contact', {'Sec-Fetch-Site':'cross-site'}),403);
assert.equal(emit('ja/contact', {Origin:'https://unrelated.example'}),403);
assert.equal(emit('ja/contact', {Referer:'https://lawnoah.com/ja/'}),403);
assert.equal(emit('ja/contact', {}, '?field=data'),403);
assert.equal(emit('ja/contact', {}, '', env, 'sensitive'),403);
assert.equal(emit('ja/accepted'),400);
assert.equal(emit('ja/free text'),400);
recordAccepted({ ...env, NOAH_MEASURE_ENABLED: 'false' },'de');
recordAccepted(env,'someone@example.com');
recordAccepted({...env,NOAH_METRICS:{ writeDataPoint(){throw Error('offline')} }},'ja');
assert.equal(points.length,0);
assert.equal(emit('ja/contact'),204);
assert.equal(emit('de/submit', {Origin:'null'}),204);
recordAccepted(env,'zh-CN');
assert.deepEqual(points.map(p=>p.blobs.slice(0,2)),[['ja','contact'],['de','submit'],['zh-cn','accepted']]);
for (const p of points) {
  assert.deepEqual(p.indexes,[p.blobs[0]]);
  assert.equal(p.blobs.length,3);
  assert.match(p.blobs[2],/^\d{4}-\d{2}-\d{2}$/);
}
function boot(enabled, privacy=false) {
  let callback;
  vm.runInNewContext(client, {location:{origin},navigator:{globalPrivacyControl:privacy},
    document:{currentScript:{dataset:{enabled}},documentElement:{lang:'zh-CN'},addEventListener:(e,f)=>callback=f},
    fetch: async (url, options)=>sent.push({url,options})});
  return callback;
}
assert.equal(boot(undefined),undefined);
assert.equal(boot('true',true),undefined);
const click=boot('true');
click({isTrusted:true,timeStamp:1000,target:{closest: selector => selector==='a' ? {getAttribute:()=>'/zh-cn/contact'} : null}});
click({isTrusted:true,timeStamp:1100,target:{closest:selector=>selector.startsWith('#contactForm')}});
click({isTrusted:false,timeStamp:2400,target:{closest:selector=>selector.startsWith('#contactForm')}});
click({isTrusted:true,timeStamp:3400,target:{closest:selector=>selector.startsWith('#contactForm')}});
click({isTrusted:true,timeStamp:5000,target:{closest:()=>true}});
assert.equal(sent.length,2);
assert.deepEqual(sent.map(x=>x.options.headers['X-Noah-Click']),['zh-cn/contact','zh-cn/submit']);
for (const {url,options} of sent) {
  assert.equal(url,'/api/measure');
  assert.equal(options.credentials,'omit');
  assert.equal(options.referrerPolicy,'no-referrer');
  assert.equal(options.body,undefined);
}
"""], cwd=ROOT, check=True)


if __name__ == '__main__':
    unittest.main()
