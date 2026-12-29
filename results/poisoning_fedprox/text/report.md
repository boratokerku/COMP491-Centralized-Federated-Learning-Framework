# Comparison: text

Settings: `{"seeds": [42, 43, 44], "rounds": null, "strategies": ["fedavg", "fedprox"], "mu": 0.5, "server_lr": 0.03, "fednova_norm": null, "scales": [1.0, 5.0], "attacker": "client_3", "alpha": 0.3}`

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---|---|---|---|
| `fedavg_iid_none` | 0.926 ± 0.008 | 0.990 ± 0.003 | 0.967 ± 0.012 | 0.981 ± 0.002 |
| `fedavg_iid_label_flip` | 0.852 ± 0.020 | 0.982 ± 0.006 | 0.948 ± 0.015 | 0.960 ± 0.005 |
| `fedavg_iid_sign_flip_x1` | 0.631 ± 0.005 | 0.892 ± 0.016 | 0.568 ± 0.024 | 0.884 ± 0.003 |
| `fedavg_iid_sign_flip_x5` | 0.022 ± 0.013 | 0.089 ± 0.007 | 0.118 ± 0.005 | 0.102 ± 0.043 |
| `fedavg_label_skew_none` | 0.921 ± 0.007 | 0.989 ± 0.002 | 0.967 ± 0.006 | 0.980 ± 0.001 |
| `fedavg_label_skew_label_flip` | 0.308 ± 0.024 | 0.801 ± 0.036 | 0.578 ± 0.060 | 0.508 ± 0.057 |
| `fedavg_label_skew_sign_flip_x1` | 0.023 ± 0.024 | 0.132 ± 0.007 | 0.116 ± 0.012 | 0.208 ± 0.101 |
| `fedavg_label_skew_sign_flip_x5` | 0.225 ± 0.000 | 0.500 ± 0.000 | 0.127 ± 0.000 | 0.127 ± 0.000 |
| `fedprox_iid_none` | 0.925 ± 0.009 | 0.990 ± 0.003 | 0.967 ± 0.012 | 0.981 ± 0.003 |
| `fedprox_iid_label_flip` | 0.871 ± 0.030 | 0.981 ± 0.007 | 0.948 ± 0.018 | 0.966 ± 0.008 |
| `fedprox_iid_sign_flip_x1` | 0.637 ± 0.017 | 0.897 ± 0.013 | 0.577 ± 0.026 | 0.884 ± 0.006 |
| `fedprox_iid_sign_flip_x5` | 0.018 ± 0.013 | 0.108 ± 0.020 | 0.119 ± 0.005 | 0.151 ± 0.072 |
| `fedprox_label_skew_none` | 0.927 ± 0.012 | 0.989 ± 0.002 | 0.967 ± 0.006 | 0.982 ± 0.003 |
| `fedprox_label_skew_label_flip` | 0.314 ± 0.019 | 0.802 ± 0.043 | 0.585 ± 0.039 | 0.525 ± 0.043 |
| `fedprox_label_skew_sign_flip_x1` | 0.023 ± 0.031 | 0.148 ± 0.017 | 0.115 ± 0.014 | 0.244 ± 0.137 |
| `fedprox_label_skew_sign_flip_x5` | 0.225 ± 0.000 | 0.500 ± 0.000 | 0.127 ± 0.000 | 0.127 ± 0.000 |
