# PhysFix Judge: Agentic Protocol and Single-shot Baseline

The main evaluation design is the [agentic evaluation protocol v1.0](../docs/agentic_evaluation_protocol_v1.md): a fresh reviewer can request native frames/ROI through read-only tools before submitting an evidence-grounded repair profile. **GPT-6.1-Sol** and **Qwen4-35B-A3B** share the protocol, prompt, observation budget and validation rules.

The existing `run_review.py` makes a single model call with a fixed evidence packet (plus optional format correction). It is a **single-shot baseline**, not an implementation of the multi-turn agentic protocol. The agentic runner, schema extensions for frozen required scope, real-backend acceptance and human study are pending. Legacy configs below belong to the baseline and do not establish the v1.0 agentic settings.

Shared specification assets: [English worker prompt](prompts/output_review_agentic_v1.txt), [machine-readable budgets/settings](protocol/agentic_v1.json).

## Files

| Path | Role |
|---|---|
| `prepare_job.py` | build alias-masked media/evidence packet and job manifest |
| `run_review.py` | single-shot baseline per alias, merge metadata, validate |
| `judge_backends.py` | GPT Responses, Qwen chat/completions, and mock backends |
| `freeze.py` | hash alias-level decisions before unmasking |
| `unmask.py` | map aliases to methods and summarize |
| `aggregate.py` | count criterion degrees, positive changes and new defects |
| `prompts/` | source-audit and output-review prompts |
| `schemas/` | source-contract and result schemas |
| `tools/` | CPU frame extractor and provenance validator |
| `configs/` | GPT-6.1-Sol, Qwen4-35B-A3B, and mock configs |
| `tests/` | end-to-end mock smoke test |

## Quick start (CPU mock)

```bash
python -m unittest discover -s tests -v
```

This creates a tiny synthetic video, prepares evidence, runs the mock backend, validates the review, freezes decisions, unmasks and aggregates.

## Prepare a real case

Case directory layout:

```text
case/
  source.mp4
  source_contract.json
  outputs/
    method_a.mp4
    method_b.mp4
```

```bash
python prepare_job.py \
  --case-dir case \
  --case-id C001 \
  --window 0.5 2.5 \
  --out jobs/C001
```

The job directory contains `job.json`, `media_manifest.json`, `evidence/`, and `evidence_ledger.jsonl`. Both JSON manifests are coordinator-private: media paths can contain method names even when keys are anonymous. Send the reviewer only the safe contract projection, alias labels and delivered evidence.

## Run GPT-6.1-Sol

```bash
export PIXELWORLD_MUX_KEY=...
python run_review.py \
  --job jobs/C001/job.json \
  --config configs/gpt61sol.json \
  --out reviews/C001/gpt61sol
```

## Run Qwen4-35B-A3B

Serve the model with vLLM on a GPU node:

```bash
vllm serve /path/to/Qwen4-35B-A3B \
  --served-model-name qwen4-35b \
  --host 0.0.0.0 --port 8000 \
  --trust-remote-code \
  --tensor-parallel-size 2 \
  --max-model-len 131072 \
  --gpu-memory-utilization 0.90 \
  --limit-mm-per-prompt '{"image": 64}' \
  --max-num-seqs 4
```

Then point `configs/qwen4_35b.json` at the endpoint and run:

```bash
python run_review.py \
  --job jobs/C001/job.json \
  --config configs/qwen4_35b.json \
  --out reviews/C001/qwen4-35b
```

For a single 80GB GPU, use the FP8 checkpoint `Qwen/Qwen4-35B-A3B-FP8`; the local BF16 checkpoint is about 113.6GB and needs at least 2x80GB.

## Freeze, unmask, aggregate

```bash
python freeze.py --reviews reviews/C001/gpt61sol/reviews.jsonl --out reviews/C001/gpt61sol/decisions_frozen.json
python unmask.py --job jobs/C001/job.json --reviews reviews/C001/gpt61sol/reviews.jsonl --out reviews/C001/gpt61sol/unmasked_summary.json
python aggregate.py --reviews reviews/C001/gpt61sol/reviews.jsonl --out reviews/C001/gpt61sol/summary.json
```

## Reproducibility contract

- Pin the model name/revision, vLLM version, prompt and schema SHA, frame-extraction code, window/ROI, temperature/top-p/seed/reasoning effort.
- Record provider-returned model, request IDs and token usage.
- The worker sees aliases, source contract and evidence images; never method names, generation code, clean references or prior scores.
- Freeze alias-level decisions before unmasking.
- Same procedure does not imply identical model output under non-deterministic serving.

## Limitations

This is a structured agent-assisted review, not human ground truth. The current pilot is non-blind, has no human adjudication, and cannot support evaluator-accuracy or model-ranking claims. A pre-registered human study is required before using it as a benchmark metric.
