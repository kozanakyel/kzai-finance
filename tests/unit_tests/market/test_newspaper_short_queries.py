"""Short TinyFish queries: the prompt asks for them, the schema cleans them, a split covers a gap."""
from __future__ import annotations

import json
import re

from app.market.newspaper.newspaper_query_prompt import NEWSPAPER_QUERY_SYSTEM_PROMPT
from app.market.newspaper.newspaper_response import (
    SHORT_QUERY_SECTIONS,
    NewspaperQueries,
)
from app.shared.text import split_long_query

LONG = ("Bitcoin BTC technical analysis October 17 2026 key support resistance levels options put/call ratio "
        "CME futures basis perpetual funding rate liquidation clusters")


def test_every_prompt_example_has_seven_keys_and_dateless_short_queries():
    examples = re.findall(r"EXAMPLE \d.*?:\n(\{.*?\n\})", NEWSPAPER_QUERY_SYSTEM_PROMPT, re.S)
    assert len(examples) == 3
    for raw in examples:
        data = json.loads(raw)
        assert list(data)[-1] == "tinyfish_queries" and len(data) == 7
        assert set(data["tinyfish_queries"]) == set(SHORT_QUERY_SECTIONS)
        for queries in data["tinyfish_queries"].values():
            assert 2 <= len(queries) <= 4
            for q in queries:
                assert 2 <= len(q.split()) <= 6 and not re.search(r"\b20\d\d\b", q)


def test_the_schema_keeps_known_sections_and_drops_bad_shapes():
    q = NewspaperQueries(tinyfish_queries={
        "technical_trading": ["Bitcoin support resistance", " ", "a b c d e f g h i j k"],
        "social_pulse": ["not a news section"],
        "macro_economic": "Fed rate decision",
        "unknown": ["x"],
        "market_analysis": ["1", "2", "3", "4", "5"],
    })
    assert q.tinyfish_queries == {
        "technical_trading": ["Bitcoin support resistance", "a b c d e f g h"],
        "macro_economic": ["Fed rate decision"],
        "market_analysis": ["1", "2", "3", "4"],
    }
    assert NewspaperQueries(tinyfish_queries="oops").tinyfish_queries == {}
    assert NewspaperQueries(tinyfish_queries=None).tinyfish_queries == {}


def test_short_queries_fall_back_to_a_split_of_the_long_query():
    q = NewspaperQueries(technical_trading=LONG, macro_economic="m", tinyfish_queries={"macro_economic": ["Fed decision"]})
    assert q.short_queries("macro_economic") == ["Fed decision"]
    assert q.short_queries("technical_trading") == [
        "Bitcoin BTC technical analysis key support",
        "resistance levels options put/call ratio CME",
        "futures basis perpetual funding rate liquidation",
    ]
    assert q.short_queries("regulatory_political") == []
    assert split_long_query("October 17 2026") == []


def test_stored_payloads_without_the_new_key_still_load():
    old = {"macro_economic": "m", "regulatory_political": "r", "market_analysis": "a",
           "geopolitical_global": "g", "technical_trading": "t", "social_pulse": "s"}
    assert NewspaperQueries(**old).tinyfish_queries == {}
