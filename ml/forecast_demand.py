"""
AquaOpt - ML step 1: forecast the tower's WATER DEMAND (evaporation, m3/h) up to 24 hours ahead.

Why evaporation?  It is the water the tower really consumes. It depends only on heat load and
weather, NOT on what the operator decides, so it is a clean thing to forecast. (Makeup water =
evaporation + blowdown + drift, and blowdown is a decision made by the optimiser.)

What is known at forecast time (this is what keeps the forecast honest)
  * the hour of day and day of week of the hour being forecast
  * a WEATHER FORECAST for that hour (temperature, humidity). In real life this comes from a weather
    service. In this simulation we take the simulated weather and ADD FORECAST ERROR to it
    (assumption: +/-1.0 C and +/-5 % humidity), so the model is not given perfect weather.
  * measurements from 24 h and 168 h (one week) earlier: evaporation and IT load
  Nothing newer than 24 h is used, so the same model works for every horizon from 1 h to 24 h.

Models compared (no deep learning needed)
  1. Naive            : "same hour yesterday"  (the baseline every model must beat)
  2. Linear regression: simple and easy to explain
  3. Random forest    : can capture non-linear effects

Evaluation: TIME-BASED split. Train on the first 42 days, test on the last 18 days. A random split
would leak the future into training and give flattering numbers.

All data are SIMULATED, so results show the method works on simulated data, not on a real plant.

Run:  python ml/forecast_demand.py
"""
import os
import sys
import numpy as np
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
import joblib
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor

# ---- make the simulator importable (sibling folder ../simulator) ----
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "simulator"))
import simulate_cooling_data as sim

OUT = os.path.join(HERE, "results")
MODEL_DIR = os.path.join(HERE, "models")
os.makedirs(OUT, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

TRAIN_DAYS = 42                      # first 42 days train, remaining days test (time-based split)
TEMP_FORECAST_ERR, RH_FORECAST_ERR = 1.0, 5.0     # ASSUMED weather-forecast error (std. dev.)
FEATURES = ["hour", "dow", "temp_fc", "rh_fc", "load_lag24", "evap_lag24", "evap_lag168"]


def build_table():
    """One row per (scenario, hour) with the features above and the target 'evap_m3h'."""
    # Strategy does not change evaporation, so B1 is enough to get the evaporation series.
    data = sim.simulate_all({"B1_fixed": sim.strat_b1})
    rng = np.random.default_rng(7)
    frames = []
    for sc, d in data.groupby("scenario"):
        d = d.sort_values("timestamp").reset_index(drop=True)
        t = pd.DataFrame({"scenario": sc, "timestamp": d["timestamp"], "evap_m3h": d["evap_m3h"]})
        t["hour"] = d["timestamp"].dt.hour
        t["dow"] = d["timestamp"].dt.dayofweek
        t["day"] = np.arange(len(d)) // 24
        # weather forecast = true weather + forecast error
        t["temp_fc"] = d["ambient_temp_c"] + rng.normal(0, TEMP_FORECAST_ERR, len(d))
        t["rh_fc"] = d["rel_humidity_pct"] + rng.normal(0, RH_FORECAST_ERR, len(d))
        # lagged measurements (already happened, so known at forecast time)
        t["load_lag24"] = d["it_load_kw"].shift(24)
        t["evap_lag24"] = d["evap_m3h"].shift(24)
        t["evap_lag168"] = d["evap_m3h"].shift(168)
        frames.append(t)
    table = pd.concat(frames, ignore_index=True).dropna()     # first week has no 168 h lag: dropped
    return table


def metrics(y, p):
    """MAE and RMSE in m3/h, MAPE in %."""
    err = p - y
    return dict(MAE=np.mean(np.abs(err)), RMSE=np.sqrt(np.mean(err ** 2)), MAPE_pct=100 * np.mean(np.abs(err) / y))


def main():
    table = build_table()
    train = table[table["day"] < TRAIN_DAYS]
    test = table[table["day"] >= TRAIN_DAYS].copy()
    print(f"Training rows: {len(train)} | test rows: {len(test)} (test = last {sim.DAYS - TRAIN_DAYS} days)")

    # --- train the models ---
    lin = LinearRegression().fit(train[FEATURES], train["evap_m3h"])
    rf = RandomForestRegressor(n_estimators=200, min_samples_leaf=3, random_state=0, n_jobs=-1)
    rf.fit(train[FEATURES], train["evap_m3h"])

    # --- predict on the unseen test days ---
    test["naive"] = test["evap_lag24"]                       # "same hour yesterday"
    test["linear"] = lin.predict(test[FEATURES])
    test["rf"] = rf.predict(test[FEATURES])

    # --- accuracy table: overall and per scenario ---
    rows = []
    for name in ["naive", "linear", "rf"]:
        m = metrics(test["evap_m3h"], test[name])
        rows.append(dict(scenario="ALL", model=name, **m))
        for sc, g in test.groupby("scenario"):
            rows.append(dict(scenario=sc, model=name, **metrics(g["evap_m3h"], g[name])))
    acc = pd.DataFrame(rows).round(4)
    acc.to_csv(os.path.join(OUT, "forecast_accuracy.csv"), index=False)
    print("\nForecast accuracy on the unseen last days (evaporation, m3/h):")
    print(acc.to_string(index=False))

    # --- save the better model for the optimiser (B3 v2) ---
    best = "rf" if metrics(test["evap_m3h"], test["rf"])["MAE"] <= metrics(test["evap_m3h"], test["linear"])["MAE"] else "linear"
    joblib.dump(dict(model=rf if best == "rf" else lin, features=FEATURES, name=best),
                os.path.join(MODEL_DIR, "evap_model.joblib"))
    print(f"\nSaved best model ({best}) to ml/models/evap_model.joblib")

    # --- plot: last 7 days of the 'normal' scenario, forecast vs actual ---
    g = test[test["scenario"] == "normal"].iloc[-7 * 24:]
    fig, ax = plt.subplots(figsize=(11, 4))
    ax.plot(g["timestamp"], g["evap_m3h"], "k", lw=1.6, label="actual")
    ax.plot(g["timestamp"], g["naive"], lw=1, label="naive (yesterday)")
    ax.plot(g["timestamp"], g[best], lw=1.2, label=f"{best} model")
    ax.set_ylabel("Evaporation (m3/h)")
    ax.set_title("Water-demand forecast vs actual, last 7 days, normal scenario (simulated data)")
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, "forecast_vs_actual.png"), dpi=150)

    # --- which inputs matter (random forest) ---
    imp = pd.Series(rf.feature_importances_, index=FEATURES).sort_values(ascending=False).round(3)
    print("\nRandom-forest feature importance:\n" + imp.to_string())

    if matplotlib.get_backend().lower() != "agg":
        plt.show()


if __name__ == "__main__":
    main()
