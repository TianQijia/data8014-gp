# DATA8014 curated research evidence

All EM values below are fractions0-1. pp means percentage points. Source IDs bind reviewed repository artifacts; no raw data, credentials, machine identities or unrelated files are included.

```json
{
  "schema": "argon-context-evidence-v1",
  "evidence": {
    "E01_task": {
      "alphabet": "abcd",
      "input_lengths": [
        8,
        9,
        10,
        11,
        12,
        13,
        14,
        15,
        16
      ],
      "program_lengths": [
        1,
        2,
        3,
        4
      ],
      "R": "reverse string",
      "T": "rotate left by one character",
      "C": "simultaneously replace current a by b iff original immediate left character is b; first character unchanged",
      "training_conditions": [
        "direct",
        "state",
        "filler"
      ],
      "state_format": "observed intermediate states separated by |, then final answer and EOS",
      "source_ids": [
        "task"
      ]
    },
    "E02_frozen_design": {
      "status": "frozen",
      "frozen_at_utc": "2026-11-06T11:23:20Z",
      "source_revision": "7a5ec458c3211fcfdaf96318d589ad34c0916c6d",
      "model": {
        "width": 128,
        "heads": 4,
        "layers": 4,
        "max_seq_len": 128,
        "dropout": 0.0
      },
      "baseline_parameters": 813312,
      "training": {
        "seed": 17,
        "batch_size": 128,
        "max_steps": 30000,
        "learning_rate": 0.0003,
        "weight_decay": 0.01,
        "auxiliary_weight": 1.0,
        "gradient_clip": 1.0,
        "checkpoint_every": 100,
        "log_every": 10,
        "threads": 4,
        "precision": "bfloat16"
      },
      "formal_seeds": [
        11,
        23,
        37
      ],
      "source_ids": [
        "freeze",
        "model_config"
      ]
    },
    "E03_formal_results": {
      "accuracy_per_seed": {
        "heldout": {
          "11": {
            "direct": 0.5384958526234558,
            "filler": 0.5566285686728388,
            "state": 0.3388792438271608
          },
          "23": {
            "direct": 0.4538242669753082,
            "filler": 0.43212287808641936,
            "state": 0.7982132523148144
          },
          "37": {
            "direct": 0.4092761381172835,
            "filler": 0.5667317708333326,
            "state": 0.4187403549382715
          }
        },
        "seen": {
          "11": {
            "direct": 0.9814392843364241,
            "filler": 0.9613373681841599,
            "state": 0.9958767361111155
          },
          "23": {
            "direct": 0.9598263085133782,
            "filler": 0.9457003118569994,
            "state": 0.9997749485596753
          },
          "37": {
            "direct": 0.9815397537294283,
            "filler": 0.971902729552473,
            "state": 0.9966603973765475
          }
        }
      },
      "heldout_advantage": false,
      "source_ids": [
        "formal"
      ]
    },
    "E04_coverage": {
      "coverage": {
        "nonempty_cell_count_max": 123,
        "nonempty_cell_count_min": 1,
        "rows": 8192,
        "template_count_max": 986,
        "template_count_min": 8,
        "template_length_cells_expected": 774,
        "template_length_cells_missing": 64,
        "template_length_cells_observed": 710,
        "templates_expected": 86,
        "templates_observed": 86,
        "unique_input_strings": 8187
      },
      "train_heldout_input_overlap": 0,
      "presentations": 3840000,
      "equivalent_epochs": 468.75,
      "source_ids": [
        "diagnostic"
      ]
    },
    "E05_exact_shortcut_oracles": {
      "definition": "Exact executor evaluates modified programs, not learned-model predictions.",
      "overall": {
        "oracle_correct_weight_mass": {
          "delete_all_C": 0.423828125,
          "delete_first_rc_C": 0.61328125,
          "identity": 0.052155671296296294,
          "swap_first_rc_CR": 0.4513165509259259
        },
        "oracle_weighted_em": {
          "delete_all_C": 0.423828125,
          "delete_first_rc_C": 0.61328125,
          "identity": 0.052155671296296294,
          "swap_first_rc_CR": 0.4513165509259259
        },
        "row_count": 15552,
        "unique_input_clusters": 13824,
        "weight_mass": 1.0
      },
      "by_first_rc_c_relevance": {
        "active_erased": {
          "oracle_correct_weight_mass": {
            "delete_all_C": 0.0,
            "delete_first_rc_C": 0.10984519675925926,
            "identity": 0.0,
            "swap_first_rc_CR": 0.06669560185185185
          },
          "oracle_weighted_em": {
            "delete_all_C": 0.0,
            "delete_first_rc_C": 1.0,
            "identity": 0.0,
            "swap_first_rc_CR": 0.6071781363187355
          },
          "row_count": 1547,
          "unique_input_clusters": 1547,
          "weight_mass": 0.10984519675925926
        },
        "answer_relevant": {
          "oracle_correct_weight_mass": {
            "delete_all_C": 0.0,
            "delete_first_rc_C": 0.0,
            "identity": 0.0,
            "swap_first_rc_CR": 0.033203125
          },
          "oracle_weighted_em": {
            "delete_all_C": 0.0,
            "delete_first_rc_C": 0.0,
            "identity": 0.0,
            "swap_first_rc_CR": 0.08585858585858586
          },
          "row_count": 6173,
          "unique_input_clusters": 5346,
          "weight_mass": 0.38671875
        },
        "inactive": {
          "oracle_correct_weight_mass": {
            "delete_all_C": 0.423828125,
            "delete_first_rc_C": 0.5034360532407407,
            "identity": 0.052155671296296294,
            "swap_first_rc_CR": 0.35141782407407407
          },
          "oracle_weighted_em": {
            "delete_all_C": 0.8418708240534521,
            "delete_first_rc_C": 1.0,
            "identity": 0.10359939650836986,
            "swap_first_rc_CR": 0.6980386522020261
          },
          "row_count": 7832,
          "unique_input_clusters": 6988,
          "weight_mass": 0.5034360532407407
        }
      },
      "limitation": "Exact executor counterfactual outputs, not learned-model mechanisms, lower bounds, or capacity bounds.",
      "source_ids": [
        "diagnostic"
      ]
    },
    "E06_existing_c_strata": {
      "heldout_per_seed": {
        "11": {
          "active_erased": {
            "weight_mass": 0.10984519675926123,
            "rows": 1547,
            "conditional_em": {
              "direct": 0.48007902535396046,
              "state": 0.5027988146196815,
              "filler": 0.3253210405004887
            }
          },
          "answer_relevant": {
            "weight_mass": 0.38671875000000916,
            "rows": 6173,
            "conditional_em": {
              "direct": 0.23756079311634315,
              "state": 0.18356403541588384,
              "filler": 0.2370619778027129
            }
          },
          "inactive": {
            "weight_mass": 0.5034360532407408,
            "rows": 7832,
            "conditional_em": {
              "direct": 0.7824077400196523,
              "state": 0.42242019302153405,
              "filler": 0.8525756160643864
            }
          }
        },
        "23": {
          "active_erased": {
            "weight_mass": 0.10984519675926123,
            "rows": 1547,
            "conditional_em": {
              "direct": 0.3035890681593629,
              "state": 0.663812973328933,
              "filler": 0.231807704972008
            }
          },
          "answer_relevant": {
            "weight_mass": 0.38671875000000916,
            "rows": 6173,
            "conditional_em": {
              "direct": 0.15600448933781852,
              "state": 0.7779024816061791,
              "filler": 0.06886768923805811
            }
          },
          "inactive": {
            "weight_mass": 0.5034360532407408,
            "rows": 7832,
            "conditional_em": {
              "direct": 0.7153770625284493,
              "state": 0.843140072323216,
              "filler": 0.754867447374105
            }
          }
        },
        "37": {
          "active_erased": {
            "weight_mass": 0.10984519675926123,
            "rows": 1547,
            "conditional_em": {
              "direct": 0.16957523872242067,
              "state": 0.4629568653276164,
              "filler": 0.5156404346394372
            }
          },
          "answer_relevant": {
            "weight_mass": 0.38671875000000916,
            "rows": 6173,
            "conditional_em": {
              "direct": 0.12114976929791395,
              "state": 0.1205886020700803,
              "filler": 0.25352288315250715
            }
          },
          "inactive": {
            "weight_mass": 0.5034360532407408,
            "rows": 7832,
            "conditional_em": {
              "direct": 0.6829034652872701,
              "state": 0.6381205546375561,
              "filler": 0.8184735493450331
            }
          }
        }
      },
      "scope": "Existing exploratory weighted breakdown; high/low conditional EM does not identify an internal circuit.",
      "source_ids": [
        "posthoc_a"
      ]
    },
    "E07_existing_prefix_probe": {
      "heldout_cells": [
        {
          "seed": 11,
          "k": 0,
          "eligible_rows": 2592,
          "eligible_original_weight_mass": 1.0,
          "natural_em_on_same_eligible_rows": 0.30287905092592593,
          "gold_prefix_continuation_em": 0.30287905092592593,
          "net_change": 0.0,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.0
        },
        {
          "seed": 11,
          "k": 1,
          "eligible_rows": 2592,
          "eligible_original_weight_mass": 1.0,
          "natural_em_on_same_eligible_rows": 0.30287905092592593,
          "gold_prefix_continuation_em": 0.30287905092592593,
          "net_change": 0.0,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.09722222222222221
        },
        {
          "seed": 11,
          "k": 2,
          "eligible_rows": 2496,
          "eligible_original_weight_mass": 0.986111111111111,
          "natural_em_on_same_eligible_rows": 0.297168427230047,
          "gold_prefix_continuation_em": 0.45554577464788737,
          "net_change": 0.15837734741784038,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.22080399061032865
        },
        {
          "seed": 11,
          "k": 3,
          "eligible_rows": 2016,
          "eligible_original_weight_mass": 0.7777777777777777,
          "natural_em_on_same_eligible_rows": 0.2551153273809524,
          "gold_prefix_continuation_em": 0.609375,
          "net_change": 0.35425967261904767,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.41248139880952384
        },
        {
          "seed": 23,
          "k": 0,
          "eligible_rows": 2592,
          "eligible_original_weight_mass": 1.0,
          "natural_em_on_same_eligible_rows": 0.7584635416666666,
          "gold_prefix_continuation_em": 0.7584635416666666,
          "net_change": 0.0,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.0
        },
        {
          "seed": 23,
          "k": 1,
          "eligible_rows": 2592,
          "eligible_original_weight_mass": 1.0,
          "natural_em_on_same_eligible_rows": 0.7584635416666666,
          "gold_prefix_continuation_em": 0.8532262731481481,
          "net_change": 0.09476273148148148,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.09722222222222221
        },
        {
          "seed": 23,
          "k": 2,
          "eligible_rows": 2496,
          "eligible_original_weight_mass": 0.986111111111111,
          "natural_em_on_same_eligible_rows": 0.7585827464788732,
          "gold_prefix_continuation_em": 0.9186473004694835,
          "net_change": 0.16006455399061034,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.22080399061032865
        },
        {
          "seed": 23,
          "k": 3,
          "eligible_rows": 2016,
          "eligible_original_weight_mass": 0.7777777777777777,
          "natural_em_on_same_eligible_rows": 0.7564174107142858,
          "gold_prefix_continuation_em": 0.9233630952380953,
          "net_change": 0.16694568452380953,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.41248139880952384
        },
        {
          "seed": 37,
          "k": 0,
          "eligible_rows": 2592,
          "eligible_original_weight_mass": 1.0,
          "natural_em_on_same_eligible_rows": 0.4000289351851852,
          "gold_prefix_continuation_em": 0.4000289351851852,
          "net_change": 0.0,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.0
        },
        {
          "seed": 37,
          "k": 1,
          "eligible_rows": 2592,
          "eligible_original_weight_mass": 1.0,
          "natural_em_on_same_eligible_rows": 0.4000289351851852,
          "gold_prefix_continuation_em": 0.4019097222222222,
          "net_change": 0.001880787037037037,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.09722222222222221
        },
        {
          "seed": 37,
          "k": 2,
          "eligible_rows": 2496,
          "eligible_original_weight_mass": 0.986111111111111,
          "natural_em_on_same_eligible_rows": 0.39920774647887325,
          "gold_prefix_continuation_em": 0.5670481220657277,
          "net_change": 0.16784037558685444,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.22080399061032865
        },
        {
          "seed": 37,
          "k": 3,
          "eligible_rows": 2016,
          "eligible_original_weight_mass": 0.7777777777777777,
          "natural_em_on_same_eligible_rows": 0.40736607142857145,
          "gold_prefix_continuation_em": 0.7142857142857144,
          "net_change": 0.3069196428571429,
          "answer_already_in_forced_states_fraction_of_eligible_mass": 0.41248139880952384
        }
      ],
      "scope": "Fixed three-input-length panel, not primary nine-length score. Eligible rows vary with k. Gold intermediate state can already equal final answer. No mechanism proof.",
      "source_ids": [
        "posthoc_b"
      ]
    },
    "E08_seed_stream": {
      "completed_seeds": [
        101,
        102,
        103,
        104,
        105,
        106,
        107,
        108,
        109
      ],
      "heldout_descriptive": {
        "n": 9,
        "mean": 0.49919088648834015,
        "sample_sd": 0.16232934020022616,
        "min": 0.22881703317901234,
        "max": 0.7521219135802468
      },
      "status": "stopped",
      "reason": "User requested stopping continuous seed training and tracking; never restart.",
      "scope": "RTX3090 batch descriptive only; do not pool with historical H100 for inference.",
      "source_ids": [
        "stream"
      ]
    },
    "E09_position_ablation": {
      "completed": [
        {
          "encoding": "learned_absolute",
          "seed": 101,
          "test_seen_em": 0.9970843782150206,
          "test_heldout_em": 0.6375626929012346,
          "seen_gate_pass": true,
          "model_parameters": 813312,
          "source_revision": "7a5ec458c3211fcfdaf96318d589ad34c0916c6d",
          "source_sha256": "383723ff080b64a206b3456d47a6c1efd4daf6c4e94ea63eb0988bd981e8e68b",
          "checkpoint_sha256": "1765be2547b0997430dbef554d537a88aac70cbcaaea10f60afbe0b9c70220fb"
        },
        {
          "encoding": "rope_relative_bias",
          "seed": 101,
          "test_seen_em": 0.9991560570987654,
          "test_heldout_em": 0.08508150077160494,
          "seen_gate_pass": true,
          "model_parameters": 798976,
          "source_revision": "d9f21d560cbfe7f10080b313c220ab800712de4e",
          "source_sha256": "24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260",
          "checkpoint_sha256": "4c0d492c299494a685667b217f685d5a77be44153fa15728db61a1dba721f213"
        },
        {
          "encoding": "segment_reset_2d",
          "seed": 101,
          "test_seen_em": 0.9999437371399177,
          "test_heldout_em": 0.9985532407407407,
          "seen_gate_pass": true,
          "model_parameters": 829696,
          "source_revision": "d9f21d560cbfe7f10080b313c220ab800712de4e",
          "source_sha256": "24d1f48d681b8432359cf7882071bf51efdc6a4658a89aaf92fe4c6cce59a260",
          "checkpoint_sha256": "742cbf38704072c63413fb2041d0803393d1717cfd958fefbe3354fa84d4f281"
        }
      ],
      "runtime_status_snapshot": {
        "batch_status": "completed",
        "current_encoding": null,
        "segment_reset_2d": {
          "status": "completed",
          "step": 30000,
          "max_steps": 30000
        }
      },
      "not_yet_finalized_encodings": [],
      "common_seed": 101,
      "updates": 30000,
      "scope": "One fitted model per encoding. Shared non-PE initialization is tested identical. RoPE+exact relative bias theta100 is one variant, not all RoPE.",
      "source_ids": [
        "baseline",
        "rope",
        "segment",
        "live_pe"
      ]
    },
    "E10_saved_output_agreement": {
      "models": [
        {
          "encoding": "learned_absolute",
          "seed": 101,
          "heldout_rows": 15552,
          "heldout_unique_input_clusters": 13824,
          "original_weight_mass": 1.0,
          "scorable_weight_mass": 0.999903549382716,
          "unscorable_weight_mass": 9.645061728395061e-05,
          "first_state_content_correct_rate": 0.9969618055555555,
          "all_state_content_correct_rate": 0.6155357831790124,
          "final_answer_em": 0.6375626929012346,
          "oracles": {
            "delete_first_rc_C": {
              "eligible_row_count": 6173,
              "eligible_unique_input_clusters": 5346,
              "eligible_weight_mass": 0.38671875,
              "eligible_unscorable_weight_mass": 2.4112654320987653e-05,
              "eligible_model_wrong_weight_mass": 0.2601032021604938,
              "model_wrong_and_agrees_oracle_weight_mass": 0.12730275848765432,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.48943172337072405
            },
            "delete_all_C": {
              "eligible_row_count": 8950,
              "eligible_unique_input_clusters": 7965,
              "eligible_weight_mass": 0.576171875,
              "eligible_unscorable_weight_mass": 9.645061728395061e-05,
              "eligible_model_wrong_weight_mass": 0.29941888503086417,
              "model_wrong_and_agrees_oracle_weight_mass": 0.09739101080246913,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.32526676062009263
            },
            "swap_first_rc_CR": {
              "eligible_row_count": 8628,
              "eligible_unique_input_clusters": 7585,
              "eligible_weight_mass": 0.5486834490740741,
              "eligible_unscorable_weight_mass": 9.645061728395061e-05,
              "eligible_model_wrong_weight_mass": 0.2729793595679012,
              "model_wrong_and_agrees_oracle_weight_mass": 0.08209153163580246,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.30072431763978447
            },
            "identity": {
              "eligible_row_count": 14670,
              "eligible_unique_input_clusters": 13103,
              "eligible_weight_mass": 0.9478443287037036,
              "eligible_unscorable_weight_mass": 9.645061728395061e-05,
              "eligible_model_wrong_weight_mass": 0.3581331983024691,
              "model_wrong_and_agrees_oracle_weight_mass": 0.01458815586419753,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.04073388318464905
            }
          }
        },
        {
          "encoding": "rope_relative_bias",
          "seed": 101,
          "heldout_rows": 15552,
          "heldout_unique_input_clusters": 13824,
          "original_weight_mass": 1.0,
          "scorable_weight_mass": 0.9994454089506172,
          "unscorable_weight_mass": 0.000554591049382716,
          "first_state_content_correct_rate": 0.6096884645061728,
          "all_state_content_correct_rate": 0.08166956018518517,
          "final_answer_em": 0.08508150077160494,
          "oracles": {
            "delete_first_rc_C": {
              "eligible_row_count": 6173,
              "eligible_unique_input_clusters": 5346,
              "eligible_weight_mass": 0.38671875,
              "eligible_unscorable_weight_mass": 0.00028935185185185184,
              "eligible_model_wrong_weight_mass": 0.3639925733024691,
              "model_wrong_and_agrees_oracle_weight_mass": 0.0,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.0
            },
            "delete_all_C": {
              "eligible_row_count": 8950,
              "eligible_unique_input_clusters": 7965,
              "eligible_weight_mass": 0.576171875,
              "eligible_unscorable_weight_mass": 0.00028935185185185184,
              "eligible_model_wrong_weight_mass": 0.5411844135802469,
              "model_wrong_and_agrees_oracle_weight_mass": 0.0,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.0
            },
            "swap_first_rc_CR": {
              "eligible_row_count": 8628,
              "eligible_unique_input_clusters": 7585,
              "eligible_weight_mass": 0.5486834490740741,
              "eligible_unscorable_weight_mass": 0.0004581404320987654,
              "eligible_model_wrong_weight_mass": 0.5091266396604938,
              "model_wrong_and_agrees_oracle_weight_mass": 0.0015432098765432098,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.0030310923772762796
            },
            "identity": {
              "eligible_row_count": 14670,
              "eligible_unique_input_clusters": 13103,
              "eligible_weight_mass": 0.9478443287037036,
              "eligible_unscorable_weight_mass": 0.000554591049382716,
              "eligible_model_wrong_weight_mass": 0.8732156635802468,
              "model_wrong_and_agrees_oracle_weight_mass": 0.00028935185185185184,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.0003313635610537361
            }
          }
        },
        {
          "encoding": "segment_reset_2d",
          "seed": 101,
          "heldout_rows": 15552,
          "heldout_unique_input_clusters": 13824,
          "original_weight_mass": 1.0,
          "scorable_weight_mass": 1.0,
          "unscorable_weight_mass": 0.0,
          "first_state_content_correct_rate": 0.9996383101851851,
          "all_state_content_correct_rate": 0.9984085648148148,
          "final_answer_em": 0.9985532407407407,
          "oracles": {
            "delete_first_rc_C": {
              "eligible_row_count": 6173,
              "eligible_unique_input_clusters": 5346,
              "eligible_weight_mass": 0.38671875,
              "eligible_unscorable_weight_mass": 0.0,
              "eligible_model_wrong_weight_mass": 0.000759548611111111,
              "model_wrong_and_agrees_oracle_weight_mass": 0.00014467592592592592,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.1904761904761905
            },
            "delete_all_C": {
              "eligible_row_count": 8950,
              "eligible_unique_input_clusters": 7965,
              "eligible_weight_mass": 0.576171875,
              "eligible_unscorable_weight_mass": 0.0,
              "eligible_model_wrong_weight_mass": 0.0010489004629629629,
              "model_wrong_and_agrees_oracle_weight_mass": 7.233796296296296e-05,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.06896551724137931
            },
            "swap_first_rc_CR": {
              "eligible_row_count": 8628,
              "eligible_unique_input_clusters": 7585,
              "eligible_weight_mass": 0.5486834490740741,
              "eligible_unscorable_weight_mass": 0.0,
              "eligible_model_wrong_weight_mass": 0.0009403935185185185,
              "model_wrong_and_agrees_oracle_weight_mass": 0.00010850694444444444,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.11538461538461539
            },
            "identity": {
              "eligible_row_count": 14670,
              "eligible_unique_input_clusters": 13103,
              "eligible_weight_mass": 0.9478443287037036,
              "eligible_unscorable_weight_mass": 0.0,
              "eligible_model_wrong_weight_mass": 0.0014105902777777778,
              "model_wrong_and_agrees_oracle_weight_mass": 0.0,
              "model_agrees_oracle_rate_on_eligible_model_wrong": 0.0
            }
          }
        }
      ],
      "scope": "Exploratory saved outputs; invalid answers remain in denominators. Wrong-oracle compatibility is not an internal-mechanism identification.",
      "source_ids": [
        "shortcuts_with_2d"
      ]
    },
    "E11_round_state": {
      "round": "001",
      "status": "diagnostic_round_reviewed_existing_pe_complete",
      "api_attempts_reserved": 2,
      "api_successful_responses": 1,
      "api_failed_attempts": 1,
      "max_new_training_runs": 3,
      "new_training_runs_started": 0,
      "new_training_runs_remaining": 3,
      "api_budget_exhausted": true,
      "frozen_f0_preserved": true,
      "stopped_seed_stream_restart_forbidden": true,
      "scope": "Recorded workflow status and budget counters only; API reply text is not scientific evidence.",
      "source_ids": [
        "round001"
      ]
    }
  },
  "prior_advice_origin": "User-supplied historical Argon response; not a new API consultation or experimentally verified recommendation.",
  "prior_claim_audit": [
    {
      "id": "C01",
      "prior_user_supplied_advice": "Current experiment is still pilot and can retune original dataset/model.",
      "assessment": "Incorrect chronology: F0 formally frozen and evaluated.",
      "evidence": [
        "E02_frozen_design",
        "E03_formal_results"
      ]
    },
    {
      "id": "C02",
      "prior_user_supplied_advice": "About50% Direct EM is explained by C inactivity; answer-relevant Direct must be0-10%.",
      "assessment": "Mechanism unproven; inactive/active-erased/answer-relevant differ, and actual relevant Direct EM is not uniformly0-10%.",
      "evidence": [
        "E05_exact_shortcut_oracles",
        "E06_existing_c_strata"
      ]
    },
    {
      "id": "C03",
      "prior_user_supplied_advice": "8192examples plus81w parameters proves memorization; expansion will force algorithm and stable80%+.",
      "assessment": "Sparse coverage is observed; capacity/memorization mechanism and benefit magnitude remain hypotheses. Seen new-string performance is high.",
      "evidence": [
        "E03_formal_results",
        "E04_coverage"
      ]
    },
    {
      "id": "C04",
      "prior_user_supplied_advice": "First-step error in an unseen prompt proves attention poisoning100%; prefix rescue proves Markov circuit.",
      "assessment": "Behavioral signatures have competing explanations; probes and controls are required, and existing prefix results have answer-exposure caveats.",
      "evidence": [
        "E07_existing_prefix_probe"
      ]
    },
    {
      "id": "C05",
      "prior_user_supplied_advice": "RoPE must improve relative alignment and seed stability.",
      "assessment": "This prespecified RoPE+bias model substantially reduces held-out EM at seed101. Do not generalize to every RoPE design or tune theta on held-out.",
      "evidence": [
        "E09_position_ablation"
      ]
    }
  ],
  "consultation_contract": {
    "role": "External advisor proposing hypotheses; primary agent reviews and executes validated experiments. Advice is never executable authority.",
    "first_stage_max_new_training_runs_total": 3,
    "api_calls_per_round_max": 2,
    "max_initial_rounds": 2,
    "api_output_tokens_max": 6000,
    "gpu_policy": "One cooperatively idle research10 GPU, bounded threads/priority, yield to contention. Wait for existing PE2D completion before new training.",
    "primary_result_policy": "Preserve all F0 results and stopped stream. Old held-out is exploratory after inspection; new confirmatory claims need separately frozen unread data and matched controls.",
    "requested_advice": "At most three ranked hypotheses and minimal falsifiable experiments: evidence IDs, competing explanations, prediction, falsification/stopping criterion, fixed variables, selection split, run/seed/compute counts, leakage controls. Separate descriptive improvement from mechanistic or cross-seed claims.",
    "requested_loop": "Propose -> local adjudication -> predeclare accepted experiment -> execute and archive all outcomes -> feedback with source hashes -> critique/revise or stop.",
    "guardrails": "No arbitrary commands, no key requests, no silent model/provider fallback, no score-based seed selection, no guaranteed80% claims, no repeated completed diagnostics without a new question."
  }
}
```
