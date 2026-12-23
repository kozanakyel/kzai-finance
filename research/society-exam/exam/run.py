"""Step 1, all of it: python -m exam.run  ->  results/step1.json. No network, no model call."""
from __future__ import annotations

import json

from exam import answers, costs, data, hold_reasons, human, noise, orders, stops

OUT = data.ROOT / "results" / "step1.json"


def main() -> None:
    people = data.person_nights()
    nightly = answers.nightly(people)
    result = {
        "scope": {"symbol": data.SYMBOL, "first": data.FIRST_NIGHT, "last": data.LAST_NIGHT, "nights": len(data.runs())},
        "orders": orders.split(people).round(4).to_dict(orient="index"),
        "reconciliation": orders.reconcile(people, data.runs()),
        "answers": {"counts": answers.counts(people), "mean_entropy": float(nightly.entropy.mean()),
                    "largest_camp": [float(nightly.largest_camp.agg(f)) for f in ("min", "mean", "max")]},
        "hold_reasons": hold_reasons.summary(people),
        "human": human.summary(people),
        "stops": stops.summary(people, data.shown_prompts()),
        "repeat_noise": noise.summary(noise.rerun_answers()),
        "costs": costs.summary(),
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(result, indent=1, default=float) + "\n")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
