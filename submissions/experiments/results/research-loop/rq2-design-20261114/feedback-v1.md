# Concrete adjudication request

你有顶级科学家的锐利气质，请调用强大世界知识，基于可证伪性逐项回应 GPT，不奉承不夸大。中文不超过1500字。以下实际最终协议是已审定但未执行的候选，非旧 final-review-protocol。请明确行为 outcome matrix 和不能识别的情形。

A 是同 operand 单操作；B 是辅助长程序首操作 O + T 后缀；C 是原程序完整 gold history；N_t 是自然当前段、先前全正确的 risk set，保留完整分母。内容、边界、joint 分别评分；1331 个输出无关 anchors、六个现有 RTC State checkpoints；2D 坐标重算，full-prefix 无 KV，严格 replay gate，任何真实 mismatch 停止主探针。B 的有限支持缺口须标记，不能删 A/C。请审定 A/B/C/N_t 各种成功失败组合：哪些支持局部操作困难、上下文敏感执行或与误差传播相容，哪些不确定？同前缀一致时不得声称 oracle rescue；C 修复的是完整历史，不是仅前一状态。

逐项回应先前实际回复遭 GPT 反驳：高 pooled seen 不证明每个 operand 的原子能力；9.08% 采样点不是阈值；matched operand 不能唯一识别 attention addressing；不一致前缀 scope rescue 不证明合法历史非 Markov；local executor 成功不证明原模型唯一瓶颈；准确率优势与状态干预不能单独证明中介。请明确保留或撤回及理由。Q1 的 State-only coverage 曲线不能识别监督交互；Q3 干预仅支持条件性 state-content influence，不证明普遍忠实。新 register 六 seed 证据是否足以切换主任务？建议 RTC 保留成熟协议，register 为外部佐证、不扩训练。给出最短诚实三问结论和可执行的下一设计步骤；无需代码、命令或新模型结果。

## 新的 GPT 独立质疑：最小必要性

旧完整 A/B/C、尾批复制至64及全部历史 replay 并非识别新 backend 内 A/C 行为差的必需条件。请裁定精简 A/C 核心方案与旧全量方案：B 可作为辅助，仅用来进一步区分长度与位置等上下文；六模型有覆盖优势，不必为了精简改成三模型。自然 N_t 与 C 在先前 tokens 全正确时前缀相同，不可称 oracle 救回，必须检查数值一致；只有与历史逐 token 配对解释才需要历史 replay gate。新 backend 内 A/C 可独立解释，但必须事先锁定设计和技术一致性规则，不可看到 mismatch 后临时放宽旧 gate。评估哪些步骤是识别所必需、哪些仅增精度或历史可比性；若建议变更，以新版本记录，保留旧 config，不扩训练。

## Exact final protocol: configs/rq2-diagnostic-protocol-20261113.json

```json
{
  "schema": "rq2-diagnostic-protocol-v1",
  "status": "design_reviewed_not_executed",
  "authority": "This turn covers design only: no new training or experimental inference; an inference runner and scorer have not been implemented or verified.",
  "identity": {
    "accepted_ledger_sha256": "9a97364d672ee2c52da4df5c87ce7eaa1e390fc377e5c8e3f8a43ff0871f9f68",
    "accepted_source_commit": "852f0e17e62c8f4aeadffafa3e69b2976b5e1fa5",
    "backup_archive_sha256": "601d4715c5aa29e68586a33a031394ac226392c4d3a6f45c0c06c856abf3a855",
    "backup_index_sha256": "dd70ff91e3cf1b226f37d77b8d1b17eced8f81bbdc8aeae1dc2558aac8a0774a",
    "trainer_source_fingerprint": "eb6d72d82e09192129581ce648a55da5e443668b602eb68b25987ed80513fe9c",
    "data_hashes": {
      "fixed_moment_manifest": "518aa42ab99290b65d275adf10159ba3d5528ec0c09f3ed58bbf94b2cb374ed4",
      "fresh_panel": "cf60f1d1d54318f8b98f0a9d4694dcb0b116169b7d0d2bc480ac79fdd7ad7ccb",
      "executor": "0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955",
      "narrow_manifest": "6614a8044e4cdeb22dd1c8ef8041d5c605034beeeb97f81738b0d207d90d36c2",
      "narrow_training": "0047fcbb08020ef704fe0f3ea14195297e1d2db767b57d51355eedd8cfe52069",
      "0_manifest": "c3aa6a7ef4a31cc90c218f1a7eba3c2055f121e8c4e6075be5a52187f51b0707",
      "0_training": "d952f7010154ae7049d870a03f40bb3a9f650f9b989bf872106c51b5842546a3"
    },
    "original_code_sha256": {
      "src/data8014/task.py": "0592e2ee4c249f1993634442de552b58e0ae30f8223ec864dbb5506bd4abe955",
      "src/data8014/formatting.py": "1bdb89eeebe2f555951df96e527a69ab8f2a61538cfa35362005bd01683b9bb9",
      "src/data8014/evaluate.py": "d0c747f7f3c27203cadd34150021b91761d636431afe6c26f597e5504d76061c",
      "src/data8014/model.py": "32dbc5739715e91ca93738363980ee7e2e6a92f1fb2f6149beedfbe6d1437697",
      "submissions/experiments/tools/run_fixed_moment_worker.py": "d7ecec35a18d8ae23dca424c114b8f1a67c1bc10c2e4779b61ca7a7f1d13cbdc"
    },
    "cohort": [
      {
        "arm": "0",
        "seed": 102,
        "checkpoint": {
          "archive_relative_path": "jobs/0__102/training/last.pt",
          "sha256": "e562fd01aa1d6a9197ed0820d9ba2a88578f1ad8088065df9add460e002dd8d2"
        },
        "fresh_prediction": {
          "archive_relative_path": "jobs/0__102/attempt-2/fresh.jsonl",
          "sha256": "ac260b2511f4c9125667136964173e7f4af653653df657d6cf9660608c19ad50"
        }
      },
      {
        "arm": "0",
        "seed": 103,
        "checkpoint": {
          "archive_relative_path": "jobs/0__103/training/last.pt",
          "sha256": "7adc924bc7cf9b43928a048200f5cf7bd8db3d41291fba07e3f56881e02c9b77"
        },
        "fresh_prediction": {
          "archive_relative_path": "jobs/0__103/attempt-1/fresh.jsonl",
          "sha256": "06c6adaadd27d1d6f8592eca50292894dfa321c20c408028b1506e59faad38d3"
        }
      },
      {
        "arm": "0",
        "seed": 104,
        "checkpoint": {
          "archive_relative_path": "jobs/0__104/training/last.pt",
          "sha256": "4a872ac85b3659bfd60313dc90a1c61fce97b9d9db54e68f95e683b4686b6785"
        },
        "fresh_prediction": {
          "archive_relative_path": "jobs/0__104/attempt-1/fresh.jsonl",
          "sha256": "787abd0b48035f9e498a90e0c84eab28ba749daf78b4b158b0dc7b9c785a24ab"
        }
      },
      {
        "arm": "narrow",
        "seed": 102,
        "checkpoint": {
          "archive_relative_path": "jobs/narrow__102/training/last.pt",
          "sha256": "172ac02db595b54e206f9a5740bb7af7fb87f8d5c7ab72cfc12b7e399736abcd"
        },
        "fresh_prediction": {
          "archive_relative_path": "jobs/narrow__102/attempt-1/fresh.jsonl",
          "sha256": "c88968a17a20c687923348a467b1f541ff2ad5b9bf7d436416cd795a0cd4aa62"
        }
      },
      {
        "arm": "narrow",
        "seed": 103,
        "checkpoint": {
          "archive_relative_path": "jobs/narrow__103/training/last.pt",
          "sha256": "397e2e4c0c36f1989c95cc9e695ca18bdfbb5c0d8e695753caeb040a71ef5dda"
        },
        "fresh_prediction": {
          "archive_relative_path": "jobs/narrow__103/attempt-1/fresh.jsonl",
          "sha256": "790c74d24721db013a7584551b7ca09950315e5e919be49d1dcdb8ea5bd8c0d0"
        }
      },
      {
        "arm": "narrow",
        "seed": 104,
        "checkpoint": {
          "archive_relative_path": "jobs/narrow__104/training/last.pt",
          "sha256": "f4a388c383c6033fdec717318c805519c5c30d8bb66de9c0b35b37b97e2f5be8"
        },
        "fresh_prediction": {
          "archive_relative_path": "jobs/narrow__104/attempt-1/fresh.jsonl",
          "sha256": "20994db5397528889a79ddd7cb27261d7a27d9a423df388cc5a241de64182bca"
        }
      }
    ],
    "verification": "Archive index is bound by published acceptance; verify each actual file byte hash and complete source inventory before any future inference. Historical flags not recorded must not be invented."
  },
  "panel": {
    "source": "existing inspected fresh held-out",
    "rows": 15552,
    "template_step_length_cells": 666,
    "selection": "SHA-256 of compact ASCII JSON array [rq2-20261113-panel-v1, program, input_length, one_based_step, stratum, row_id], ascending bytes; tie by row_id. Select 1 per nonempty C stratum or up to 2 for R/T.",
    "anchor_count": 1331,
    "c_empty_strata": [
      {
        "program": "RCCC",
        "input_length": 9,
        "step": 4,
        "stratum": "active",
        "source_weight": 0
      }
    ],
    "rule": "R/T: two per cell; C: one per nonempty active/inactive stratum. No score-based selection, refill or deletion.",
    "weights": "For each selected case: original source stratum mass / ((L-1) * sampled count in that stratum); normalize once over all selected cases. Retain function/template aliases and shared-input clusters.",
    "natural_failure_cases": "Secondary only; never select primary anchors by model outcome.",
    "case_id": "Lowercase hexadecimal SHA-256 digest of the exact compact ASCII JSON ranking payload [rq2-20261113-panel-v1, program, input_length, one_based_step, stratum, row_id]; shared across all models and conditions.",
    "cluster": "(function_id, input_length, sample_id); source-panel CPU audit established 13,824 clusters, each associated with a unique input and consistent with function_id/input."
  },
  "conditions": {
    "operand": "s*=oracle state after t-1 operations, identical for all conditions; operation O=P[t]",
    "A": "input s*, program O",
    "B": "input s*, program O followed by L-1 copies of T, with gold execution recomputed",
    "C": "original input and program, correct oracle prefix through t-1; generate current segment only",
    "primary": "A versus C; B is auxiliary, changes operation multiset and program context.",
    "finite_support": "B3 CTTT length 10 and 14 has zero training rows in theta0; retain all A/C cases and flag B. Do not adapt program based on model results.",
    "interpretation": "Contrasts can show context sensitivity on tested operands, not unique internal addressing or a complete mechanism."
  },
  "decode_and_scoring": {
    "algorithm": "greedy, full-prefix forward with no reused KV and no inference CUDA graph; recompute coordinates from actual prefix",
    "precision": "historical evaluation source constructs FP32 model without autocast; record actual model/checkpoint dtype, inference mode, TF32 and backend at execution; do not invent historical flags.",
    "per_segment_max_new_tokens": "n+1",
    "expected_boundary": {
      "A": "EOS",
      "B": "|",
      "C": "| when t<L; EOS when t=L"
    },
    "measures": [
      "first n character content exact match",
      "boundary type and position correctness",
      "joint content and boundary success",
      "early boundary/EOS and invalid or unscorable output"
    ],
    "denominator": "All selected cases, including malformed/early-ended cases; no substring rescue. Existing full-trace EOS scorer cannot directly score a stopped segment.",
    "maximum_main_segments": 23958,
    "maximum_main_generated_token_opportunities": 311508,
    "budget_scope": "Token opportunities are not FLOPs or full-prefix computation.",
    "batch_rule": {
      "size": 64,
      "group_keys": {
        "A": [
          "condition",
          "n"
        ],
        "B": [
          "condition",
          "n",
          "L"
        ],
        "C": [
          "condition",
          "n",
          "L",
          "t"
        ]
      },
      "ordering": "Sort by fixed case ID within each group; never merge groups merely because token-prefix lengths coincide.",
      "partial_batch": "Cycle valid prefixes from that same final batch until 64 rows. Record duplicate-of ID, is_scored=false and statistical weight 0; remove duplicates before weighted aggregation, whose existing implementation rejects zero weights.",
      "deduplication": "None; no KV reuse.",
      "note": "Duplicate padding is unscored but incurs computation; token parity is empirical."
    },
    "content_ok": "First n generated tokens are all a/b/c/d and exactly equal oracle output. Any earlier boundary or invalid token makes content false. An extra character at token n+1 may leave content true but makes boundary false.",
    "boundary_ok": "First | or EOS is exactly generated token n+1 and matches expected boundary type.",
    "joint_ok": "content_ok AND boundary_ok",
    "invalid_or_failure": "Early end, invalid tokens and malformed output are model failures with flags in denominator; infrastructure-missing cases mark run incomplete, never count as model false.",
    "main_compute_upper_bound": {
      "batch_forwards": 9126,
      "batch_row_step_opportunities": 584064,
      "scope": "Maximum padded full-batch forward iterations under group rules, excluding replay gate; not FLOPs. The 23958 segments and 311508 generated-token opportunities count scored cases only; padding adds computation."
    },
    "stopping": "Each row in the new short loop stops on its first | or EOS and becomes inactive/PAD; the historical full-trace replay stops on EOS only."
  },
  "replay_gate": {
    "status": "designed_not_run",
    "design": "For n=8,12,16 and L=2,3,4, select one complete original 64-row batch per group outcome-independently; replay old source grouping/order/EOS/PAD/extra_tokens=4 for six checkpoints and compare raw token IDs.",
    "maximum_natural_full_traces": 3456,
    "kernel_cut": "t=2 for L=4, otherwise t=L; reconstruct original batch prefix, finished/PAD state, compare up to n+1 generated tokens.",
    "limits": "Passing the prescribed small gate covers only the sampled subset. Preserve all mismatches and stop main probe and historical pairing; do not automatically switch backend or regenerate the full panel.",
    "failure_policy": "Any genuine mismatch in the above scope stops main probe and historical pairing; retain offline analysis and errors for technical review. No automatic fallback to a new backend or full-panel rerun. Passing covers only sampled subset. Later C versus N_t with identical actual token prefixes must use the same boundary-limited short slice; a discrepancy is technical and cannot be interpreted as oracle rescue.",
    "selection": "Group original fresh rows by the old worker (prompt length, generation limit), preserve original source row order, chunk into batches of 64. For each (n,L) with n in 8,12,16 and L in 2,3,4 consider complete batches. Compute SHA-256 of compact ASCII JSON array [rq2-20261113-replay-v1, panel_sha256, n, L, zero_based_batch_index, ordered_source_row_ids]; choose minimum digest bytes, tie by batch index. Batch index is zero-based within its original worker group. Freeze rule now; generate and hash-verify the private selected-batch manifest before any GPU work.",
    "stage_1": "Replay complete original source batches; the historical full-trace decoder stops on EOS, not on |. Compare complete raw token IDs exactly.",
    "stage_2": "At the specified technical kernel cut, short-loop rows stop on their first | or EOS and become inactive/PAD; compare archive slices only through the first boundary inclusive or n+1 tokens, whichever occurs first. Matching early | is a format failure, not parity failure; cut after EOS is NA without replacement. A technical cut that is not a legal segment start supports numerical parity only, not an operation-level interpretation.",
    "maximum_batch_forwards": {
      "stage1_full_trace": 2322,
      "stage2_short_cut": 702,
      "combined_total": 3024,
      "scope": "Additional to main-probe forwards; upper bounds, not an extra 3024 stage-two forwards."
    }
  },
  "analysis": {
    "natural_risk_set": "N_t is the natural CURRENT segment at step t, not the whole-program final answer. Risk set requires every previous character and delimiter to match gold token-by-token. Empty risk set is NA. C supplies the entire oracle history, is not natural alpha_t and is not merely a last-state repair. Use archived exact-token rollouts; six fresh records total 93312.",
    "matrix": "Report eight binary A/B/C content correctness patterns and boundary/joint quality separately; mark model-invalid and infrastructure-missing distinct. Compare N_t at same t, not final answer.",
    "statistics": "Per seed weighted rates, paired differences, means, sample SD and ranges; cluster shared input/function aliases. Descriptive, not population-level model-seed certainty."
  },
  "review": {
    "gpt_scientific_pass": true,
    "argon_new_reply": false,
    "argon_attempts": 4,
    "argon_failures": 4,
    "previous_real_reply_source_commit": "9c661f2f050d121fbaddb4f2c348543ece8b2e89",
    "previous_real_reply_sha256": "65caedb47125ad14ed1b2e34d8199683da5de7b74ca7369be1f758a6d262f30d"
  },
  "preflight": "Before any GPU work, implement and verify the runner/scorer, generate the private case and selected-batch manifests according to frozen rules, and verify source, dataset, checkpoint, manifest and prediction hashes. These actions have not been performed."
}

```
