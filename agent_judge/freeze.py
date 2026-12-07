"""Freeze alias-level decisions before unmasking the method mapping."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviews", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.reviews.read_text().splitlines() if line.strip()]
    payload = {
        "protocol_version": rows[0]["protocol_version"] if rows else None,
        "review_count": len(rows),
        "reviews_sha256": sha(args.reviews),
        "frozen_utc": datetime.now(timezone.utc).isoformat(),
        "note": "Alias-level decisions frozen before unmasking; do not overwrite after seeing method names.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(payload, ensure_ascii=False))


if __name__ == "__main__":
    main()
