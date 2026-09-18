"""Small shared UI pieces — badges, banners, footers, page chrome.

Kept beside charts.py so the pages contain layout only, no styling strings.
"""
from __future__ import annotations

import streamlit as st

from app.components.charts import (
    ACTION_COLORS,
    BEAR,
    BIAS_COLORS,
    BULL,
    GOLD,
    INK_MUTED,
    MOOD_COLORS,
    NEUTRAL,
    SURFACE_CARD,
)

_BADGE_CSS = """
<style>
.kz-badge {
  display: inline-block; padding: 3px 12px; border-radius: 12px;
  font-size: 0.82rem; font-weight: 600; letter-spacing: 0.02em;
  border: 1px solid; background: transparent;
}
.kz-verdict {
  border-radius: 14px; padding: 26px 30px; text-align: center;
  background: %(card)s; border: 1px solid rgba(159,176,195,0.18);
}
.kz-verdict h1 { margin: 0; font-size: 2.4rem; letter-spacing: 0.04em; }
.kz-verdict p { margin: 6px 0 0; color: %(muted)s; }
</style>
""" % {"card": SURFACE_CARD, "muted": INK_MUTED}


def page_setup(title: str, icon: str, wide: bool = True) -> None:
    """Standard page chrome: config + shared CSS. Call first on every page."""
    st.set_page_config(page_title=f"KZAI · {title}", page_icon=icon,
                       layout="wide" if wide else "centered")
    st.markdown(_BADGE_CSS, unsafe_allow_html=True)


def badge(text: str, color: str) -> str:
    """Inline pill; color carries the meaning, text restates it (never color alone)."""
    return f'<span class="kz-badge" style="color:{color};border-color:{color}">{text}</span>'


def verdict_badge(verdict: str) -> str:
    return badge(verdict.upper(), BIAS_COLORS.get(verdict.lower(), NEUTRAL))


def action_badge(action: str) -> str:
    return badge(action.upper(), ACTION_COLORS.get(action.upper(), NEUTRAL))


def mood_badge(mood: str | None) -> str:
    if not mood:
        return badge("N/A", NEUTRAL)
    return badge(mood.upper(), MOOD_COLORS.get(mood.lower(), NEUTRAL))


def trap_badge(trap_side: str) -> str:
    colors = {"longs_exposed": BEAR, "shorts_exposed": BULL, "none": NEUTRAL}
    return badge(trap_side.replace("_", " ").upper(), colors.get(trap_side, NEUTRAL))


def verdict_card(verdict: str, margin: float, subtitle: str) -> None:
    color = BIAS_COLORS.get(verdict.lower(), NEUTRAL)
    st.markdown(
        f"""
        <div class="kz-verdict">
          <h1 style="color:{color}">{verdict.upper()}</h1>
          <p>verdict margin <b style="color:{GOLD}">{margin:.0%}</b> · {subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def credibility_caveat(n_scored: int, minimum: int) -> None:
    """The honesty banner — prominent, not a footnote. Mirrors the CLI caveat."""
    st.warning(
        f"**{n_scored} scored day(s) is below the {minimum}-day minimum** for a "
        "credible record. These numbers are a plumbing check, not a track record. "
        "The daily pipeline grows the sample one scored day at a time."
    )


def zero_cost_footer() -> None:
    st.divider()
    st.caption(
        "Zero model calls on this page — every number is read from stored rows. "
        "For informational purposes only. Not financial advice."
    )


def md(text: str) -> str:
    """Stored prose is not markdown: escape `$` so '$295M' never becomes LaTeX."""
    return (text or "").replace("$", "\\$")


def na(value, fmt: str = "{:.2f}") -> str:
    """Nullable stat → string. None stays 'n/a', never a fabricated 0."""
    return "n/a" if value is None else fmt.format(value)


def rate(value: float | None, n: int) -> str:
    """A rate always travels with its denominator: '57% of n=21' or 'n/a (n=0)'."""
    return f"n/a (n={n})" if value is None else f"{value:.0%} of n={n}"


def usd(value: float | None) -> str:
    return "n/a" if value is None else f"${value:,.0f}"


def pct(value: float | None, digits: int = 2) -> str:
    return "n/a" if value is None else f"{value:+.{digits}f}%"
