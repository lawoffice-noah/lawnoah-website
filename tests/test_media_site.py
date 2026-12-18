"""Offline, synthetic coverage tests. No production content or source requests."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import media_site as media


def sign(item):
    # Test-only approval of a fictional document inside TemporaryDirectory.
    item['approval'] = {'sha256': media.digest(item), 'by': '김보경',
                        'date': '2023-02-01', 'verified': True}
    return item


def item(n=1, **values):
    record = {
        'id': f'synthetic-{n}', 'type': 'citation', 'outlet': '테스트 & 검증',
        'participation': 'cited', 'placement': 'independent', 'insight': 'fixture',
        'published': f'2023-01-{n:02d}', 'checked': '2023-01-10',
        'registered': '2023-02-01', 'modified': '2023-02-01',
        'originalTitle': f'원제목 {n}', 'originalLanguage': 'ko', 'author': '테스트 기자',
        'url': f'https://press.example.org/mock/{n}?a=1&b=2',
        'translations': {
            lang: {'title': f'{title} {n}', 'summary': f'{title} {n} — "{lang}"'}
            for lang, title in zip(media.CODES, ['원제목','Translated title','翻訳題','Übersetzung','译文'])
        },
    }
    record.update(values)
    return sign(record)


def shell(lang):
    note = f'<a href="{media.local_url(lang, "note")}">Insight</a>'
    data = json.dumps({'@graph': [{'@id': media.BASE + '/#' + key}
                                  for key in ('organization','attorney','website','unrelated')]})
    return (f'<html><head><script type="application/ld+json">{data}</script>'
            f'<link type="application/rss+xml" href="{media.local_url(lang,"rss.xml")}"></head>'
            f'<body data-page="index.html"><aside class="sidebar"><nav>{note}</nav></aside>'
            f'<header class="mobile-header"><details class="ln-language">{note}</details><nav>{note}</nav></header>'
            '<main><article class="ni-body">Unchanged &amp; approved</article>'
            '<section class="home-contact-editorial"></section></main><footer></footer></body></html>')


class MediaSite(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.paths = []
        labels = {}
        for lang in media.CODES:
            labels[lang] = {k: k + '-' + lang for k in (
                'paid','release','translation','by','original','source','related','title','all',
                'home','credit','description')}
            labels[lang]['types'] = {k: k + '-' + lang for k in media.ROLES}
            for route in ('index.html', 'insights/fixture.html'):
                target = self.path(lang, route)
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_text(shell(lang), encoding='utf-8')
                self.paths.append(target)
        self.labels = labels
        (self.root/'locales').mkdir()
        (self.root/'locales/media.json').write_text(json.dumps(labels))
        (self.root/media.CATALOG).parent.mkdir()
        self.initial = self.snapshot()

    def path(self, lang, route='media.html'):
        return self.root / media.local_url(lang, route).lstrip('/')

    def snapshot(self):
        return {f: f.read_bytes() for f in self.root.rglob('*.html')}

    def publish(self, *articles):
        (self.root/media.CATALOG).write_text(json.dumps({'version':1,'items':articles}))
        items = media.load(self.root)
        media.build(self.root, list(self.root.rglob('*.html')), items)

    def test_lifecycle_idempotence_and_metadata(self):
        self.publish()
        self.assertEqual(self.snapshot(), self.initial)
        entries = [item(n) for n in (3, 2, 4, 1)]
        self.publish(*entries)
        generated = self.snapshot()
        self.publish(*entries)
        self.assertEqual(self.snapshot(), generated)
        for lang, code in media.CODES.items():
            with self.subTest(lang=lang):
                url = media.BASE + media.local_url(lang,'media')
                doc = BeautifulSoup(self.path(lang).read_text(), 'lxml')
                self.assertEqual(doc.html['lang'], code)
                self.assertEqual(doc.select_one('link[rel=canonical]')['href'], url)
                self.assertEqual(doc.select_one('meta[property="og:url"]')['content'], url)
                self.assertEqual({a['hreflang']:a['href'] for a in doc.select('link[hreflang]')},
                                 {**{v: media.BASE+media.local_url(k,'media') for k,v in media.CODES.items()},
                                  'x-default':media.BASE+'/media'})
                self.assertEqual({a['href'] for a in doc.select('.ln-language a')},
                                 {media.local_url(k,'media') for k in media.CODES})
                self.assertEqual(len(doc.select('.press-nav[aria-current=page]')), 2)
                self.assertEqual(doc.select_one('link[type="application/rss+xml"]')['href'],
                                 media.local_url(lang, 'rss.xml'))
                graph = json.loads(doc.select_one('script[type="application/ld+json"]').string)['@graph']
                self.assertFalse(any(n.get('@type') in ('Article','NewsArticle') for n in graph))
                self.assertFalse(any(n['@id'].endswith('#unrelated') for n in graph))
                collection = next(n for n in graph if n.get('@type') == 'CollectionPage')
                self.assertEqual(collection['inLanguage'], code)
                self.assertEqual(collection['mainEntity']['numberOfItems'], 4)
                self.assertEqual([a['id'] for a in doc.select('.press-entry')],
                                 [f'synthetic-{i}' for i in (4,3,2,1)])
                self.assertEqual(doc.select_one('.press-source')['href'], item(4)['url'])
                self.assertEqual(doc.select_one('.press-actions a:last-child')['href'],
                                 media.local_url(lang,'insights/fixture'))
                self.assertEqual(doc.select_one('.press-entry h2').text, item(4)['translations'][lang]['title'])
                self.assertEqual(len(doc.select('.press-original')), 0 if lang=='ko' else 4)
                self.assertFalse(doc.select('.press-home'))
                home = BeautifulSoup(self.path(lang,'index.html').read_text(), 'lxml')
                self.assertEqual([a['href'] for a in home.select('a.press-teaser')],
                                 [media.local_url(lang,'media')+f'#synthetic-{i}' for i in (4,3,2)])
                self.assertFalse(home.select('.ln-language .press-nav'))
                article = self.path(lang,'insights/fixture.html').read_text()
                self.assertIn('<article class="ni-body">Unchanged &amp; approved</article>', article)
                self.assertNotIn('press-teaser', article)
        self.publish(item())
        self.assertNotIn('synthetic-4', self.path('en','index.html').read_text())
        self.publish()
        self.assertEqual(self.snapshot(), self.initial)

    def test_role_and_placement(self):
        for kind, roles in media.ROLES.items():
            for role in roles:
                with self.subTest(kind=kind, role=role):
                    entry = item(type=kind, participation=role, placement='paid',
                                 insight='fixture' if kind=='citation' else None)
                    media.validate_item(entry, self.root)
                    markup = media.card(entry,'en',self.labels['en'])
                    doc = BeautifulSoup(markup,'lxml')
                    self.assertIn('paid-en', doc.select_one('.press-kind').text)
                    self.assertIn('sponsored', doc.select_one('.press-source')['rel'])
                    self.assertEqual('release-en' in doc.select_one('.press-kind').text, role=='release')
                    self.assertIn('원제목 1', doc.select_one('.press-original').text)
                    self.assertEqual(len(doc.select('.press-actions a')), 2 if kind=='citation' else 1)
        release = item(type='mention', participation='release', placement='press-release', insight=None)
        media.validate_item(release, self.root)
        self.assertIn('release-en', media.card(release,'en',self.labels['en'],True))
        for invalid in (dict(participation='author'), dict(type='mention',participation='release'),
                        dict(placement='hidden'), dict(insight=None), dict(type='not-allowed'),
                        dict(registered='2022-01-01'), dict(checked='2100-01-01')):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                media.validate_item(item(**invalid), self.root)
        self.path('zh-cn','insights/fixture.html').unlink()
        with self.assertRaises(ValueError):
            media.validate_item(item(), self.root)

    def test_denies_missing_stale_and_duplicate(self):
        for patch in ({'verified':1}, {'by':'other'}, {'sha256':'z'*64}, {'date':'2023-01-09'}):
            record = item()
            record['approval'].update(patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.publish(record)
        record = item()
        record['translations']['ja']['summary'] += ' changed'
        with self.assertRaises(ValueError):
            self.publish(record)
        del record['approval']
        with self.assertRaises(ValueError):
            self.publish(record)
        with self.assertRaises(ValueError):
            self.publish(item(), item(2, id='synthetic-1'))
        with self.assertRaises(ValueError):
            self.publish(item(), item(2, url=item()['url']+'#fragment'))
        self.assertEqual(self.snapshot(), self.initial)

    def test_rejects_injection_leaks_and_missing_editions(self):
        for url in ('https://host.example:bad/', 'https://@host.example/', 'https://127.0.0.1/',
                    'https://press.example.org/%0a', 'https://press.example.org/"', 'javascript:alert(1)', 'https://user@press.example.org/x', 'https://lawnoah.com/x',
                    'https://en.lawnoah.com/x', 'https://press.example.org/?token=foo',
                    'https://press.example.org/a?utm_campaign=foo', 'http://press.example.org'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.publish(item(url=url))
        for patch in ({'author':'<script>'}, {'proof':'private'}, {'insight':'../index'},
                      {'id':'quote" onclick="foo'}, {'originalTitle':'mismatch'}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.publish(item(**patch))
        missing = item()
        del missing['translations']['ja']
        with self.assertRaises(ValueError):
            self.publish(sign(missing))
        for patch in ({'summary':'</script><script>alert(1)'}, {'title':' '}, {'evidence':'private'}):
            record = item()
            record['translations']['de'].update(patch)
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.publish(sign(record))
        self.assertEqual(self.snapshot(), self.initial)

    def test_does_not_replace_an_unrelated_page(self):
        page = self.path('ko')
        page.write_text('existing different page')
        before = self.snapshot()
        for entries in ((), (item(),)):
            with self.assertRaises(ValueError):
                self.publish(*entries)
            self.assertEqual(self.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
