"""Give an existing population the plan-018 per-person trigger thresholds.

A population minted before plan 018 has no ``chase_sentiment`` / ``take_profit_pct``
/ ... in its traits. This adds exactly what a fresh build would mint for each
person (``trigger_traits_for``, seeded per person), and only the keys that are
missing — nothing already stored is overwritten, so a second run changes nothing.

    python scripts/backfill_persona_traits.py --population btc-v1            # dry run
    python scripts/backfill_persona_traits.py --population btc-v1 --apply
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai.config.crowd_config import ARCHETYPE_TEMPLATES  # noqa: E402
from ai.services.crowd.population_builder import trigger_traits_for  # noqa: E402
from infra.db.store import DataStore  # noqa: E402


async def main(population_id: str, seed: int, apply: bool) -> int:
    store = DataStore()
    await store.initialize()
    personas = await store.fetch_personas(population_id)
    if not personas:
        print(f"population {population_id!r} not found")
        return 1

    changed = []
    for p in personas:
        template = ARCHETYPE_TEMPLATES[p.archetype]
        drawn = trigger_traits_for(template, population_id, p.persona_code, seed)
        missing = {k: v for k, v in drawn.items() if k not in p.traits}
        if missing:
            changed.append(p.model_copy(update={"traits": {**p.traits, **missing}}))
            print(f"  {p.persona_code:9} + {missing}")

    print(f"{len(changed)} of {len(personas)} personas need thresholds ({'apply' if apply else 'dry run'})")
    if apply and changed:
        await store.upsert_personas(changed)
        print("stored")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--population", default="btc-v1")
    parser.add_argument("--seed", type=int, default=42, help="the seed the population was minted with")
    parser.add_argument("--apply", action="store_true", help="write to the DB (default: dry run)")
    args = parser.parse_args()
    sys.exit(asyncio.run(main(args.population, args.seed, args.apply)))
