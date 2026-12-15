# Comparison: text

Settings: `{"seeds": [42, 43, 44], "rounds": null, "strategies": ["fedavg", "fedadam", "fednova", "fedmedian"], "server_lr": 0.03, "fednova_norm": "harmonic", "scales": [1.0, 5.0], "attacker": "client_3", "alpha": 0.3}`

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---|---|---|---|
| `fedavg_iid_none` | 0.875 ± 0.005 | 0.989 ± 0.002 | 0.933 ± 0.009 | 0.967 ± 0.001 |
| `fedavg_iid_label_flip` | 0.758 ± 0.011 | 0.968 ± 0.004 | 0.855 ± 0.008 | 0.927 ± 0.003 |
| `fedavg_iid_sign_flip_x1` | 0.646 ± 0.023 | 0.913 ± 0.013 | 0.631 ± 0.012 | 0.895 ± 0.008 |
| `fedavg_iid_sign_flip_x5` | 0.105 ± 0.038 | 0.229 ± 0.069 | 0.096 ± 0.003 | 0.097 ± 0.007 |
| `fedavg_label_skew_none` | 0.791 ± 0.045 | 0.979 ± 0.004 | 0.892 ± 0.019 | 0.952 ± 0.009 |
| `fedavg_label_skew_label_flip` | 0.261 ± 0.008 | 0.678 ± 0.020 | 0.237 ± 0.025 | 0.419 ± 0.011 |
| `fedavg_label_skew_sign_flip_x1` | 0.152 ± 0.030 | 0.354 ± 0.043 | 0.098 ± 0.007 | 0.258 ± 0.031 |
| `fedavg_label_skew_sign_flip_x5` | 0.225 ± 0.000 | 0.500 ± 0.000 | 0.127 ± 0.000 | 0.127 ± 0.000 |
| `fedadam_iid_none` | 0.858 ± 0.028 | 0.984 ± 0.001 | 0.899 ± 0.017 | 0.963 ± 0.008 |
| `fedadam_iid_label_flip` | 0.640 ± 0.024 | 0.927 ± 0.009 | 0.736 ± 0.059 | 0.879 ± 0.008 |
| `fedadam_iid_sign_flip_x1` | 0.615 ± 0.005 | 0.862 ± 0.008 | 0.473 ± 0.004 | 0.878 ± 0.001 |
| `fedadam_iid_sign_flip_x5` | 0.180 ± 0.009 | 0.391 ± 0.019 | 0.106 ± 0.002 | 0.125 ± 0.001 |
| `fedadam_label_skew_none` | 0.837 ± 0.012 | 0.980 ± 0.003 | 0.874 ± 0.018 | 0.960 ± 0.003 |
| `fedadam_label_skew_label_flip` | 0.277 ± 0.023 | 0.795 ± 0.008 | 0.379 ± 0.023 | 0.400 ± 0.071 |
| `fedadam_label_skew_sign_flip_x1` | 0.186 ± 0.006 | 0.414 ± 0.012 | 0.110 ± 0.002 | 0.171 ± 0.007 |
| `fedadam_label_skew_sign_flip_x5` | 0.225 ± 0.001 | 0.500 ± 0.003 | 0.126 ± 0.001 | 0.128 ± 0.001 |
| `fednova_iid_none` | 0.875 ± 0.005 | 0.989 ± 0.002 | 0.933 ± 0.009 | 0.967 ± 0.001 |
| `fednova_iid_label_flip` | 0.758 ± 0.011 | 0.968 ± 0.004 | 0.855 ± 0.008 | 0.927 ± 0.003 |
| `fednova_iid_sign_flip_x1` | 0.646 ± 0.023 | 0.913 ± 0.013 | 0.631 ± 0.012 | 0.895 ± 0.008 |
| `fednova_iid_sign_flip_x5` | 0.105 ± 0.038 | 0.229 ± 0.069 | 0.096 ± 0.003 | 0.097 ± 0.007 |
| `fednova_label_skew_none` | 0.824 ± 0.031 | 0.983 ± 0.005 | 0.913 ± 0.018 | 0.957 ± 0.008 |
| `fednova_label_skew_label_flip` | 0.624 ± 0.057 | 0.932 ± 0.020 | 0.672 ± 0.089 | 0.865 ± 0.029 |
| `fednova_label_skew_sign_flip_x1` | 0.279 ± 0.006 | 0.634 ± 0.026 | 0.204 ± 0.017 | 0.701 ± 0.024 |
| `fednova_label_skew_sign_flip_x5` | 0.224 ± 0.002 | 0.498 ± 0.005 | 0.126 ± 0.001 | 0.126 ± 0.001 |
| `fedmedian_iid_none` | 0.854 ± 0.006 | 0.988 ± 0.001 | 0.944 ± 0.002 | 0.959 ± 0.002 |
| `fedmedian_iid_label_flip` | 0.825 ± 0.005 | 0.980 ± 0.006 | 0.905 ± 0.017 | 0.951 ± 0.001 |
| `fedmedian_iid_sign_flip_x1` | 0.800 ± 0.018 | 0.975 ± 0.007 | 0.848 ± 0.027 | 0.945 ± 0.006 |
| `fedmedian_iid_sign_flip_x5` | 0.800 ± 0.005 | 0.972 ± 0.006 | 0.844 ± 0.018 | 0.946 ± 0.001 |
| `fedmedian_label_skew_none` | 0.607 ± 0.087 | 0.966 ± 0.009 | 0.811 ± 0.055 | 0.923 ± 0.013 |
| `fedmedian_label_skew_label_flip` | 0.747 ± 0.050 | 0.959 ± 0.020 | 0.784 ± 0.099 | 0.929 ± 0.016 |
| `fedmedian_label_skew_sign_flip_x1` | 0.000 ± 0.000 | 0.580 ± 0.067 | 0.141 ± 0.022 | 0.870 ± 0.007 |
| `fedmedian_label_skew_sign_flip_x5` | 0.008 ± 0.014 | 0.601 ± 0.045 | 0.153 ± 0.016 | 0.865 ± 0.015 |
