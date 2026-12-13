"""Wikipedia REST page summary: description, extract and thumbnail for the university card."""
from urllib.parse import quote

from semesterscore.http import request_json

API = "Wikipedia"
URL = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"


def summary(title: str) -> dict:
    """Title comes from Wikidata's enwiki sitelink, because Yonsei's names are anglicised."""
    d = request_json(API, URL.format(title=quote(title.replace(" ", "_"), safe="")))
    return {"title": d.get("title"), "description": d.get("description", ""), "extract": d.get("extract", ""),
            "thumbnail": (d.get("thumbnail") or {}).get("source"),
            "url": (d.get("content_urls") or {}).get("desktop", {}).get("page")}
