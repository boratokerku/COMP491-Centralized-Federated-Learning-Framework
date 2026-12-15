# Comparison: tabular

Settings: `{"seeds": [42, 43, 44], "rounds": null, "privacy_mode": "on", "strategies": ["fedavg", "fedprox", "fedadam", "fednova"], "alpha": 0.3, "mus": [0.01], "server_lrs": [0.01], "fednova_norm": "harmonic", "clip_norm": 2.0, "base_noise_std": 0.005, "secagg_enabled": true, "baselines_only": false}`

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---|---|---|---|
| `fedavg_iid_secagg_dp` | 0.516 ± 0.002 | 0.809 ± 0.001 | 0.482 ± 0.005 | 0.870 ± 0.003 |
| `fedavg_label_skew_secagg_dp` | 0.498 ± 0.007 | 0.799 ± 0.001 | 0.463 ± 0.001 | 0.868 ± 0.006 |
| `fedprox_mu0.01_iid_secagg_dp` | 0.518 ± 0.004 | 0.809 ± 0.000 | 0.482 ± 0.005 | 0.870 ± 0.003 |
| `fedprox_mu0.01_label_skew_secagg_dp` | 0.499 ± 0.007 | 0.799 ± 0.001 | 0.462 ± 0.001 | 0.867 ± 0.007 |
| `fedadam_lr0.01_iid_secagg_dp` | 0.515 ± 0.000 | 0.807 ± 0.000 | 0.479 ± 0.001 | 0.871 ± 0.002 |
| `fedadam_lr0.01_label_skew_secagg_dp` | 0.457 ± 0.009 | 0.798 ± 0.000 | 0.465 ± 0.001 | 0.822 ± 0.010 |
| `fednova_iid_secagg_dp` | 0.517 ± 0.001 | 0.809 ± 0.000 | 0.481 ± 0.004 | 0.870 ± 0.002 |
| `fednova_label_skew_secagg_dp` | 0.506 ± 0.001 | 0.805 ± 0.000 | 0.471 ± 0.003 | 0.861 ± 0.001 |
| `centralized` | 0.505 ± 0.007 | 0.801 ± 0.004 | 0.469 ± 0.012 | 0.867 ± 0.010 |
| `local_only` | 0.448 ± 0.012 | 0.770 ± 0.006 | 0.414 ± 0.007 | 0.847 ± 0.008 |
| `local_only_client_test` | 0.430 ± 0.013 | 0.756 ± 0.006 | 0.384 ± 0.007 | 0.837 ± 0.012 |
