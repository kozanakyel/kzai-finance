KZAI Finance | Report IV | v1.0 | replication materials
Run all commands from this directory, offline, with Python 3, NumPy, SciPy and Matplotlib.
python verify.py    # order attribution, classification and calendar checks
python audit.py     # additional component and event summaries
python plots.py     # regenerate the four vector figures
pdflatex main.tex   # run twice to resolve references
pdflatex main.tex

The included vector PDFs allow direct compilation in standard TeX Live without Python.
BTC and BTC.sc contain selected JSON fields from the public record and scorecard.
daily/ contains only the run and order fields used in this audit (no investor texts).
ETH.sc and STRK.sc are the two supplementary scorecards.
The extraction date is 2026-12-22. Historical comparison figures come from the
published papers linked in the bibliography. This is a frozen research extract.
No live service, credentials or model calls are needed.
