# PhysFix

Canonical repository for **PhysFix / PhysFixBench**: physics-error video repair benchmark, evaluation code, and agent-judge protocol.

## Links

- **HF dataset (media + annotations):** https://huggingface.co/datasets/HuggingFriends/PhysFixBench
- **Live dashboard:** https://huggingfriends-pixelworld-dashboard.static.hf.space/physfix.html
- **Synthetic sample construction notes:** [docs/synthetic_samples.md](docs/synthetic_samples.md)
- **Sample distribution and synthetic v0.1 records:** [docs/sample_distribution_v0_1.md](docs/sample_distribution_v0_1.md)
- **Agentic evaluation protocol v1.0 (GPT-6.1-Sol + Qwen4-35B-A3B):** [docs/agentic_evaluation_protocol_v1.md](docs/agentic_evaluation_protocol_v1.md)
- **Judge tools and single-shot baseline:** [agent_judge/](agent_judge/)
- **Legacy README:** [docs/legacy_readme.md](docs/legacy_readme.md)

## What is in this repository

| Path | Contents |
|---|---|
| `data/` | benchmark annotations, batch manifests, sample50 subsets, Physics-IQ records |
| `docs/` | annotation protocol, data schema, human review guide, synthetic-sample notes |
| `model_results/` | judge results, model-result tables and evidence images |
| `agent_judge/` | agentic protocol assets, evidence tools, schemas, single-shot baseline, GPT/Qwen configs |
| `index.html`, `fixing_tasks.html`, `batch2.html` | static review and task pages |
| `model_results/index.html` | model-results page |

Large videos and generated media live on the **HF dataset**, not in Git. This repository is the code/documentation hub.

## Benchmark scope

- 268 frozen cases: 161 Real natural errors + 91 rule-injected synthetic + 16 model-injected synthetic.
- 107 synthetic cases: 7 original formal (6 rule + 1 model) + 100 expansion candidates (85 rule + 15 model).
- 90 synthetic cases have a usable clean reference; 17 do not (15 insufficient outside-window calibration frames, 2 weak localized reference change).
- Real cases have no clean repair reference; they are evaluated with reference-free source/event diagnostics and agent review.

## Quick start

Browse the HF dataset and dashboard first. For the synthetic-sample construction protocol, see [docs/synthetic_samples.md](docs/synthetic_samples.md).

For the standard agentic procedure, see [the v1.0 protocol](docs/agentic_evaluation_protocol_v1.md). The existing runner is a single-shot baseline; the multi-turn agentic runner and real-backend acceptance are pending. A CPU-only baseline mock smoke test is:

```bash
cd agent_judge
python -m unittest discover -s tests -v
```

## Migration note

This repository supersedes `SiYuanJasperMa/PhysFixBench` as the canonical code/documentation repository. The old repository is retained for history. The canonical data/media host remains **HuggingFriends/PhysFixBench** on Hugging Face.

## Scope and limitations

- Agent review is a development protocol, not human ground truth. Do not report it as an accuracy or model-ranking metric without a human study.
- Synthetic labels are provisional until the 6 FPS pair review and reference-eligibility checks are complete.
- Do not commit credentials, private keys, or large generated media to this repository.
