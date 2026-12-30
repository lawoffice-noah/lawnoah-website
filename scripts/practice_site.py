"""Shared catalogue, page order and rendering for all five editions."""
import json
from html import escape as esc

TOPICS = ("civil", "real-estate", "recovery", "family", "inheritance", "criminal",
          "school", "labor", "administrative", "rehabilitation", "bankruptcy",
          "corporate", "contracts", "corporate-disputes", "market-entry", "ma")
FEATURED = ("civil", "real-estate", "family", "criminal", "inheritance", "corporate")
EXPANDED = {"civil", "real-estate"}
RELATED = ("civil", "real-estate", "recovery")


def unique(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("Duplicate key in practice copy")
    return data


def copy_for(root, lang):
    data = json.loads((root / "locales" / f"practice-{lang}.json").read_text(encoding="utf-8"),
                      object_pairs_hook=unique)
    return validate(data, lang)


def validate(data, lang):
    services = data["services"]
    if set(services) != set(TOPICS):
        raise ValueError(f"Incomplete practice catalogue for {lang}")
    for key, row in services.items():
        counts = (8, 5) if key in EXPANDED else (3, 3)
        if not ((len(row["issues"]), len(row["prepare"])) == counts and
                all(isinstance(i, list) and len(i) == 2 for i in row["issues"])):
            raise ValueError(f"Invalid review or preparation list in {lang}/{key}")
        fields = [row[k] for k in ("name", "title", "summary", "intro")]
        fields.extend(row["prepare"])
        fields.extend(text for pair in row["issues"] for text in pair)
        if any(not isinstance(v, str) or not v.strip() for v in fields):
            raise ValueError(f"Missing text for {lang}/{key}")
    for field in ("name", "title", "summary", "intro"):
        if len({row[field] for row in services.values()}) != len(services):
            raise ValueError(f"Duplicate practice {field} for {lang}")
    return data


def listing(ed):
    page, services = ed.copy["practice"], ed.copy["services"]
    cards = []
    for i, key in enumerate(TOPICS, 1):
        area = services[key]
        cards.append(f'''<a id="{key}" class="practice-card" href="{ed.url("practice/"+key)}">
<span>{i:02d}</span><h2>{esc(area["name"])} →</h2><p>{esc(area["summary"])}</p></a>''')
    return ed.hero(page["title"], page["lead"]) + f'''
<section class="practice-list">{"".join(cards)}</section>
<section class="practice-note"><h2>{esc(page["more"])}</h2><p>{esc(page["note"])}</p>{ed.action()}</section>'''


def generate(edition, outputs):
    dest = edition.root if edition.lang == "ko" else edition.root / edition.lang
    about = edition.copy["about"]
    outputs[dest / "about.html"] = edition.render(
        "about", about["title"], about["summary"],
        edition.prose(about["title"], about["lead"], about["sections"]))
    home = edition.copy["practice"]
    outputs[dest / "practice.html"] = edition.render(
        "practice", home["title"], home["summary"], listing(edition))
    for key, row in edition.copy["services"].items():
        route = "practice/" + key
        body = edition.prose(row["title"], row["intro"], row["issues"], key)
        outputs[dest / (route + ".html")] = edition.render(route, row["title"], row["summary"], body)
    unexpected = set((dest / "practice").rglob("*.html")) - outputs.keys()
    if unexpected:
        raise ValueError(f"Unmanaged practice pages {unexpected}")


# Only name a service where the subject of a published report warrants it.
# Unpublished articles must never produce a link, including on partial builds.
READING = {
    'civil': ('2026-supreme-court-litigation-enforcement-costs-default-interest',
              '2026-supreme-court-time-barred-debt-partial-payment'),
    'real-estate': ('2026-jeonse-fraud-minimum-guarantee', '2026-specific-building-regularization',
                    '2027-vacant-buildings-special-act'),
    'recovery': ('2027-living-expenses-account-split-deposits',
                 '2026-supreme-court-attachment-mutual-rescission',
                 '2026-supreme-court-time-barred-debt-partial-payment',
                 '2026-supreme-court-litigation-enforcement-costs-default-interest'),
    'family': ('2026-child-support-advance-amendments',),
    'inheritance': ('2026-inheritance-reserved-share-amendments',),
    'criminal': ('2026-sexual-violence-mandatory-referral', '2027-stalking-victim-protection-order', '2026-stalking-field-investigation-amendments',
                 '2026-voice-phishing-virtual-asset-refund'),
    'school': ('2026-school-violence-disabled-students',),
    'labor': ('2026-2027-labor-standards-rest-annual-leave', '2026-equal-employment-amendments',
              '2026-occupational-safety-health-amendments'),
    'administrative': ('2026-specific-building-regularization', '2027-fair-trade-evidence-reinvestigation',
                       '2026-public-hygiene-lodging-platform-amendments'),
    'corporate': ('2026-treasury-shares-amendments', '2026-pipa-amendments', '2026-ai-basic-act'),
    'contracts': ('2026-subcontract-energy-indexation-amendments',
                  '2026-sports-leisure-standard-agency-agreement', '2027-large-retail-payment-deadlines'),
    'corporate-disputes': ('electronic-shareholders-meeting-2027', 'trade-secret-brokerage-hacking-2027'),
    'market-entry': ('2027-game-industry-domestic-agent-user-protection',),
}
READING_LABELS = {
    'ko': ('관련 인사이트', '관련 업무분야'),
    'en': ('Related insights', 'Related practice areas'),
    'ja': ('関連する解説', '関連する取扱分野'),
    'de': ('Passende Beiträge', 'Passende Rechtsgebiete'),
    'zh-cn': ('相关解读', '相关业务领域'),
}


def reading_links(ed, service):
    articles = {a['slug']: a['title'] for a in ed.items}
    links = ''.join(f'<a href="{ed.url("insights/"+s)}">{esc(articles[s])}</a>'
                    for s in READING.get(service, ()) if s in articles)
    if not links:
        return ''
    heading = READING_LABELS[ed.lang][0]
    return (f'<nav class="practice-reading" aria-labelledby="reading-title">'
            f'<h3 id="reading-title">{heading}</h3>{links}</nav>')


def service_links(code, slug, services, url):
    links = ''.join(f'<li><a href="{url(code,"practice/"+k)}">{esc(services[k]["name"])} →</a></li>'
                    for k, slugs in READING.items() if slug in slugs)
    if not links:
        return ''
    heading = READING_LABELS[code][1]
    return (f'<nav class="ni-practice" aria-labelledby="ni-practice-title">'
            f'<h2 id="ni-practice-title">{heading}</h2><ul>{links}</ul></nav>')
