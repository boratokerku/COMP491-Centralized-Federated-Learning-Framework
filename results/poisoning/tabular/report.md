# Comparison: tabular

Settings: `{"seeds": [42, 43, 44], "rounds": null, "strategies": ["fedavg", "fedadam", "fednova", "fedmedian"], "server_lr": 0.01, "fednova_norm": "harmonic", "scales": [1.0, 5.0], "attacker": "client_3", "alpha": 0.3}`

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---|---|---|---|
| `fedavg_iid_none` | 0.516 ± 0.003 | 0.809 ± 0.001 | 0.480 ± 0.005 | 0.870 ± 0.003 |
| `fedavg_iid_label_flip` | 0.465 ± 0.018 | 0.799 ± 0.002 | 0.445 ± 0.013 | 0.829 ± 0.018 |
| `fedavg_iid_sign_flip_x1` | 0.503 ± 0.011 | 0.798 ± 0.001 | 0.456 ± 0.002 | 0.863 ± 0.009 |
| `fedavg_iid_sign_flip_x5` | 0.082 ± 0.004 | 0.271 ± 0.013 | 0.087 ± 0.004 | 0.380 ± 0.188 |
| `fedavg_label_skew_none` | 0.476 ± 0.003 | 0.787 ± 0.001 | 0.428 ± 0.008 | 0.882 ± 0.006 |
| `fedavg_label_skew_label_flip` | 0.137 ± 0.007 | 0.266 ± 0.052 | 0.073 ± 0.006 | 0.133 ± 0.019 |
| `fedavg_label_skew_sign_flip_x1` | 0.202 ± 0.000 | 0.500 ± 0.000 | 0.113 ± 0.000 | 0.113 ± 0.000 |
| `fedavg_label_skew_sign_flip_x5` | 0.227 ± 0.077 | 0.551 ± 0.152 | 0.137 ± 0.053 | 0.322 ± 0.260 |
| `fedadam_iid_none` | 0.515 ± 0.001 | 0.806 ± 0.000 | 0.479 ± 0.001 | 0.872 ± 0.002 |
| `fedadam_iid_label_flip` | 0.482 ± 0.013 | 0.805 ± 0.002 | 0.468 ± 0.006 | 0.839 ± 0.011 |
| `fedadam_iid_sign_flip_x1` | 0.496 ± 0.001 | 0.797 ± 0.001 | 0.459 ± 0.001 | 0.858 ± 0.001 |
| `fedadam_iid_sign_flip_x5` | 0.167 ± 0.061 | 0.415 ± 0.147 | 0.099 ± 0.024 | 0.144 ± 0.055 |
| `fedadam_label_skew_none` | 0.466 ± 0.017 | 0.790 ± 0.001 | 0.450 ± 0.005 | 0.842 ± 0.018 |
| `fedadam_label_skew_label_flip` | 0.107 ± 0.014 | 0.216 ± 0.003 | 0.068 ± 0.000 | 0.145 ± 0.032 |
| `fedadam_label_skew_sign_flip_x1` | 0.202 ± 0.000 | 0.500 ± 0.000 | 0.113 ± 0.000 | 0.113 ± 0.000 |
| `fedadam_label_skew_sign_flip_x5` | 0.187 ± 0.028 | 0.455 ± 0.078 | 0.105 ± 0.014 | 0.112 ± 0.001 |
| `fednova_iid_none` | 0.516 ± 0.003 | 0.809 ± 0.001 | 0.481 ± 0.006 | 0.870 ± 0.003 |
| `fednova_iid_label_flip` | 0.465 ± 0.018 | 0.799 ± 0.002 | 0.445 ± 0.013 | 0.829 ± 0.018 |
| `fednova_iid_sign_flip_x1` | 0.504 ± 0.012 | 0.798 ± 0.001 | 0.457 ± 0.003 | 0.863 ± 0.010 |
| `fednova_iid_sign_flip_x5` | 0.082 ± 0.003 | 0.271 ± 0.014 | 0.086 ± 0.003 | 0.380 ± 0.189 |
| `fednova_label_skew_none` | 0.503 ± 0.003 | 0.801 ± 0.000 | 0.466 ± 0.002 | 0.866 ± 0.004 |
| `fednova_label_skew_label_flip` | 0.327 ± 0.047 | 0.774 ± 0.018 | 0.427 ± 0.027 | 0.645 ± 0.088 |
| `fednova_label_skew_sign_flip_x1` | 0.334 ± 0.008 | 0.784 ± 0.001 | 0.433 ± 0.008 | 0.659 ± 0.022 |
| `fednova_label_skew_sign_flip_x5` | 0.202 ± 0.000 | 0.574 ± 0.130 | 0.146 ± 0.058 | 0.113 ± 0.000 |
| `fedmedian_iid_none` | 0.516 ± 0.002 | 0.809 ± 0.001 | 0.480 ± 0.003 | 0.869 ± 0.002 |
| `fedmedian_iid_label_flip` | 0.494 ± 0.011 | 0.805 ± 0.001 | 0.464 ± 0.004 | 0.851 ± 0.009 |
| `fedmedian_iid_sign_flip_x1` | 0.506 ± 0.009 | 0.799 ± 0.001 | 0.463 ± 0.003 | 0.862 ± 0.007 |
| `fedmedian_iid_sign_flip_x5` | 0.503 ± 0.011 | 0.800 ± 0.001 | 0.464 ± 0.002 | 0.863 ± 0.009 |
| `fedmedian_label_skew_none` | 0.501 ± 0.002 | 0.804 ± 0.001 | 0.469 ± 0.002 | 0.859 ± 0.004 |
| `fedmedian_label_skew_label_flip` | 0.470 ± 0.015 | 0.800 ± 0.002 | 0.459 ± 0.005 | 0.833 ± 0.012 |
| `fedmedian_label_skew_sign_flip_x1` | 0.444 ± 0.017 | 0.797 ± 0.001 | 0.457 ± 0.001 | 0.811 ± 0.018 |
| `fedmedian_label_skew_sign_flip_x5` | 0.448 ± 0.011 | 0.796 ± 0.001 | 0.457 ± 0.002 | 0.816 ± 0.013 |
