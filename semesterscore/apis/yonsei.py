"""Yonsei OIA partner list: public JSON on GitHub (never scrape oia.yonsei.ac.kr)."""
from semesterscore import config
from semesterscore.http import request_json

API = "Yonsei partners (GitHub)"


def fetch_partners() -> dict:
    """Return the raw JSON document: {generated_at, source, schema_version, universities: [...]}."""
    return request_json(API, config.YONSEI_URL)
