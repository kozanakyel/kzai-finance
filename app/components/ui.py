"""Small shared UI pieces — badges, banners, footers, page chrome.

Kept beside charts.py so the pages contain layout only, no styling strings.
"""
from __future__ import annotations

import streamlit as st

from app.components.charts import (
    BEAR,
    BIAS_COLORS,
    BULL,
    EMOTION_COLORS,
    GOLD,
    INK_MUTED,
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


def bias_badge(bias: str) -> str:
    return badge(bias.upper(), BIAS_COLORS.get(bias.lower(), NEUTRAL))


def emotion_badge(emotion: str) -> str:
    return badge(emotion.upper(), EMOTION_COLORS.get(emotion.lower(), NEUTRAL))


def direction_badge(direction: str) -> str:
    colors = {"UP": BULL, "DOWN": BEAR, "NEUTRAL": NEUTRAL}
    return badge(direction.upper(), colors.get(direction.upper(), NEUTRAL))


def verdict_card(bias: str, confidence: float, subtitle: str) -> None:
    color = BIAS_COLORS.get(bias.lower(), NEUTRAL)
    st.markdown(
        f"""
        <div class="kz-verdict">
          <h1 style="color:{color}">{bias.upper()}</h1>
          <p>confidence <b style="color:{GOLD}">{confidence:.0%}</b> · {subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def credibility_caveat(n_evaluated: int, minimum: int) -> None:
    """The honesty banner — prominent, not a footnote. Mirrors the CLI caveat."""
    st.warning(
        f"**{n_evaluated} evaluated day(s) is below the {minimum}-day minimum** for a "
        "meaningful hit rate. These numbers are a plumbing check, not a track record. "
        "The daily runner grows the sample one scored day at a time."
    )


def zero_cost_footer() -> None:
    st.divider()
    st.caption(
        "Zero LLM calls on this page — every number is read from persisted rows. "
        "For informational purposes only. Not financial advice."
    )


def na(value, fmt: str = "{:.2f}") -> str:
    """Nullable stat → string. None stays 'n/a', never a fabricated 0."""
    return "n/a" if value is None else fmt.format(value)
