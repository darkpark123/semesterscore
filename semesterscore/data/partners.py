"""Load Yonsei partner universities: snapshot (default) -> live GitHub JSON (optional) -> backup CSV.

Values arrive as a mix of strings, numbers and nulls; everything is coerced here so the rest of
the code never sees "", "None" or "Y"/"N".
"""
import csv
import json
from dataclasses import dataclass, field

from semesterscore import config
from semesterscore.http import ApiError

MISSING = ("", "none", "null", "n/a", "-")


class SchemaError(Exception):
    """The partner file no longer looks like what this code expects."""


def text(v) -> str | None:
    s = "" if v is None else str(v).strip()
    return None if s.lower() in MISSING else s


def num(v) -> float | None:
    s = text(v)
    try:
        return float(s) if s is not None else None
    except ValueError:
        return None


def yes(v) -> bool | None:
    s = text(v)
    return None if s is None else s.upper() in ("Y", "YES", "TRUE", "1")


@dataclass
class Partner:
    slug: str
    name: str
    country: str
    continent: str | None
    lang1: str | None
    lang2: str | None
    lang2_level: str | None
    accepts_undergrad: bool | None
    accepts_grad: bool | None
    gpa_required: float | None
    toefl_total: float | None
    quota: int | None
    quota_unit: str | None
    fall_ok: bool | None
    spring_ok: bool | None
    academic_system: str | None
    major_restriction: str | None
    major_note: str | None
    available_areas: str | None
    restricted_areas: str | None
    housing_guaranteed: str | None
    housing_info: str | None
    scholarship: bool | None
    lat: float | None
    lng: float | None
    website: str | None
    factsheet: str | None
    academic_calendar: str | None
    deadlines: dict = field(default_factory=dict)  # {"Fall": {"nomination", "application"}, "Spring": {...}}
    hidden: bool = False

    @property
    def uic_only(self) -> bool:
        return self.name.startswith("(UIC Exclusive)")

    def offers(self, semester: str) -> bool:
        return bool(self.fall_ok if semester == "Fall" else self.spring_ok)


def to_partner(r: dict) -> Partner:
    q = num(r.get("quota"))
    return Partner(
        slug=str(r["slug"]), name=str(r["university_name"]).strip(), country=str(r["country"]).strip(),
        continent=text(r.get("continent")), lang1=text(r.get("language_of_instruction_1")),
        lang2=text(r.get("language_of_instruction_2")), lang2_level=text(r.get("lang2_level")),
        accepts_undergrad=yes(r.get("accepts_undergrad")), accepts_grad=yes(r.get("accepts_grad")),
        gpa_required=num(r.get("gpa_required")), toefl_total=num(r.get("toefl_total")),
        quota=int(q) if q is not None else None, quota_unit=text(r.get("quota_unit")),
        fall_ok=yes(r.get("fall_one_semester")), spring_ok=yes(r.get("spring_one_semester")),
        academic_system=text(r.get("academic_system")), major_restriction=text(r.get("major_restriction")),
        major_note=text(r.get("major_restriction_note")), available_areas=text(r.get("available_areas")),
        restricted_areas=text(r.get("restricted_areas")), housing_guaranteed=text(r.get("housing_guaranteed")),
        housing_info=text(r.get("housing_info")), scholarship=yes(r.get("scholarship")),
        lat=num(r.get("campus_lat")), lng=num(r.get("campus_lng")), website=text(r.get("website")),
        factsheet=text(r.get("recent_factsheet")), academic_calendar=text(r.get("academic_calendar")),
        deadlines={s: {"nomination": text(r.get(f"{s.lower()}_nomination_deadline")),
                       "application": text(r.get(f"{s.lower()}_application_deadline"))} for s in ("Fall", "Spring")},
        hidden=bool(yes(r.get("hide_from_students"))),
    )


def validate(doc: dict) -> None:
    """Raise SchemaError with a clear message if the JSON's shape changed."""
    if not isinstance(doc, dict) or "universities" not in doc:
        raise SchemaError("partner JSON has no 'universities' list")
    if doc.get("schema_version") != config.SCHEMA_VERSION:
        raise SchemaError(f"schema_version is {doc.get('schema_version')!r}, expected {config.SCHEMA_VERSION}")
    missing = config.REQUIRED_KEYS - set(doc["universities"][0] if doc["universities"] else {})
    if missing:
        raise SchemaError(f"partner rows are missing fields: {sorted(missing)}")


def _from_csv() -> tuple[list[Partner], dict]:
    with open(config.BACKUP_CSV, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    return [to_partner(r) for r in rows], {"generated_at": "backup CSV", "source": str(config.BACKUP_CSV.name)}


def load_partners(live: bool = False) -> tuple[list[Partner], dict]:
    """Return (visible partners, meta). meta has generated_at, source and a 'warning' if we fell back."""
    warning = None
    doc = None
    if live:
        from semesterscore.apis.yonsei import fetch_partners
        try:
            doc = fetch_partners()
            validate(doc)
        except (ApiError, SchemaError) as e:
            warning, doc = f"Live partner data unusable ({e}); using the snapshot.", None
    if doc is None:
        try:
            doc = json.loads(config.SNAPSHOT.read_text(encoding="utf-8"))
            validate(doc)
        except (OSError, ValueError, SchemaError) as e:
            if config.BACKUP_CSV.exists():
                partners, meta = _from_csv()
                return [p for p in partners if not p.hidden], {**meta, "warning": f"Snapshot unusable ({e})."}
            raise SchemaError(f"No usable partner data: {e}") from e
    partners = [to_partner(r) for r in doc["universities"]]
    meta = {"generated_at": doc.get("generated_at", "?")[:10], "source": "live" if live and not warning else "snapshot",
            "total": len(partners), "warning": warning}
    return [p for p in partners if not p.hidden], meta
