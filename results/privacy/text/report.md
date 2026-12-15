# Comparison: text

Settings: `{"seeds": [42, 43, 44], "rounds": null, "privacy_mode": "on", "strategies": ["fedavg", "fedprox", "fedadam", "fednova"], "alpha": 0.3, "mus": [0.01], "server_lrs": [0.03], "fednova_norm": "harmonic", "clip_norm": 15.0, "base_noise_std": 0.0375, "secagg_enabled": true, "baselines_only": false}`

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---|---|---|---|
| `fedavg_iid_secagg_dp` | 0.866 ± 0.013 | 0.990 ± 0.002 | 0.952 ± 0.008 | 0.963 ± 0.004 |
| `fedavg_label_skew_secagg_dp` | 0.791 ± 0.055 | 0.979 ± 0.006 | 0.879 ± 0.030 | 0.952 ± 0.010 |
| `fedprox_mu0.01_iid_secagg_dp` | 0.867 ± 0.011 | 0.990 ± 0.002 | 0.952 ± 0.008 | 0.964 ± 0.004 |
| `fedprox_mu0.01_label_skew_secagg_dp` | 0.791 ± 0.055 | 0.978 ± 0.006 | 0.879 ± 0.030 | 0.952 ± 0.010 |
| `fedadam_lr0.03_iid_secagg_dp` | 0.874 ± 0.013 | 0.987 ± 0.001 | 0.909 ± 0.007 | 0.967 ± 0.003 |
| `fedadam_lr0.03_label_skew_secagg_dp` | 0.853 ± 0.018 | 0.983 ± 0.004 | 0.888 ± 0.031 | 0.961 ± 0.007 |
| `fednova_iid_secagg_dp` | 0.866 ± 0.013 | 0.990 ± 0.002 | 0.952 ± 0.008 | 0.963 ± 0.004 |
| `fednova_label_skew_secagg_dp` | 0.823 ± 0.039 | 0.981 ± 0.005 | 0.900 ± 0.024 | 0.957 ± 0.007 |
| `centralized` | 0.859 ± 0.008 | 0.987 ± 0.002 | 0.932 ± 0.023 | 0.962 ± 0.002 |
| `local_only` | 0.757 ± 0.023 | 0.970 ± 0.006 | 0.844 ± 0.041 | 0.929 ± 0.007 |
| `local_only_client_test` | 0.754 ± 0.017 | 0.973 ± 0.001 | 0.839 ± 0.028 | 0.927 ± 0.009 |
