# PhysFix 样本分布与合成 v0.1 记录

> 更新日期：2026-12-07  
> 范围：Real 161 条 + 合成 107 条；合成 v0.1 是早期 release candidate，不是完整 107。  
> 说明：本文的“Real”指模型自然产生的物理错误视频，不是实拍视频；“合成”指在干净源视频上注入可控错误。

## 1. 总口径

- 冻结 benchmark：268 条 = 161 Real + 91 规则合成 + 16 模型合成。
- 合成 107 条 = 7 条早期 formal（6 规则 + 1 模型）+ 100 条 expansion（85 规则 + 15 模型）。
- 107 条合成中，90 条有可用正确参考，17 条没有。
- Real 161 条没有正确修复参考，只能做无参考的源片/事件诊断和 Agent 复核。
- 合成 v0.1 只有 3 条：2 条规则 + 1 条模型；它是早期 release candidate，不是当前 107 条。

## 2. Real 161 分布

### 2.1 来源

| 来源 | 数量 | 占比 |
|---|---:|---:|
| Physion-Eval | 81 | 50.3% |
| PhyGround | 43 | 26.7% |
| RoboJudge | 20 | 12.4% |
| VideoPhy2 | 13 | 8.1% |
| Physics-IQ | 3 | 1.9% |
| MME-CoF-Pro | 1 | 0.6% |

### 2.2 生成模型

| 生成模型 | 数量 | 占比 |
|---|---:|---:|
| Veo 3.1 Fast | 27 | 16.8% |
| Sora 2 | 18 | 11.2% |
| Kling 2.5 | 15 | 9.3% |
| Veo 3.1 | 13 | 8.1% |
| Hailuo 2.3 | 11 | 6.8% |
| Wan 2.2 | 10 | 6.2% |
| Wan 2.2 I2V-A14B | 7 | 4.3% |
| Cosmos-Predict2.5 2B | 7 | 4.3% |
| 其他 23 个模型 | 53 | 32.9% |

Veo 家族合计 40 条（24.8%），是最主要的错误来源。

### 2.3 场景

| 场景 | 数量 | 占比 |
|---|---:|---:|
| 烹饪与居家操作 | 53 | 32.9% |
| 桌面与受控实验 | 46 | 28.6% |
| 机器人操作 | 20 | 12.4% |
| 工业与工具 | 17 | 10.6% |
| 运动与人体活动 | 16 | 9.9% |
| 户外现象 | 9 | 5.6% |

### 2.4 动作

| 动作 | 数量 | 占比 |
|---|---:|---:|
| 开合、抓取与搬运 | 33 | 20.5% |
| 倒注、流动与混合 | 28 | 17.4% |
| 碰撞、反弹与滚动 | 26 | 16.1% |
| 挤压、破裂与形变 | 24 | 14.9% |
| 切割、擦拭与装配 | 21 | 13.0% |
| 熔化、燃烧与相变 | 12 | 7.5% |
| 跌落、堆叠与支撑 | 9 | 5.6% |
| 体育动作与投掷 | 8 | 5.0% |

### 2.5 错误类型：主类型

每条视频一个主类型，互斥，合计 161。

| 主错误类型 | 数量 | 占比 |
|---|---:|---:|
| 物体持续性 / 消失重现 | 51 | 31.7% |
| 力与运动因果 | 44 | 27.3% |
| 材料 / 状态变化 | 19 | 11.8% |
| 流体 | 16 | 9.9% |
| 实体穿透 | 14 | 8.7% |
| 接触 / 支撑 | 11 | 6.8% |
| 软体形变 | 5 | 3.1% |
| 其他 | 1 | 0.6% |

物体持续性 + 力与运动因果合计 95 条，占 59.0%。

### 2.6 错误类型：多标签

| 错误类型 | 视频数 | 占比 |
|---|---:|---:|
| 物体持续性 / 消失重现 | 69 | 42.9% |
| 力与运动因果 | 60 | 37.3% |
| 接触 / 支撑 | 36 | 22.4% |
| 材料 / 状态变化 | 35 | 21.7% |
| 流体 | 29 | 18.0% |
| 实体穿透 | 18 | 11.2% |
| 软体形变 | 16 | 9.9% |
| 其他 | 1 | 0.6% |

### 2.7 难度、问题数、清晰度

| 维度 | 分布 |
|---|---|
| 难度 | hard 80（49.7%）、medium 68（42.2%）、easy 13（8.1%） |
| 问题卡数量 | 1 个 134（83.2%）、2 个 25（15.5%）、3–4 个 2（1.2%） |
| 标注清晰度 | clear 99（61.5%）、ambiguous 34（21.1%）、needs_refinement 28（17.4%） |

## 3. 合成 v0.1 记录

### 3.1 v0.1 是什么

合成 v0.1 是早期 release candidate，共 **3 条**：

| benchmark_id | 构造路线 | 来源 | operator | physics type | repair difficulty | split |
|---|---|---|---|---|---|---|
| SR-HO-0018 | rule | AgiBotWorld task787 | tracked_appearance_identity_discontinuity | object_persistence | easy | synthetic_eval_release_candidate_v0_1 |
| SR-HO-REFINED-0002 | rule | AgiBotWorld task694 | native_tracked_lower_cup_body_appearance_discontinuity | object_persistence | easy | synthetic_eval_release_candidate_v0_1 |
| SM-HO-NATIVE-TEMP-0018 | model | AgiBotWorld task787 | tracked_appearance_identity_discontinuity | object_persistence | easy | synthetic_model_eval_release_candidate_v0_1 |

共同点：

- 全部来自 AgiBotWorld；
- 全部是 `object_persistence`；
- 全部 `repair_difficulty=easy`；
- 全部 `accepted=true`、`training_eligible=false`；
- `correct_target_origin = original real observation, not model-generated good side`；
- 正确侧只给 evaluator，不给模型。

### 3.2 v0.1 记录位置

本地工作区：

- `benchmark_metadata/synthetic/eval_rule_v0_1.jsonl`（2 条规则）
- `benchmark_metadata/synthetic/eval_model_v0_1.jsonl`（1 条模型）
- `benchmark_metadata/publication/eval_rule_v0_1.jsonl`（规则发布副本）
- `benchmark_metadata/synthetic_smoke_v0_1/`（2 条规则 smoke 运行）
- `benchmark_metadata/synthetic_model_smoke_v0_1/`（1 条模型 smoke 运行）

HF：

- 规则：https://huggingface.co/datasets/HuggingFriends/PhysFix-codeagent/blob/main/benchmark_organization/v04/eval_rule_v0_1.jsonl
- 模型：https://huggingface.co/datasets/HuggingFriends/PhysFix-codeagent/blob/main/benchmark_organization/v04/eval_model_v0_1.jsonl

### 3.3 v0.1 的用途和限制

用途：

- 验证“干净源 + 注入错误 + 正确参考”的构造链路；
- 验证 GPT-6.1-Sol 的输入/输出契约和 early smoke；
- 作为后续合成 expansion 的模板。

限制：

- 只有 3 条，不能代表当前合成集；
- 全部 easy、全部 object_persistence、全部 AgiBotWorld；
- 不是最终 benchmark，不能用来估计模型成功率；
- `training_eligible=false`，但仍需保留来源隔离和训练重叠审计。

## 4. 当前合成 107 分布（v0.7 candidate）

### 4.1 构成

| 批次 | 数量 | 构造 |
|---|---:|---|
| 早期 formal | 7 | 6 规则 + 1 模型 |
| expansion | 100 | 85 规则 + 15 模型 |
| 合计 | 107 | 91 规则 + 16 模型 |

### 4.2 来源

| 来源 | 数量 |
|---|---:|
| Ego4D-clips-v1 | 54 |
| WISA | 27 |
| AgiBotWorld-original-observations | 26 |

### 4.3 错误类型

| 错误类型 | 数量 | 占比 |
|---|---:|---:|
| 物体持续性 | 62 | 57.9% |
| 力与运动因果 | 14 | 13.1% |
| 接触 / 支撑 | 12 | 11.2% |
| 流体 | 11 | 10.3% |
| 材料 / 状态变化 | 8 | 7.5% |
| 实体穿透 | 0 | 0% |
| 软体形变 | 0 | 0% |

### 4.4 场景

| 场景 | 数量 |
|---|---:|
| 机器人操作 | 26 |
| 桌面与受控实验 | 24 |
| 烹饪与居家操作 | 24 |
| 运动与人体活动 | 16 |
| 工业与工具 | 16 |
| 户外现象 | 1 |

### 4.5 难度与参考可用性

- 100 条新增中：medium 87、hard 13、easy 0。
- 107 条中：90 条有可用参考，17 条不合格。
  - 15 条：异常窗外校准帧不足；
  - 2 条：目标区参考变化太弱。
- 新增 100 条仍是 `pending_fresh_6fps_pair_review`，`final_benchmark_admitted=false`。

### 4.6 v0.1 与当前 107 的差别

| 维度 | v0.1 | 当前 107 |
|---|---|---|
| 数量 | 3 | 107 |
| 来源 | 全部 AgiBotWorld | Ego4D/WISA/AgiBotWorld |
| 错误类型 | 全部 object_persistence | 5 类，但 object 占 57.9% |
| 难度 | 全部 easy | medium 87 / hard 13 / easy 0（新增 100） |
| 参考 | 3 条 | 90 条合格 / 17 条不合格 |

结论：**v0.1 是链路验证集，不是分布分析集。** 当前 107 才是合成主集，但它仍与 Real 分布有明显差距。

## 5. 记录索引

| 内容 | 位置 |
|---|---|
| Real 161 标注与分类 | `data/benchmark_v0_4/`、`data/reviewed_batch1/`；HF `HuggingFriends/PhysFixBench` |
| 合成 v0.1 规则 | `benchmark_metadata/synthetic/eval_rule_v0_1.jsonl`；HF `PhysFix-codeagent/benchmark_organization/v04/eval_rule_v0_1.jsonl` |
| 合成 v0.1 模型 | `benchmark_metadata/synthetic/eval_model_v0_1.jsonl`；HF `PhysFix-codeagent/benchmark_organization/v04/eval_model_v0_1.jsonl` |
| v0.1 smoke | `benchmark_metadata/synthetic_smoke_v0_1/`、`synthetic_model_smoke_v0_1/` |
| 当前 100 条选择记录 | `synthetic_expansion_20261130/selection100.private.jsonl` |
| 当前 100 条公开 metadata | HF `PhysFixBench/data/latest_gpt_20261130/metadata/synthetic_candidates.jsonl` |
| 当前 100 条 pair review | `synthetic_expansion_20261130/pair_review/` |
| 合成构造经验 | GitHub `SiYuanJasperMa/PhyFix/docs/synthetic_samples.md` |
| 本文 | GitHub `SiYuanJasperMa/PhyFix/docs/sample_distribution_v0_1.md` |

## 6. 注意事项

- v0.1 只有 3 条，不能用来报合成集成功率。
- 当前 107 的 physics type 是 provisional，最终以 6 FPS pair review 为准。
- 17 条参考不合格的合成样本仍保留在 268 里，但不进入目标区 SSIM/PSNR。
- Real 没有正确参考，不能把源片 SSIM/PSNR 当成修复成功率。
- 合成集目前缺实体穿透和软体形变，且 object persistence 偏多；这是后续 matched synthetic 的主要缺口。
