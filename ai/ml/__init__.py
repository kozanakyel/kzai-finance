"""Evaluation layer — track record and weekly digest.

The XGBoost model (feature_engineering + trainer) was removed 2026-08-15
(see docs/notes/2026-08-14-reality-audit.md): the simulation is now compared
directly against realized prices, without a trained baseline model. Historical
``ml_prediction`` echoes remain in `simulation_runs` and are still scored on
the segments that carry them.
"""
