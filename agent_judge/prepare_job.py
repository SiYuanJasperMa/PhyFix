"""Prepare a frozen, alias-masked evidence packet for the agent judge.

Input case directory:
  source.mp4
  source_contract.json
  outputs/<method>.mp4   (one per repaired output)
  aliases.json           (optional: {"<method>": "<alias>"})

The worker-visible manifest contains aliases and hashes, never method names.
The coordinator-only job.json contains the alias -> method mapping.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import av
import jsonschema
from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parent


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def timeline(path: Path) -> tuple[list[float], tuple[int, int]]:
    pts: list[float] = []
    dims = None
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        stream.codec_context.thread_count = 1
        for frame in container.decode(stream):
            if frame.pts is None or frame.time_base is None:
                raise ValueError("Native PTS unavailable")
            pts.append(float(frame.pts * frame.time_base))
            dims = (frame.width, frame.height)
    if not pts or any(b <= a for a, b in zip(pts, pts[1:])):
        raise ValueError("Empty or non-monotonic native PTS")
    return pts, dims


def frames_at(path: Path, indices: set[int]) -> dict[int, Image.Image]:
    result: dict[int, Image.Image] = {}
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        stream.codec_context.thread_count = 1
        for index, frame in enumerate(container.decode(stream)):
            if index in indices:
                result[index] = frame.to_image()
                if len(result) == len(indices):
                    break
    if len(result) != len(indices):
        raise ValueError("Missing requested native frames")
    return result


def overview_indices(pts: list[float]) -> list[int]:
    return sorted({round((len(pts) - 1) * j / 15) for j in range(16)})


def window_indices(pts: list[float], start: float, end: float) -> list[int]:
    if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end):
        raise ValueError("Invalid window")
    if start < pts[0] - 1e-6 or end > pts[-1] + 1e-6:
        raise ValueError("Window outside native PTS support")
    indices = [i for i, value in enumerate(pts) if start <= value <= end]
    if len(indices) < 2:
        raise ValueError("Window contains fewer than two native frames")
    return indices


def make_sheet(
    case: str,
    label: str,
    indices: list[int],
    frames: dict[int, Image.Image],
    pts: list[float],
    destination: Path,
    roi: tuple[int, int, int, int] | None,
) -> dict:
    cell_w, cell_h = 480, 270
    columns = 4
    rows = math.ceil(len(indices) / columns)
    sheet = Image.new("RGB", (columns * cell_w, rows * (cell_h + 26) + 30), "#eeeeee")
    draw = ImageDraw.Draw(sheet)
    draw.text((8, 7), f"{case} {label} | native frames, display resize only", fill="black")
    for position, index in enumerate(indices):
        image = frames[index]
        if roi:
            image = image.crop(roi)
        image = image.copy()
        image.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
        x = (position % columns) * cell_w
        y = 30 + (position // columns) * (cell_h + 26)
        draw.text((x + 6, y + 5), f"frame={index} pts={pts[index]:.6f}s", fill="black")
        sheet.paste(image, (x + (cell_w - image.width) // 2, y + 26))
    destination.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(destination, quality=94)
    return {
        "path": str(destination),
        "sha256": sha(destination),
        "native_frame_indices": indices,
        "native_pts_seconds": [pts[i] for i in indices],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case-dir", type=Path, required=True)
    parser.add_argument("--case-id", required=True)
    parser.add_argument("--window", nargs=2, type=float, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--roi", nargs=4, type=int)
    parser.add_argument("--aliases", type=Path)
    args = parser.parse_args()

    case_dir = args.case_dir.resolve()
    source = case_dir / "source.mp4"
    contract_path = case_dir / "source_contract.json"
    outputs_dir = case_dir / "outputs"
    if not source.is_file() or not contract_path.is_file() or not outputs_dir.is_dir():
        raise SystemExit("case-dir must contain source.mp4, source_contract.json, outputs/")

    contract = json.loads(contract_path.read_text())
    jsonschema.Draft202012Validator(
        json.loads((ROOT / "schemas/source_contract.schema.json").read_text())
    ).validate(contract)
    if contract["case_id"] != args.case_id:
        raise SystemExit("case_id mismatch")
    source_sha = sha(source)
    if contract["source_sha256"] != source_sha:
        raise SystemExit("source_sha256 mismatch")

    if args.aliases:
        aliases = json.loads(args.aliases.read_text())
    else:
        aliases = {}
    output_paths = sorted(outputs_dir.glob("*.mp4"))
    if not output_paths:
        raise SystemExit("No output videos")
    for path in output_paths:
        method = path.stem
        aliases.setdefault(
            method,
            "K" + hashlib.sha256(method.encode()).hexdigest()[:6].upper(),
        )
    if len(set(aliases[m] for m in [p.stem for p in output_paths])) != len(output_paths):
        raise SystemExit("Alias collision")

    out = args.out.resolve()
    evidence_root = out / "evidence"
    out.mkdir(parents=True, exist_ok=True)
    evidence_root.mkdir(exist_ok=True)
    ledger = []
    clips = {}
    media_clips = {}
    start, end = args.window
    roi = tuple(args.roi) if args.roi else None

    def add_clip(label: str, path: Path, role: str, clip: str) -> dict:
        pts, dims = timeline(path)
        video_sha = sha(path)
        evidence_ids = []
        selected = overview_indices(pts)
        frame_map = frames_at(path, set(selected))
        evidence_id = f"{args.case_id}_{label}_overview"
        sheet = make_sheet(
            args.case_id, label, selected, frame_map, pts,
            evidence_root / (evidence_id + ".jpg"), roi,
        )
        ledger.append({
            "evidence_id": evidence_id,
            "case": args.case_id,
            "clip": clip,
            "role": role,
            "path": str(Path(sheet["path"]).relative_to(out)),
            "sha256": sheet["sha256"],
            "video_sha256": video_sha,
            "operation": "overview",
            "coverage_kind": "sparse",
            "continuous_interval_certified": False,
            "certified_interval_s": None,
            "native_frame_indices": sheet["native_frame_indices"],
            "native_pts_seconds": sheet["native_pts_seconds"],
            "crop_xyxy": list(roi) if roi else None,
            "display_cell": [480, 270],
            "native_dimensions": list(dims),
            "created_utc": datetime.now(timezone.utc).isoformat(),
        })
        evidence_ids.append(evidence_id)

        native = window_indices(pts, start, end)
        pages = [native[i:i + 16] for i in range(0, len(native), 16)]
        for page_number, page in enumerate(pages, 1):
            page_map = frames_at(path, set(page))
            evidence_id = f"{args.case_id}_{label}_native_{page_number}"
            sheet = make_sheet(
                args.case_id, label, page, page_map, pts,
                evidence_root / (evidence_id + ".jpg"), roi,
            )
            single_page = len(pages) == 1
            ledger.append({
                "evidence_id": evidence_id,
                "case": args.case_id,
                "clip": clip,
                "role": role,
                "path": str(Path(sheet["path"]).relative_to(out)),
                "sha256": sheet["sha256"],
                "video_sha256": video_sha,
                "operation": "native_window",
                "coverage_kind": "consecutive_native",
                "continuous_interval_certified": single_page,
                "certified_interval_s": [start, end] if single_page else None,
                "native_frame_indices": sheet["native_frame_indices"],
                "native_pts_seconds": sheet["native_pts_seconds"],
                "crop_xyxy": list(roi) if roi else None,
                "display_cell": [480, 270],
                "native_dimensions": list(dims),
                "created_utc": datetime.now(timezone.utc).isoformat(),
            })
            evidence_ids.append(evidence_id)
        return {
            "path": str(path),
            "sha256": video_sha,
            "role": role,
            "evidence_ids": evidence_ids,
        }

    clips["source"] = add_clip("source", source, "source", "source")
    media_clips["source"] = {
        "path": str(source),
        "sha256": source_sha,
        "case": args.case_id,
        "clip": "source",
        "role": "source",
    }
    alias_map = {}
    for path in output_paths:
        method = path.stem
        alias = aliases[method]
        clips[alias] = add_clip(alias, path, "output", alias)
        media_clips[alias] = {
            "path": str(path),
            "sha256": sha(path),
            "case": args.case_id,
            "clip": alias,
            "role": "output",
        }
        alias_map[alias] = method

    frozen_contract = out / "source_contract.json"
    frozen_contract.write_bytes(contract_path.read_bytes())
    job = {
        "schema_version": "0.1",
        "protocol_version": "physfix_agent_judge_v1_20261207",
        "case_id": args.case_id,
        "source_contract": "source_contract.json",
        "source_contract_sha256": sha(frozen_contract),
        "source_sha256": source_sha,
        "window": [start, end],
        "clips": clips,
        "aliases": alias_map,
    }
    (out / "job.json").write_text(json.dumps(job, ensure_ascii=False, indent=2) + "\n")
    (out / "media_manifest.json").write_text(json.dumps({
        "allowed_media_root": str(case_dir),
        "clips": media_clips,
    }, ensure_ascii=False, indent=2) + "\n")
    (out / "evidence_ledger.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in ledger)
    )
    print(json.dumps({
        "job": str(out / "job.json"),
        "clips": list(clips),
        "evidence": len(ledger),
        "aliases": alias_map,
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
