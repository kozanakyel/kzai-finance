"""Find the sentences that hand a person a trading role: python -m exam.habits  ->  texts/habits.json. A few cents.

A life text mixes what happened to a person with ready-made rules for the market ("sells after one
frightening post"). Three separate readings by a model mark the second kind with the rubric below; a
sentence is taken out when at least two readings mark it. Single past events stay, even past trades.
The marked sentences are stored word for word, so anyone can read what was taken out.
"""
from __future__ import annotations

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor

from exam import data, prompts

PATH = data.ROOT / "texts" / "habits.json"
READINGS, NEEDED = 3, 2
BREAK = "\n\n---\n\n"
RUBRIC = """You mark sentences in the life text of a person who holds some Bitcoin.

MARK a unit when it tells, as a pattern, a rule or a self-description, how this person trades or reacts to the
market: what they usually or always do when a price, a news item or someone's post moves; how much, how often or
when they buy, sell, hold or wait; their stops, targets, limits, bands, schedules and trading rules; whose calls
they copy or wait for; how they judge an entry or an exit; what kind of trader or investor they are; a promise or
plan about future trades. Mark it too when only half of the unit does this, and when the pattern is told as
something they fail to follow.

DO NOT MARK a unit about family, work, health, money worries, feelings, beliefs about the world, what they read
or whom they know, when it does not say what they do in the market. DO NOT MARK a single dated or one-time event
of the past, even when it is a trade ("In June 2022 I sold everything in the parking lot").

Return only JSON: {"mark": [unit numbers]}"""


def split(text: str) -> list[str]:
    """Pieces that join back to the text: sentences in prose, clauses in the fact lines."""
    return [piece for piece in re.split(r"(?<=[.!?])(?=\s)|(?<=[.!?][\"')”])(?=\s)|(?<=;)(?=\s)|(?= Outcome: )|(?=\n)", text) if piece]


def life(code: str) -> list[str]:
    """The four personal parts of the system prompt: story, facts, memories, voice."""
    parts = prompts.system_prompt(code).split(BREAK)
    if len(parts) != 6:
        raise ValueError(f"{code}: {len(parts)} parts")
    return parts[1:5]


def pieces(code: str) -> list[str]:
    return split(BREAK.join(life(code)))


def is_unit(piece: str) -> bool:
    return bool(re.search(r"[A-Za-z]{2}", piece)) and not piece.strip().startswith("#")


def read_once(api, code: str) -> tuple[set[int], dict]:
    units = {i: p.strip() for i, p in enumerate(pieces(code)) if is_unit(p)}
    reply = api.messages.create(
        model="claude-haiku-5-5", max_tokens=20_000, output_config={"effort": "high"}, system=RUBRIC,
        messages=[{"role": "user", "content": "\n".join(f"{i}: {p}" for i, p in units.items())}])
    text = "".join(block.text for block in reply.content if block.type == "text")
    marked = set(json.loads(text[text.index("{"):text.rindex("}") + 1])["mark"])
    if not marked <= set(units):
        raise ValueError(f"{code}: unknown units {sorted(marked - set(units))[:5]}")
    return marked, reply.usage.to_dict()


def main() -> None:
    import anthropic

    from exam import batch
    if PATH.exists():
        raise SystemExit(f"{PATH} exists; the experiment uses it as it is")
    api = anthropic.Anthropic(api_key=os.environ["EXAM_ANTHROPIC_KEY"], base_url="https://api.anthropic.com", max_retries=4)
    codes = prompts.codes()
    with ThreadPoolExecutor(19) as pool:
        found = list(pool.map(lambda code: read_once(api, code), codes * READINGS))
    people, both, either = {}, 0, 0
    for k, code in enumerate(codes):
        votes = [found[k + r * len(codes)][0] for r in range(READINGS)]
        both += len(votes[0] & votes[1])
        either += len(votes[0] | votes[1])
        text = pieces(code)
        people[code] = [text[i].strip() for i in range(len(text)) if sum(i in v for v in votes) >= NEEDED]
    price = 2 * sum(batch.cost(usage) for _, usage in found)       # these are normal calls, twice the batch price
    PATH.parent.mkdir(exist_ok=True)
    PATH.write_text(json.dumps({"rubric": RUBRIC, "readings": READINGS, "needed": NEEDED, "cost_usd": round(price, 4),
                                "overlap_of_two_readings": round(both / either, 3), "people": people}, indent=1, ensure_ascii=False) + "\n")
    print(f"${price:.3f}, overlap {both / either:.2f}", {c: len(v) for c, v in people.items()})


if __name__ == "__main__":
    main()
