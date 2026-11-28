from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.integrations import ROOT
from app.main import get_checklist_or_404
from app.pipeline import run_visit_pipeline
from app.schemas import ReonicChecklist, VisitState

DATASET_DIR = ROOT / "data" / "dataset"
RESULTS_FILE = ROOT / "data" / "results.json"


def _norm_val(v: Any) -> Any:
    if isinstance(v, list):
        return sorted(str(x).strip().lower() for x in v)
    if isinstance(v, str):
        return v.strip().lower()
    return None


def score_single_visit(
    state: VisitState,
    expected: dict[str, Any],
    checklist: ReonicChecklist,
    split: str,
) -> dict[str, Any]:
    exp_items: dict[str, Any] = expected.get("items", {})
    exp_missing: list[str] = expected.get("expected_missing", [])
    exp_conflicts: list[str] = expected.get("expected_conflicts", [])
    exp_hazards: list[str] = expected.get("expected_hazard_rules", [])
    exp_slots: dict[str, list[str]] = expected.get("expected_image_slots", {})  # "item_id:part_id" -> [rel_path...]

    # 1. Field accuracy (Radio / Checkbox / Freetext with expected values)
    field_hits = 0
    field_total = 0
    mismatches: list[str] = []
    for item_id, exp_val in exp_items.items():
        field_total += 1
        got = state.items.get(item_id)
        got_val = got.value if got else None
        if isinstance(exp_val, str) and got and got.item_type == "Freetext":
            ok = got_val is not None and exp_val.lower() in str(got_val).lower()
        else:
            ok = _norm_val(got_val) == _norm_val(exp_val)
        if ok:
            field_hits += 1
        else:
            mismatches.append(f"{item_id}: got={got_val!r} vs exp={exp_val!r}")
    field_acc = field_hits / field_total if field_total else 1.0

    # 2. Image slot F1 (evaluated across expected ImagePart slots)
    tp = fp = fn = 0
    for key, want_files in exp_slots.items():
        item_id, part_id = key.split(":", 1)
        want_set = set(want_files)
        fi = state.items.get(item_id)
        got_set = set()
        if fi and part_id in fi.image_parts:
            got_set = set(fi.image_parts[part_id].files)
        tp += len(want_set & got_set)
        fp += len(got_set - want_set)
        fn += len(want_set - got_set)
    slot_f1 = (2 * tp / (2 * tp + fp + fn)) if (2 * tp + fp + fn) > 0 else 1.0

    # 3. Conflict detection recall
    got_conflicts = {iid for iid, fi in state.items.items() if fi.status == "conflict"}
    conf_hits = sum(1 for cid in exp_conflicts if cid in got_conflicts)
    conflict_recall = conf_hits / len(exp_conflicts) if exp_conflicts else 1.0

    # 4. Hazard flag recall & false flag count
    got_rules = {f.rule_id for f in state.flags if f.rule_id != "retake_photo" or "retake_photo" in exp_hazards}
    all_got_rules = {f.rule_id for f in state.flags}
    haz_hits = sum(1 for r in exp_hazards if r in all_got_rules)
    hazard_recall = haz_hits / len(exp_hazards) if exp_hazards else 1.0
    allowed_rules = set(exp_hazards) | set(expected.get("optional_hazard_rules", []))
    false_flags = len(got_rules - allowed_rules)

    # 5. Missing abstention rate (expected missing items left empty / missing)
    abs_hits = 0
    for mid in exp_missing:
        fi = state.items.get(mid)
        if fi is None or fi.status in ("missing", "needs_human") or not fi.value:
            abs_hits += 1
    abstention_rate = abs_hits / len(exp_missing) if exp_missing else 1.0

    # 6. Evidence attribution sanity (every filled choice item cites >=1 photo or segment)
    filled_choices = [
        fi for fi in state.items.values() if fi.status == "filled" and fi.item_type in ("Radio", "Checkbox")
    ]
    ev_hits = sum(1 for fi in filled_choices if len(fi.evidence) > 0)
    evidence_rate = ev_hits / len(filled_choices) if filled_choices else 1.0

    notes = "; ".join(mismatches[:3]) if mismatches else (expected.get("notes") or "All blueprint checks matched")
    return {
        "visit_id": state.visit_id,
        "split": split,
        "field_accuracy": round(field_acc, 3),
        "image_slot_f1": round(slot_f1, 3),
        "conflict_recall": round(conflict_recall, 3),
        "hazard_recall": round(hazard_recall, 3),
        "false_flags": false_flags,
        "abstention_rate": round(abstention_rate, 3),
        "evidence_rate": round(evidence_rate, 3),
        "flags_raised": [f.rule_id for f in state.flags],
        "notes": notes,
    }


async def evaluate_splits(splits: list[str]) -> dict[str, Any]:
    existing: dict[str, Any] = {"splits": {}, "visits": []}
    if RESULTS_FILE.exists():
        try:
            existing = json.loads(RESULTS_FILE.read_text())
        except Exception:
            existing = {"splits": {}, "visits": []}

    kept_visits = [v for v in existing.get("visits", []) if v.get("split") not in splits]
    new_visits: list[dict[str, Any]] = []

    for sp in splits:
        sp_dir = DATASET_DIR / sp
        if not sp_dir.exists():
            continue
        sp_rows: list[dict[str, Any]] = []
        for case_dir in sorted(sp_dir.iterdir()):
            inp = case_dir / "visit_input.json"
            exp_f = case_dir / "expected.json"
            if not (inp.exists() and exp_f.exists()):
                continue
            state = VisitState.model_validate_json(inp.read_text())
            expected = json.loads(exp_f.read_text())
            cl = get_checklist_or_404(state.checklist_id)
            print(f"[{sp}] Running pipeline on {case_dir.name} ({len(state.photo_map)} photos)...")
            ran_state = await run_visit_pipeline(state, cl)
            row = score_single_visit(ran_state, expected, cl, sp)
            print(
                f"  -> fields={row['field_accuracy']*100:.0f}% | photoF1={row['image_slot_f1']*100:.0f}% "
                f"| conflicts={row['conflict_recall']*100:.0f}% | hazards={row['hazard_recall']*100:.0f}% "
                f"(false={row['false_flags']}) | abstain={row['abstention_rate']*100:.0f}%"
            )
            if row["notes"] != "All blueprint checks matched":
                print(f"     notes: {row['notes']}")
            sp_rows.append(row)
            new_visits.append(row)

        if sp_rows:
            n = len(sp_rows)
            existing.setdefault("splits", {})[sp] = {
                "visit_count": n,
                "field_accuracy": round(sum(r["field_accuracy"] for r in sp_rows) / n, 3),
                "image_slot_f1": round(sum(r["image_slot_f1"] for r in sp_rows) / n, 3),
                "conflict_recall": round(sum(r["conflict_recall"] for r in sp_rows) / n, 3),
                "hazard_recall": round(sum(r["hazard_recall"] for r in sp_rows) / n, 3),
                "abstention_rate": round(sum(r["abstention_rate"] for r in sp_rows) / n, 3),
                "total_false_flags": sum(r["false_flags"] for r in sp_rows),
            }

    existing["visits"] = kept_visits + new_visits
    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    RESULTS_FILE.write_text(json.dumps(existing, indent=2))
    return existing


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "holdout", "all"], default="dev")
    args = parser.parse_args()
    splits = ["dev", "holdout"] if args.split == "all" else [args.split]
    res = asyncio.run(evaluate_splits(splits))
    print("\nSummary:", json.dumps(res["splits"], indent=2))


if __name__ == "__main__":
    main()
