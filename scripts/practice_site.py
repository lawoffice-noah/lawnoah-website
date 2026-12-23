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
