"""Record every API response the demo needs into fixtures/ so `--offline` works with no internet.

Runs the three example profiles (both semesters) plus Wikipedia cards for each plan's universities.
  python scripts/record_fixtures.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from semesterscore import config, http  # noqa: E402
from semesterscore.fetch import gather, wiki_card  # noqa: E402
from semesterscore.profile.schema import Profile, load_profile  # noqa: E402
from semesterscore.scoring.engine import make_plan, score_all  # noqa: E402

if __name__ == "__main__":
    http.set_mode("record")
    for path in sorted((config.ROOT / "profiles").glob("*.yaml")):
        base = load_profile(path)
        for sem in ("Spring", "Fall"):
            prof = base.model_copy(update={"semester": sem})
            # the UI fetches with neutral comfort sliders and default weights; record that key too
            ui_prof = prof.model_copy(update={
                "pillar_weights": Profile.model_fields["pillar_weights"].default,
                "preferences": prof.preferences.model_copy(update={"ideal_temp_c": 20, "city_size": "big",
                                                                   "safety_importance": 3, "travel_appetite": 3})})
            for p in (prof, ui_prof):
                world = gather(p, progress=lambda m: print("  ", m))
                results = score_all(world, p)
                for r in [x for x in results if x.eligible and x.campus_loaded]:
                    wiki_card(world, r.partner.slug)
                plan = make_plan(results, p)
                print(f"{path.stem} {sem}: 1st = {plan['picks'][0].partner.name if plan['picks'] else '-'}; "
                      f"{len(world.errors)} degraded inputs")
    n = sum(1 for _ in config.FIXTURE_DIR.rglob("*.json"))
    print(f"Fixtures: {n} files in {config.FIXTURE_DIR}")
