"""Unmask alias-level reviews and produce a case-level descriptive summary."""
from __future__ import annotations

import argparse
import collections
import json
from datetime import datetime, timezone
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    job = json.loads(args.job.read_text())
    aliases = job["aliases"]
    reviews = [json.loads(line) for line in args.reviews.read_text().splitlines() if line.strip()]
    rows = []
    for review in reviews:
        alias = review["output_alias"]
        rows.append({
            "case_id": review["case_id"],
            "method": aliases[alias],
            "alias": alias,
            "degrees": {item["criterion_id"]: item["degree"] for item in review["criteria"]},
            "positive_task_change": review["positive_task_change"]["status"],
            "new_defects": review["new_defects"],
            "limitations": review["limitations"],
            "review_job_id": review["job_id"],
        })
    summary = {
        "protocol_version": job["protocol_version"],
        "case_id": job["case_id"],
        "unmasked_utc": datetime.now(timezone.utc).isoformat(),
        "rows": rows,
        "positive_by_method": dict(collections.Counter(
            f"{row['method']}/{row['positive_task_change']}" for row in rows
        )),
        "not_human_ground_truth": True,
        "not_an_accuracy_estimate": True,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"rows": len(rows), "out": str(args.out)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
