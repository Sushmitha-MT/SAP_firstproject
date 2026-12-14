# Plan and roles
- **Person A:** optimiser (B3), scenarios, results table, sensitivity analysis.
- **Person B:** ML forecasting and anomaly detection, report generator, ESP32 test.
- **Person C:** SAP approval workflow, dashboard, API link.

| Week | Goal |
|---|---|
| 1 | Confirm assumptions, B3 v1, SAP account check and hello-world, repo set up |
| 2 | B3 done and 3-way results table, API and database, SAP data model, ESP32 reading |
| 3 | ML forecasting and anomaly detection, SAP workflow with dummy data, ESP32 posting |
| 4 | Forecasts feed the optimiser, dashboard v1, report generator, live SAP link |
| 5 | End-to-end: sensor to API to optimiser to SAP approval to dashboard |
| 6 | Evaluation: all scenarios, sensitivity, ablation, real sensor test |
| 7 | Report, slides, demo video, export SAP configuration |
| 8 | Buffer, rehearsal, submission |

Rules: 15-minute check-in every 2 to 3 days, weekly demo of what works, commit often, no secrets in the repo.
If behind, cut the SAP dashboard first (keep the approval workflow), then anomaly detection, then the report generator. Never cut B3, the results table, or the end-to-end demo.
