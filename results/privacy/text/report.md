# Comparison: text

Settings: `{"seeds": [42, 43, 44], "rounds": null, "privacy_mode": "on", "strategies": ["fedavg", "fedprox", "fedadam", "fednova"], "alpha": 0.3, "mus": [0.5], "server_lrs": [0.03], "fednova_norm": "harmonic", "clip_norm": 15.0, "base_noise_std": 0.0375, "secagg_enabled": true, "baselines_only": false}`

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---|---|---|---|
| `fedavg_iid_secagg_dp` | 0.906 ± 0.014 | 0.991 ± 0.002 | 0.971 ± 0.004 | 0.975 ± 0.004 |
| `fedavg_label_skew_secagg_dp` | 0.904 ± 0.017 | 0.990 ± 0.002 | 0.965 ± 0.005 | 0.975 ± 0.005 |
| `fedprox_mu0.5_iid_secagg_dp` | 0.904 ± 0.020 | 0.991 ± 0.002 | 0.971 ± 0.004 | 0.975 ± 0.006 |
| `fedprox_mu0.5_label_skew_secagg_dp` | 0.908 ± 0.007 | 0.991 ± 0.002 | 0.967 ± 0.007 | 0.976 ± 0.003 |
| `fedadam_lr0.03_iid_secagg_dp` | 0.931 ± 0.005 | 0.989 ± 0.003 | 0.939 ± 0.013 | 0.982 ± 0.001 |
| `fedadam_lr0.03_label_skew_secagg_dp` | 0.935 ± 0.010 | 0.992 ± 0.001 | 0.974 ± 0.002 | 0.984 ± 0.002 |
| `fednova_iid_secagg_dp` | 0.905 ± 0.012 | 0.991 ± 0.002 | 0.971 ± 0.004 | 0.975 ± 0.003 |
| `fednova_label_skew_secagg_dp` | 0.908 ± 0.008 | 0.990 ± 0.001 | 0.968 ± 0.003 | 0.976 ± 0.003 |
| `centralized` | 0.925 ± 0.009 | 0.989 ± 0.002 | 0.969 ± 0.003 | 0.981 ± 0.002 |
| `local_only` | 0.875 ± 0.007 | 0.985 ± 0.003 | 0.955 ± 0.005 | 0.967 ± 0.002 |
| `local_only_client_test` | 0.840 ± 0.023 | 0.976 ± 0.003 | 0.935 ± 0.008 | 0.958 ± 0.007 |
