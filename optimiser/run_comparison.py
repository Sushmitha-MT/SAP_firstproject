"""
AquaOpt - run B1, B2 and B3 on the SAME three scenarios and compare them.

Run from anywhere:   python optimiser/run_comparison.py
Outputs (in optimiser/results/):
    b3_comparison_summary.csv   - the results table
    b3_water_quality.png        - conductivity and hardness vs their limits (shows the source-water upset)
    b3_comparison_bars.png      - freshwater, cost and violations per strategy
"""
import os
import sys
import numpy as np
import matplotlib
import matplotlib.pyplot as plt

# Make the simulator importable (it lives in the sibling folder ../simulator)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "simulator"))
import simulate_cooling_data as sim          # safe to import now: it only runs when executed directly
from b3_optimiser import make_b3

OUT = os.path.join(HERE, "results")
os.makedirs(OUT, exist_ok=True)

# ------------------------------------------------------------------ strategies
# B3 comes in two settings of the same optimiser:
#   B3_min_cost    : pure cost minimisation
#   B3_water_first : the operator values saving freshwater (water_premium Rs per m3 of freshwater)
WATER_PREMIUM = 40.0       # Rs per m3 of freshwater: an ASSUMED "value of saved water" - justify or vary it
STRATEGIES = {
    "B1_fixed": sim.strat_b1,
    "B2_rule_based": sim.strat_b2,
    "B3_min_cost": make_b3(sim.A, margin=0.90, water_premium=0.0),
    "B3_water_first": make_b3(sim.A, margin=0.90, water_premium=WATER_PREMIUM),
}

# ------------------------------------------------------------------ run + table
data = sim.simulate_all(STRATEGIES)
summary = sim.summarise(data)
summary.to_csv(os.path.join(OUT, "b3_comparison_summary.csv"))

# Show the columns that matter most, then savings of B3 versus B2 (the stronger baseline)
cols = ["freshwater_m3_per_day", "reuse_fraction", "cost_inr_per_day", "violation_hours_pct", "avg_cycles",
        "blowdown_m3_per_day"]
print(summary[cols].to_string())

print("\nChange of each B3 setting versus B2 (negative = lower than B2):")
rows = []
for sc in sim.SCENARIOS:
    b2 = summary.loc[(sc, "B2_rule_based")]
    for b3 in ["B3_min_cost", "B3_water_first"]:
        x = summary.loc[(sc, b3)]
        rows.append((sc, b3,
                     round(100 * (x["freshwater_m3_per_day"] / b2["freshwater_m3_per_day"] - 1), 1),
                     round(100 * (x["cost_inr_per_day"] / b2["cost_inr_per_day"] - 1), 1),
                     round(100 * (x["blowdown_m3_per_day"] / b2["blowdown_m3_per_day"] - 1), 1),
                     x["violation_hours_pct"]))
import pandas as pd
print(pd.DataFrame(rows, columns=["scenario", "strategy", "freshwater_%", "cost_%", "blowdown_%",
                                  "violation_hours_%"]).to_string(index=False))

# ------------------------------------------------------------------ plot 1: conductivity AND hardness
# Both are limited in the simulator. Hardness is usually the binding one, so show both.
fig, axes = plt.subplots(3, 2, figsize=(14, 9), sharex=True)
panels = [("cond_true", sim.A["limit_cond"], "Conductivity (uS/cm)"),
          ("hardness_true", sim.A["limit_hard"], "Hardness (mg/L as CaCO3)")]
for r, sc in enumerate(sim.SCENARIOS):
    for cidx, (col, lim, ylabel) in enumerate(panels):
        ax = axes[r, cidx]
        for sname in STRATEGIES:
            d = data[(data.scenario == sc) & (data.strategy == sname)].iloc[15 * 24: 35 * 24]   # days 15-35 include the upset
            ax.plot(d["timestamp"], d[col], label=sname, lw=1.1)
        ax.axhline(lim, color="red", ls="--", lw=1, label="limit")
        ax.set_title(f"{sc.replace('_', ' ')}: {ylabel.split(' (')[0].lower()}", fontsize=10)
        ax.set_ylabel(ylabel, fontsize=8)
axes[0, 0].legend(ncol=3, fontsize=7)
fig.autofmt_xdate()
fig.suptitle("Simulated tower-water quality, days 15-35 (source-water upset on days 20-26; limits are assumptions)")
fig.tight_layout()
fig.savefig(os.path.join(OUT, "b3_water_quality.png"), dpi=150)

# ------------------------------------------------------------------ plot 2: bars
fig2, axs = plt.subplots(1, 3, figsize=(13, 4))
s = summary.reset_index()
for ax, col, ttl in zip(axs, ["freshwater_m3_per_day", "cost_inr_per_day", "violation_hours_pct"],
                        ["Freshwater (m3/day)", "Cost (Rs/day)", "Violation hours (%)"]):
    s.pivot(index="scenario", columns="strategy", values=col)[list(STRATEGIES)].plot.bar(ax=ax, rot=15, legend=False)
    ax.set_title(ttl, fontsize=10)
    ax.set_xlabel("")
axs[0].legend(fontsize=7)
fig2.tight_layout()
fig2.savefig(os.path.join(OUT, "b3_comparison_bars.png"), dpi=150)

print("\nSaved to", os.path.abspath(OUT))
if matplotlib.get_backend().lower() != "agg":
    plt.show()
