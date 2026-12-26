"""Deterministic accounting. This module has no access to files or the answer key."""
from fractions import Fraction

SOURCES = ("main", "summary", "retrieval", "outcomes")
PLANS = ("A", "B")


def _change(pair):
    if not pair["A"]:
        return None
    return round(float((Fraction(pair["B"], pair["A"]) - 1) * 100), 2)


def decide(records):
    """Only cited, unambiguous rows can support the comparison."""
    result = {"evidence": {k: records[k]["revision"] for k in SOURCES if k in records}}
    missing = [k for k in SOURCES if k not in records or not records[k]["rows"]]
    conflicts = [k for k in SOURCES if k in records and len(records[k]["rows"]) > 1]
    if conflicts or missing:
        return dict(result, status="conflict" if conflicts else "insufficient",
                    issues=conflicts + missing)

    rows = {k: records[k]["rows"][0] for k in SOURCES}
    total = {p: sum(rows[k][p] for k in SOURCES[:-1]) for p in PLANS}
    if 0 in rows["outcomes"].values():
        return dict(result, status="no_success", issues=["outcomes"])

    cost = {p: Fraction(total[p], rows["outcomes"][p]) for p in PLANS}
    lower = "tie" if cost["A"] == cost["B"] else min(cost, key=cost.get)
    result.update(status="ok", total=total, lower_cost=lower,
                  per_success={p: round(float(cost[p]), 2) for p in PLANS},
                  change_pct={"main": _change(rows["main"]), "total": _change(total),
                              "per_success": _change(cost)})
    return result
