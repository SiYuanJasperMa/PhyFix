"""Run the frozen PhysFix agent judge for one prepared job.

The same prompt, evidence packet, output schema and validator are used for
GPT-6.1-Sol and Qwen4-35B-A3B. Only the backend config changes.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import jsonschema

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))

import judge_backends  # noqa: E402
from validate_reviews import validate as validate_review  # noqa: E402


MODEL_OUTPUT_SCHEMA = {
    "type": "object",
    "required": ["criteria", "target_event", "positive_task_change", "new_defects", "limitations"],
    "additionalProperties": False,
    "properties": {
        "criteria": {
            "type": "array",
            "items": {
                "type": "object",
                "required": [
                    "criterion_id", "degree", "source_evidence_ids",
                    "output_evidence_ids", "observation", "claim_scope",
                    "output_interval_s", "remaining_uncertainty",
                ],
                "additionalProperties": False,
                "properties": {
                    "criterion_id": {"type": "string"},
                    "degree": {"enum": ["resolved", "materially_improved", "no_meaningful_change", "worse", "unassessable"]},
                    "source_evidence_ids": {"type": "array", "items": {"type": "string"}},
                    "output_evidence_ids": {"type": "array", "items": {"type": "string"}},
                    "observation": {"type": "string"},
                    "claim_scope": {"enum": ["inspected_phases_only", "continuous_interval", "unassessable"]},
                    "output_interval_s": {"type": ["array", "null"], "items": {"type": "number"}, "minItems": 2, "maxItems": 2},
                    "remaining_uncertainty": {"type": "string"},
                },
            },
            "minItems": 1,
        },
        "target_event": {
            "type": "object",
            "required": ["status", "evidence_ids", "notes"],
            "additionalProperties": False,
            "properties": {
                "status": {"enum": ["preserved", "removed", "uncertain"]},
                "evidence_ids": {"type": "array", "items": {"type": "string"}},
                "notes": {"type": "string"},
            },
        },
        "positive_task_change": {
            "type": "object",
            "required": ["status", "evidence_ids", "notes"],
            "additionalProperties": False,
            "properties": {
                "status": {"enum": ["yes", "no", "unknown"]},
                "evidence_ids": {"type": "array", "items": {"type": "string"}},
                "notes": {"type": "string"},
            },
        },
        "new_defects": {
            "type": "object",
            "required": ["physical", "appearance", "evidence_ids", "notes"],
            "additionalProperties": False,
            "properties": {
                "physical": {"enum": ["none_observed", "minor", "major", "critical", "unchecked"]},
                "appearance": {"enum": ["none_observed", "minor", "major", "critical", "unchecked"]},
                "evidence_ids": {"type": "array", "items": {"type": "string"}},
                "notes": {"type": "string"},
            },
        },
        "limitations": {"type": "string"},
    },
}


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def evidence_for_alias(job: dict, alias: str, ledger: dict[str, dict]) -> tuple[list[dict], list[Path]]:
    source_ids = job["clips"]["source"]["evidence_ids"]
    output_ids = job["clips"][alias]["evidence_ids"]
    ids = source_ids + output_ids
    missing = [eid for eid in ids if eid not in ledger]
    if missing:
        raise ValueError("Missing evidence IDs: " + ", ".join(missing))
    rows = [ledger[eid] for eid in ids]
    images = [Path(job["_job_dir"]) / row["path"] for row in rows]
    return rows, images


def build_prompt(job: dict, contract: dict, alias: str, evidence: list[dict]) -> str:
    base = (ROOT / "prompts/output_review_api_v1.txt").read_text()
    lines = [
        base.strip(),
        "",
        "SOURCE CONTRACT (frozen; do not add or remove criteria):",
        json.dumps(contract, ensure_ascii=False, indent=2),
        "",
        "EVIDENCE (images are attached in exactly this order):",
    ]
    for index, row in enumerate(evidence, 1):
        lines.append(
            f"{index}. evidence_id={row['evidence_id']} clip={row['clip']} "
            f"role={row['role']} operation={row['operation']} "
            f"frames={row['native_frame_indices']} pts={row['native_pts_seconds']}"
        )
    lines += [
        "",
        "Return JSON only, with this exact top-level shape:",
        json.dumps({
            "criteria": [{
                "criterion_id": "I1",
                "degree": "resolved|materially_improved|no_meaningful_change|worse|unassessable",
                "source_evidence_ids": ["..."],
                "output_evidence_ids": ["..."],
                "observation": "...",
                "claim_scope": "inspected_phases_only|continuous_interval|unassessable",
                "output_interval_s": None,
                "remaining_uncertainty": "...",
            }],
            "target_event": {"status": "preserved|removed|uncertain", "evidence_ids": ["..."], "notes": "..."},
            "positive_task_change": {"status": "yes|no|unknown", "evidence_ids": ["..."], "notes": "..."},
            "new_defects": {"physical": "none_observed|minor|major|critical|unchecked", "appearance": "none_observed|minor|major|critical|unchecked", "evidence_ids": ["..."], "notes": "..."},
            "limitations": "...",
        }, ensure_ascii=False, indent=2),
        "",
        "Every criterion_id in the source contract must appear exactly once. "
        "Use only the attached evidence IDs. Do not output markdown fences or prose outside JSON.",
    ]
    return "\n".join(lines)


def merge_review(job: dict, contract: dict, config: dict, alias: str, result: dict, evidence: list[dict]) -> dict:
    answer = result["answer"]
    jsonschema.Draft202012Validator(MODEL_OUTPUT_SCHEMA).validate(answer)
    criteria = []
    by_id = {c["criterion_id"]: c for c in contract["criteria"]}
    seen = set()
    for item in answer["criteria"]:
        criterion_id = item["criterion_id"]
        if criterion_id in seen or criterion_id not in by_id:
            raise ValueError("Criterion denominator mismatch: " + criterion_id)
        seen.add(criterion_id)
        source = by_id[criterion_id]
        criteria.append({
            "criterion_id": criterion_id,
            "domain": source["domain"],
            "source_validity": source["source_validity"],
            "degree": item["degree"],
            "source_evidence_ids": item["source_evidence_ids"],
            "output_evidence_ids": item["output_evidence_ids"],
            "observation": item["observation"],
            "claim_scope": item["claim_scope"],
            "output_interval_s": item["output_interval_s"],
            "remaining_uncertainty": item["remaining_uncertainty"],
        })
    if seen != set(by_id):
        raise ValueError("Criterion denominator mismatch")
    run_mode = config.get("run_mode", "development")
    exposure = config.get("exposure")
    if exposure is None:
        exposure = {
            "prior_case_exposure": run_mode == "development",
            "prior_method_exposure": run_mode == "development",
            "generator_identity_masked": True,
            "independent_blinding_claim": run_mode == "formal",
            "notes": (
                "Development run; prior exposure means this is not independent blind validation."
                if run_mode == "development"
                else "Fresh API worker; method identity is not present in the prompt or evidence packet."
            ),
        }
    return {
        "schema_version": "0.1",
        "protocol_version": job["protocol_version"],
        "job_id": f"{job['case_id']}_{alias}_{config.get('name', config['backend'])}",
        "case_id": job["case_id"],
        "output_alias": alias,
        "run_mode": run_mode,
        "source_contract_sha256": job["source_contract_sha256"],
        "media": {
            "source_sha256": job["source_sha256"],
            "output_sha256": job["clips"][alias]["sha256"],
        },
        "reviewer": {
            "kind": "agent",
            "application_configured_model": config.get("model"),
            "requested_model": config.get("model"),
            "provider_response_model": result.get("provider_model") or config.get("model"),
            "backend_snapshot": config.get("backend_snapshot"),
            "identity_source": "config + provider response",
            "reasoning_effort": config.get("reasoning_effort"),
            "request_ids": [result["request_id"]] if result.get("request_id") else [],
        },
        "exposure": exposure,
        "inspection": {
            "modality": "frame_images",
            "normal_speed_playback": False,
            "evidence_ids": [row["evidence_id"] for row in evidence],
            "stop_reason": "fixed evidence budget exhausted",
            "scope_limitations": "Frame images only; no normal-speed playback; claims limited to inspected windows.",
        },
        "criteria": criteria,
        "target_event": answer["target_event"],
        "positive_task_change": answer["positive_task_change"],
        "new_defects": answer["new_defects"],
        "usage": result.get("usage") or {
            "input_tokens": None,
            "output_tokens": None,
            "billed_cost": None,
            "currency": None,
            "price_version": None,
        },
        "limitations": answer["limitations"],
    }


def run_alias(job: dict, contract: dict, ledger: dict[str, dict], config: dict, alias: str, out: Path) -> dict:
    contract_path = (Path(job["_job_dir"]) / job["source_contract"]).resolve()
    evidence, images = evidence_for_alias(job, alias, ledger)
    prompt = build_prompt(job, contract, alias, evidence)
    result = judge_backends.call(config, prompt, images, {
        "contract": contract,
        "source_evidence_ids": job["clips"]["source"]["evidence_ids"],
        "output_evidence_ids": job["clips"][alias]["evidence_ids"],
    })
    try:
        review = merge_review(job, contract, config, alias, result, evidence)
    except Exception as first_error:
        repair_prompt = (
            prompt + "\n\nYOUR PREVIOUS ANSWER WAS INVALID:\n" + json.dumps(result.get("answer"), ensure_ascii=False)
            + "\nVALIDATION ERROR:\n" + str(first_error)
            + "\nReturn a corrected JSON object only."
        )
        result = judge_backends.call(config, repair_prompt, images, {
            "contract": contract,
            "source_evidence_ids": job["clips"]["source"]["evidence_ids"],
            "output_evidence_ids": job["clips"][alias]["evidence_ids"],
        })
        review = merge_review(job, contract, config, alias, result, evidence)
    validate_review(
        review,
        ledger,
        evidence_root=Path(job["_job_dir"]),
        formal=review["run_mode"] == "formal",
        source_contract_file=contract_path,
    )
    raw = out / "raw" / alias
    raw.mkdir(parents=True, exist_ok=True)
    (raw / "prompt.txt").write_text(prompt)
    (raw / "evidence.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
    (raw / "backend_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    (raw / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n")
    return review


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--alias", action="append")
    args = parser.parse_args()

    job = json.loads(args.job.read_text())
    job["_job_dir"] = str(args.job.resolve().parent)
    contract_path = (args.job.resolve().parent / job["source_contract"]).resolve()
    contract = json.loads(contract_path.read_text())
    config = json.loads(args.config.read_text())
    ledger_rows = load_jsonl(args.job.resolve().parent / "evidence_ledger.jsonl")
    ledger = {row["evidence_id"]: row for row in ledger_rows}
    aliases = args.alias or [alias for alias in job["clips"] if alias != "source"]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    reviews = []
    for alias in aliases:
        if alias not in job["clips"] or alias == "source":
            raise SystemExit("Unknown output alias: " + alias)
        reviews.append(run_alias(job, contract, ledger, config, alias, out))
        print(json.dumps({"alias": alias, "degree": reviews[-1]["criteria"][0]["degree"],
                          "positive_task_change": reviews[-1]["positive_task_change"]["status"]}), flush=True)
    (out / "reviews.jsonl").write_text(
        "".join(json.dumps(review, ensure_ascii=False) + "\n" for review in reviews)
    )
    print(json.dumps({"reviews": len(reviews), "out": str(out)}), flush=True)


if __name__ == "__main__":
    main()
