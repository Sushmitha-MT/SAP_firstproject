# simulator
`simulate_cooling_data.py` generates hourly cooling-tower water data for 3 scenarios and runs baselines B1 (fixed blowdown) and B2 (rule-based).

Run: `python simulate_cooling_data.py` (outputs go to `./sim_output`).
Edit the constants under `ASSUMPTIONS` at the top of the file. Document every change in `docs/assumptions.md`.
Do not commit the large CSV; regenerate it with the script (the small summary CSV is allowed).
