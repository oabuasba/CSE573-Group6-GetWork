# Probe summaries

## eval/plus/probes/judge/summary.json

```json
{
  "base": "eval/preliminary_results",
  "modes": {
    "ablate": {
      "gemma4-31b-it": {
        "dropped_to_0_rate": 0.0,
        "labels": {
          "0": 0,
          "1": 10,
          "2": 90
        },
        "mean_skills_removed": 7.22,
        "n": 100,
        "ok": 100,
        "still_2_rate": 0.9
      },
      "llama4-maverick-17b": {
        "dropped_to_0_rate": 0.0,
        "labels": {
          "0": 0,
          "1": 14,
          "2": 86
        },
        "mean_skills_removed": 7.22,
        "n": 100,
        "ok": 100,
        "still_2_rate": 0.86
      }
    },
    "negative": {
      "gemma4-31b-it": {
        "false_positive_rate_label2": 0.0,
        "labels": {
          "0": 95,
          "1": 5,
          "2": 0
        },
        "n": 100,
        "ok": 100,
        "rate_label_at_least_1": 0.05
      },
      "llama4-maverick-17b": {
        "false_positive_rate_label2": 0.01,
        "labels": {
          "0": 94,
          "1": 5,
          "2": 1
        },
        "n": 100,
        "ok": 100,
        "rate_label_at_least_1": 0.06
      }
    },
    "repeat": {
      "gemma4-31b-it": {
        "agree_with_original": 0.97,
        "kappa_with_original": 0.94180407371484,
        "labels": {
          "0": 12,
          "1": 65,
          "2": 23
        },
        "mean_shift": 0.01,
        "n": 100,
        "ok": 100
      },
      "llama4-maverick-17b": {
        "agree_with_original": 0.95,
        "kappa_with_original": 0.912033779028853,
        "labels": {
          "0": 8,
          "1": 54,
          "2": 38
        },
        "mean_shift": 0.01,
        "n": 100,
        "ok": 100
      }
    },
    "swap": {
      "gemma4-31b-it": {
        "agree_with_original": 0.89,
        "kappa_with_original": 0.8159303882195448,
        "labels": {
          "0": 20,
          "1": 51,
          "2": 29
        },
        "mean_shift": -0.11,
        "n": 100,
        "ok": 100
      },
      "llama4-maverick-17b": {
        "agree_with_original": 0.64,
        "kappa_with_original": 0.3704092339979014,
        "labels": {
          "0": 7,
          "1": 44,
          "2": 49
        },
        "mean_shift": 0.08,
        "n": 100,
        "ok": 100
      }
    }
  },
  "rubric_hash": "sha256:87ecca1b14a7"
}
```

## eval/plus/probes/judge_judge_v4/summary.json

```json
{
  "base": "eval/preliminary_results",
  "modes": {
    "ablate": {
      "gemma4-31b-it": {
        "control_2_rate": 0.85,
        "dropped_to_0_rate": 0.0,
        "labels": {
          "0": 0,
          "1": 30,
          "2": 70
        },
        "lowered_rate": 0.19,
        "mean_drop": 0.15,
        "mean_skills_removed": 7.22,
        "n": 100,
        "ok": 100,
        "paired_n": 100,
        "still_2_given_control_2": 0.7764705882352941,
        "still_2_rate": 0.7
      },
      "llama4-maverick-17b": {
        "control_2_rate": 0.91,
        "dropped_to_0_rate": 0.01,
        "labels": {
          "0": 1,
          "1": 24,
          "2": 75
        },
        "lowered_rate": 0.19,
        "mean_drop": 0.17,
        "mean_skills_removed": 7.22,
        "n": 100,
        "ok": 100,
        "paired_n": 100,
        "still_2_given_control_2": 0.7912087912087912,
        "still_2_rate": 0.75
      }
    },
    "ablate_base": {
      "gemma4-31b-it": {
        "labels": {
          "0": 0,
          "1": 15,
          "2": 85
        },
        "n": 100,
        "ok": 100
      },
      "llama4-maverick-17b": {
        "labels": {
          "0": 0,
          "1": 9,
          "2": 91
        },
        "n": 100,
        "ok": 100
      }
    },
    "negative": {
      "gemma4-31b-it": {
        "false_positive_rate_label2": 0.0,
        "labels": {
          "0": 95,
          "1": 5,
          "2": 0
        },
        "n": 100,
        "ok": 100,
        "rate_label_at_least_1": 0.05
      },
      "llama4-maverick-17b": {
        "false_positive_rate_label2": 0.0,
        "labels": {
          "0": 91,
          "1": 9,
          "2": 0
        },
        "n": 100,
        "ok": 100,
        "rate_label_at_least_1": 0.09
      }
    }
  },
  "rubric_hash": "sha256:d0d5c5f5944b"
}
```

## eval/plus/probes/model_granite41-30b/summary.json

```json
{
  "base": "eval/preliminary_results",
  "modes": {
    "ablate": {
      "granite41-30b": {
        "control_2_rate": 0.35,
        "dropped_to_0_rate": 0.13,
        "labels": {
          "0": 13,
          "1": 63,
          "2": 24
        },
        "lowered_rate": 0.22,
        "mean_drop": 0.2,
        "mean_skills_removed": 6.66,
        "n": 100,
        "ok": 100,
        "paired_n": 100,
        "still_2_given_control_2": 0.6285714285714286,
        "still_2_rate": 0.24
      }
    },
    "ablate_base": {
      "granite41-30b": {
        "labels": {
          "0": 4,
          "1": 61,
          "2": 35
        },
        "n": 100,
        "ok": 100
      }
    },
    "negative": {
      "granite41-30b": {
        "false_positive_rate_label2": 0.0,
        "labels": {
          "0": 97,
          "1": 3,
          "2": 0
        },
        "n": 100,
        "ok": 100,
        "rate_label_at_least_1": 0.03
      }
    }
  },
  "rubric_hash": "sha256:87ecca1b14a7"
}
```

## eval/plus/probes/model_kimi-k3-1-pro/summary.json

```json
{
  "base": "eval/preliminary_results",
  "modes": {
    "ablate": {
      "kimi-k3-1-pro": {
        "control_2_rate": 0.8571428571428571,
        "dropped_to_0_rate": 0.05555555555555555,
        "labels": {
          "0": 3,
          "1": 36,
          "2": 15
        },
        "lowered_rate": 0.14285714285714285,
        "mean_drop": 0.14285714285714285,
        "mean_skills_removed": 6.833333333333333,
        "n": 100,
        "ok": 54,
        "paired_n": 14,
        "still_2_given_control_2": 0.8333333333333334,
        "still_2_rate": 0.2777777777777778
      }
    },
    "ablate_base": {
      "kimi-k3-1-pro": {
        "labels": {
          "0": 0,
          "1": 2,
          "2": 12
        },
        "n": 100,
        "ok": 14
      }
    },
    "negative": {
      "kimi-k3-1-pro": {
        "false_positive_rate_label2": 0.0,
        "labels": {
          "0": 96,
          "1": 4,
          "2": 0
        },
        "n": 100,
        "ok": 100,
        "rate_label_at_least_1": 0.04
      }
    }
  },
  "rubric_hash": "sha256:87ecca1b14a7"
}
```

## eval/plus/probes/model_mimo-v2-6-pro/summary.json

```json
{
  "base": "eval/preliminary_results",
  "modes": {
    "ablate": {
      "mimo-v2-6-pro": {
        "control_2_rate": 0.30612244897959184,
        "dropped_to_0_rate": 0.05102040816326531,
        "labels": {
          "0": 5,
          "1": 72,
          "2": 21
        },
        "lowered_rate": 0.12244897959183673,
        "mean_drop": 0.12244897959183673,
        "mean_skills_removed": 6.714285714285714,
        "n": 100,
        "ok": 98,
        "paired_n": 98,
        "still_2_given_control_2": 0.7,
        "still_2_rate": 0.21428571428571427
      }
    },
    "ablate_base": {
      "mimo-v2-6-pro": {
        "labels": {
          "0": 2,
          "1": 67,
          "2": 30
        },
        "n": 100,
        "ok": 99
      }
    },
    "negative": {
      "mimo-v2-6-pro": {
        "false_positive_rate_label2": 0.0,
        "labels": {
          "0": 96,
          "1": 4,
          "2": 0
        },
        "n": 100,
        "ok": 100,
        "rate_label_at_least_1": 0.04
      }
    }
  },
  "rubric_hash": "sha256:87ecca1b14a7"
}
```

## eval/plus/probes/substitution/pipeline_run_v7/summary.json

```json
{
  "artifacts_dir": "data/pipeline_run_v7",
  "b2_order": "grouped",
  "by_sub": {
    "AWS->Azure/Salesforce": {
      "B1+": {
        "far_overlap": 0.8699999999999999,
        "median_rank_drop": {
          "far": 0.40000000000000036,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.013333333333333338,
            0.09666666666666669
          ],
          "diff": 0.05333333333333334,
          "n": 30,
          "p": 0.028994201159768047
        },
        "near_overlap": 0.9233333333333333
      },
      "B2": {
        "far_overlap": 0.8399999999999999,
        "median_rank_drop": {
          "far": 0.75,
          "near": 0.75
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.1,
            0.02333333333333334
          ],
          "diff": -0.03666666666666665,
          "n": 30,
          "p": 0.3057388522295541
        },
        "near_overlap": 0.8033333333333331
      },
      "Full": {
        "far_overlap": 0.8099999999999999,
        "median_rank_drop": {
          "far": 1.0,
          "near": 1.0999999999999996
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.09000000000000001,
            0.006749999999998797
          ],
          "diff": -0.04000000000000001,
          "n": 30,
          "p": 0.16876624675064986
        },
        "near_overlap": 0.77
      }
    },
    "Angular->React/Tableau": {
      "B1+": {
        "far_overlap": 0.8333333333333334,
        "median_rank_drop": {
          "far": 0.6499999999999999,
          "near": 0.6999999999999997
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.03666666666666667,
            0.03666666666666667
          ],
          "diff": 3.7007434154171884e-18,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.8333333333333333
      },
      "B2": {
        "far_overlap": 0.8033333333333335,
        "median_rank_drop": {
          "far": 0.7999999999999998,
          "near": 0.6500000000000004
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.030000000000000016,
            0.06333333333333332
          ],
          "diff": 0.013333333333333327,
          "n": 30,
          "p": 0.7088582283543291
        },
        "near_overlap": 0.8166666666666665
      },
      "Full": {
        "far_overlap": 0.7633333333333335,
        "median_rank_drop": {
          "far": 1.4500000000000002,
          "near": 1.25
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.016666666666666677,
            0.11
          ],
          "diff": 0.04333333333333333,
          "n": 30,
          "p": 0.249750049990002
        },
        "near_overlap": 0.8066666666666665
      }
    },
    "Django->Flask/Jenkins": {
      "B1+": {
        "far_overlap": 0.8799999999999998,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.019999999999999997,
            0.09333333333333332
          ],
          "diff": 0.05333333333333333,
          "n": 30,
          "p": 0.016396720655868825
        },
        "near_overlap": 0.9333333333333332
      },
      "B2": {
        "far_overlap": 0.7233333333333332,
        "median_rank_drop": {
          "far": 1.6,
          "near": 0.25
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.11000000000000001,
            0.25
          ],
          "diff": 0.17666666666666664,
          "n": 30,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8999999999999998
      },
      "Full": {
        "far_overlap": 0.7733333333333331,
        "median_rank_drop": {
          "far": 0.7000000000000002,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.07,
            0.15999999999999998
          ],
          "diff": 0.11333333333333333,
          "n": 30,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8866666666666666
      }
    },
    "Docker->Kubernetes/AutoCAD": {
      "B1+": {
        "far_overlap": 0.89,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.0033333333333333435,
            0.08000000000000003
          ],
          "diff": 0.04000000000000001,
          "n": 30,
          "p": 0.08938212357528494
        },
        "near_overlap": 0.93
      },
      "B2": {
        "far_overlap": 0.88,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.25
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.02999999999999999,
            0.056666666666666685
          ],
          "diff": 0.010000000000000012,
          "n": 30,
          "p": 0.7766446710657868
        },
        "near_overlap": 0.89
      },
      "Full": {
        "far_overlap": 0.8533333333333332,
        "median_rank_drop": {
          "far": 0.5499999999999998,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.01666666666666667,
            0.1
          ],
          "diff": 0.05666666666666667,
          "n": 30,
          "p": 0.016796640671865627
        },
        "near_overlap": 0.9099999999999999
      }
    },
    "MySQL->PostgreSQL/Photoshop": {
      "B1+": {
        "far_overlap": 0.9166666666666666,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.04000000000000001,
            0.039999999999999994
          ],
          "diff": -0.003333333333333336,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.9133333333333334
      },
      "B2": {
        "far_overlap": 0.9199999999999997,
        "median_rank_drop": {
          "far": 0.09999999999999964,
          "near": 0.25
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.06333333333333332,
            0.006666666666666662
          ],
          "diff": -0.026666666666666665,
          "n": 30,
          "p": 0.20715856828634274
        },
        "near_overlap": 0.8933333333333333
      },
      "Full": {
        "far_overlap": 0.8699999999999999,
        "median_rank_drop": {
          "far": 0.1499999999999999,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.003333333333333331,
            0.07
          ],
          "diff": 0.033333333333333326,
          "n": 30,
          "p": 0.1341731653669266
        },
        "near_overlap": 0.9033333333333332
      }
    },
    "React->Vue.js/Java": {
      "B1+": {
        "far_overlap": 0.7433333333333334,
        "median_rank_drop": {
          "far": 2.0,
          "near": 1.3000000000000003
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.029999999999999995,
            0.0966666666666667
          ],
          "diff": 0.06333333333333337,
          "n": 30,
          "p": 0.002999400119976005
        },
        "near_overlap": 0.8066666666666665
      },
      "B2": {
        "far_overlap": 0.6233333333333333,
        "median_rank_drop": {
          "far": 3.8499999999999996,
          "near": 0.9000000000000004
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.1366666666666667,
            0.25000000000000006
          ],
          "diff": 0.19333333333333336,
          "n": 30,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8166666666666665
      },
      "Full": {
        "far_overlap": 0.5933333333333335,
        "median_rank_drop": {
          "far": 3.1500000000000004,
          "near": 0.9000000000000004
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.1499166666666667,
            0.29000000000000004
          ],
          "diff": 0.2166666666666667,
          "n": 30,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.81
      }
    }
  },
  "identity_cosine_min": 0.9999998807907104,
  "k": 10,
  "overall": {
    "ALL": {
      "B1+": {
        "far_overlap": 0.8555555555555555,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.2999999999999998
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.018888888888888893,
            0.05111111111111111
          ],
          "diff": 0.03444444444444445,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8900000000000001
      },
      "B2": {
        "far_overlap": 0.7983333333333335,
        "median_rank_drop": {
          "far": 0.7000000000000002,
          "near": 0.40000000000000036
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.029999999999999995,
            0.08166666666666668
          ],
          "diff": 0.05499999999999999,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8533333333333336
      },
      "Full": {
        "far_overlap": 0.7772222222222224,
        "median_rank_drop": {
          "far": 0.7999999999999998,
          "near": 0.40000000000000036
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.04611111111111112,
            0.09555555555555553
          ],
          "diff": 0.07055555555555555,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8477777777777779
      }
    }
  },
  "taxonomy_effect_full_minus_b2": {
    "ci": [
      -0.007777777777777781,
      0.03888888888888889
    ],
    "diff": 0.01555555555555555,
    "n": 180,
    "p": 0.20875824835032994
  }
}
```

## eval/plus/probes/substitution/v7_b2record/summary.json

```json
{
  "artifacts_dir": "artifacts_trial/v7_b2record",
  "b2_order": "record",
  "by_sub": {
    "AWS->Azure/Salesforce": {
      "B1+": {
        "far_overlap": 0.8699999999999999,
        "median_rank_drop": {
          "far": 0.40000000000000036,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.013333333333333338,
            0.09666666666666669
          ],
          "diff": 0.05333333333333334,
          "n": 30,
          "p": 0.028994201159768047
        },
        "near_overlap": 0.9233333333333333
      },
      "B2": {
        "far_overlap": 0.8066666666666666,
        "median_rank_drop": {
          "far": 0.75,
          "near": 1.1
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.056666666666666685,
            0.02333333333333333
          ],
          "diff": -0.01666666666666667,
          "n": 30,
          "p": 0.5342931413717257
        },
        "near_overlap": 0.7899999999999998
      },
      "Full": {
        "far_overlap": 0.8099999999999999,
        "median_rank_drop": {
          "far": 1.0,
          "near": 1.0999999999999996
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.09000000000000001,
            0.006749999999998797
          ],
          "diff": -0.04000000000000001,
          "n": 30,
          "p": 0.16876624675064986
        },
        "near_overlap": 0.77
      }
    },
    "Angular->React/Tableau": {
      "B1+": {
        "far_overlap": 0.8333333333333334,
        "median_rank_drop": {
          "far": 0.6499999999999999,
          "near": 0.6999999999999997
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.03666666666666667,
            0.03666666666666667
          ],
          "diff": 3.7007434154171884e-18,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.8333333333333333
      },
      "B2": {
        "far_overlap": 0.7999999999999999,
        "median_rank_drop": {
          "far": 0.9500000000000002,
          "near": 1.0499999999999998
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07666666666666666,
            0.010000000000000005
          ],
          "diff": -0.029999999999999992,
          "n": 30,
          "p": 0.2385522895420916
        },
        "near_overlap": 0.77
      },
      "Full": {
        "far_overlap": 0.7633333333333335,
        "median_rank_drop": {
          "far": 1.4500000000000002,
          "near": 1.25
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.016666666666666677,
            0.11
          ],
          "diff": 0.04333333333333333,
          "n": 30,
          "p": 0.249750049990002
        },
        "near_overlap": 0.8066666666666665
      }
    },
    "Django->Flask/Jenkins": {
      "B1+": {
        "far_overlap": 0.8799999999999998,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.019999999999999997,
            0.09333333333333332
          ],
          "diff": 0.05333333333333333,
          "n": 30,
          "p": 0.016396720655868825
        },
        "near_overlap": 0.9333333333333332
      },
      "B2": {
        "far_overlap": 0.8433333333333334,
        "median_rank_drop": {
          "far": 0.4500000000000002,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.006666666666666665,
            0.09000000000000001
          ],
          "diff": 0.046666666666666655,
          "n": 30,
          "p": 0.05338932213557288
        },
        "near_overlap": 0.89
      },
      "Full": {
        "far_overlap": 0.7733333333333331,
        "median_rank_drop": {
          "far": 0.7000000000000002,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.07,
            0.15999999999999998
          ],
          "diff": 0.11333333333333333,
          "n": 30,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8866666666666666
      }
    },
    "Docker->Kubernetes/AutoCAD": {
      "B1+": {
        "far_overlap": 0.89,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.0033333333333333435,
            0.08000000000000003
          ],
          "diff": 0.04000000000000001,
          "n": 30,
          "p": 0.08938212357528494
        },
        "near_overlap": 0.93
      },
      "B2": {
        "far_overlap": 0.8766666666666666,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.02,
            0.09666666666666666
          ],
          "diff": 0.05666666666666666,
          "n": 30,
          "p": 0.006798640271945611
        },
        "near_overlap": 0.9333333333333332
      },
      "Full": {
        "far_overlap": 0.8533333333333332,
        "median_rank_drop": {
          "far": 0.5499999999999998,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.01666666666666667,
            0.1
          ],
          "diff": 0.05666666666666667,
          "n": 30,
          "p": 0.016796640671865627
        },
        "near_overlap": 0.9099999999999999
      }
    },
    "MySQL->PostgreSQL/Photoshop": {
      "B1+": {
        "far_overlap": 0.9166666666666666,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.04000000000000001,
            0.039999999999999994
          ],
          "diff": -0.003333333333333336,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.9133333333333334
      },
      "B2": {
        "far_overlap": 0.9366666666666664,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.20000000000000018
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07333333333333332,
            -0.009999999999999998
          ],
          "diff": -0.039999999999999994,
          "n": 30,
          "p": 0.027794441111777646
        },
        "near_overlap": 0.8966666666666665
      },
      "Full": {
        "far_overlap": 0.8699999999999999,
        "median_rank_drop": {
          "far": 0.1499999999999999,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.003333333333333331,
            0.07
          ],
          "diff": 0.033333333333333326,
          "n": 30,
          "p": 0.1341731653669266
        },
        "near_overlap": 0.9033333333333332
      }
    },
    "React->Vue.js/Java": {
      "B1+": {
        "far_overlap": 0.7433333333333334,
        "median_rank_drop": {
          "far": 2.0,
          "near": 1.3000000000000003
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.029999999999999995,
            0.0966666666666667
          ],
          "diff": 0.06333333333333337,
          "n": 30,
          "p": 0.002999400119976005
        },
        "near_overlap": 0.8066666666666665
      },
      "B2": {
        "far_overlap": 0.7166666666666668,
        "median_rank_drop": {
          "far": 1.25,
          "near": 1.7000000000000002
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.02666666666666667,
            0.03666666666666666
          ],
          "diff": 0.006666666666666662,
          "n": 30,
          "p": 0.8518296340731853
        },
        "near_overlap": 0.7233333333333333
      },
      "Full": {
        "far_overlap": 0.5933333333333335,
        "median_rank_drop": {
          "far": 3.1500000000000004,
          "near": 0.9000000000000004
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.1499166666666667,
            0.29000000000000004
          ],
          "diff": 0.2166666666666667,
          "n": 30,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.81
      }
    }
  },
  "identity_cosine_min": 0.9999998807907104,
  "k": 10,
  "overall": {
    "ALL": {
      "B1+": {
        "far_overlap": 0.8555555555555555,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.2999999999999998
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.018888888888888893,
            0.05111111111111111
          ],
          "diff": 0.03444444444444445,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8900000000000001
      },
      "B2": {
        "far_overlap": 0.8300000000000002,
        "median_rank_drop": {
          "far": 0.5999999999999996,
          "near": 0.40000000000000036
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            -0.012777777777777782,
            0.02055555555555555
          ],
          "diff": 0.0038888888888888888,
          "n": 180,
          "p": 0.6980603879224155
        },
        "near_overlap": 0.833888888888889
      },
      "Full": {
        "far_overlap": 0.7772222222222224,
        "median_rank_drop": {
          "far": 0.7999999999999998,
          "near": 0.40000000000000036
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.04611111111111112,
            0.09555555555555553
          ],
          "diff": 0.07055555555555555,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8477777777777779
      }
    }
  },
  "taxonomy_effect_full_minus_b2": {
    "ci": [
      0.042222222222222223,
      0.09112499999999982
    ],
    "diff": 0.06666666666666667,
    "n": 180,
    "p": 0.0001999600079984003
  }
}
```

## eval/plus/probes/substitution/v7_ser_areas_first/summary.json

```json
{
  "artifacts_dir": "artifacts_trial/v7_ser_areas_first",
  "b2_order": "record",
  "by_sub": {
    "AWS->Azure/Salesforce": {
      "B1+": {
        "far_overlap": 0.8699999999999999,
        "median_rank_drop": {
          "far": 0.40000000000000036,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.013333333333333338,
            0.09666666666666669
          ],
          "diff": 0.05333333333333334,
          "n": 30,
          "p": 0.028994201159768047
        },
        "near_overlap": 0.9233333333333333
      },
      "B2": {
        "far_overlap": 0.8066666666666666,
        "median_rank_drop": {
          "far": 0.75,
          "near": 1.1
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.056666666666666685,
            0.02333333333333333
          ],
          "diff": -0.01666666666666667,
          "n": 30,
          "p": 0.5342931413717257
        },
        "near_overlap": 0.7899999999999998
      },
      "Full": {
        "far_overlap": 0.7933333333333333,
        "median_rank_drop": {
          "far": 0.9500000000000002,
          "near": 0.8500000000000001
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.053333333333333344,
            0.06999999999999999
          ],
          "diff": 0.006666666666666662,
          "n": 30,
          "p": 0.9192161567686463
        },
        "near_overlap": 0.8
      }
    },
    "Angular->React/Tableau": {
      "B1+": {
        "far_overlap": 0.8333333333333334,
        "median_rank_drop": {
          "far": 0.6499999999999999,
          "near": 0.6999999999999997
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.03666666666666667,
            0.03666666666666667
          ],
          "diff": 3.7007434154171884e-18,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.8333333333333333
      },
      "B2": {
        "far_overlap": 0.7999999999999999,
        "median_rank_drop": {
          "far": 0.9500000000000002,
          "near": 1.0499999999999998
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07666666666666666,
            0.010000000000000005
          ],
          "diff": -0.029999999999999992,
          "n": 30,
          "p": 0.2385522895420916
        },
        "near_overlap": 0.77
      },
      "Full": {
        "far_overlap": 0.76,
        "median_rank_drop": {
          "far": 1.4,
          "near": 1.6999999999999997
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.06333333333333331,
            0.07000000000000005
          ],
          "diff": 0.006666666666666684,
          "n": 30,
          "p": 0.9222155568886222
        },
        "near_overlap": 0.7666666666666667
      }
    },
    "Django->Flask/Jenkins": {
      "B1+": {
        "far_overlap": 0.8799999999999998,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.019999999999999997,
            0.09333333333333332
          ],
          "diff": 0.05333333333333333,
          "n": 30,
          "p": 0.016396720655868825
        },
        "near_overlap": 0.9333333333333332
      },
      "B2": {
        "far_overlap": 0.8433333333333334,
        "median_rank_drop": {
          "far": 0.4500000000000002,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.006666666666666665,
            0.09000000000000001
          ],
          "diff": 0.046666666666666655,
          "n": 30,
          "p": 0.05338932213557288
        },
        "near_overlap": 0.89
      },
      "Full": {
        "far_overlap": 0.8333333333333334,
        "median_rank_drop": {
          "far": 0.7999999999999998,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.07333333333333333,
            0.15666666666666668
          ],
          "diff": 0.11333333333333334,
          "n": 30,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.9466666666666667
      }
    },
    "Docker->Kubernetes/AutoCAD": {
      "B1+": {
        "far_overlap": 0.89,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.0033333333333333435,
            0.08000000000000003
          ],
          "diff": 0.04000000000000001,
          "n": 30,
          "p": 0.08938212357528494
        },
        "near_overlap": 0.93
      },
      "B2": {
        "far_overlap": 0.8766666666666666,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.02,
            0.09666666666666666
          ],
          "diff": 0.05666666666666666,
          "n": 30,
          "p": 0.006798640271945611
        },
        "near_overlap": 0.9333333333333332
      },
      "Full": {
        "far_overlap": 0.8133333333333332,
        "median_rank_drop": {
          "far": 0.8500000000000001,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.016666666666666677,
            0.1566666666666667
          ],
          "diff": 0.09000000000000001,
          "n": 30,
          "p": 0.02539492101579684
        },
        "near_overlap": 0.9033333333333332
      }
    },
    "MySQL->PostgreSQL/Photoshop": {
      "B1+": {
        "far_overlap": 0.9166666666666666,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.04000000000000001,
            0.039999999999999994
          ],
          "diff": -0.003333333333333336,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.9133333333333334
      },
      "B2": {
        "far_overlap": 0.9366666666666664,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.20000000000000018
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07333333333333332,
            -0.009999999999999998
          ],
          "diff": -0.039999999999999994,
          "n": 30,
          "p": 0.027794441111777646
        },
        "near_overlap": 0.8966666666666665
      },
      "Full": {
        "far_overlap": 0.8599999999999998,
        "median_rank_drop": {
          "far": 0.3500000000000001,
          "near": 0.04999999999999982
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.023333333333333327,
            0.11333333333333333
          ],
          "diff": 0.06666666666666665,
          "n": 30,
          "p": 0.008598280343931213
        },
        "near_overlap": 0.9266666666666664
      }
    },
    "React->Vue.js/Java": {
      "B1+": {
        "far_overlap": 0.7433333333333334,
        "median_rank_drop": {
          "far": 2.0,
          "near": 1.3000000000000003
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.029999999999999995,
            0.0966666666666667
          ],
          "diff": 0.06333333333333337,
          "n": 30,
          "p": 0.002999400119976005
        },
        "near_overlap": 0.8066666666666665
      },
      "B2": {
        "far_overlap": 0.7166666666666668,
        "median_rank_drop": {
          "far": 1.25,
          "near": 1.7000000000000002
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.02666666666666667,
            0.03666666666666666
          ],
          "diff": 0.006666666666666662,
          "n": 30,
          "p": 0.8518296340731853
        },
        "near_overlap": 0.7233333333333333
      },
      "Full": {
        "far_overlap": 0.7266666666666666,
        "median_rank_drop": {
          "far": 1.85,
          "near": 1.6999999999999997
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.05,
            0.05333333333333334
          ],
          "diff": 7.401486830834377e-18,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.7266666666666667
      }
    }
  },
  "identity_cosine_min": 0.9999998807907104,
  "k": 10,
  "overall": {
    "ALL": {
      "B1+": {
        "far_overlap": 0.8555555555555555,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.2999999999999998
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.018888888888888893,
            0.05111111111111111
          ],
          "diff": 0.03444444444444445,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8900000000000001
      },
      "B2": {
        "far_overlap": 0.8300000000000002,
        "median_rank_drop": {
          "far": 0.5999999999999996,
          "near": 0.40000000000000036
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            -0.012777777777777782,
            0.02055555555555555
          ],
          "diff": 0.0038888888888888888,
          "n": 180,
          "p": 0.6980603879224155
        },
        "near_overlap": 0.833888888888889
      },
      "Full": {
        "far_overlap": 0.7977777777777777,
        "median_rank_drop": {
          "far": 0.9000000000000004,
          "near": 0.25
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.023333333333333338,
            0.07168055555555537
          ],
          "diff": 0.04722222222222222,
          "n": 180,
          "p": 0.0003999200159968006
        },
        "near_overlap": 0.8450000000000001
      }
    }
  },
  "taxonomy_effect_full_minus_b2": {
    "ci": [
      0.018888888888888893,
      0.06722222222222222
    ],
    "diff": 0.043333333333333335,
    "n": 180,
    "p": 0.0011997600479904018
  }
}
```

## eval/plus/probes/substitution/v7_ser_expand/summary.json

```json
{
  "artifacts_dir": "artifacts_trial/v7_ser_expand",
  "b2_order": "record",
  "by_sub": {
    "AWS->Azure/Salesforce": {
      "B1+": {
        "far_overlap": 0.8699999999999999,
        "median_rank_drop": {
          "far": 0.40000000000000036,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.013333333333333338,
            0.09666666666666669
          ],
          "diff": 0.05333333333333334,
          "n": 30,
          "p": 0.028994201159768047
        },
        "near_overlap": 0.9233333333333333
      },
      "B2": {
        "far_overlap": 0.8066666666666666,
        "median_rank_drop": {
          "far": 0.75,
          "near": 1.1
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.056666666666666685,
            0.02333333333333333
          ],
          "diff": -0.01666666666666667,
          "n": 30,
          "p": 0.5342931413717257
        },
        "near_overlap": 0.7899999999999998
      },
      "Full": {
        "far_overlap": 0.7666666666666667,
        "median_rank_drop": {
          "far": 0.8500000000000001,
          "near": 0.75
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.016666666666666646,
            0.11333333333333334
          ],
          "diff": 0.06666666666666667,
          "n": 30,
          "p": 0.02399520095980804
        },
        "near_overlap": 0.8333333333333333
      }
    },
    "Angular->React/Tableau": {
      "B1+": {
        "far_overlap": 0.8333333333333334,
        "median_rank_drop": {
          "far": 0.6499999999999999,
          "near": 0.6999999999999997
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.03666666666666667,
            0.03666666666666667
          ],
          "diff": 3.7007434154171884e-18,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.8333333333333333
      },
      "B2": {
        "far_overlap": 0.7999999999999999,
        "median_rank_drop": {
          "far": 0.9500000000000002,
          "near": 1.0499999999999998
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07666666666666666,
            0.010000000000000005
          ],
          "diff": -0.029999999999999992,
          "n": 30,
          "p": 0.2385522895420916
        },
        "near_overlap": 0.77
      },
      "Full": {
        "far_overlap": 0.8033333333333331,
        "median_rank_drop": {
          "far": 0.5500000000000003,
          "near": 0.2999999999999998
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.04666666666666666,
            0.05
          ],
          "diff": 0.0033333333333333288,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.8066666666666666
      }
    },
    "Django->Flask/Jenkins": {
      "B1+": {
        "far_overlap": 0.8799999999999998,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.019999999999999997,
            0.09333333333333332
          ],
          "diff": 0.05333333333333333,
          "n": 30,
          "p": 0.016396720655868825
        },
        "near_overlap": 0.9333333333333332
      },
      "B2": {
        "far_overlap": 0.8433333333333334,
        "median_rank_drop": {
          "far": 0.4500000000000002,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.006666666666666665,
            0.09000000000000001
          ],
          "diff": 0.046666666666666655,
          "n": 30,
          "p": 0.05338932213557288
        },
        "near_overlap": 0.89
      },
      "Full": {
        "far_overlap": 0.8466666666666668,
        "median_rank_drop": {
          "far": 0.6499999999999999,
          "near": 0.20000000000000018
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -3.7007434154171884e-18,
            0.07666666666666667
          ],
          "diff": 0.03666666666666667,
          "n": 30,
          "p": 0.11237752449510098
        },
        "near_overlap": 0.8833333333333332
      }
    },
    "Docker->Kubernetes/AutoCAD": {
      "B1+": {
        "far_overlap": 0.89,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.0033333333333333435,
            0.08000000000000003
          ],
          "diff": 0.04000000000000001,
          "n": 30,
          "p": 0.08938212357528494
        },
        "near_overlap": 0.93
      },
      "B2": {
        "far_overlap": 0.8766666666666666,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.02,
            0.09666666666666666
          ],
          "diff": 0.05666666666666666,
          "n": 30,
          "p": 0.006798640271945611
        },
        "near_overlap": 0.9333333333333332
      },
      "Full": {
        "far_overlap": 0.8433333333333333,
        "median_rank_drop": {
          "far": 0.40000000000000036,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.02,
            0.12333333333333335
          ],
          "diff": 0.07333333333333333,
          "n": 30,
          "p": 0.013397320535892822
        },
        "near_overlap": 0.9166666666666665
      }
    },
    "MySQL->PostgreSQL/Photoshop": {
      "B1+": {
        "far_overlap": 0.9166666666666666,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.04000000000000001,
            0.039999999999999994
          ],
          "diff": -0.003333333333333336,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.9133333333333334
      },
      "B2": {
        "far_overlap": 0.9366666666666664,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.20000000000000018
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07333333333333332,
            -0.009999999999999998
          ],
          "diff": -0.039999999999999994,
          "n": 30,
          "p": 0.027794441111777646
        },
        "near_overlap": 0.8966666666666665
      },
      "Full": {
        "far_overlap": 0.89,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.013333333333333324,
            0.07333333333333335
          ],
          "diff": 0.030000000000000006,
          "n": 30,
          "p": 0.2509498100379924
        },
        "near_overlap": 0.9199999999999999
      }
    },
    "React->Vue.js/Java": {
      "B1+": {
        "far_overlap": 0.7433333333333334,
        "median_rank_drop": {
          "far": 2.0,
          "near": 1.3000000000000003
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.029999999999999995,
            0.0966666666666667
          ],
          "diff": 0.06333333333333337,
          "n": 30,
          "p": 0.002999400119976005
        },
        "near_overlap": 0.8066666666666665
      },
      "B2": {
        "far_overlap": 0.7166666666666668,
        "median_rank_drop": {
          "far": 1.25,
          "near": 1.7000000000000002
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.02666666666666667,
            0.03666666666666666
          ],
          "diff": 0.006666666666666662,
          "n": 30,
          "p": 0.8518296340731853
        },
        "near_overlap": 0.7233333333333333
      },
      "Full": {
        "far_overlap": 0.7166666666666667,
        "median_rank_drop": {
          "far": 1.75,
          "near": 1.75
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.023333333333333352,
            0.07333333333333333
          ],
          "diff": 0.02333333333333333,
          "n": 30,
          "p": 0.45810837832433515
        },
        "near_overlap": 0.74
      }
    }
  },
  "identity_cosine_min": 0.9999998807907104,
  "k": 10,
  "overall": {
    "ALL": {
      "B1+": {
        "far_overlap": 0.8555555555555555,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.2999999999999998
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.018888888888888893,
            0.05111111111111111
          ],
          "diff": 0.03444444444444445,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8900000000000001
      },
      "B2": {
        "far_overlap": 0.8300000000000002,
        "median_rank_drop": {
          "far": 0.5999999999999996,
          "near": 0.40000000000000036
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            -0.012777777777777782,
            0.02055555555555555
          ],
          "diff": 0.0038888888888888888,
          "n": 180,
          "p": 0.6980603879224155
        },
        "near_overlap": 0.833888888888889
      },
      "Full": {
        "far_overlap": 0.8111111111111111,
        "median_rank_drop": {
          "far": 0.5999999999999996,
          "near": 0.2999999999999998
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.01998611111111111,
            0.05944444444444444
          ],
          "diff": 0.03888888888888889,
          "n": 180,
          "p": 0.0003999200159968006
        },
        "near_overlap": 0.85
      }
    }
  },
  "taxonomy_effect_full_minus_b2": {
    "ci": [
      0.01333333333333334,
      0.056666666666666664
    ],
    "diff": 0.034999999999999996,
    "n": 180,
    "p": 0.002999400119976005
  }
}
```

## eval/plus/probes/substitution/v7_ser_no_other/summary.json

```json
{
  "artifacts_dir": "artifacts_trial/v7_ser_no_other",
  "b2_order": "record",
  "by_sub": {
    "AWS->Azure/Salesforce": {
      "B1+": {
        "far_overlap": 0.8699999999999999,
        "median_rank_drop": {
          "far": 0.40000000000000036,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.013333333333333338,
            0.09666666666666669
          ],
          "diff": 0.05333333333333334,
          "n": 30,
          "p": 0.028994201159768047
        },
        "near_overlap": 0.9233333333333333
      },
      "B2": {
        "far_overlap": 0.8066666666666666,
        "median_rank_drop": {
          "far": 0.75,
          "near": 1.1
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.056666666666666685,
            0.02333333333333333
          ],
          "diff": -0.01666666666666667,
          "n": 30,
          "p": 0.5342931413717257
        },
        "near_overlap": 0.7899999999999998
      },
      "Full": {
        "far_overlap": 0.7699999999999999,
        "median_rank_drop": {
          "far": 1.0499999999999998,
          "near": 1.0999999999999996
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.05666666666666667,
            0.046666666666666676
          ],
          "diff": -0.0033333333333333327,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.7666666666666665
      }
    },
    "Angular->React/Tableau": {
      "B1+": {
        "far_overlap": 0.8333333333333334,
        "median_rank_drop": {
          "far": 0.6499999999999999,
          "near": 0.6999999999999997
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.03666666666666667,
            0.03666666666666667
          ],
          "diff": 3.7007434154171884e-18,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.8333333333333333
      },
      "B2": {
        "far_overlap": 0.7999999999999999,
        "median_rank_drop": {
          "far": 0.9500000000000002,
          "near": 1.0499999999999998
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07666666666666666,
            0.010000000000000005
          ],
          "diff": -0.029999999999999992,
          "n": 30,
          "p": 0.2385522895420916
        },
        "near_overlap": 0.77
      },
      "Full": {
        "far_overlap": 0.7966666666666667,
        "median_rank_drop": {
          "far": 0.9499999999999997,
          "near": 0.7999999999999998
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.06666666666666668,
            0.09000000000000001
          ],
          "diff": 0.009999999999999998,
          "n": 30,
          "p": 0.8702259548090382
        },
        "near_overlap": 0.8066666666666665
      }
    },
    "Django->Flask/Jenkins": {
      "B1+": {
        "far_overlap": 0.8799999999999998,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.019999999999999997,
            0.09333333333333332
          ],
          "diff": 0.05333333333333333,
          "n": 30,
          "p": 0.016396720655868825
        },
        "near_overlap": 0.9333333333333332
      },
      "B2": {
        "far_overlap": 0.8433333333333334,
        "median_rank_drop": {
          "far": 0.4500000000000002,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.006666666666666665,
            0.09000000000000001
          ],
          "diff": 0.046666666666666655,
          "n": 30,
          "p": 0.05338932213557288
        },
        "near_overlap": 0.89
      },
      "Full": {
        "far_overlap": 0.7666666666666667,
        "median_rank_drop": {
          "far": 1.0499999999999998,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.08666666666666666,
            0.18333333333333332
          ],
          "diff": 0.13333333333333333,
          "n": 30,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.9
      }
    },
    "Docker->Kubernetes/AutoCAD": {
      "B1+": {
        "far_overlap": 0.89,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.0033333333333333435,
            0.08000000000000003
          ],
          "diff": 0.04000000000000001,
          "n": 30,
          "p": 0.08938212357528494
        },
        "near_overlap": 0.93
      },
      "B2": {
        "far_overlap": 0.8766666666666666,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.02,
            0.09666666666666666
          ],
          "diff": 0.05666666666666666,
          "n": 30,
          "p": 0.006798640271945611
        },
        "near_overlap": 0.9333333333333332
      },
      "Full": {
        "far_overlap": 0.88,
        "median_rank_drop": {
          "far": 0.4500000000000002,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.006666666666666662,
            0.07666666666666666
          ],
          "diff": 0.03333333333333333,
          "n": 30,
          "p": 0.17596480703859227
        },
        "near_overlap": 0.9133333333333334
      }
    },
    "MySQL->PostgreSQL/Photoshop": {
      "B1+": {
        "far_overlap": 0.9166666666666666,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.04000000000000001,
            0.039999999999999994
          ],
          "diff": -0.003333333333333336,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.9133333333333334
      },
      "B2": {
        "far_overlap": 0.9366666666666664,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.20000000000000018
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07333333333333332,
            -0.009999999999999998
          ],
          "diff": -0.039999999999999994,
          "n": 30,
          "p": 0.027794441111777646
        },
        "near_overlap": 0.8966666666666665
      },
      "Full": {
        "far_overlap": 0.8733333333333332,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.20000000000000018
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.026666666666666655,
            0.046666666666666676
          ],
          "diff": 0.010000000000000007,
          "n": 30,
          "p": 0.7318536292741452
        },
        "near_overlap": 0.8833333333333333
      }
    },
    "React->Vue.js/Java": {
      "B1+": {
        "far_overlap": 0.7433333333333334,
        "median_rank_drop": {
          "far": 2.0,
          "near": 1.3000000000000003
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.029999999999999995,
            0.0966666666666667
          ],
          "diff": 0.06333333333333337,
          "n": 30,
          "p": 0.002999400119976005
        },
        "near_overlap": 0.8066666666666665
      },
      "B2": {
        "far_overlap": 0.7166666666666668,
        "median_rank_drop": {
          "far": 1.25,
          "near": 1.7000000000000002
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.02666666666666667,
            0.03666666666666666
          ],
          "diff": 0.006666666666666662,
          "n": 30,
          "p": 0.8518296340731853
        },
        "near_overlap": 0.7233333333333333
      },
      "Full": {
        "far_overlap": 0.61,
        "median_rank_drop": {
          "far": 2.95,
          "near": 1.2000000000000002
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.12666666666666668,
            0.28
          ],
          "diff": 0.19999999999999998,
          "n": 30,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8099999999999999
      }
    }
  },
  "identity_cosine_min": 0.9999998807907104,
  "k": 10,
  "overall": {
    "ALL": {
      "B1+": {
        "far_overlap": 0.8555555555555555,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.2999999999999998
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.018888888888888893,
            0.05111111111111111
          ],
          "diff": 0.03444444444444445,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8900000000000001
      },
      "B2": {
        "far_overlap": 0.8300000000000002,
        "median_rank_drop": {
          "far": 0.5999999999999996,
          "near": 0.40000000000000036
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            -0.012777777777777782,
            0.02055555555555555
          ],
          "diff": 0.0038888888888888888,
          "n": 180,
          "p": 0.6980603879224155
        },
        "near_overlap": 0.833888888888889
      },
      "Full": {
        "far_overlap": 0.782777777777778,
        "median_rank_drop": {
          "far": 0.7999999999999998,
          "near": 0.40000000000000036
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.037777777777777785,
            0.0911111111111111
          ],
          "diff": 0.06388888888888888,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8466666666666669
      }
    }
  },
  "taxonomy_effect_full_minus_b2": {
    "ci": [
      0.03333333333333334,
      0.08666666666666667
    ],
    "diff": 0.060000000000000005,
    "n": 180,
    "p": 0.0001999600079984003
  }
}
```

## eval/plus/probes/substitution/v7_ser_summary/summary.json

```json
{
  "artifacts_dir": "artifacts_trial/v7_ser_summary",
  "b2_order": "record",
  "by_sub": {
    "AWS->Azure/Salesforce": {
      "B1+": {
        "far_overlap": 0.8699999999999999,
        "median_rank_drop": {
          "far": 0.40000000000000036,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.013333333333333338,
            0.09666666666666669
          ],
          "diff": 0.05333333333333334,
          "n": 30,
          "p": 0.028994201159768047
        },
        "near_overlap": 0.9233333333333333
      },
      "B2": {
        "far_overlap": 0.8066666666666666,
        "median_rank_drop": {
          "far": 0.75,
          "near": 1.1
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.056666666666666685,
            0.02333333333333333
          ],
          "diff": -0.01666666666666667,
          "n": 30,
          "p": 0.5342931413717257
        },
        "near_overlap": 0.7899999999999998
      },
      "Full": {
        "far_overlap": 0.7666666666666665,
        "median_rank_drop": {
          "far": 0.9000000000000004,
          "near": 1.4499999999999997
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.04666666666666666,
            0.04333333333333333
          ],
          "diff": -0.0033333333333333383,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.7633333333333332
      }
    },
    "Angular->React/Tableau": {
      "B1+": {
        "far_overlap": 0.8333333333333334,
        "median_rank_drop": {
          "far": 0.6499999999999999,
          "near": 0.6999999999999997
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.03666666666666667,
            0.03666666666666667
          ],
          "diff": 3.7007434154171884e-18,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.8333333333333333
      },
      "B2": {
        "far_overlap": 0.7999999999999999,
        "median_rank_drop": {
          "far": 0.9500000000000002,
          "near": 1.0499999999999998
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07666666666666666,
            0.010000000000000005
          ],
          "diff": -0.029999999999999992,
          "n": 30,
          "p": 0.2385522895420916
        },
        "near_overlap": 0.77
      },
      "Full": {
        "far_overlap": 0.7833333333333333,
        "median_rank_drop": {
          "far": 1.0499999999999998,
          "near": 1.4
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07000000000000002,
            0.03666666666666667
          ],
          "diff": -0.016666666666666673,
          "n": 30,
          "p": 0.6444711057788443
        },
        "near_overlap": 0.7666666666666665
      }
    },
    "Django->Flask/Jenkins": {
      "B1+": {
        "far_overlap": 0.8799999999999998,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.019999999999999997,
            0.09333333333333332
          ],
          "diff": 0.05333333333333333,
          "n": 30,
          "p": 0.016396720655868825
        },
        "near_overlap": 0.9333333333333332
      },
      "B2": {
        "far_overlap": 0.8433333333333334,
        "median_rank_drop": {
          "far": 0.4500000000000002,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.006666666666666665,
            0.09000000000000001
          ],
          "diff": 0.046666666666666655,
          "n": 30,
          "p": 0.05338932213557288
        },
        "near_overlap": 0.89
      },
      "Full": {
        "far_overlap": 0.8399999999999999,
        "median_rank_drop": {
          "far": 0.40000000000000036,
          "near": 0.09999999999999964
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.033333333333333326,
            0.11333333333333333
          ],
          "diff": 0.07,
          "n": 30,
          "p": 0.002999400119976005
        },
        "near_overlap": 0.9099999999999999
      }
    },
    "Docker->Kubernetes/AutoCAD": {
      "B1+": {
        "far_overlap": 0.89,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.1499999999999999
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.0033333333333333435,
            0.08000000000000003
          ],
          "diff": 0.04000000000000001,
          "n": 30,
          "p": 0.08938212357528494
        },
        "near_overlap": 0.93
      },
      "B2": {
        "far_overlap": 0.8766666666666666,
        "median_rank_drop": {
          "far": 0.20000000000000018,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.02,
            0.09666666666666666
          ],
          "diff": 0.05666666666666666,
          "n": 30,
          "p": 0.006798640271945611
        },
        "near_overlap": 0.9333333333333332
      },
      "Full": {
        "far_overlap": 0.8299999999999998,
        "median_rank_drop": {
          "far": 0.7000000000000002,
          "near": 0.20000000000000018
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.04666666666666666,
            0.10000000000000002
          ],
          "diff": 0.07333333333333332,
          "n": 30,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.9033333333333332
      }
    },
    "MySQL->PostgreSQL/Photoshop": {
      "B1+": {
        "far_overlap": 0.9166666666666666,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.0
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.04000000000000001,
            0.039999999999999994
          ],
          "diff": -0.003333333333333336,
          "n": 30,
          "p": 1.0
        },
        "near_overlap": 0.9133333333333334
      },
      "B2": {
        "far_overlap": 0.9366666666666664,
        "median_rank_drop": {
          "far": 0.0,
          "near": 0.20000000000000018
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.07333333333333332,
            -0.009999999999999998
          ],
          "diff": -0.039999999999999994,
          "n": 30,
          "p": 0.027794441111777646
        },
        "near_overlap": 0.8966666666666665
      },
      "Full": {
        "far_overlap": 0.8866666666666666,
        "median_rank_drop": {
          "far": 0.1499999999999999,
          "near": 0.04999999999999982
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.01666666666666667,
            0.08333333333333334
          ],
          "diff": 0.05000000000000002,
          "n": 30,
          "p": 0.009798040391921616
        },
        "near_overlap": 0.9366666666666664
      }
    },
    "React->Vue.js/Java": {
      "B1+": {
        "far_overlap": 0.7433333333333334,
        "median_rank_drop": {
          "far": 2.0,
          "near": 1.3000000000000003
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.029999999999999995,
            0.0966666666666667
          ],
          "diff": 0.06333333333333337,
          "n": 30,
          "p": 0.002999400119976005
        },
        "near_overlap": 0.8066666666666665
      },
      "B2": {
        "far_overlap": 0.7166666666666668,
        "median_rank_drop": {
          "far": 1.25,
          "near": 1.7000000000000002
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            -0.02666666666666667,
            0.03666666666666666
          ],
          "diff": 0.006666666666666662,
          "n": 30,
          "p": 0.8518296340731853
        },
        "near_overlap": 0.7233333333333333
      },
      "Full": {
        "far_overlap": 0.6833333333333332,
        "median_rank_drop": {
          "far": 3.1500000000000004,
          "near": 2.1
        },
        "n": 30,
        "near_minus_far": {
          "ci": [
            0.009999999999999988,
            0.08
          ],
          "diff": 0.04333333333333334,
          "n": 30,
          "p": 0.038592281543691265
        },
        "near_overlap": 0.7266666666666668
      }
    }
  },
  "identity_cosine_min": 0.9999998807907104,
  "k": 10,
  "overall": {
    "ALL": {
      "B1+": {
        "far_overlap": 0.8555555555555555,
        "median_rank_drop": {
          "far": 0.5,
          "near": 0.2999999999999998
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.018888888888888893,
            0.05111111111111111
          ],
          "diff": 0.03444444444444445,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8900000000000001
      },
      "B2": {
        "far_overlap": 0.8300000000000002,
        "median_rank_drop": {
          "far": 0.5999999999999996,
          "near": 0.40000000000000036
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            -0.012777777777777782,
            0.02055555555555555
          ],
          "diff": 0.0038888888888888888,
          "n": 180,
          "p": 0.6980603879224155
        },
        "near_overlap": 0.833888888888889
      },
      "Full": {
        "far_overlap": 0.7983333333333335,
        "median_rank_drop": {
          "far": 0.7000000000000002,
          "near": 0.2999999999999998
        },
        "n": 180,
        "near_minus_far": {
          "ci": [
            0.019444444444444438,
            0.05388888888888888
          ],
          "diff": 0.03611111111111111,
          "n": 180,
          "p": 0.0001999600079984003
        },
        "near_overlap": 0.8344444444444444
      }
    }
  },
  "taxonomy_effect_full_minus_b2": {
    "ci": [
      0.013874999999999995,
      0.05111111111111111
    ],
    "diff": 0.032222222222222215,
    "n": 180,
    "p": 0.0009998000399920016
  }
}
```

## eval/plus/probes/explanations/summary.json

```json
{
  "auto_by_quality": {
    "good": 1.0,
    "weak": 1.0
  },
  "auto_hallucination_rate": 1.0,
  "explanations": 40,
  "rater_agreement": {
    "exact": 0.85,
    "kappa_quadratic": 0.6551724137931034,
    "models": [
      "gemma4-31b-it",
      "llama4-maverick-17b"
    ],
    "n": 40,
    "within_one": 0.925
  },
  "raters": {
    "gemma4-31b-it": {
      "by_quality": {
        "good": {
          "hallucination_rate": 0.1,
          "mean_faithfulness": 4.7,
          "mentions_gaps_rate": 0.65,
          "n": 20
        },
        "weak": {
          "hallucination_rate": 0.2,
          "mean_faithfulness": 4.6,
          "mentions_gaps_rate": 0.35,
          "n": 20
        }
      },
      "distribution": {
        "1": 1,
        "2": 0,
        "3": 5,
        "4": 0,
        "5": 34
      },
      "hallucination_rate": 0.15,
      "mean_faithfulness": 4.65,
      "n": 40
    },
    "llama4-maverick-17b": {
      "by_quality": {
        "good": {
          "hallucination_rate": 0.05,
          "mean_faithfulness": 4.85,
          "mentions_gaps_rate": 0.7,
          "n": 20
        },
        "weak": {
          "hallucination_rate": 0.1,
          "mean_faithfulness": 4.9,
          "mentions_gaps_rate": 0.4,
          "n": 20
        }
      },
      "distribution": {
        "1": 0,
        "2": 1,
        "3": 0,
        "4": 2,
        "5": 37
      },
      "hallucination_rate": 0.075,
      "mean_faithfulness": 4.875,
      "n": 40
    }
  }
}
```
