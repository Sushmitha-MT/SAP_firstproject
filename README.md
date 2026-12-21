# AquaOpt: AI-Driven Water Reuse and Cost Optimisation for Data Centre Cooling

A decision-support system that helps mid-sized data centres decide when to reuse treated wastewater and how much water to discharge (blowdown), while keeping cooling-water chemistry inside safe limits. An operator approves every recommendation through an SAP BTP workflow.

> **Data note:** all cooling-tower data in this repository is **simulated**. It is not measured data from a real plant.

## Repository structure
| Folder | Contents |
|---|---|
| `simulator/` | Synthetic data generator and baselines (B1 fixed, B2 rule-based) |
| `optimiser/` | B3: forecast-aware, quality-aware optimiser |
| `ml/` | Demand forecasting and anomaly detection |
| `api/` | FastAPI backend and database |
| `sap/` | SAP BTP workflow notes and configuration |
| `hardware/` | ESP32 sensor code |
| `docs/` | Assumptions, data dictionary, API contract, plan, report |

## Quick start
    git clone https://github.com/Sushmitha-MT/SAP_firstproject.git
    cd SAP_firstproject
    pip install -r requirements.txt
    cd simulator
    python simulate_cooling_data.py

## Status
- [x] Simulator and baselines B1/B2
- [ ] Assumptions confirmed with mentor
- [ ] Optimiser B3
- [ ] ML forecasting
- [ ] API and database
- [ ] SAP approval workflow
- [ ] ESP32 sensor test
- [ ] Dashboard
- [ ] Results, report and slides