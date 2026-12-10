"""A stored page takes today's stylesheet, seal and chart palette; its words stay as they were."""
import pytest

from app.documents.render import _assets
from app.documents.restyle import restyle

OLD = (
    '<head><meta name="theme-color" content="#a8441f">'
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Fraunces&display=swap">'
    "<style>/* The page of every publication: old look */ .x{color:#c2552b}</style></head>"
    '<body><div class="brand"><svg viewBox="0 0 1 1"><circle r="1" fill="#C2552B"/></svg><b>KIRKE</b></div>'
    "<p>MVRV fell to 0.827.</p>"
    '<svg class="chart chart-x" viewBox="0 0 2 2"><path style="stroke: #1a6f9e; font-family: \'Inter\'"/></svg></body>'
)


def test_restyle_swaps_style_seal_and_palette():
    css, seal = _assets()
    new = restyle(OLD)
    assert css in new and "old look" not in new
    assert seal in new and 'fill="#C2552B"' not in new
    assert "#23465a" in new and "#1a6f9e" not in new and "'Mona Sans'" in new
    assert "family=Oswald" in new and "Fraunces" not in new
    assert 'content="#0a0a0a"' in new
    assert "<p>MVRV fell to 0.827.</p>" in new


def test_restyle_refuses_a_page_without_the_stylesheet():
    with pytest.raises(ValueError):
        restyle("<html><body>nothing here</body></html>")
