"""Aggregate alias-level reviews without inventing a score or accuracy claim."""
from __future__ import annotations

import argparse
import collections
import json
from datetime import datetime, timezone
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    reviews = [json.loads(line) for line in args.reviews.read_text().splitlines() if line.strip()]
    degrees = collections.Counter()
    positive = collections.Counter()
    physical = collections.Counter()
    appearance = collections.Counter()
    for review in reviews:
        for criterion in review["criteria"]:
            degrees[criterion["degree"]] += 1
        positive[review["positive_task_change"]["status"]] += 1
        physical[review["new_defects"]["physical"]] += 1
        appearance[review["new_defects"]["appearance"]] += 1
    summary = {
        "protocol_version": reviews[0]["protocol_version"] if reviews else None,
        "review_count": len(reviews),
        "criteria_degrees": dict(degrees),
        "positive_task_change": dict(positive),
        "new_physical_defects": dict(physical),
        "new_appearance_defects": dict(appearance),
        "not_human_ground_truth": True,
        "not_an_accuracy_estimate": True,
        "aggregated_utc": datetime.now(timezone.utc).isoformat(),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
