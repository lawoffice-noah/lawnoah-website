"""Local fixtures for pages returned by the production CDN. No network or email."""
from pathlib import Path
import sys
import unittest

from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import intl_verify as gate


def protected(address='info@lawnoah.com', key=37, tag='a'):
    value = bytes([key] + [key ^ b for b in address.encode('ascii')]).hex()
    link = ' href="/cdn-cgi/l/email-protection"' if tag == 'a' else ''
    return (f'<{tag} class="__cf_email__" data-cfemail="{value}"{link}>'
            f'[email&#160;protected]</{tag}>')


def fixtures(rel, replacement=None):
    text = (gate.ROOT / rel).read_text(encoding='utf-8')
    approved = BeautifulSoup(text, 'lxml')
    live = BeautifulSoup(text, 'lxml')
    if replacement:
        notice = live.select_one('.ln-routing')
        fragment = str(notice).replace('info@lawnoah.com', replacement)
        notice.replace_with(BeautifulSoup(fragment, 'lxml').select_one('.ln-routing'))
    return live, approved


class CrawlPolicyTests(unittest.TestCase):
    pages = {'zh-cn/index.html': (gate.BASE + '/zh-cn/', {})}
    source = 'User-agent: *\nAllow: /\nSitemap: ' + gate.BASE + '/sitemap.xml\n'
    managed = ('User-agent: *\nContent-Signal: search=yes,ai-train=no,use=reference\nAllow: /\n\n'
               'User-agent: Baiduspider\nDisallow: /\n\n# END Cloudflare Managed Content\n')

    def test_distinct_repository_and_edge_policy(self):
        gate.crawl_check(self.source, self.pages)
        gate.crawl_check(self.managed + self.source, self.pages, deployed=True)
        with self.assertRaises(ValueError):
            gate.crawl_check(self.managed + self.source, self.pages)

    def test_policy_drift_and_unexpected_blocks_fail(self):
        for marker in ('Baiduspider', 'ai-train=no', 'Disallow: /', '# END Cloudflare Managed Content'):
            with self.assertRaises(ValueError):
                gate.crawl_check(self.managed.replace(marker, '') + self.source, self.pages, deployed=True)
        for bot in ('Googlebot', 'Bingbot', 'Yeti'):
            rule = f'User-agent: {bot}\nDisallow: /zh-cn/\n\n'
            with self.assertRaisesRegex(ValueError, bot):
                gate.crawl_check(rule + self.managed + self.source, self.pages, deployed=True)


class IntakeAndIdentityTests(unittest.TestCase):
    def test_naver_listing_is_consistent_across_locales(self):
        pages = gate.table(gate.ROOT)
        place = 'https://map.naver.com/p/entry/place/2043112605'
        for lang in gate.CODES:
            rel = gate.local_url(lang, 'contact').lstrip('/') + '.html'
            with self.subTest(lang=lang):
                page, stale = fixtures(rel)
                gate.check_document(page, rel, *pages[rel])
                page.find('a', href=place)['href'] = 'https://map.naver.com/p/search/old'
                with self.assertRaisesRegex(ValueError, 'direct Naver Place link'):
                    gate.check_document(page, rel, *pages[rel])
                for tag in stale.select('script[type="application/ld+json"]'):
                    tag.string = tag.string.replace(place, 'https://map.naver.com/p/entry/place/1')
                with self.assertRaisesRegex(ValueError, 'office sameAs'):
                    gate.check_document(stale, rel, *pages[rel])

    def test_localized_names_keep_official_alias(self):
        pages = gate.table(gate.ROOT)
        for lang, display in (('ja', '金宝京（キム・ボギョン）'), ('zh-cn', '金宝京')):
            rel = lang + '/attorney.html'
            page, _ = fixtures(rel)
            self.assertEqual(page.h1.get_text(strip=True), display)
            self.assertEqual(gate.PERSON[lang], display)
            self.assertNotIn('金寶京', page.get_text())
            schema = page.select_one('script[type="application/ld+json"]')
            schema.string = schema.string.replace('金寶京', '金宝京')
            with self.assertRaisesRegex(ValueError, 'official name'):
                gate.check_document(page, rel, *pages[rel])

    def test_matter_drift_is_rejected(self):
        for lang in gate.CODES:
            rel = gate.local_url(lang, 'contact').lstrip('/') + '.html'
            for error in ('label', 'value', 'order', 'extra'):
                with self.subTest(lang=lang, error=error):
                    page, _ = fixtures(rel)
                    gate.check_matters(page, lang, rel)
                    choices = page.select('select[name=matter] option')
                    if error == 'label':
                        choices[1].string = 'wrong label'
                    elif error == 'value':
                        choices[1]['value'] = 'wrong value'
                    elif error == 'order':
                        choices[1].insert_before(choices[2].extract())
                    else:
                        choices[-1].insert_after(page.new_tag('option'))
                    with self.assertRaisesRegex(ValueError, 'matter values'):
                        gate.check_matters(page, lang, rel)


class LiveDisclosureTests(unittest.TestCase):
    def test_effective_date_and_edge_disclosures(self):
        for rel in ('privacy.html', 'en/privacy.html', 'ja/privacy.html',
                    'de/privacy.html', 'zh-cn/privacy.html'):
            fields = ['.ln-edge-routing', '#p5 tbody tr:last-child td:nth-child(2)',
                      '#p5 tbody tr:last-child td:last-child']
            if rel.startswith(('ja/', 'de/', 'zh-cn/')):
                fields.append('.ln-policy-effective')
            for selector in fields:
                with self.subTest(rel=rel, selector=selector):
                    live, approved = fixtures(rel)
                    live.select_one(selector).string = 'stale'
                    with self.assertRaisesRegex(ValueError, 'deployed disclosure differs'):
                        gate.verify_live_disclosures(live, approved, rel)

    def test_verifier_identifies_itself_for_discovery_files(self):
        for path in ('/robots.txt', '/sitemap.xml', '/ja/rss.xml', '/en/contact'):
            req = gate.production_request(gate.BASE + path)
            self.assertEqual(req.full_url, gate.BASE + path)
            self.assertEqual(req.get_header('User-agent'), 'LAW-NOAH-Production-Verify/1.0')
            self.assertEqual(req.get_header('Cache-control'), 'no-cache')

    def test_plain_and_protected_addresses_in_all_editions(self):
        pages = gate.table(gate.ROOT)
        for rel, (url, alternates) in pages.items():
            lang, route = gate.split_rel(rel)
            if route not in ('privacy', 'contact'):
                continue
            for replacement in (None, protected(), protected(key=255, tag='span')):
                with self.subTest(rel=rel, replacement=replacement):
                    live, approved = fixtures(rel, replacement)
                    gate.verify_live_disclosures(live, approved, rel)
                    gate.check_document(live, rel, url, alternates)

    def test_local_verification_does_not_allow_protected_markup(self):
        rel = 'en/contact.html'
        live, _ = fixtures(rel, protected())
        with self.assertRaisesRegex(ValueError, 'delivery notice'):
            gate.check_document(live, rel, *gate.table(gate.ROOT)[rel])

    def test_unknown_addresses_and_arbitrary_placeholders_are_rejected(self):
        rel = 'ja/privacy.html'
        for fake in ('[email protected]', protected('user@lawnoah.com'), protected() + protected(),
                     protected().replace('data-cfemail="', 'data-cfemail="xx'),
                     protected().replace('[email&#160;protected]', 'wrong@lawnoah.com'),
                     protected().replace('/cdn-cgi/l/email-protection', 'https://example.invalid'),
                     protected().replace('__cf_email__', 'something-else')):
            with self.subTest(fake=fake):
                with self.assertRaises(ValueError):
                    gate.verify_live_disclosures(*fixtures(rel, fake), rel)

    def test_wrong_sending_region_is_rejected(self):
        for rel in ('privacy.html', 'en/contact.html', 'de/privacy.html', 'ja/privacy.html', 'zh-cn/privacy.html'):
            with self.subTest(rel=rel):
                live, _ = fixtures(rel)
                live.select_one('.ln-mail-transfer').string = 'Resend 30 / 7'
                with self.assertRaisesRegex(ValueError, 'expected sending'):
                    gate.check_document(live, rel, *gate.table(gate.ROOT)[rel])

    def test_stale_policies_and_form_notices_are_rejected(self):
        for rel, selector in [('privacy.html', '#p2 .ln-replied-period'),
                              ('en/privacy.html', '#p4 .ln-mail-settings'),
                              ('zh-cn/privacy.html', '#p6 p:last-child'),
                              ('contact.html', '.ln-disclosure strong')]:
            with self.subTest(rel=rel):
                live, approved = fixtures(rel, protected())
                live.select_one(selector).string = 'Previous release'
                with self.assertRaisesRegex(ValueError, 'deployed disclosure differs'):
                    gate.verify_live_disclosures(live, approved, rel)

    def test_policy_link_drift_is_rejected(self):
        rel = 'de/privacy.html'
        live, approved = fixtures(rel)
        live.select_one('#p4 a')['href'] = 'https://example.invalid'
        with self.assertRaisesRegex(ValueError, 'deployed disclosure differs'):
            gate.verify_live_disclosures(live, approved, rel)

    def test_missing_unanswered_retention_is_rejected(self):
        for rel in ('privacy.html', 'en/privacy.html', 'ja/privacy.html', 'de/privacy.html', 'zh-cn/privacy.html'):
            with self.subTest(rel=rel):
                live, _ = fixtures(rel)
                period = live.select_one('#p2 .ln-replied-period')
                period.string = period.get_text().replace('30', '90')
                with self.assertRaisesRegex(ValueError, 'retention period'):
                    gate.check_document(live, rel, *gate.table(gate.ROOT)[rel])

    def test_protected_location_links(self):
        pages = gate.table(gate.ROOT)
        for lang in gate.LANGS:
            rel = f'{lang}/contact.html'
            with self.subTest(rel=rel):
                live, approved = fixtures(rel)
                gate.check_document(live, rel, *pages[rel])
                gate.verify_live_disclosures(live, approved, rel)
                link = live.select_one('#location a[href="mailto:info@lawnoah.com"]')
                label = BeautifulSoup(protected(key=89, tag='span'), 'lxml').span
                link.clear()
                link.append(label)
                link['href'] = '/cdn-cgi/l/email-protection#' + label['data-cfemail']
                gate.verify_live_disclosures(live, approved, rel)
                gate.check_document(live, rel, *pages[rel])

    def test_rejects_stale_content_and_wrong_telephone(self):
        rel = 'ja/contact.html'
        for selector in ('.ln-disclosure strong', '#location p'):
            with self.subTest(selector=selector):
                live, approved = fixtures(rel)
                live.select_one(selector).string = 'Previous release'
                with self.assertRaisesRegex(ValueError, 'deployed disclosure differs'):
                    gate.verify_live_disclosures(live, approved, rel)
        live, _ = fixtures(rel)
        live.select_one('#location a[href^="tel:"]')['href'] = 'tel:000'
        with self.assertRaisesRegex(ValueError, 'office telephone'):
            gate.check_document(live, rel, *gate.table(gate.ROOT)[rel])

    def test_unapproved_intake_or_wrong_locale_is_rejected(self):
        for rel in ('contact.html', 'en/contact.html', 'ja/contact.html', 'de/contact.html', 'zh-cn/contact.html'):
            with self.subTest(rel=rel):
                live, _ = fixtures(rel)
                live.body.append(BeautifulSoup('<form hidden method="post" action="/api/contact"></form>', 'lxml').form)
                with self.assertRaisesRegex(ValueError, 'intake form'):
                    gate.check_document(live, rel, *gate.table(gate.ROOT)[rel])
                live, _ = fixtures(rel)
                live.select_one('input[name=lang]')['value'] = 'fr'
                with self.assertRaisesRegex(ValueError, 'form language'):
                    gate.check_document(live, rel, *gate.table(gate.ROOT)[rel])

    def test_phone_notice_cannot_replace_any_form(self):
        for rel in ('contact.html', 'en/contact.html', 'ja/contact.html', 'de/contact.html', 'zh-cn/contact.html'):
            with self.subTest(rel=rel):
                live, _ = fixtures(rel)
                live.select_one('form#contactForm').replace_with(BeautifulSoup('<div class="ln-phone-only"></div>', 'lxml').div)
                with self.assertRaisesRegex(ValueError, 'delivery notice'):
                    gate.check_document(live, rel, *gate.table(gate.ROOT)[rel])


if __name__ == '__main__':
    unittest.main()
