"""Regression tests for the five editions' navigation and practice catalogue."""
import json
import sys
import unittest
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from practice_site import TOPICS, FEATURED
from intl_site import CODES, local_url, BASE


def document(lang, route):
    path = local_url(lang, route).lstrip('/')
    return BeautifulSoup((ROOT / (path + '.html')).read_text(encoding='utf-8'), 'lxml')


class NavigationTests(unittest.TestCase):
    def test_header_order(self):
        routes = ['', 'practice', 'attorney', 'note']
        if (ROOT / 'media.html').is_file():
            routes.append('media')
        routes.append('contact')
        for lang in CODES:
            expected = [local_url(lang, key) for key in routes]
            for key in routes + ['about', 'practice/civil']:
                with self.subTest(lang=lang, route=key):
                    doc = document(lang, key) if key else BeautifulSoup(
                        (ROOT / expected[0].lstrip('/') / 'index.html').read_text(encoding='utf-8'), 'lxml')
                    for selector in ['.sidebar nav', '.mobile-header nav']:
                        self.assertEqual([link['href'] for link in doc.select(selector + ' a')], expected)

    def test_practice_links(self):
        for lang in CODES:
            with self.subTest(lang=lang):
                topics = TOPICS
                doc = document(lang, 'practice')
                self.assertEqual(len(doc.select('.practice-card')), 16)
                self.assertEqual([node['id'] for node in doc.select('.practice-card')], list(TOPICS))
                self.assertEqual([node['href'] for node in doc.select('.practice-list a')],
                                 [local_url(lang, 'practice/' + slug) for slug in topics])
                home = BeautifulSoup(
                    (ROOT / local_url(lang).lstrip('/') / 'index.html').read_text(encoding='utf-8'), 'lxml')
                self.assertEqual(home.select_one('.hero-actions .text-link')['href'], local_url(lang, 'attorney'))
                self.assertFalse(home.select(f'a[href="{local_url(lang, "about")}"]'))
                self.assertEqual([a['href'] for a in home.select('.home-practice-link')],
                                 [local_url(lang, 'practice/' + k) for k in FEATURED])
                self.assertTrue(any('16' in a.get_text() for a in home.select('.home-practice-layout a')))
                self.assertTrue(document(lang, 'attorney').select_one('main img'))

    def test_pages_and_translations(self):
        office = {'@id': BASE + '/#organization'}
        for lang in CODES:
            topics = TOPICS
            for route in ['about'] + ['practice/' + key for key in topics]:
                with self.subTest(lang=lang, route=route):
                    doc = document(lang, route)
                    graph = json.loads(doc.select_one('script[type="application/ld+json"]').string)['@graph']
                    if route == 'about':
                        page = next(node for node in graph if node['@type'] == 'AboutPage')
                        self.assertEqual(page['mainEntity'], office)
                        self.assertFalse(doc.select('main img'))
                        self.assertNotIn('attorney-profile', str(doc))
                        self.assertNotIn('hero-profile', str(doc))
                    else:
                        service = next(node for node in graph if node['@type'] == 'Service')
                        self.assertEqual(service['provider'], office)
                        long_page = route in ('practice/civil', 'practice/real-estate')
                        self.assertEqual(len(doc.select('main .ln-content section h3')), 8 if long_page else 3)
                        self.assertEqual(len(doc.select('main .ln-content aside li')), 5 if long_page else 3)
                        if long_page:
                            self.assertEqual([a['href'] for a in doc.select('.practice-jump a')],
                                             ['#issue-' + str(i) for i in range(1, 9)])
                            self.assertEqual(len(doc.select('.practice-related a')), 2)
                        self.assertEqual(doc.select_one('main aside .text-link')['href'], local_url(lang, 'practice'))
                    self.assertEqual(doc.select_one('main aside .button')['href'], local_url(lang, 'contact'))
                    switches = {label: local_url(code, route) for code, label in CODES.items()}
                    alternatives = {label: BASE + url for label, url in switches.items()}
                    self.assertEqual({a['hreflang']: a['href'] for a in doc.select('link[hreflang]')
                                      if a['hreflang'] != 'x-default'}, alternatives)
                    for picker in doc.select('.ln-language'):
                        self.assertEqual({a['lang']: a['href'] for a in picker.select('a')}, switches)


class DiscoveryTests(unittest.TestCase):
    def test_shared_office_and_website(self):
        for lang in CODES:
            home = ROOT / local_url(lang).strip('/') / 'index.html'
            page = BeautifulSoup(home.read_text(encoding='utf-8'), 'lxml')
            graph = json.loads(page.select_one('script[type="application/ld+json"]').string)['@graph']
            for fragment in ('#website', '#organization'):
                node, = [item for item in graph if item.get('@id') == BASE + '/' + fragment]
                self.assertEqual(node['name'], '법률사무소 노아')
                self.assertEqual(set(node['alternateName']), {'LAW OFFICE NOAH', 'LAW NOAH'})
            self.assertNotEqual(*document(lang, 'about').title.get_text(strip=True).split(' | ', 1))

    def test_bidirectional_local_links(self):
        from practice_site import READING
        for lang in CODES:
            pairs = set()
            for service, slugs in READING.items():
                page = document(lang, 'practice/' + service)
                self.assertEqual([a['href'] for a in page.select('main .practice-reading a')],
                                 [local_url(lang, 'insights/'+s) for s in slugs])
                pairs.update((s, local_url(lang, 'practice/'+service)) for s in slugs)
            seen = set()
            for slug in {slug for slug, _ in pairs}:
                article = document(lang, 'insights/' + slug)
                self.assertFalse(article.select('article.ni-body .ni-practice'))
                anchors = article.select('main .ni-practice a')
                self.assertEqual(len(anchors), len({a['href'] for a in anchors}))
                seen.update((slug, a['href']) for a in anchors)
            self.assertEqual(seen, pairs)
