"""Release control tests. Test articles, decisions and static assets live in disposable directories."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from datetime import datetime
from shutil import copytree

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import insight_release as pub
from insight_corpus import CODES, TOPIC, aligned, source, index, changes, segment_keys
from insight_audit import facts, compare, item
from intl_insights import KST, digest, load_insights


class FiveEditions(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)/'test'
        self.work=Path(temp.name)/'desk'
        self.approval=Path(temp.name)/'synthetic.json'
        self.day=datetime.now(KST).date().isoformat()
        copytree(pub.ROOT/'locales',self.root/'locales')
        self.slug='sample'
        for lang in ('ko','en'):
            self.sample(lang)
        pub.prepare(self.root,self.work)
        self.rows={'ja':'検証見本','de':'Testprobe','zh-cn':'测试样稿'}
        for code,word in self.rows.items():
            pub.write(self.work/self.slug/(code+'.txt'),'Sample\n'+(word+'\n')*4)

    def sample(self,lang='ko',body=None):
        directory=self.root if lang=='ko' else self.root/lang
        word='검사' if lang=='ko' else 'Test'
        doc='<script type="application/ld+json">'+json.dumps(
            {'@type':'Article','datePublished':'2025-01-01'})+'</script>'
        doc+=f'<div class="ni-breadcrumb"><li>{TOPIC["technology"][lang]}</li></div>'
        doc+=f'<h1>Sample</h1><p class="ni-article-summary">{word}</p><p class="ni-author-line">{word}</p>'
        doc+=f'<article class="ni-body"><h2 id="a">{word}</h2><p>{body or word}</p>'
        doc+='<section class="ni-sources"><ol><li><a href="https://www.law.go.kr/">Source</a></li></ol></section></article>'
        pub.write(directory/'insights'/f'{self.slug}.html',doc)

    def review(self):
        req,pairs,records,_=pub.collect(self.root,self.work,self.day)
        slug=self.slug
        info={'approvedOn':self.day,'approvedBy':pub.EDITOR}
        review={'reviewer':'test fixture','checks':dict.fromkeys(pub.REQUIRED,True),
                'sha256':req['changed'][slug],'reviewedOn':self.day,
                'comparison':digest(item(*pairs[slug],records[slug])),'resolution':'test only'}
        decision={**info,'phase':'publication','sha256':req['sha256'],'articles':{slug:{
            'reason':'test only','review':review,
            'sourceApproval':{**info,'phase':'korean','sha256':pairs[slug][0]['sha256']}}}}
        pub.write(self.work/'request.json',req)
        pub.write(self.approval,decision)
        return decision

    def install(self):
        pub.materialize(self.root,self.work,self.day,self.approval)

    def test_related_insight_is_localized_without_rewriting_sources(self):
        self.sample(body='<a href="/insights/example-2">Related</a>')
        path=self.root/'insights'/'sample.html'
        path.write_text(path.read_text().replace('<p><a href="/insights/', '<p class="ni-reading"><a href="/insights/'))
        article=source(self.root,self.slug)
        from insight_corpus import localized
        for code,word in self.rows.items():
            rec=dict(language=code,slug=self.slug,date=self.day,modified=self.day,
                     source=article['sha256'],units=[word]*len(article['units']))
            result=localized(article,rec,{'disclaimer':word})
            self.assertIn(f'href="/{code}/insights/example-2">{word}</a>',result['rich'])
            self.assertEqual(result['sources'],[{'url':'https://www.law.go.kr/'}])
        path.write_text(path.read_text().replace('/insights/example-2','/insights/../contact'))
        with self.assertRaisesRegex(ValueError,'source URL'):
            source(self.root,self.slug)

    def test_one_missing_language_blocks_all(self):
        (self.work/self.slug/'de.txt').unlink()
        with self.assertRaisesRegex(ValueError,'unfinished editions'):
            self.review()
        self.assertFalse((self.root/pub.MANIFEST).exists())

    def test_stale_or_missing_approval(self):
        d=self.review()
        d['phase']='korean'
        pub.write(self.approval,d)
        with self.assertRaisesRegex(ValueError,'publication'):
            self.install()
        self.review()
        pub.write(self.work/self.slug/'ja.txt','変更\n'*5)
        with self.assertRaisesRegex(ValueError,'preview'):
            self.install()
        self.assertFalse((self.root/pub.FOLDER).exists())

    def test_independent_check(self):
        d=self.review()
        d['articles'][self.slug]['review']['checks']['legalMeaning']=False
        pub.write(self.approval,d)
        with self.assertRaisesRegex(ValueError,'review'):
            self.install()
        d=self.review()
        d['articles'][self.slug]['review']['comparison']='invalid'
        pub.write(self.approval,d)
        with self.assertRaisesRegex(ValueError,'comparison'):
            self.install()
        self.assertFalse((self.root/pub.MANIFEST).exists())

    def test_drift_and_partial_reuse(self):
        self.review()
        self.install()
        published=load_insights(self.root)
        self.assertEqual(list(published),list(pub.LANGS))
        self.assertIn('https://www.law.go.kr/',published['ja'][0]['rich'])
        draft=self.work.parent/'nochanges'
        pub.prepare(self.root,draft)
        self.assertFalse(pub.collect(self.root,draft,self.day)[0]['changed'])
        self.sample(body='교체')
        with self.assertRaisesRegex(ValueError,'drift'):
            pub.published(self.root)
        revised=self.work.parent/'revision'
        pub.prepare(self.root,revised)
        self.assertEqual(pub._read(revised/self.slug/'basis.json')['requiresTranslation'],[4])
        for code in self.rows:
            self.assertEqual((revised/self.slug/(code+'.txt')).read_text().splitlines()[3],'')

    def test_legacy_en_change_invalidates(self):
        self.review()
        self.install()
        self.sample(lang='en',body='Replacement')
        with self.assertRaisesRegex(ValueError,'drift'):
            pub.published(self.root)

    def test_unreviewed_draft_or_html_forbidden(self):
        for dangerous in ('', '한국어 본문', '<script>bad</script>', '이 문단은 일본어가 아닙니다'):
            with self.assertRaises(ValueError):
                aligned({'slug':'sample','units':['한국어']},'ja',[dangerous])

    def test_locale_amounts_and_dates(self):
        expect=facts('2026년 10월 12일 제42조의2, 2조 원, 1,304,189원, 10%', 'ko')
        for lang,txt in (
            ('de','12. Oktober 2026, Art. 42-2, 2 Billionen Won, 1.304.189 Won, 10 %'),
            ('ja','2026年10月12日第42条の2、2兆ウォン、1,304,189ウォン、10％'),
            ('zh-cn','2026年10月12日第42条之二、2万亿韩元、1,304,189韩元、10%')):
            self.assertFalse(compare(expect,facts(txt,lang)))
        self.assertIn('ratio',compare(facts('1%', 'ko'),facts('10 %', 'de')))
        self.assertEqual(facts('10억 5,784만 2,590원','ko')['won'],['1057842590'])
        self.assertEqual(facts('2024다323528','ja')['case'],['2024다323528'])

    def test_cannot_claim_unrelated_migration(self):
        k=source(self.root,self.slug)
        for sha in ('0'*40,'88fda8874025b66f23ff0e4abf254b0ee7e5a007'):
            with self.assertRaisesRegex(ValueError,'migration'):
                pub.source_approval(dict(sourceCommit=sha,sha256=k['sha256'],phase='preapproved-korean',publishedOn=k['date']),k)

    def test_inline_notes_in_order_required(self):
        self.sample(body='첫째<sup><a href="#src1">[1]</a></sup> 둘째<sup><a href="#src2">[2]</a></sup>')
        k=source(self.root,self.slug)
        self.assertIn('4',k['inline'])
        for text in ('第一','第一{{1}}','第一{{2}}第二{{1}}'):
            with self.assertRaisesRegex(ValueError,'citation position'):
                aligned(k,'ja',['題名','概要','見出し',text,'根拠'])
        record={'slug':self.slug,'date':self.day,'modified':self.day,'language':'ja',
                'source':k['sha256'],'units':['題名','概要','見出し','第一{{1}}第二{{2}}','根拠']}
        rendered=pub.corpus.localized(k,record,{'sources':'出典','contents':'目次'})['rich']
        self.assertIn('</sup>第二<sup>',rendered)
        self.assertNotIn('{{',rendered)

    def test_same_feed_url_wrong_content_rejected(self):
        from intl_verify import verify_feed
        from xml.etree import ElementTree as ET
        def rss(value):
            return ET.fromstring('<rss><channel><item><link>https://lawnoah.com/note</link><title>'+value+'</title></item></channel></rss>')
        verify_feed(rss('A'),rss('A'),'feed')
        with self.assertRaisesRegex((ValueError,AssertionError,RuntimeError),'RSS'):
            verify_feed(rss('A'),rss('B'),'feed')

    def test_private_workspace_only(self):
        with self.assertRaises(ValueError):
            pub.prepare(self.root,self.root/'tmp')
        with self.assertRaises(ValueError):
            pub.prepare(self.root,self.work)

if __name__=='__main__':
    unittest.main()
