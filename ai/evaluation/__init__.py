"""Evaluation layer — track record and weekly digest.

Scores stored simulation runs against realized prices. No trained model is
involved: the XGBoost baseline, its feature pipeline, and the numeric
population engine were removed 2026-08-15 (see
docs/notes/2026-08-14-reality-audit.md), and the package was renamed from
``ai.ml`` to ``ai.evaluation`` once nothing here did any machine learning.
"""
