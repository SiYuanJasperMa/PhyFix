# PhysFix 合成样本构造经验

> 状态：合作者工作笔记，不是最终 benchmark 规范。  
> 当前合成集：107 条 = 91 条规则注入 + 16 条模型注入；其中 90 条有可用正确参考，17 条没有。新增 100 条仍是 candidate，未最终准入。

## 0. 一句话

合成样本不是“让模型生成一个正确视频”，而是：

> 在干净源视频上注入一个可控的物理错误，把原始干净视频留作 evaluator-only reference。

因此 `wrong.mp4` 是注入后的错误视频，`clean.mp4` 是原始干净源视频的确定性归一化版本，不是模型修出来的视频。

## 1. 两条构造路线

### 1.1 规则注入

从干净源视频出发：

1. 跟踪/分割目标前景，得到 mask；
2. 对 mask 区域做确定性像素操作；
3. 输出 `wrong.mp4`；
4. `clean.mp4` 使用原始干净源，只做时长/分辨率/帧率归一化。

当前使用过的 operator：

| operator | 典型错误 | 主要物理类型 |
|---|---|---|
| `foreground_erasure` | 前景消失/重现 | object persistence |
| `foreground_attachment_shift` | 附着物相对主体偏移 | contact/support |
| `foreground_teleport` | 无因瞬移 | force/motion causality |
| `foreground_scale_jump` | 尺度跳变 | material/state |
| `continuous_state_regression` | 连续状态回退 | material/state |
| `local_state_rewind` | 局部倒放 | force/motion |
| `foreground_duplicate` | 复制/数量变化 | object persistence |
| `foreground_sink` | 下沉/穿透 | solidity/interpenetration |

规则注入的优点是可控、可复现、mask 和参数都能记录；缺点是候选池很容易被 `foreground_erasure` 占满，错误类型会偏。

### 1.2 模型注入

从干净源视频出发，用 VACE / MiniMax-H3 等模型按指定缺陷生成 `wrong.mp4`；`clean.mp4` 仍然是原始干净源。

模型注入可以构造更复杂的形变、流体、材质变化，但有两个硬问题：

1. 生成结果不一定真的出现指定缺陷；
2. 模型重绘会改变外观/时序，导致干净参考与错误视频的对应关系变弱。

所以模型注入必须逐条做 pair review 和 reference eligibility 检查。

## 2. 源数据与候选池

当前 107 条的来源：

| 来源 | 数量 |
|---|---:|
| Ego4D-clips-v1 | 54 |
| WISA | 27 |
| AgiBotWorld-original-observations | 26 |

新增 100 条来自一个 322 条的 eligible、未训练重叠候选池；选 100 条，剩 222 条进 reserve。选择时每个 source group 最多 2 条，避免同一场景刷屏。

## 3. 分布感知筛选

`build_selection.py` 的流程：

1. 对候选池逐条 profile：
   - 由 operator / family / 文本推断 provisional physics type；
   - 推断 scene；
   - 推断 difficulty；
   - 记录 prior pair review 的质量。
2. 用贪心匹配 Real 161 的分布：
   - physics 权重 5；
   - scene 权重 3；
   - 每个 source group 最多 2 条；
   - 选择发生在看 GPT 结果之前，避免按模型成败挑样本。
3. 选 100 条，剩 222 条 reserve。

它确实尝试匹配 Real，但候选池本身不够，所以 `distribution_report.json` 明确记录了缺口：

| 维度 | 缺口 |
|---|---|
| force/motion | +14.3 个百分点 |
| material/state | +7.8 |
| solidity/interpenetration | +8.7 |
| soft body | +3.1 |
| object persistence | −28.3 |
| contact/support | −5.2 |
| difficulty medium | −44.8 |
| difficulty hard | +36.7 |
| difficulty easy | +8.1 |

结论：**分布感知筛选只能从池子里选，不能凭空补类。** 池子里没有 solidity/soft-body，筛选就补不出来。

## 4. 物化与 reference

`materialize_pairs.py` 做三件事：

1. 把 `wrong.mp4` 和 `clean.mp4` 归一到 1280×720、24 FPS；
2. 保留原始时长和帧顺序，不做插值；
3. 记录 native/normalized 的分辨率、FPS、帧数、时长和 SHA256。

关键约束：

- `clean.mp4` 是 evaluator-only，不能出现在模型输入里；
- `wrong.mp4` 是模型看到的唯一视频；
- 不能把模型修复结果当作 correct target；
- 不能把 clean 侧当成“绝对物理真值”，它仍然需要视觉 QC。

## 5. 复核与 reference eligibility

当前 107 条：

- 90 条有可用参考；
- 17 条不合格。

不合格原因：

| 原因 | 数量 |
|---|---:|
| 异常窗外校准帧不足（少于 2 帧） | 15 |
| 目标区参考变化太弱 | 2 |

这 17 条仍然保留在 268 里，但只能做无参考的源片/事件诊断，不能算目标区 SSIM/PSNR、change gain、编辑 F1。

新增 100 条的状态是 `pending_fresh_6fps_pair_review`，`final_benchmark_admitted=false`。它们不是最终 benchmark。

## 6. 当前错误类型分布

107 条合成样本的 provisional 主类型：

| 错误类型 | 数量 | 占比 |
|---|---:|---:|
| object persistence | 62 | 57.9% |
| force/motion causality | 14 | 13.1% |
| contact/support | 12 | 11.2% |
| fluid | 11 | 10.3% |
| material/state | 8 | 7.5% |
| solidity/interpenetration | 0 | 0% |
| soft body | 0 | 0% |

场景：

| 场景 | 数量 |
|---|---:|
| 机器人操作 | 26 |
| 桌面与受控实验 | 24 |
| 烹饪与居家操作 | 24 |
| 运动与人体活动 | 16 |
| 工业与工具 | 16 |
| 户外现象 | 1 |

和 Real 161 相比，合成集明显偏 object persistence、偏机器人、缺实体穿透和软体形变，难度也偏 medium。

## 7. 经验与坑

1. **候选池决定上限。** 322 条候选里 254 条是 `foreground_erasure`，reserve 222 条里 201 条是 object persistence；筛选算法再好也补不出不存在的类别。
2. **不要为了配额改标签。** 不能把擦除硬标成 soft-body 或 solidity；缺类就承认缺类，或者新造。
3. **difficulty 不要静默强制。** 当前选择明确写了 `difficulty_is_not_forced_to_quota=true`，所以 100 条里 medium 87、hard 13、easy 0；这是事实，不是 bug，但和 Real 差距很大。
4. **reference eligibility 是硬门槛。** 模型注入 16 条里只有 1 条通过；15 条因为窗外校准帧不足。模型重绘会改变时序，导致无法做稳定的窗外噪声估计。
5. **source domain 不一致。** Real 主要来自 Physion-Eval/PhyGround/RoboJudge/VideoPhy2；合成主要来自 Ego4D/WISA/AgiBotWorld。错误类型可以匹配，但源域不能完全匹配。
6. **physics type 不能只靠 operator。** operator 推断是 provisional；最终要以 6 FPS 逐帧复核为准。早期 7 条 formal 合成还没有统一字段，类型是从问题文本反推的。
7. **两批样本命名/provenance 不一致。** 早期 `SR-HO-*`/`SM-HO-*`，新增 `SX-20261130-*`；需要统一 manifest，不要混成一个“合成 107”而不标来源。
8. **选择必须发生在模型结果之前。** 不能因为 GPT 修好了就留下，修不好就删掉；当前选择是 before GPT outcomes 的。
9. **失败/不合格样本也要保留。** 记录失败原因，不要只留成功样本；否则无法审计筛选偏差。
10. **clean 侧也要 QC。** 原始干净源可能有运动模糊、遮挡、裁剪问题；不能默认 clean 一定可信。

## 8. 推荐给合作者的构造协议

### Step 1：先定配额

按 Real 分布定目标，例如 107 条：

| 错误类型 | 目标 |
|---|---:|
| object persistence | 34 |
| force/motion causality | 29 |
| material/state | 13 |
| fluid | 11 |
| solidity/interpenetration | 9 |
| contact/support | 7 |
| soft body | 3 |
| other | 1 |

难度目标：easy 9、medium 45、hard 53。  
场景目标：烹饪居家 35、桌面受控 31、机器人 13、工业 11、运动人体 11、户外 6。

### Step 2：选源视频

- 有干净源；
- 有足够长的、问题窗之外的片段，至少 2 帧，最好更多；
- 目标物体可跟踪/可分割；
- 不与训练集重叠；
- 同一 source group 最多 2 条。

### Step 3：构造错误

- 规则注入：先做 mask/track，再做局部像素操作；
- 模型注入：固定模型、prompt、seed、分辨率、帧数；
- 每条都记录 operator、参数、mask、rule version、model revision。

### Step 4：物化

- `wrong.mp4` 和 `clean.mp4` 同时归一化；
- 记录 native 和 normalized 的 SHA、FPS、帧数、分辨率、时长；
- 不插值、不改变帧顺序；
- clean 只给 evaluator。

### Step 5：6 FPS pair review

逐条看：

- 指定错误是否真的出现；
- 错误时间窗是否准确；
- 场景、物体、动作是否保留；
- 是否有明显合成痕迹/局部涂抹；
- clean 侧是否物理可信；
- 是否与训练来源重叠。

### Step 6：reference eligibility

检查：

- 问题窗外是否有至少 2 帧用于噪声校准；
- 输入和 clean 在目标区是否有足够局部变化；
- 变化是否能被阈值稳定提取；
- 不合格就记录原因，不要硬算目标指标。

### Step 7：写 manifest

每条至少包含：

```json
{
  "benchmark_id": "SX-...",
  "source_id": "...",
  "source_group": "...",
  "source_dataset": "Ego4D-clips-v1",
  "construction_route": "rule",
  "injector": "rule",
  "injector_model": null,
  "operator": "foreground_erasure",
  "rule_version": 2,
  "strength": "low",
  "physics_type": "object_persistence",
  "physics_type_source": "visual_review",
  "scene": "运动与人体活动",
  "difficulty": "medium",
  "difficulty_source": "visual_review",
  "issue": "...",
  "expected": "...",
  "fix_keep": "...",
  "wrong_sha256": "...",
  "clean_sha256": "...",
  "reference_eligibility": "eligible",
  "reference_ineligibility_reason": null,
  "review_status": "accepted",
  "final_benchmark_admitted": false,
  "training_overlap": false,
  "notes": "..."
}
```

### Step 8：独立复核

- 不要用 GPT 修复结果决定样本去留；
- 至少做一次独立视觉复核；
- 对 ambiguous / needs_refinement 的卡片单独标记；
- 保留失败样本和失败原因。

## 9. 当前结果观察

规则合成 PE 是目前唯一有足够参考、可以比较的部分：

| 模型 | 视频 | 目标 n | 目标 SSIM ↑ | 目标 PSNR ↑ | 误差减半帧占比 ↑ | 目标方向投影 ↑ | 编辑 F1 ↑ | 保护区改动 ↓ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Coding Agent | 79 | 78 | 0.734 | 21.91 | 68.4% | 0.837 | 0.842 | 0.0003% |
| MiniMax-H3 | 91 | 89 | 0.299 | 14.60 | 15.4% | 0.373 | 0.043 | 30.7% |
| Omni-Reason | 91 | 89 | 0.293 | 14.87 | 7.9% | 0.057 | 0.108 | 4.25% |

模型合成 PE：

- 15–16 条视频；
- 只有 1 条合格参考；
- 目标指标 n=1，只能当个案，不能比较。

这进一步说明：**规则合成和模型合成不能混在一起报一个“合成集成功率”。**

## 10. 开放 TODO

1. 构造与 Real 分布匹配的 matched synthetic 107；
2. 补实体穿透 9 条、软体 3 条、force/motion 15 条、material/state 5 条；
3. 补 easy 9 条、hard 40 条，压低 medium；
4. 增加模型注入样本，并让更多样本通过 reference eligibility；
5. 对新增 100 条做 fresh 6 FPS pair review；
6. 统一 formal / expansion / reserve 三层 manifest；
7. 不要用 GPT 修复结果做样本筛选。

## 11. 相关链接

- HF dataset: https://huggingface.co/datasets/HuggingFriends/PhysFixBench
- H3/Omni 视频 PR: https://huggingface.co/datasets/HuggingFriends/PhysFixBench/discussions/10
- 数值/PhyRubric/感知评测 PR: https://huggingface.co/datasets/HuggingFriends/PhysFixBench/discussions/9
- Agent 评测 SOP PR: https://huggingface.co/datasets/HuggingFriends/PhysFixBench/discussions/11
