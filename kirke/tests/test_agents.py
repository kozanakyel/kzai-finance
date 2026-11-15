"""The agents against the real models. These cost money, so they run only with ``--paid``.

    pytest tests/test_agents.py --paid
"""
from __future__ import annotations

import pytest
from sqlalchemy import func, select

from desk.agents.classifier import classify
from desk.agents.prompts import kirke_instructions, prompt_version
from desk.infra.db.models import Claim, Evidence, Report, Request
from desk.infra.db.session import session
from desk.infra.llm.models import RunCost
from desk.infra.storage.local import LocalStorage
from desk.intake import service as intake
from desk.kzai.temperaments import has_persona_code
from desk.pipeline.run import run_request
from desk.report.pdf import page_count
from desk.report.sheet import StoredReport
from tests.sample import QUESTION


def test_prompts_are_files_and_versioned():
    text = kirke_instructions()
    assert "# The procedure" in text and "# Truth comes first" in text and "# The kzai skill" in text
    assert "title: at most" in text
    assert prompt_version().startswith("p-") and len(prompt_version()) == 14


@pytest.mark.paid
async def test_classifier_types_scope_and_reframing():
    cost = RunCost()
    event = await classify(QUESTION, cost)
    assert event.in_scope and event.language == "tr" and event.question_type == "event" and not event.reframed
    advice = await classify("Should I buy Bitcoin now?", cost)
    assert advice.in_scope and advice.reframed and advice.question_type == "mirror" and advice.mirror_question
    other = await classify("What is the best pizza in Naples?", cost)
    assert not other.in_scope and other.out_of_scope_reason
    print("classifier cost usd:", cost.total_usd)


@pytest.mark.paid
async def test_one_question_becomes_a_stored_report():
    request = await intake.ask("e2e@example.test", QUESTION, "tr", owner=True)
    outcome = await run_request(request.id)
    assert outcome.status == "awaiting_approval", outcome.detail
    async with session() as db:
        report = await db.get(Report, outcome.report_id)
        assert (await db.get(Request, request.id)).status == "done"
        n_evidence = await db.scalar(select(func.count()).select_from(Evidence).where(Evidence.report_id == report.id))
        n_claims = await db.scalar(select(func.count()).select_from(Claim).where(Claim.report_id == report.id))
    stored = StoredReport.model_validate(report.draft)
    assert report.prompt_version == prompt_version() and report.plan["plan"] and n_evidence > 10 and n_claims >= 1
    assert not has_persona_code(stored.written.model_dump_json())
    storage = LocalStorage()
    assert page_count(await storage.get(report.pdf_path)) == 3
    assert await storage.exists(report.html_path)
    print("title:", stored.written.title.encode("ascii", "replace").decode())
    print("pdf:", outcome.delivered.pdf_path)
    print("cost usd:", outcome.cost["total_usd"])
