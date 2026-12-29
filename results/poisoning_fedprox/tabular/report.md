# Comparison: tabular

Settings: `{"seeds": [42, 43, 44], "rounds": null, "strategies": ["fedavg", "fedprox"], "mu": 0.01, "server_lr": 0.01, "fednova_norm": null, "scales": [1.0, 5.0], "attacker": "client_3", "alpha": 0.3}`

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---|---|---|---|
| `fedavg_iid_none` | 0.517 ± 0.003 | 0.809 ± 0.001 | 0.481 ± 0.005 | 0.871 ± 0.003 |
| `fedavg_iid_label_flip` | 0.462 ± 0.007 | 0.799 ± 0.003 | 0.443 ± 0.012 | 0.827 ± 0.009 |
| `fedavg_iid_sign_flip_x1` | 0.505 ± 0.006 | 0.798 ± 0.000 | 0.459 ± 0.003 | 0.864 ± 0.007 |
| `fedavg_iid_sign_flip_x5` | 0.098 ± 0.097 | 0.346 ± 0.133 | 0.098 ± 0.013 | 0.419 ± 0.403 |
| `fedavg_label_skew_none` | 0.471 ± 0.010 | 0.785 ± 0.004 | 0.427 ± 0.010 | 0.880 ± 0.008 |
| `fedavg_label_skew_label_flip` | 0.127 ± 0.011 | 0.239 ± 0.016 | 0.070 ± 0.002 | 0.134 ± 0.011 |
| `fedavg_label_skew_sign_flip_x1` | 0.202 ± 0.000 | 0.500 ± 0.000 | 0.113 ± 0.000 | 0.113 ± 0.000 |
| `fedavg_label_skew_sign_flip_x5` | 0.243 ± 0.075 | 0.580 ± 0.120 | 0.145 ± 0.051 | 0.305 ± 0.302 |
| `fedprox_iid_none` | 0.516 ± 0.003 | 0.809 ± 0.001 | 0.480 ± 0.005 | 0.869 ± 0.002 |
| `fedprox_iid_label_flip` | 0.464 ± 0.006 | 0.798 ± 0.001 | 0.445 ± 0.004 | 0.829 ± 0.009 |
| `fedprox_iid_sign_flip_x1` | 0.504 ± 0.011 | 0.798 ± 0.001 | 0.460 ± 0.001 | 0.862 ± 0.009 |
| `fedprox_iid_sign_flip_x5` | 0.110 ± 0.042 | 0.304 ± 0.042 | 0.090 ± 0.004 | 0.220 ± 0.085 |
| `fedprox_label_skew_none` | 0.470 ± 0.009 | 0.789 ± 0.001 | 0.432 ± 0.007 | 0.882 ± 0.005 |
| `fedprox_label_skew_label_flip` | 0.129 ± 0.001 | 0.243 ± 0.008 | 0.070 ± 0.001 | 0.140 ± 0.016 |
| `fedprox_label_skew_sign_flip_x1` | 0.202 ± 0.000 | 0.500 ± 0.000 | 0.113 ± 0.000 | 0.113 ± 0.000 |
| `fedprox_label_skew_sign_flip_x5` | 0.238 ± 0.122 | 0.582 ± 0.197 | 0.167 ± 0.077 | 0.382 ± 0.348 |
