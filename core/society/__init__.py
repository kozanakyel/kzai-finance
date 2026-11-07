"""core.society — the population layer: people, their ties, their attention, their words
and their memory. Pure, and knows nothing about money or any market.

An arena (today only ``core/crowd``) sits on top: it gives each person a stake, says what
alarms them, turns their decisions into ledgered orders and computes the day's verdict.
Dependencies run one way: ``core/crowd`` imports ``core/society``, never the reverse.
"""
from __future__ import annotations

from core.society.aggregate import BeliefRow, belief_balance
from core.society.attention import attention_from_traits, look_probability, looks_today
from core.society.memory import beliefs_grounded
from core.society.messages import build_feed, group_members, messages_from_decision, social_from_traits, top_posts
from core.society.models import Attention, DirectMessage, Evidence, Person, PersonaBelief, PersonaMessage, Social

__all__ = [
    "Attention",
    "BeliefRow",
    "DirectMessage",
    "Evidence",
    "Person",
    "PersonaBelief",
    "PersonaMessage",
    "Social",
    "attention_from_traits",
    "belief_balance",
    "beliefs_grounded",
    "build_feed",
    "group_members",
    "look_probability",
    "looks_today",
    "messages_from_decision",
    "social_from_traits",
    "top_posts",
]
