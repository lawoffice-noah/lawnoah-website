from pathlib import Path

path = Path("en/insights/2026-supreme-court-attachment-mutual-rescission.html")
text = path.read_text(encoding="utf-8")
plain_old = "Corporate & Transactions"
plain_new = "Corporate & Commercial"
html_old = "Corporate &amp; Transactions"
html_new = "Corporate &amp; Commercial"
plain_count = text.count(plain_old)
html_count = text.count(html_old)
if plain_count != 1 or html_count != 2:
    raise SystemExit(
        f"Expected 1 plain and 2 HTML-encoded labels, found {plain_count} and {html_count}"
    )
text = text.replace(plain_old, plain_new).replace(html_old, html_new)
path.write_text(text, encoding="utf-8")
print("INSIGHT_34_EN_CATEGORY_PASS")
