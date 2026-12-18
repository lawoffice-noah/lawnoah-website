"""Render one reviewed candidate in an isolated, non-indexable local copy."""
import argparse
from pathlib import Path

from insight_corpus import index
from insight_preview import scratch, render_and_check, isolate
from intl_site import load_insights
from media_registry import private, run, verify_proof, require
from media_site import load, validate_item, digest

ROOT = Path(__file__).resolve().parents[1]


def preview(folder, key):
    folder = private(folder, ROOT)
    history = run([str(folder), 'history', key])
    require(history and history[-1]['action'] == 'review', 'Review the draft before preview')
    event = history[-1]
    item = event['item']
    validate_item(item, ROOT, approved=False)
    sha = digest(item)
    require(event['sha256'] == sha and event['evidenceSha256'] ==
            verify_proof(folder,event['review'],key,sha), 'Stale review')
    others = [x for x in load(ROOT) if x['id'] != key]
    require(all(x['url'].split('#')[0] != item['url'].split('#')[0] for x in others), 'Duplicate source')
    items = sorted(others+[item], key=lambda x:(x['published'],x['id']), reverse=True)
    target = folder / ('preview-'+sha[:12])
    require(not target.exists(), 'Move the previous preview first')
    with scratch(ROOT,target) as build:
        render_and_check(build,load_insights(ROOT),index(ROOT),items)
        isolate(build,target)
    print('Private review only',target,sha)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('id')
    args = parser.parse_args()
    preview(args.folder,args.id)
