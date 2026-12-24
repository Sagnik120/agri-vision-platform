"""
schemes.py — Government scheme finder: a short farmer profile -> eligible / maybe / not eligible.

Rules live in data/schemes.json as small predicates ({field, op, value} or {any: [...]}) so adding a
scheme is a data change, not a code change. Unknown profile fields give "maybe" (ask, don't exclude).
"""

from __future__ import annotations

from src.farm_cycle import catalog


def _check(rule: dict, profile: dict) -> bool | None:
    if "any" in rule:
        results = [_check(r, profile) for r in rule["any"]]
        if any(r is True for r in results):
            return True
        return None if any(r is None for r in results) else False
    v = profile.get(rule["field"])
    if v is None:
        return None
    op, target = rule["op"], rule["value"]
    if op == "eq":
        return v == target
    if op == "in":
        return v in target
    if op == "lte":
        return float(v) <= target
    if op == "gte":
        return float(v) >= target
    if op == "between":
        return target[0] <= float(v) <= target[1]
    raise ValueError(f"unknown op {op}")


def match(profile: dict) -> dict:
    eligible, maybe, not_eligible = [], [], []
    for s in catalog.schemes():
        results = [_check(r, profile) for r in s["rules"]]
        item = {k: s.get(k) for k in ("id", "name", "name_hi", "category", "benefit", "benefit_hi", "eligibility_text",
                                      "documents", "how_to_apply", "url")}
        if all(r is True for r in results):
            eligible.append(item)
        elif any(r is False for r in results):
            not_eligible.append({**item, "why_not": s["eligibility_text"]})
        else:
            maybe.append(item)
    return {"eligible": eligible, "maybe": maybe, "not_eligible": not_eligible,
            "note": catalog.schemes_meta()["_note"], "reviewed": catalog.schemes_meta()["reviewed"]}
