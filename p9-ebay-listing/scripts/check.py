"""Compare seller Active snapshots with approved P9 fixed-price listings."""
import json
import re
import sys
from pathlib import Path


def read_rows(path):
    rows = json.loads(Path(path).read_text(encoding="utf-8"))["cards"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("Expected non-empty cards array")
    result = {}
    for row in rows:
        if not isinstance(row, list) or len(row) != 4:
            raise ValueError("Expected four fields per card")
        item, title, qty, sale = row
        if not isinstance(item, str) or not re.fullmatch(r"[0-9]+", item) or item in result:
            raise ValueError(f"Invalid or duplicate item ID in {path}")
        result[item] = (title, qty, sale)
    return result


def main(plan, *pages):
    expected = read_rows(plan)
    live = {}
    for page in pages:
        cards = read_rows(page)
        if live.keys() & cards.keys():
            raise ValueError("Repeated Active item across pages")
        live.update(cards)
    mismatches = []
    for item, (title, qty, sale) in expected.items():
        if not isinstance(title, str) or not title.strip() or len(title) > 80:
            raise ValueError(f"Invalid title for {item}")
        if not isinstance(qty, str) or not re.fullmatch(r"[1-9][0-9]*", qty):
            raise ValueError(f"Invalid quantity for {item}")
        if not isinstance(sale, str) or not re.fullmatch(r"£(?!0\.00 )[0-9]+\.[0-9]{2} Buy It Now(?: Or Best Offer)?", sale):
            raise ValueError(f"Invalid seller terms for {item}")
        if live.get(item) != expected[item]:
            mismatches.append(item)
    print(json.dumps({"checked": len(expected), "review": mismatches}))
    return int(bool(mismatches))


if __name__ == "__main__":
    try:
        if len(sys.argv) < 3:
            raise ValueError("Pass plan.json and at least one Active snapshot")
        sys.exit(main(*sys.argv[1:]))
    except (OSError, KeyError, TypeError, ValueError) as error:
        print(error, file=sys.stderr)
        sys.exit(2)
