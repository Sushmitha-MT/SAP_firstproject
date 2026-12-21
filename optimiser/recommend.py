"""
AquaOpt - the "recommend" step: B3 action + ML demand forecast  ->  Recommendation record.

This is the function the API (Role C) calls. It produces exactly the JSON in docs/api_contract.md.

What each part does
  * B3 (optimiser/b3_optimiser.py) decides the ACTION: reuse fraction and target cycles.
  * The ML forecast (ml/forecast_demand.py) predicts the next 24 h of evaporation (water demand).
  * Here we combine them: "if we hold this action for the next 24 h and demand follows the forecast,
    how much freshwater and money will it use, and how does that compare with B2 and B1?"

Why the forecast is NOT used to choose the action (be ready to explain this in the viva)
  We tested it: B3 picks the same (reuse, cycles) whether the tower evaporates 0.5 or 2.0 m3/h.
  The settled water quality equals  cycles x makeup quality  (no demand in it) and cost simply scales
  with demand, so the best action does not change with demand. The forecast's real job is to give the
  operator forward-looking numbers (expected cost and freshwater) and to feed the dashboard.

Cost shown = WATER-RELATED operating cost (freshwater, reused water, treatment chemicals, discharge).
Fan/pump energy is excluded because the action does not change it in the simulator.

Run the demo:   python optimiser/recommend.py      (needs ml/models/evap_model.joblib:
                                                    run  python ml/forecast_demand.py  first)
"""
import os
import sys
import json
import numpy as np
import pandas as pd
import joblib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "simulator"))
sys.path.insert(0, os.path.join(HERE, "..", "ml"))
import simulate_cooling_data as sim
from b3_optimiser import make_b3


def project_24h(action, evap_fc, drift, A):
    """Water used and cost over the next 24 h if `action` is held and demand = forecast."""
    reuse, cycles = action
    evap = np.asarray(evap_fc, dtype=float)
    blow = np.maximum(evap / (cycles - 1) - drift, 0.0)          # blowdown each hour (m3/h)
    mk = evap + blow + drift                                      # makeup each hour (m3/h)
    fresh = mk * (1 - reuse)                                      # freshwater part of the makeup
    cost = (fresh * A["price_fresh"] + mk * reuse * (A["price_waste"] + A["price_polish"])
            + mk * A["price_chem"] + blow * A["price_discharge"])
    return dict(freshwater_m3=float(fresh.sum()), cost_inr=float(cost.sum()), blowdown_m3=float(blow.sum()))


def risk_level(state, A):
    """low / medium / high from how close the tower water is to its tightest limit right now."""
    util = max(state["c"] / A["limit_cond"], state["h"] / A["limit_hard"])
    return ("high" if util >= 0.95 else "medium" if util >= 0.85 else "low"), util


def recommend(state, evap_fc_24h, b3_strategy, rec_no=1, timestamp=None, tower="A", A=sim.A):
    """
    state          : dict with the current tower state (same keys the simulator gives strategies)
    evap_fc_24h    : the next 24 forecast evaporation values (m3/h)
    b3_strategy    : function from make_b3(...)
    Returns a dict that follows docs/api_contract.md (plus a 'details' block for the dashboard).
    """
    reuse, cycles = b3_strategy(state)

    plan = project_24h((reuse, cycles), evap_fc_24h, state["drift"], A)
    b2_action = sim.strat_b2(state)                               # what the rule-based controller would do
    b2 = project_24h(b2_action, evap_fc_24h, state["drift"], A)
    b1 = project_24h((0.0, 3.0), evap_fc_24h, state["drift"], A)  # fixed strategy
    risk, util = risk_level(state, A)

    saved_vs_b2 = b2["freshwater_m3"] - plan["freshwater_m3"]      # positive = we use LESS freshwater
    saved_vs_b1 = b1["freshwater_m3"] - plan["freshwater_m3"]
    cost_saved_vs_b2 = b2["cost_inr"] - plan["cost_inr"]           # positive = we cost LESS
    cost_saved_vs_b1 = b1["cost_inr"] - plan["cost_inr"]

    def compare(name, water, money):
        """Words, not signs: '1.2 m3 more freshwater and Rs 123 less cost'."""
        return (f"{name}: {abs(water):.1f} m3 {'less' if water >= 0 else 'more'} freshwater and "
                f"Rs {abs(money):.0f} {'less' if money >= 0 else 'more'} water cost")
    ts = (timestamp or pd.Timestamp.now()).strftime("%Y-%m-%dT%H:%M:%S")

    report = (
        f"Daily Water Operations Report ({ts})\n"
        f"Recommended action: reuse {reuse:.0%} treated wastewater, run at {cycles:.2f} cycles of concentration.\n"
        f"Next 24 h (forecast demand {float(np.sum(evap_fc_24h)):.1f} m3 evaporated): "
        f"freshwater {plan['freshwater_m3']:.1f} m3, water-related cost Rs {plan['cost_inr']:.0f}.\n"
        f"Compared over the same 24 h, this plan uses -> {compare('rule-based B2', saved_vs_b2, cost_saved_vs_b2)}; "
        f"{compare('fixed B1', saved_vs_b1, cost_saved_vs_b1)}.\n"
        f"Tower water now uses {util:.0%} of its tightest limit. Risk level: {risk}.\n"
        f"If rejected, fall back to B2: reuse {b2_action[0]:.0%}, {b2_action[1]:.1f} cycles."
    )
    return {
        "recommendation_id": f"REC-{rec_no:04d}",
        "timestamp": ts,
        "tower": tower,
        "reuse_fraction": round(reuse, 2),
        "target_cycles": round(cycles, 2),
        "expected_cost_inr_per_day": round(plan["cost_inr"], 1),
        "expected_freshwater_m3_per_day": round(plan["freshwater_m3"], 1),
        "risk_level": risk,
        "report_text": report,
        "status": "pending",
        "details": {                                              # extra info for the dashboard
            "forecast_evaporation_m3h_next24": [round(float(x), 3) for x in evap_fc_24h],
            "blowdown_m3_next24": round(plan["blowdown_m3"], 1),
            "freshwater_saved_vs_B2_m3": round(saved_vs_b2, 1),
            "freshwater_saved_vs_B1_m3": round(saved_vs_b1, 1),
            "cost_saved_vs_B2_inr": round(cost_saved_vs_b2, 1),
            "cost_saved_vs_B1_inr": round(cost_saved_vs_b1, 1),
            "fallback_action_if_rejected": {"strategy": "B2", "reuse_fraction": b2_action[0], "target_cycles": b2_action[1]},
            "limit_utilisation": round(util, 3),
            "data_source": "SIMULATED",
        },
    }


# ------------------------------------------------------------------ demo on simulated data
def demo(scenario="normal", day=50, hour=8, water_premium=40.0):
    from forecast_demand import build_table, FEATURES         # same feature builder used for training
    bundle_path = os.path.join(HERE, "..", "ml", "models", "evap_model.joblib")
    if not os.path.exists(bundle_path):
        sys.exit("Model not found. Run  python ml/forecast_demand.py  first.")
    model = joblib.load(bundle_path)["model"]
    b3 = make_b3(sim.A, 0.90, water_premium)

    # 1) simulate the tower with B3 and remember the state it saw at the chosen hour
    seen = []
    def recording(s):
        seen.append(dict(s))
        return b3(s)
    inp = sim.make_inputs(scenario, list(sim.SCENARIOS).index(scenario) + sim.SEED)
    sim.run(inp, scenario, recording)
    i = day * 24 + hour
    state, now = seen[i], inp["timestamp"].iloc[i]

    # 2) forecast the next 24 hours of evaporation with the ML model
    tbl = build_table()
    tbl = tbl[tbl["scenario"] == scenario].set_index("timestamp")
    nxt = tbl.loc[now + pd.Timedelta(hours=1): now + pd.Timedelta(hours=24)]
    fc = model.predict(nxt[FEATURES])
    actual = nxt["evap_m3h"].values

    rec = recommend(state, fc, b3, rec_no=1, timestamp=now)
    print(rec["report_text"])
    print(f"\n(Forecast check: forecast {fc.sum():.2f} m3 vs actual {actual.sum():.2f} m3 evaporated in those 24 h)")
    print("\nJSON that the API would send (details block shortened):")
    short = dict(rec, details={k: v for k, v in rec["details"].items() if k != "forecast_evaporation_m3h_next24"})
    print(json.dumps(short, indent=2))


if __name__ == "__main__":
    demo()
