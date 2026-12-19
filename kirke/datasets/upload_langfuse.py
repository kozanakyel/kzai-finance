"""Upload a golden set (YAML) to Langfuse as a dataset.

    cd kirke && python datasets/upload_langfuse.py datasets/golden/kirke_studio_golden_v1.yaml

Uses Langfuse's public REST API. Keys: KIRKE_LANGFUSE_PUBLIC_KEY / KIRKE_LANGFUSE_SECRET_KEY (or LANGFUSE_*),
host: LANGFUSE_BASE_URL (or LANGFUSE_HOST). Item ids are the case ids, so a re-run updates items in place.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import httpx
import yaml


def _env(*names: str) -> str:
    for name in names:
        if os.environ.get(name):
            return os.environ[name]
    sys.exit(f"missing env var: {' or '.join(names)}")


def main(path: str) -> None:
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    host = _env("LANGFUSE_BASE_URL", "LANGFUSE_HOST").rstrip("/")
    auth = (_env("KIRKE_LANGFUSE_PUBLIC_KEY", "LANGFUSE_PUBLIC_KEY"),
            _env("KIRKE_LANGFUSE_SECRET_KEY", "LANGFUSE_SECRET_KEY"))
    name = spec["name"]
    with httpx.Client(base_url=host, auth=auth, timeout=30) as http:
        r = http.post("/api/public/v2/datasets", json={
            "name": name,
            "description": spec.get("description", ""),
            "metadata": {"version": spec.get("version"), "scoring": spec.get("scoring"),
                         "judge_model": spec.get("judge_model"), "source": "kirke/" + path.removeprefix("kirke/")},
        })
        r.raise_for_status()
        for case in spec["cases"]:
            item = {
                "datasetName": name,
                "id": f"{name}-{case['id']}",
                "input": {"question": case["question"]},
                "expectedOutput": {
                    "must_call": case["expected"]["must_call"],
                    "must_not_call": case["expected"]["must_not_call"],
                    "desks": case.get("desks", []),
                    "max_usd": case["max_usd"],
                    "rubric": case["rubric"],
                },
                "metadata": {"case_id": case["id"], "path": case["path"], "version": spec.get("version")},
            }
            r = http.post("/api/public/dataset-items", json=item)
            r.raise_for_status()
            print(f"ok {case['id']}")
    print(f"{len(spec['cases'])} items in dataset {name} at {host}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
