"""The report from collect to PDF, on real data and with no model: the validator's gate, the
three pages, the stored files and the unsent mail summary."""
from __future__ import annotations

import json

from desk.agents.prompts import prompt_version
from desk.agents.validator import check_draft
from desk.infra.storage.local import LocalStorage
from desk.kzai.temperaments import has_persona_code
from desk.pipeline.run import finish
from desk.report.pdf import page_count
from tests.sample import FOCUS, sample_draft, sample_run


async def test_collect_files_every_datum_as_evidence():
    run, _, _ = await sample_run("collect@example.test")
    for name in ("calendar", "kzai_latest", "kzai_record", f"kzai_day:{FOCUS}", f"kzai_story:{FOCUS}",
                 f"kzai_newspaper:{FOCUS}", "said_vs_did", "net_flow", "flow_by_temperament", "similar_days",
                 "traces", "chart:price_verdicts", "chart:said_vs_did", "chart:net_flow"):
        assert name in run.pack, f"{name} was not collected; gaps: {run.gaps}"
    days = {d["date"]: d for d in run.pack["said_vs_did"].data["days"]}
    assert (days["2026-11-13"]["read_bearish"], days["2026-11-13"]["sellers"]) == (36, 2)
    assert not has_persona_code(json.dumps([f.data for f in run.pack.values()]))
    print("evidence rows:", len(run.log.rows), "gaps:", list(run.gaps))


async def test_validator_passes_a_sound_draft_and_names_what_is_wrong():
    run, _, _ = await sample_run("validator@example.test")
    draft = sample_draft(run)
    assert check_draft(draft, run) == []

    broken = draft.model_copy(deep=True)
    broken.short_answer = "36 people read the day bearish."                       # a figure with no evidence
    broken.findings[0].evidence = ["E999999"]                           # evidence that does not exist
    broken.crowd_charts[1].chart = "said_vs_did"                        # the same chart twice
    broken.title = "x" * 90                                             # longer than the page
    broken.traces_note = "CAUT-10 sold [E999999]."                     # one person named
    broken.news = broken.news[:2]                                       # a section short of items
    problems = "\n".join(check_draft(broken, run))
    for expected in ("no [E..] marker", "E999999", "two different charts", "title is 90 characters",
                     "persona code", "news must have exactly 3"):
        assert expected in problems, f"missing: {expected}\n{problems}"


async def test_report_renders_to_three_pages_and_files(out_dir):
    run, code, token = await sample_run("render@example.test")
    stored, delivered = await finish(run, sample_draft(run), code=code, unsub_token=token)
    storage = LocalStorage()
    pdf = await storage.get(delivered.pdf_key)
    assert page_count(pdf) == 3
    html = (await storage.get(delivered.html_key)).decode("utf-8")
    assert "KZAI" in html and "<svg" in html and not has_persona_code(html)
    meta = json.loads(await storage.get(f"{delivered.prefix}/meta.json"))
    assert meta["prompt_version"] == prompt_version() and "@" not in json.dumps(meta)
    for chart in stored.sheet.charts.values():
        assert await storage.exists(f"{delivered.prefix}/{chart.ref}.png")
    assert delivered.prefix.startswith(f"u/{code}/") and "@" not in delivered.prefix
    mail = open(delivered.mail_preview_path, encoding="utf-8").read()
    assert stored.written.title in mail and "unsubscribe?token=" in mail
    print("pdf:", delivered.pdf_path)
    print("mail preview:", delivered.mail_preview_path)


async def test_the_fullest_valid_draft_still_fits_three_pages():
    from desk.report.fit import fit_problems
    from tests.sample import longest_draft

    run, _, _ = await sample_run("fit@example.test")
    draft = longest_draft(run)
    assert check_draft(draft, run) == []
    assert await fit_problems(run, draft) == []
    draft.similar_days_note += " " + "This sentence does not fit on the page. " * 12 + f"[{run.pack['similar_days'].key}]"
    problems = await fit_problems(run, draft)
    assert problems and "page 2" in problems[0]
