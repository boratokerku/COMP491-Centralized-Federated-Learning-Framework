# Comparison: text

Settings: `{"seeds": [42, 43, 44], "rounds": null, "strategies": ["fedavg", "fedadam", "fednova", "fedmedian"], "server_lr": 0.03, "fednova_norm": "harmonic", "scales": [1.0, 5.0], "attacker": "client_3", "alpha": 0.3}`

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---|---|---|---|
| `fedavg_iid_none` | 0.926 ± 0.008 | 0.990 ± 0.003 | 0.967 ± 0.012 | 0.981 ± 0.002 |
| `fedavg_iid_label_flip` | 0.855 ± 0.024 | 0.982 ± 0.006 | 0.948 ± 0.015 | 0.961 ± 0.007 |
| `fedavg_iid_sign_flip_x1` | 0.630 ± 0.005 | 0.893 ± 0.016 | 0.567 ± 0.026 | 0.882 ± 0.001 |
| `fedavg_iid_sign_flip_x5` | 0.022 ± 0.013 | 0.089 ± 0.007 | 0.118 ± 0.005 | 0.102 ± 0.043 |
| `fedavg_label_skew_none` | 0.921 ± 0.007 | 0.989 ± 0.002 | 0.967 ± 0.006 | 0.980 ± 0.001 |
| `fedavg_label_skew_label_flip` | 0.308 ± 0.024 | 0.801 ± 0.036 | 0.579 ± 0.060 | 0.508 ± 0.057 |
| `fedavg_label_skew_sign_flip_x1` | 0.024 ± 0.025 | 0.132 ± 0.006 | 0.115 ± 0.013 | 0.207 ± 0.101 |
| `fedavg_label_skew_sign_flip_x5` | 0.225 ± 0.000 | 0.500 ± 0.000 | 0.127 ± 0.000 | 0.127 ± 0.000 |
| `fedadam_iid_none` | 0.918 ± 0.007 | 0.985 ± 0.001 | 0.924 ± 0.010 | 0.979 ± 0.002 |
| `fedadam_iid_label_flip` | 0.744 ± 0.037 | 0.960 ± 0.003 | 0.818 ± 0.043 | 0.920 ± 0.016 |
| `fedadam_iid_sign_flip_x1` | 0.505 ± 0.054 | 0.769 ± 0.034 | 0.331 ± 0.054 | 0.838 ± 0.028 |
| `fedadam_iid_sign_flip_x5` | 0.161 ± 0.026 | 0.349 ± 0.060 | 0.103 ± 0.006 | 0.110 ± 0.009 |
| `fedadam_label_skew_none` | 0.912 ± 0.002 | 0.982 ± 0.003 | 0.920 ± 0.012 | 0.977 ± 0.001 |
| `fedadam_label_skew_label_flip` | 0.472 ± 0.028 | 0.887 ± 0.019 | 0.521 ± 0.049 | 0.751 ± 0.039 |
| `fedadam_label_skew_sign_flip_x1` | 0.070 ± 0.021 | 0.171 ± 0.033 | 0.103 ± 0.005 | 0.104 ± 0.011 |
| `fedadam_label_skew_sign_flip_x5` | 0.223 ± 0.003 | 0.497 ± 0.008 | 0.126 ± 0.002 | 0.128 ± 0.002 |
| `fednova_iid_none` | 0.926 ± 0.008 | 0.990 ± 0.003 | 0.967 ± 0.012 | 0.981 ± 0.002 |
| `fednova_iid_label_flip` | 0.855 ± 0.024 | 0.982 ± 0.006 | 0.948 ± 0.015 | 0.961 ± 0.007 |
| `fednova_iid_sign_flip_x1` | 0.630 ± 0.005 | 0.893 ± 0.016 | 0.567 ± 0.026 | 0.882 ± 0.001 |
| `fednova_iid_sign_flip_x5` | 0.022 ± 0.013 | 0.089 ± 0.007 | 0.118 ± 0.005 | 0.102 ± 0.043 |
| `fednova_label_skew_none` | 0.936 ± 0.012 | 0.990 ± 0.001 | 0.969 ± 0.005 | 0.984 ± 0.003 |
| `fednova_label_skew_label_flip` | 0.720 ± 0.122 | 0.942 ± 0.028 | 0.845 ± 0.058 | 0.913 ± 0.053 |
| `fednova_label_skew_sign_flip_x1` | 0.018 ± 0.031 | 0.301 ± 0.008 | 0.102 ± 0.009 | 0.826 ± 0.082 |
| `fednova_label_skew_sign_flip_x5` | 0.161 ± 0.054 | 0.348 ± 0.124 | 0.106 ± 0.010 | 0.090 ± 0.030 |
| `fedmedian_iid_none` | 0.919 ± 0.016 | 0.990 ± 0.005 | 0.970 ± 0.010 | 0.979 ± 0.005 |
| `fedmedian_iid_label_flip` | 0.929 ± 0.003 | 0.990 ± 0.003 | 0.973 ± 0.004 | 0.982 ± 0.001 |
| `fedmedian_iid_sign_flip_x1` | 0.871 ± 0.010 | 0.984 ± 0.004 | 0.929 ± 0.019 | 0.966 ± 0.002 |
| `fedmedian_iid_sign_flip_x5` | 0.860 ± 0.012 | 0.982 ± 0.004 | 0.921 ± 0.013 | 0.963 ± 0.004 |
| `fedmedian_label_skew_none` | 0.894 ± 0.027 | 0.982 ± 0.003 | 0.950 ± 0.008 | 0.975 ± 0.005 |
| `fedmedian_label_skew_label_flip` | 0.856 ± 0.032 | 0.978 ± 0.006 | 0.933 ± 0.013 | 0.966 ± 0.005 |
| `fedmedian_label_skew_sign_flip_x1` | 0.000 ± 0.000 | 0.323 ± 0.082 | 0.089 ± 0.011 | 0.873 ± 0.000 |
| `fedmedian_label_skew_sign_flip_x5` | 0.000 ± 0.000 | 0.434 ± 0.073 | 0.115 ± 0.020 | 0.873 ± 0.000 |
