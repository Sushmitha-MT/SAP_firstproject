"""
AquaOpt - B3 optimiser, version 1 (no ML forecast yet).

Every hour the optimiser answers one question:
    "Which (reuse fraction, cycles of concentration) is the CHEAPEST option
     that is still SAFE?"

How it works (plain language)
  1. List many candidate actions: reuse 0-50 % (step 10 %) x cycles 2-6 (step 0.25).
  2. For each candidate, use the same water-balance equations as the simulator to
     work out what the tower-water quality would become.
  3. Throw away every candidate that is unsafe (see the two safety checks below).
  4. From the rest, pick the one with the lowest cost.
  5. If nothing is safe, fall back to the most cautious action (no reuse, 2 cycles).

Two safety checks per candidate (both use a safety margin, default 90 % of each limit)
  - NEXT-HOUR check : conductivity / hardness / pH one hour from now are inside limits.
  - STEADY-STATE check: if we kept this action forever, the tower water would settle at
        concentration = cycles x (makeup concentration)      (this is the definition of
        "cycles of concentration"). That settled value must also be inside the limits.
    The steady-state check matters because the basin changes slowly (time constant of
    about 3 days), so a next-hour check alone would let the optimiser drift towards a limit.

Why grid search? ~100 candidates per hour is tiny, the result is exact on that grid,
it is easy to explain in a viva, and it needs no extra libraries beyond numpy.

IMPORTANT assumptions made by this version (state them in the report):
  * It uses the measured freshwater quality (fresh_cond, fresh_hard). In the real
    prototype that needs an inlet conductivity probe, or a supplier-quality value.
    B1 and B2 do not use this information.
  * Fan/pump energy does not depend on the action in the simulator, so it is left
    out of the objective (it is identical for all strategies).
  * No forecasts yet: it reacts to the current hour. Version 2 will use ML forecasts.
"""
import numpy as np


def make_b3(A, margin=0.90, water_premium=0.0,
            reuse_grid=np.arange(0.0, 0.501, 0.1),
            cycles_grid=np.arange(2.0, 6.001, 0.25)):
    """
    Build and return a strategy function that can be plugged into the simulator.

    A              : the ASSUMPTIONS dictionary from the simulator (limits and prices)
    margin         : fraction of each limit we allow ourselves to use (0.90 = 10 % buffer)
    water_premium  : extra "value of saving water" in Rs per m3 of FRESHWATER.
                     0   -> pure minimum-cost optimisation
                     >0  -> operator prefers saving freshwater even if it costs a bit more
    """
    # Build the table of all candidate actions once (reuse x cycles), as flat arrays
    R, N = np.meshgrid(reuse_grid, cycles_grid, indexing="ij")
    R, N = R.ravel(), N.ravel()

    lim_c, lim_h = margin * A["limit_cond"], margin * A["limit_hard"]
    ph_lo, ph_hi = A["ph_min"] + 0.1, A["ph_max"] - 0.1        # small pH buffer

    def strat_b3(s):
        """s = state of the tower this hour (dictionary built by the simulator)."""
        evap, drift = s["evap"], s["drift"]

        # --- water flows for every candidate action (same formulas as the simulator) ---
        blow = np.maximum(evap / (N - 1) - drift, 0.0)          # blowdown (m3/h)
        mk = evap + blow + drift                                 # makeup (m3/h)

        # --- quality of the makeup water = mix of freshwater and treated wastewater ---
        cm = (1 - R) * s["fresh_cond"] + R * s["w_cond"]         # conductivity
        hm = (1 - R) * s["fresh_hard"] + R * s["w_hard"]         # hardness
        phm = (1 - R) * s["fresh_ph"] + R * s["w_ph"]            # pH

        # --- check 1: tower water one hour from now ---
        c_next = s["c"] + (mk * cm - (blow + drift) * s["c"]) / A["basin_m3"]
        h_next = s["h"] + (mk * hm - (blow + drift) * s["h"]) / A["basin_m3"]
        ph_next = np.minimum(phm + 0.55 * np.log10(np.maximum(c_next / cm, 1.0)), 9.2)

        # --- check 2: where the tower water would settle if we held this action ---
        ph_eq = phm + 0.55 * np.log10(N)

        safe = ((c_next <= lim_c) & (h_next <= lim_h) &
                (N * cm <= lim_c) & (N * hm <= lim_h) &
                (ph_next >= ph_lo) & (ph_next <= ph_hi) &
                (ph_eq >= ph_lo) & (ph_eq <= ph_hi))

        # --- cost of every candidate (same price formula as the simulator, minus energy) ---
        fresh_m3 = mk * (1 - R)
        cost = (fresh_m3 * A["price_fresh"]
                + mk * R * (A["price_waste"] + A["price_polish"])
                + mk * A["price_chem"]
                + blow * A["price_discharge"]
                + water_premium * fresh_m3)                      # optional preference for saving water

        if not safe.any():                                       # nothing safe: most cautious action
            return 0.0, 2.0
        cost = np.where(safe, cost, np.inf)                      # unsafe candidates can never win
        k = int(np.argmin(cost))                                 # cheapest safe candidate
        return float(R[k]), float(N[k])

    return strat_b3
