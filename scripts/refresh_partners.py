"""Re-download the Yonsei partner JSON into data/yonsei_partners_snapshot.json.

The new file is validated first; if its schema changed, the old snapshot is kept and the error printed.
  python scripts/refresh_partners.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from semesterscore import config  # noqa: E402
from semesterscore.apis.yonsei import fetch_partners  # noqa: E402
from semesterscore.data.partners import SchemaError, validate  # noqa: E402
from semesterscore.http import ApiError  # noqa: E402

if __name__ == "__main__":
    try:
        doc = fetch_partners()
        validate(doc)
    except (ApiError, SchemaError) as e:
        sys.exit(f"Kept the existing snapshot: {e}")
    config.SNAPSHOT.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Saved {len(doc['universities'])} universities, generated {doc['generated_at']}. "
          "Run scripts/match_wikidata.py if partners were added.")
