# Data dictionary: `cooling_water_simulated_hourly.csv`
All data is **simulated**. One row per hour, per scenario, per strategy.

| Column | Meaning | Unit |
|---|---|---|
| timestamp | Hour of simulation | datetime |
| scenario | normal, hot_high_load, poor_wastewater | - |
| strategy | B1_fixed or B2_rule_based | - |
| fresh_cond, fresh_hard | Freshwater conductivity, hardness | uS/cm, mg/L |
| it_load_kw | IT heat load on the tower | kW |
| ambient_temp_c, rel_humidity_pct, wet_bulb_c | Weather inputs | C, %, C |
| waste_cond, waste_hard, waste_ph | Treated wastewater quality | uS/cm, mg/L, pH |
| evap_m3h, blowdown_m3h, makeup_m3h | Water flows | m3/h |
| reuse_frac | Share of make-up from treated wastewater | 0 to 1 |
| cycles | Target cycles of concentration | - |
| cond_true, hardness_true, ph_true | True tower-water state | uS/cm, mg/L, pH |
| energy_kwh | Fan and pump energy that hour | kWh |
| cost_inr | Operating cost that hour | Rs |
| violation | 1 if any limit exceeded | 0/1 |
| cond_meas, hardness_meas, ph_meas | Sensor readings with noise, drift, spikes, dropouts (NaN) | as above |
| makeup_flow_meas | Measured make-up flow | m3/h |
| basin_temp_c, basin_level_pct | Basin temperature and level readings | C, % |
