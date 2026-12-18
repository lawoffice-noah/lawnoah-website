"""Temporary synthetic content only. Never write into the site's output directories."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import intl_insights as ii


LABELS = "previous next rss page note home read disclaimer contents by updated sources".split()
COPY = {"note": {"title": "目次", "lead": "概要", "empty": "未掲載", "readOther": "他の言語"},
        "nav": {k: k for k in LABELS}, "meta": {"note": ["title", "summary"]}}


def page(route, title, description, body, article=None):
    return f"<main>{body}</main>"


def fixture(code="ja", index=1):
    return {"language": code, "slug": f"fixture-{index:02d}", "date": "2025-01-10",
            "title": "A&B — 令和 诉讼", "summary": "Übersicht", "category": "A&B",
            "sections": [{"heading": "<strong>Heading</strong>", "paragraphs": ["x < y & z " * 70]}],
            "sources": [{"url": "https://example.org/legal?a=1&b=2", "label": "Quelle & URL"}]}


class EditionTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def write(self, data, approve=True):
        folder = self.root / ".github" / "insights" / data["language"]
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / (data["slug"] + ".json")
        path.write_text(json.dumps(data), encoding="utf-8")
        if approve:
            record = {"approvedOn": "2025-01-10", "approvedBy": "김보경",
                      "sha256": ii.digest(ii._source(path, data["language"]))}
            path.with_suffix(".approval.json").write_text(json.dumps(record), encoding="utf-8")
        return path

    def build(self, code="ja"):
        approved = ii.load_insights(self.root)
        ii.build_insights(self.root, code, COPY, approved[code], page)
        return self.root / code

    def test_empty_and_isolated(self):
        self.write(fixture("ja"))
        for lang in ("de", "zh-cn"):
            target = self.build(lang)
            archive = (target / "note.html").read_text()
            self.assertIn("未掲載", archive)
            self.assertIn('href="/en/note"', archive)
            self.assertIn('href="/note"', archive)
            self.assertNotIn("rss.xml", archive)
            self.assertFalse((target / "rss.xml").exists())
        self.assertFalse((self.root / "ja").exists())

    def test_boundaries_retirement_and_rebuild(self):
        for index in range(1, 6):
            path = self.write(fixture(index=index))
            folder = self.build()
            self.assertEqual((folder / "note-page-2.html").exists(), index == 5)
        archive = folder / "note.html"
        initial = archive.read_bytes()
        self.build()
        self.assertEqual(initial, archive.read_bytes())
        self.assertIn('href="/ja/note-page-2"', archive.read_text())
        self.assertIn('href="/ja/note"', (folder / "note-page-2.html").read_text())
        self.assertEqual(archive.read_text().count('class="ni-card"'), 4)
        for item in path.parent.glob("*.json"):
            item.unlink()
        self.build()
        self.assertFalse((folder / "rss.xml").exists())
        self.assertFalse((folder / "note-page-2.html").exists())
        self.assertFalse(list((folder / "insights").iterdir()))

    def test_feed_escaping_and_authors(self):
        for code in ii.LANGS:
            self.write(fixture(code))
            folder = self.build(code)
            feed = ET.parse(folder / "rss.xml").find("channel")
            self.assertEqual(feed.findtext("language"), ii.LANGS[code])
            item = feed.find("item")
            self.assertEqual(item.findtext("dc:creator", namespaces=ii.XMLNS), ii.AUTHORS[code])
            self.assertEqual(item.findtext("link"), f"https://lawnoah.com/{code}/insights/fixture-01")
            self.assertEqual(item.findtext("guid"), item.findtext("link"))
            body = item.findtext("description")
            self.assertEqual(body, item.findtext("content:encoded", namespaces=ii.XMLNS))
            self.assertGreater(len(body), 500)
            self.assertIn("a=1&amp;b=2", body)
            html = (folder / "insights/fixture-01.html").read_text()
            for document in (body, html):
                self.assertNotIn("<strong>Heading", document)
                self.assertIn("&lt;strong&gt;Heading", document)
            self.assertIn(ii.AUTHORS[code], html)
            self.assertIn('href="#section-1"', html)
            self.assertIn('id="section-1"', html)

    def test_cap_latest_first(self):
        for n in range(31):
            self.write(fixture(index=n))
        folder = self.build()
        items = ET.parse(folder / "rss.xml").findall("./channel/item")
        self.assertEqual(30, len(items))
        self.assertTrue(items[0].findtext("link").endswith("/fixture-30"))
        self.assertTrue(items[-1].findtext("link").endswith("/fixture-01"))
        self.assertEqual(31, len(list((folder / "insights").glob("*.html"))))

    def test_missing_wrong_stale_and_orphan_approval(self):
        data = fixture()
        self.write(data, approve=False)
        with self.assertRaises(ValueError):
            self.build()
        path = self.write(data)
        attestation = path.with_suffix(".approval.json")
        attestation.write_text(attestation.read_text().replace('approvedBy', 'unauthorized'))
        with self.assertRaises(ValueError):
            self.build()
        self.write(data)
        data["summary"] = "unapproved change"
        self.write(data, approve=False)
        with self.assertRaises(ValueError):
            self.build()
        path.unlink()
        with self.assertRaises(ValueError):
            self.build()
        self.assertFalse((self.root / "ja").exists())

    def test_unapproved_direct_render(self):
        with self.assertRaises(ValueError):
            ii.build_insights(self.root, "ja", COPY, [fixture()], page)

    def test_language_binding_and_ambiguous_translation(self):
        data = fixture()
        path = self.write(data)
        self.write({**data, "language": "de", "translation": "original"}, approve=False)
        other = path.parent.parent / "de" / path.with_suffix(".approval.json").name
        other.write_bytes(path.with_suffix(".approval.json").read_bytes())
        with self.assertRaises(ValueError):
            self.build("de")
        self.write({**data, "language": "de", "translation": "original"})
        self.write({**fixture("de", 2), "translation": "original"})
        with self.assertRaises(ValueError):
            self.build("de")

    def test_localized_shell_and_translation_groups(self):
        from bs4 import BeautifulSoup
        from intl_site import Edition, groups
        from seo_normalize import article_jsonld, office_entities

        root = Path(__file__).resolve().parents[1]
        for code in ii.LANGS:
            data = fixture(code)
            data["title"] = "</script><script>bad()</script>"
            if code != "de":
                data["translation"] = "shared"
            self.write(data)
        approved = ii.load_insights(self.root)
        available = {"insights/shared.html", "en/insights/shared.html"}
        for code in ii.LANGS:
            copy = json.loads((root / "locales" / f"{code}.json").read_text(encoding="utf-8"))
            edition = Edition(self.root, code, copy, approved[code], office_entities(True))
            ii.build_insights(self.root, code, copy, approved[code], edition.render)
            rel = f"{code}/insights/fixture-01.html"
            available.add(rel)
            text = (self.root / rel).read_text()
            soup = BeautifulSoup(text, "lxml")
            self.assertEqual(soup.html["lang"], ii.LANGS[code])
            self.assertEqual(soup.find("link", rel="canonical")["href"], f"{ii.BASE}/{code}/insights/fixture-01")
            self.assertEqual(soup.find("link", type="application/rss+xml")["href"], f"{ii.BASE}/{code}/rss.xml")
            self.assertNotIn("<script>bad()", text)
            article = article_jsonld(text)
            self.assertEqual(article["author"]["name"], ii.AUTHORS[code])
            self.assertEqual(article["headline"], approved[code][0]["title"])
        routes = groups(available, approved)
        self.assertEqual(set(routes["ja/insights/fixture-01.html"]), {"ko", "en", "zh-cn", "ja"})
        self.assertEqual(set(routes["de/insights/fixture-01.html"]), {"de"})

    def test_malformed_source(self):
        path = self.write(fixture())
        future = (datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat()
        for change in ({"slug": "../outside"}, {"language": "de"}, {"modified": "2025-01-01"},
                       {"date": future}, {"sections": []}, {"approval": "yes"}, {"title": "\x00"},
                       {"translation": "../traversal"}, {"sources": []},
                       *({"sources": [{"label": "x", "url": src}]} for src in
                         ["javascript:alert(1)", "https://user@host", "//example.com",
                          "https://example.org/;jsessionid=1", 'https://example.org/" onclick="'])):
            with self.subTest(change=change):
                path.write_text(json.dumps({**fixture(), **change}))
                with self.assertRaises(ValueError):
                    ii._source(path, "ja")
        path.write_text('{"a":1,"a":2}')
        with self.assertRaises(ValueError):
            ii._read(path)

    def test_no_overwrite_unmanaged(self):
        path = self.root / "ja" / "rss.xml"
        path.parent.mkdir()
        path.write_text("external content")
        with self.assertRaises(ValueError):
            self.build()
        self.assertEqual(path.read_text(), "external content")


if __name__ == "__main__":
    unittest.main()
