# Comparison: text

Settings: `{"seeds": [42, 43, 44], "rounds": null, "privacy_mode": "both", "strategies": ["fedavg", "fednova"], "alpha": 0.3, "clip_norm": 2.0, "base_noise_std": 0.005, "secagg_enabled": true, "baselines_only": false}`

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---|---|---|---|
| `fedavg_iid` | 0.868 ± 0.011 | 0.988 ± 0.001 | 0.940 ± 0.015 | 0.965 ± 0.003 |
| `fedavg_iid_secagg_dp` | 0.695 ± 0.057 | 0.959 ± 0.017 | 0.759 ± 0.119 | 0.903 ± 0.024 |
| `fedavg_label_skew` | 0.745 ± 0.047 | 0.978 ± 0.005 | 0.883 ± 0.030 | 0.944 ± 0.008 |
| `fedavg_label_skew_secagg_dp` | 0.032 ± 0.056 | 0.896 ± 0.011 | 0.494 ± 0.020 | 0.873 ± 0.000 |
| `fednova_iid` | 0.868 ± 0.011 | 0.988 ± 0.001 | 0.940 ± 0.015 | 0.965 ± 0.003 |
| `fednova_iid_secagg_dp` | 0.695 ± 0.057 | 0.959 ± 0.017 | 0.759 ± 0.119 | 0.903 ± 0.024 |
| `fednova_label_skew` | 0.823 ± 0.023 | 0.983 ± 0.004 | 0.912 ± 0.021 | 0.958 ± 0.006 |
| `fednova_label_skew_secagg_dp` | 0.085 ± 0.122 | 0.909 ± 0.011 | 0.538 ± 0.034 | 0.876 ± 0.004 |
| `centralized` | 0.854 ± 0.011 | 0.985 ± 0.002 | 0.924 ± 0.024 | 0.961 ± 0.003 |
| `local_only` | 0.769 ± 0.030 | 0.969 ± 0.006 | 0.837 ± 0.043 | 0.935 ± 0.007 |
| `local_only_client_test` | 0.752 ± 0.011 | 0.972 ± 0.000 | 0.833 ± 0.030 | 0.929 ± 0.006 |
