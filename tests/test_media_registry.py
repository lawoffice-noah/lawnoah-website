"""Private-only test fixtures. No live sites, production repository writes or client data."""
import csv
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import media_registry as registry


class Ledger(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / 'repo'
        self.folder = self.root.parent / 'restricted'
        self.catalog = self.root / registry.CATALOG
        self.catalog.parent.mkdir(parents=True)
        registry.save(self.catalog, {'version': 1, 'items': []})
        self.run_cli('init', '--launch', '2023-01-01')
        self.key = 'media-test-01'
        self.entry = {
            'id': self.key, 'type': 'mention', 'outlet': '테스트신문',
            'originalTitle': '보도 검토를 위한 테스트 제목', 'originalLanguage': 'ko',
            'published': '2023-01-01', 'registered': '2023-01-05', 'modified': '2023-01-05',
            'checked': '2023-01-04', 'author': None, 'url': 'https://press.example.org/fixture',
            'insight': None, 'participation': 'mentioned', 'placement': 'independent',
            'translations': {k:{'title': text, 'summary': text + '.'} for k, text in
                             zip(registry.LANGUAGES, ['보도 검토를 위한 테스트 제목',
                                                      'Testing the coverage workflow',
                                                      '掲載手順のテスト記事', 'Artikel zum Test der Veröffentlichung',
                                                      '媒体报道发布流程测试标题'])}
        }
        self.auth = ('--by', '김보경', '--date', '2023-01-05')

    def run_cli(self, *args):
        return registry.run([str(self.folder), *args], self.root)

    def draft(self):
        registry.save(self.folder / 'entry.json', self.entry)
        sha = self.run_cli('draft', 'entry.json')['sha256']
        self.proof = {'id': self.key, 'sha256': sha, 'reviewer': 'internal-only',
                      'brand': '법률사무소 노아', 'basis': 'private-only', 'evidence': 'proof.txt',
                      'checks': dict.fromkeys(registry.CHECKS, True)}
        (self.folder/'proof.txt').write_bytes(b'never_publish')
        return sha

    def review(self):
        registry.save(self.folder / 'verification.json', self.proof)
        return self.run_cli('review', 'verification.json')

    def test_end_to_end(self):
        sha = self.draft()
        self.assertEqual(self.review()['evidenceSha256'],
                         hashlib.sha256(b'never_publish').hexdigest())
        self.run_cli('approve', self.key, sha, *self.auth)
        self.assertEqual(json.loads(self.catalog.read_text())['items'], [])
        self.run_cli('export', self.key)
        public = self.catalog.read_text()
        for private in ('internal-only', 'private-only', 'proof.txt', 'never_publish', 'evidenceSha256'):
            self.assertNotIn(private, public)
        self.assertEqual(json.loads(public)['items'][0]['approval']['sha256'], sha)
        self.run_cli('live', self.key, '--date', '2023-01-07', '--commit', 'd'*40)
        self.assertIn('보도일 기준 1건 · 독립적인 인용 0건', self.run_cli('report'))
        self.run_cli('check', self.key, '--date', '2023-04-10', '--status', 'missing')
        self.assertEqual(self.catalog.read_text(), public)
        self.run_cli('withdraw', self.key, sha, '--date', '2023-04-11', '--by', '김보경')
        self.assertFalse(json.loads(self.catalog.read_text())['items'])
        self.assertEqual([e['action'] for e in self.run_cli('history', self.key)],
                         ['draft','review','approve','export','live','check','withdraw'])
        with self.assertRaises(ValueError):
            self.run_cli('export', self.key)

    def test_unreviewed_or_stale_fails(self):
        sha = self.draft()
        with self.assertRaises(ValueError):
            self.run_cli('approve', self.key, sha, *self.auth)
        self.proof['checks']['role'] = False
        with self.assertRaises(ValueError):
            self.review()
        self.proof['checks']['role'] = True
        self.review()
        with self.assertRaises(ValueError):
            self.run_cli('approve', self.key, sha, '--by', 'other', '--date', '2023-01-05')
        with self.assertRaises(ValueError):
            self.run_cli('export', self.key)
        self.entry['translations']['en']['title'] += ' (corrected)'
        self.assertNotEqual(sha, self.draft())
        self.review()
        with self.assertRaises(ValueError):
            self.run_cli('approve', self.key, sha, *self.auth)
        self.assertEqual(json.loads(self.catalog.read_text())['items'], [])

    def test_invalid_private_inputs(self):
        with self.assertRaises(ValueError):
            registry.run([str(self.root / 'data'), 'init'], self.root)
        with self.assertRaises(ValueError):
            self.run_cli('draft', str(self.catalog))
        self.draft()
        self.proof['evidence'] = '../repo/.github/media.json'
        with self.assertRaises(ValueError):
            self.review()
        self.entry['privateNotes'] = 'not-for-publication'
        with self.assertRaises(ValueError):
            self.draft()

    def test_changed_evidence_or_review_blocks_approval(self):
        sha = self.draft()
        self.review()
        (self.folder / 'proof.txt').write_text('altered')
        with self.assertRaisesRegex(ValueError, 'evidence changed'):
            self.run_cli('approve', self.key, sha, *self.auth)
        path = self.folder / 'ledger.json'
        data = json.loads(path.read_text())
        data['events'][-1]['item']['outlet'] = 'modified'
        registry.save(path, data)
        with self.assertRaisesRegex(ValueError, 'ledger integrity'):
            self.run_cli('approve', self.key, sha, *self.auth)

    def test_metrics(self):
        file = self.folder / 'metrics.csv'
        with file.open(encoding='utf-8-sig') as f:
            rows = list(csv.reader(f))
        rows[1][3:9] = ['5','0','1','1','1','0']
        with file.open('w', encoding='utf-8-sig', newline='') as f:
            csv.writer(f).writerows(rows)
        report = self.run_cli('report')
        self.assertIn('|언론보도 클릭|0|—|—|—|—|', report)
        self.assertIn('|김보경 변호사 노출|', report)
        rows[1][8] = '5'
        with file.open('w', encoding='utf-8-sig', newline='') as f:
            csv.writer(f).writerows(rows)
        with self.assertRaises(ValueError):
            self.run_cli('report')


if __name__ == '__main__':
    unittest.main()
