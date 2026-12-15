# Comparison: tabular

Settings: `{"seeds": [42, 43, 44], "rounds": null, "privacy_mode": "on", "strategies": ["fedavg", "fedprox", "fedadam", "fednova"], "alpha": 0.3, "mus": [0.01], "server_lrs": [0.01, 0.03, 0.1], "clip_norm": 2.0, "base_noise_std": 0.005, "secagg_enabled": true, "baselines_only": false}`

| Case | F1 | ROC-AUC | PR-AUC | Accuracy |
|---|---|---|---|---|
| `fedavg_iid_secagg_dp` | 0.523 ± 0.002 | 0.810 ± 0.001 | 0.481 ± 0.005 | 0.873 ± 0.002 |
| `fedavg_label_skew_secagg_dp` | 0.429 ± 0.028 | 0.794 ± 0.001 | 0.455 ± 0.003 | 0.894 ± 0.001 |
| `fedprox_mu0.01_iid_secagg_dp` | 0.523 ± 0.003 | 0.810 ± 0.001 | 0.481 ± 0.003 | 0.873 ± 0.002 |
| `fedprox_mu0.01_label_skew_secagg_dp` | 0.421 ± 0.008 | 0.794 ± 0.000 | 0.454 ± 0.001 | 0.894 ± 0.000 |
| `fedadam_lr0.01_iid_secagg_dp` | 0.518 ± 0.001 | 0.808 ± 0.000 | 0.478 ± 0.001 | 0.873 ± 0.000 |
| `fedadam_lr0.01_label_skew_secagg_dp` | 0.449 ± 0.031 | 0.794 ± 0.001 | 0.451 ± 0.005 | 0.892 ± 0.003 |
| `fedadam_lr0.03_iid_secagg_dp` | 0.518 ± 0.003 | 0.808 ± 0.001 | 0.474 ± 0.003 | 0.873 ± 0.002 |
| `fedadam_lr0.03_label_skew_secagg_dp` | 0.369 ± 0.044 | 0.790 ± 0.003 | 0.445 ± 0.009 | 0.898 ± 0.002 |
| `fedadam_lr0.1_iid_secagg_dp` | 0.490 ± 0.025 | 0.797 ± 0.010 | 0.451 ± 0.019 | 0.855 ± 0.015 |
| `fedadam_lr0.1_label_skew_secagg_dp` | 0.428 ± 0.008 | 0.772 ± 0.016 | 0.390 ± 0.074 | 0.878 ± 0.016 |
| `fednova_iid_secagg_dp` | 0.522 ± 0.003 | 0.811 ± 0.001 | 0.482 ± 0.004 | 0.873 ± 0.002 |
| `fednova_label_skew_secagg_dp` | 0.499 ± 0.009 | 0.794 ± 0.004 | 0.458 ± 0.003 | 0.871 ± 0.009 |
| `centralized` | 0.507 ± 0.006 | 0.797 ± 0.003 | 0.466 ± 0.007 | 0.865 ± 0.002 |
| `local_only` | 0.446 ± 0.014 | 0.769 ± 0.007 | 0.410 ± 0.009 | 0.844 ± 0.009 |
| `local_only_client_test` | 0.431 ± 0.016 | 0.751 ± 0.005 | 0.383 ± 0.009 | 0.836 ± 0.012 |
