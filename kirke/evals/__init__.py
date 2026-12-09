"""Kirke's evals (pydantic-evals): datasets in YAML next to the code that scores them.

    tier_sizing   does the main agent pick an acceptable size? 20 questions, first decision only (paid, ~$0.40)

Run one with ``python -m evals.tier_sizing``. The free test suite checks that each dataset loads and
that its evaluators score right (tests/test_evals.py); the paid suite runs them (``--paid``).
"""
