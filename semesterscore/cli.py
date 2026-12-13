"""Terminal version (and stage fallback if the UI breaks).

  python -m semesterscore.cli --profile profiles/frugal_engineer.yaml [--offline] [--budget-change 20]
"""
import argparse
import time

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from semesterscore import config, http
from semesterscore.fetch import gather
from semesterscore.profile.schema import load_profile
from semesterscore.scoring.engine import PILLARS, checklist, country_rows, give_up, make_plan, score_all, sensitivity, why, why_not

TIER_STYLE = {"reach": "red", "match": "yellow", "safe": "green"}


def fmt(x: float | None) -> str:
    return "—" if x is None else f"{x:.0f}"


def main() -> None:
    ap = argparse.ArgumentParser(description="SemesterScore: which Yonsei exchange destination should I apply to?")
    ap.add_argument("--profile", default="profiles/frugal_engineer.yaml")
    ap.add_argument("--offline", action="store_true", help="answer only from recorded fixtures")
    ap.add_argument("--budget-change", type=float, default=20, help="sensitivity: budget +/- percent")
    ap.add_argument("--why-not", default="", help="explain why a university is not in your plan")
    args = ap.parse_args()

    con = Console()
    http.set_mode("offline" if args.offline else "live")
    prof = load_profile(args.profile)
    t0 = time.perf_counter()
    world = gather(prof, progress=lambda m: con.print(f"[dim]… {m}[/dim]"))
    results = score_all(world, prof)
    plan = make_plan(results, prof)
    con.print(f"[dim]Done in {time.perf_counter() - t0:.1f}s · {config.ATTRIBUTION} Snapshot {world.meta['generated_at']}.[/dim]\n")

    plc = plan.get("placement") or {}
    parts = " + ".join(f"{label} {v:.0f}/{m}" for label, v, m in plc.get("parts", []))
    con.print(Panel(f"[bold]{prof.name}[/bold] · {prof.semester} {config.SEMESTER_YEAR} · budget {prof.monthly_budget_krw:,} KRW/month\n"
                    f"Placement score [bold]{plc.get('score', 0):.0f}/{plc.get('max', 0)}[/bold] = {parts}",
                    title="Profile"))

    elig = [r for r in results if r.eligible]
    con.print(f"[bold]{len(elig)}[/bold] of {len(results)} partners are eligible.")
    if not plan["picks"]:
        con.print("[red]No eligible universities.[/red] " + " ".join(results[0].reasons if results else []))
        return

    plan_table = Table(title="APPLICATION PLAN", title_style="bold")
    for col in ("Role", "University", "Country", "Score", "Budget", "Academics", "Lifestyle", "Est. KRW/mo", "Tier"):
        plan_table.add_column(col)
    for role, r in zip(plan["roles"], plan["picks"]):
        tier = r.comp["tier"]
        plan_table.add_row(role, r.partner.name, f"{r.country.get('emoji', '')} {r.partner.country}",
                           f"[bold]{fmt(r.final)}[/bold]", *(fmt(r.pillars[k].score) for k in PILLARS),
                           f"{r.est_cost:,.0f}" if r.est_cost else "no data", f"[{TIER_STYLE[tier]}]{tier}[/]")
    con.print(plan_table)
    if plan["hedged"]:
        con.print("[cyan]2nd choice hedged to a different country (within 10 points of the 1st).[/cyan]")
    if plan["toss_up"]:
        con.print(f"[yellow]{plan['toss_up']}[/yellow]")

    first = plan["picks"][0]
    for i, (role, r) in enumerate(zip(plan["roles"], plan["picks"]), 1):
        body = why(r, results.index(r) + 1, prof)
        if r is not first:
            body += f"\n[magenta]vs 1st:[/magenta] {give_up(first, r)}"
        body += "\n[bold]Verify before applying:[/bold]\n" + "\n".join(f" • {c}" for c in checklist(r, prof.semester)[:6])
        con.print(Panel(body, title=f"{role}: {r.partner.name}", border_style="blue"))

    lst = Table(title=f"Full preference list ({len(plan['list'])})")
    for col in ("#", "University", "Country", "Score", "Tier", "Degraded"):
        lst.add_column(col)
    for i, r in enumerate(plan["list"], 1):
        tier = r.comp["tier"]
        lst.add_row(str(i), r.partner.name, r.partner.country, fmt(r.final), f"[{TIER_STYLE[tier]}]{tier}[/]",
                    "⚠" if r.degraded else "")
    con.print(lst)

    ct = Table(title="Countries (top 10)")
    for col in ("Country", "Score", "Fall", "Spring", "Better", "Eligible"):
        ct.add_column(col)
    for row in country_rows(world, results, prof)[:10]:
        ct.add_row(f"{row['emoji']} {row['country']}", fmt(row["score"]), fmt(row["fall"]), fmt(row["spring"]),
                   row["better"], f"{row['eligible']}/{row['total']}")
    con.print(ct)

    sens = sensitivity(world, prof, args.budget_change)
    moved = [s for s in sens if s["change"]]
    con.print(f"\n[bold]Budget {args.budget_change:+.0f}%:[/bold] " +
              (", ".join(f"{s['university']} {s['old_rank']}→{s['new_rank']}" for s in moved) or "no rank changes in the top 10."))
    if args.why_not:
        con.print(f"[bold]Why not {args.why_not}?[/bold] {why_not(results, args.why_not)}")

    health = Table(title="API health")
    for col in ("API", "Status", "ms", "Last called", "Note"):
        health.add_column(col)
    for api, h in sorted(http.HEALTH.items()):
        health.add_row(api, str(h["status"]), str(h["latency_ms"]), h["last_called"], h["note"])
    con.print(health)
    if world.errors:
        con.print(f"[yellow]Degraded inputs: {len(world.errors)} (first: {next(iter(world.errors.items()))})[/yellow]")
    con.print(f"[dim]{config.DISCLAIMER}[/dim]")


if __name__ == "__main__":
    main()
