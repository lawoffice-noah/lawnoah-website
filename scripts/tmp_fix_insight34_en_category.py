from pathlib import Path

path = Path("en/insights/2026-supreme-court-attachment-mutual-rescission.html")
text = path.read_text(encoding="utf-8")
old = "Corporate & Transactions"
new = "Corporate & Commercial"
count = text.count(old)
if count != 3:
    raise SystemExit(f"Expected 3 category labels, found {count}")
path.write_text(text.replace(old, new), encoding="utf-8")
print("INSIGHT_34_EN_CATEGORY_PASS")
