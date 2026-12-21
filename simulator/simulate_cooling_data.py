"""
AquaOpt - synthetic cooling-tower water dataset simulator
Single block, Colab and VS Code compatible (numpy, pandas, matplotlib only).

What it does
  1. Builds hourly inputs (weather, IT load, treated-wastewater quality) for 3 scenarios.
  2. Runs a cooling-tower water/mass balance under two baseline strategies:
       B1 = fixed blowdown (3 cycles of concentration, freshwater only)
       B2 = rule-based control (threshold blowdown + simple reuse quality check)
  3. Adds realistic sensor noise, drift, spikes and dropouts to the readings.
  4. Saves CSV files and two plots in ./sim_output

All numbers marked ASSUMPTION are placeholders: confirm them with your mentor and
state in the report that the data are SIMULATED, not measurements from a real plant.
"""
import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

SEED, DAYS, START, OUT_DIR = 42, 60, "2026-12-01", "sim_output"

# ------------------------- ASSUMPTIONS (edit these) -------------------------
A = dict(
    basin_m3=40.0,            # ASSUMPTION: tower basin + loop volume
    delta_T=5.5,              # K, cooling-water temperature range
    latent=2400.0,            # kJ/kg, latent heat of vaporisation
    cp=4.18,                  # kJ/kg.K
    drift_frac=0.0005,        # drift loss as fraction of circulation flow
    fresh=dict(cond=400.0, hard=150.0, ph=7.6),   # ASSUMPTION: freshwater quality
    limit_cond=2000.0,        # uS/cm  ASSUMPTION: max allowed in tower water
    limit_hard=600.0,         # mg/L as CaCO3  ASSUMPTION
    ph_min=7.0, ph_max=9.0,   # ASSUMPTION
    price_fresh=60.0, price_waste=25.0, price_polish=15.0,   # Rs per m3 (ASSUMPTION)
    price_discharge=10.0, price_chem=8.0, price_kwh=8.0,     # Rs per m3 / m3 / kWh
)
SCENARIOS = {
    "normal":          dict(load=1000, t_mean=27, t_amp=5, w_cond=1100, w_hard=250, w_var=0.06),
    "hot_high_load":   dict(load=1500, t_mean=34, t_amp=6, w_cond=1100, w_hard=250, w_var=0.06),
    "poor_wastewater": dict(load=1000, t_mean=27, t_amp=5, w_cond=1700, w_hard=380, w_var=0.15),
}

# ------------------------------ INPUT GENERATION ----------------------------
def make_inputs(name, seed):
    p, rng = SCENARIOS[name], np.random.default_rng(seed)
    idx = pd.date_range(START, periods=DAYS * 24, freq="h")
    h, dow = idx.hour.values, idx.dayofweek.values
    day_off = np.repeat(rng.normal(0, 1.5, DAYS), 24)                 # day-to-day weather
    temp = p["t_mean"] + p["t_amp"] * np.sin(2 * np.pi * (h - 9) / 24) + day_off + rng.normal(0, 0.3, len(idx))
    rh = np.clip(65 - 2.2 * (temp - 27) + rng.normal(0, 3, len(idx)), 25, 95)
    wet = (temp * np.arctan(0.151977 * np.sqrt(rh + 8.313659)) + np.arctan(temp + rh)
           - np.arctan(rh - 1.676331) + 0.00391838 * rh ** 1.5 * np.arctan(0.023101 * rh) - 4.686035)
    load = p["load"] * (0.88 + 0.12 * np.sin(2 * np.pi * (h - 14) / 24)) * np.where(dow >= 5, 0.95, 1.0)
    load = np.clip(load + rng.normal(0, 0.02 * p["load"], len(idx)), 0.4 * p["load"], None)
    def ar1(sd, phi=0.98):                                             # slowly varying quality
        x = np.zeros(len(idx))
        for i in range(1, len(idx)):
            x[i] = phi * x[i - 1] + rng.normal(0, sd * np.sqrt(1 - phi ** 2))
        return x
    day = np.arange(len(idx)) // 24
    event = (day >= 20) & (day < 27)                      # source-water upset (e.g. supply switch)
    fr_c = A["fresh"]["cond"] * (1 + ar1(0.08, 0.995)) * np.where(event, 1.3, 1.0)
    fr_h = A["fresh"]["hard"] * (1 + ar1(0.08, 0.995)) * np.where(event, 1.6, 1.0)
    return pd.DataFrame({
        "timestamp": idx, "fresh_cond": fr_c, "fresh_hard": fr_h, "it_load_kw": load, "ambient_temp_c": temp, "rel_humidity_pct": rh,
        "wet_bulb_c": wet,
        "waste_cond": p["w_cond"] * (1 + ar1(p["w_var"])),
        "waste_hard": p["w_hard"] * (1 + ar1(p["w_var"])),
        "waste_ph": 7.4 + 0.1 * ar1(1.0),
    })

# ------------------------------- STRATEGIES ---------------------------------
def strat_b1(s):                       # fixed blowdown, no reuse
    return 0.0, 3.0

def strat_b2(s):                       # rule-based: threshold blowdown + basic reuse check
    reuse = 0.3 if (s["w_cond"] <= 1300 and s["w_hard"] <= 300) else 0.0
    hi = max(s["c"] / A["limit_cond"], s["h"] / A["limit_hard"])
    cycles = 2.0 if hi > 0.9 else (4.0 if hi < 0.7 else 3.0)
    return reuse, cycles

STRATEGIES = {"B1_fixed": strat_b1, "B2_rule_based": strat_b2}

# ------------------------------ WATER BALANCE -------------------------------
def run(inp, name, strategy):
    f, c, h, rows = A["fresh"], A["fresh"]["cond"] * 3, A["fresh"]["hard"] * 3, []
    for r in inp.itertuples(index=False):
        Q, T = r.it_load_kw, r.ambient_temp_c
        evap = Q * np.clip(0.75 + 0.005 * (T - 27), 0.6, 0.9) * 3.6 / A["latent"]    # m3/h
        circ = Q / (A["cp"] * A["delta_T"]) * 3.6                                      # m3/h
        drift = A["drift_frac"] * circ
        reuse, cycles = strategy(dict(
            c=c, h=h,                                              # current tower-water state
            w_cond=r.waste_cond, w_hard=r.waste_hard, w_ph=r.waste_ph,       # treated-wastewater quality
            fresh_cond=r.fresh_cond, fresh_hard=r.fresh_hard, fresh_ph=f["ph"],  # freshwater quality
            evap=evap, drift=drift))                               # this hour's water losses (m3/h)
        blow = max(evap / (cycles - 1) - drift, 0.0)
        mk = evap + blow + drift
        cm = (1 - reuse) * r.fresh_cond + reuse * r.waste_cond
        hm = (1 - reuse) * r.fresh_hard + reuse * r.waste_hard
        phm = (1 - reuse) * f["ph"] + reuse * r.waste_ph
        c += (mk * cm - (blow + drift) * c) / A["basin_m3"]        # evaporation leaves salts behind
        h += (mk * hm - (blow + drift) * h) / A["basin_m3"]        # no scaling/precipitation modelled
        ph = min(phm + 0.55 * np.log10(max(c / cm, 1.0)), 9.2)
        kwh = Q * 0.012 * (1 + 0.03 * (T - 27)) + Q * 0.004        # fan + pumps, 1 hour
        cost = (mk * (1 - reuse) * A["price_fresh"] + mk * reuse * (A["price_waste"] + A["price_polish"])
                + mk * A["price_chem"] + blow * A["price_discharge"] + kwh * A["price_kwh"])
        viol = int(c > A["limit_cond"] or h > A["limit_hard"] or not (A["ph_min"] <= ph <= A["ph_max"]))
        rows.append((evap, blow, mk, reuse, cycles, c, h, ph, kwh, cost, viol))
    out = inp.copy()
    out[["evap_m3h", "blowdown_m3h", "makeup_m3h", "reuse_frac", "cycles", "cond_true",
         "hardness_true", "ph_true", "energy_kwh", "cost_inr", "violation"]] = pd.DataFrame(rows, index=out.index)
    out.insert(1, "scenario", name)
    return out

# ----------------------------- SENSOR EFFECTS --------------------------------
def add_sensors(df, seed):
    rng, n = np.random.default_rng(seed), len(df)
    days = np.arange(n) / 24
    cond = df["cond_true"] * (1 + rng.normal(0, 0.015, n)) * (1 + 0.003 * days / 7)   # noise + slow drift
    spike = rng.random(n) < 0.004
    cond = np.where(spike, cond * 1.35, cond)
    cond = np.where(rng.random(n) < 0.003, np.nan, cond)                               # dropouts
    df["cond_meas"] = cond
    df["hardness_meas"] = df["hardness_true"] * (1 + rng.normal(0, 0.03, n))
    df["ph_meas"] = df["ph_true"] + rng.normal(0, 0.05, n)
    df["makeup_flow_meas"] = df["makeup_m3h"] * (1 + rng.normal(0, 0.02, n))
    df["basin_temp_c"] = df["wet_bulb_c"] + 4.0 + rng.normal(0, 0.3, n)
    df["basin_level_pct"] = 75 + rng.normal(0, 1.5, n)
    return df

# ------------------------------ RUN + SUMMARY --------------------------------
def simulate_all(strategies):
    """Run every scenario with every strategy. All strategies see IDENTICAL inputs."""
    frames = []
    for i, sc in enumerate(SCENARIOS):
        inp = make_inputs(sc, SEED + i)                     # same weather/load/quality for every strategy
        for j, (sname, fn) in enumerate(strategies.items()):
            d = add_sensors(run(inp, sc, fn), SEED + 100 * i + j)
            d.insert(2, "strategy", sname)
            frames.append(d)
    return pd.concat(frames, ignore_index=True)

def summarise(data):
    """One row per (scenario, strategy) with the metrics from the project plan."""
    d = data.assign(fresh_m3=data["makeup_m3h"] * (1 - data["reuse_frac"]),
                    reuse_m3=data["makeup_m3h"] * data["reuse_frac"])
    g = d.groupby(["scenario", "strategy"])
    return pd.DataFrame({
        "freshwater_m3_per_day": g["fresh_m3"].sum() / DAYS,
        "reuse_fraction": g["reuse_m3"].sum() / g["makeup_m3h"].sum(),
        "cost_inr_per_day": g["cost_inr"].sum() / DAYS,
        "violation_hours_pct": g["violation"].mean() * 100,
        "avg_cycles": g["cycles"].mean(),
        "blowdown_m3_per_day": g["blowdown_m3h"].sum() / DAYS,          # water discharged
        "energy_kwh_per_day": g["energy_kwh"].sum() / DAYS,
        "chemical_inr_per_day": g["makeup_m3h"].sum() * A["price_chem"] / DAYS,  # dosing is per m3 of makeup
    }).round(2)

# --------------------------------- MAIN --------------------------------------
def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    data = simulate_all(STRATEGIES)
    data.to_csv(os.path.join(OUT_DIR, "cooling_water_simulated_hourly.csv"), index=False)
    summary = summarise(data)
    summary.to_csv(os.path.join(OUT_DIR, "baseline_results_summary.csv"))
    print(summary.to_string())
    print("Rows:", len(data), "| saved to", os.path.abspath(OUT_DIR))

    fig, axes = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    for ax, sc in zip(axes, SCENARIOS):
        for sname in STRATEGIES:
            d = data[(data.scenario == sc) & (data.strategy == sname)].iloc[: 14 * 24]
            ax.plot(d["timestamp"], d["cond_true"], label=sname, lw=1.2)
        ax.axhline(A["limit_cond"], color="red", ls="--", lw=1, label="limit")
        ax.set_title(sc.replace("_", " "), fontsize=10)
        ax.set_ylabel("Conductivity (uS/cm)")
    axes[0].legend(ncol=3, fontsize=8)
    fig.autofmt_xdate()
    fig.suptitle("Simulated tower-water conductivity, first 14 days (limit is an assumption)")
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "conductivity_baselines.png"), dpi=150)

    fig2, axs = plt.subplots(1, 3, figsize=(12, 3.8))
    s = summary.reset_index()
    for ax, col, ttl in zip(axs, ["freshwater_m3_per_day", "cost_inr_per_day", "violation_hours_pct"],
                            ["Freshwater (m3/day)", "Cost (Rs/day)", "Violation hours (%)"]):
        pv = s.pivot(index="scenario", columns="strategy", values=col)
        pv.plot.bar(ax=ax, rot=15, legend=False)
        ax.set_title(ttl, fontsize=10)
        ax.set_xlabel("")
    axs[0].legend(fontsize=8)
    fig2.tight_layout()
    fig2.savefig(os.path.join(OUT_DIR, "baseline_comparison.png"), dpi=150)
    plt.show()

if __name__ == "__main__":      # runs only when you execute this file directly, not when it is imported
    main()
