"""Build an isolated review tree. A preview is never a source of production approvals."""
from __future__ import annotations

import json
import re
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from bs4 import BeautifulSoup
from insight_archive import legacy
from insight_release import private, write
from insight_corpus import index
import intl_site
import intl_verify
import media_site
import seo_normalize as seo
from intl_insights import _check


@contextmanager
def scratch(root, target):
    private(root,target)
    # Only static files are copied. Do not copy credentials, approval documents or Pages Functions.
    with tempfile.TemporaryDirectory(prefix='insight-review-',dir=target.parent) as tmp:
        build=Path(tmp)
        for name in ['ko','en','ja','zh-cn','de','assets','insights','locales']:
            if (root/name).is_dir():
                shutil.copytree(root/name,build/name)
        for ext in ('*.html','*.js','*.css','*.xml','_headers','_redirects','robots.txt','.insights-manifest.json'):
            for f in root.glob(ext):
                shutil.copy2(f,build/f.name)
        yield build


def render_and_check(output, editions, pairs, items):
    with patch.object(seo,'ROOT',output):
        legacy(output,editions)
        existing=[seo.relpath(f) for f in seo.all_html_files() if seo.canonical_url(f) and
                  intl_site.split_rel(seo.relpath(f))[0] not in intl_site.LANGS]
        groups=intl_site.render_editions(output, seo.office_entities, existing, editions)
        seo.normalize_html(groups)
        seo.render_media(items)
        seo.build_manifest()
        seo.build_sitemap()
        seo.build_rss(False)
        seo.build_rss(True)
        seo.validate(editions)
        intl_verify.local(output,editions,media_items=items)
        _check({s:(a['sha256'],b['sha256']) for s,(a,b) in pairs.items()}==
               {s:(a['sha256'],b['sha256']) for s,(a,b) in index(output).items()},'KO/EN source mutation')


def preview(root,work,editions,pairs,request):
    target=work/('preview-'+request['sha256'][:12])
    private(root,target)
    _check(not target.exists(),'use a new target for each review')
    with scratch(root,target) as build:
        render_and_check(build,editions,pairs,media_site.load(root))
        isolate(build,target)
    print('Private review only:',target)


def isolate(build, target):
    write(build/'robots.txt','User-agent: *\nDisallow: /\n')
    write(build/'_headers','/*\n  X-Robots-Tag: noindex, nofollow\n  Content-Security-Policy: form-action \'none\'; connect-src \'none\'\n')
    manifest=build/'.insights-manifest.json'
    write(manifest,dict(json.loads(manifest.read_text(encoding='utf-8')),preview=True))
    for path in build.rglob('*.html'):
        text=path.read_text(encoding='utf-8')
        text=re.sub('<head[^>]*>',r'\g<0><meta name="robots" content="noindex,nofollow"><meta http-equiv="Content-Security-Policy" content="connect-src \'none\'; form-action \'none\'; frame-src \'none\'">',text,count=1)
        write(path,text)
    shutil.copytree(build,target)
