# etac-asym (copy for Homework 7)

My tested gluon-GPD physics package, included here so that `jpsi-gpd-server` installs from this folder alone.
The project's main copy lives in its own repository; this folder is a snapshot of it (25 October 2026).

- `src/etac_asym/jpsi.py`: exclusive J/psi cross section used by the `predict_jpsi` tool.
- `src/etac_asym/gpd_models.py`, `evolution.py`, `asymmetries.py`: gluon GPD models, LO evolution, eta_c observables.
- `tests/`: invariant tests (`pytest etac-asym/tests -m "not slow"`).
