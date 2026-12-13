"""Country overrides for places the APIs don't cover (Taiwan, 'Other' programmes)."""
from functools import lru_cache

import yaml

from semesterscore import config


@lru_cache(maxsize=1)
def overrides() -> dict[str, dict]:
    """{country name: {code, currency, languages, no_data: [...]}} from data/country_overrides.yaml."""
    return yaml.safe_load(config.OVERRIDES.read_text(encoding="utf-8")) or {}
