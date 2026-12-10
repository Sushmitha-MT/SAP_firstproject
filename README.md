# AquaOpt: AI-Driven Water Reuse and Cost Optimisation for Data Centre Cooling

A decision-support system that helps mid-sized data centres decide **when to reuse treated wastewater, how much water to discharge (blowdown), and how to balance water, treatment and electricity cost**, while keeping cooling-water chemistry inside safe limits. An operator approves every recommendation through an SAP BTP workflow.

> **Data note:** all cooling-tower data in this repository is **simulated** (physical water-balance model + noise). It is not measured data from a real plant.

## Team
| Member | Role |
|---|---|
| Shree Mughi | _to be agreed_ (A: optimiser and evaluation) |
| Sushmitha | _to be agreed_ (B: ML, report generator, ESP32) |
| Shashank | _to be agreed_ (C: SAP, dashboard, API link) |

Internal mentor: New Begin M | External mentor: Nagarajan

## Repository structure
| Folder | Contents |
|---|---|
| `simulator/` | Synthetic data generator and baseline strategies (B1 fixed, B2 rule-based) |
| `optimiser/` | B3: forecast-aware, quality-aware optimiser |
| `ml/` | Demand forecasting and anomaly detection |
| `api/` | FastAPI backend and database |
| `sap/` | SAP BTP workflow notes, exported configuration, screenshots |
| `hardware/` | ESP32 sensor code |
| `docs/` | Assumptions, data dictionary, API contract, plan, report, slides |

## Quick start
```bash
git clone https://github.com/Shreemughi/SAP-Project.git
cd SAP-Project
pip install -r requirements.txt
cd simulator
python simulate_cooling_data.py     # writes ./sim_output (CSV + plots)
```

## Evaluation
Strategies compared on the same scenarios (normal, hot high-load, poor-quality wastewater): **B1** fixed blowdown, **B2** rule-based, **B3** our optimiser. Metrics: freshwater used, reuse fraction, total cost, water-quality violation hours.

## Status
- [x] Simulator and baselines B1/B2
- [ ] Assumptions confirmed with mentor
- [ ] Optimiser B3
- [ ] ML forecasting and anomaly detection
- [ ] API and database
- [ ] SAP approval workflow
- [ ] ESP32 sensor test
- [ ] Dashboard and report generator
- [ ] Results, report and slides

See `docs/plan.md` for the weekly plan and `docs/api_contract.md` for the shared data format.
