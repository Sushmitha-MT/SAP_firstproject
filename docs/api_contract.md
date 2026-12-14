# API contract (all team members build against this)

## Reading (ESP32 or simulator -> API)
```json
{"timestamp": "2026-12-15T10:00:00", "tower": "A", "flow_m3h": 1.6,
 "temp_c": 31.2, "level_pct": 75, "ph": 8.1, "conductivity_uscm": 1850,
 "hardness_mgl": 520, "energy_kwh": 14.3}
```

## Recommendation (optimiser -> SAP)
```json
{"recommendation_id": "REC-0001", "timestamp": "2026-12-15T10:00:00", "tower": "A",
 "reuse_fraction": 0.3, "target_cycles": 3.5,
 "expected_cost_inr_per_day": 5081.0, "expected_freshwater_m3_per_day": 25.8,
 "risk_level": "low", "report_text": "Daily Water Operations Report ...",
 "status": "pending"}
```

## Approval (SAP -> API)
```json
{"recommendation_id": "REC-0001", "status": "approved",
 "decided_by": "operator1", "decided_at": "2026-12-15T10:05:00", "comment": ""}
```
`status` is one of `pending`, `approved`, `rejected`. A rejected recommendation falls back to the safe default rule (B2).
