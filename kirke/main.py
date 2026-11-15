"""Kirke's report desk, from the command line.

    python main.py ask "BTC fell 10% in a week. Did the crowd panic?" --email you@example.com --lang en
    python main.py work                 run the queue once: every due request, one at a time
    python main.py report "..." --email you@example.com --lang tr     ask and run it now (owner)
    python main.py list                 the reports and their status
    python main.py approve 1            approve a report that waits for approval
    python main.py render 1             print a stored report again from its row and evidence
    python main.py send 1               mail an approved report (the only command that sends mail)
    python main.py worker               stay up and run the queue every few minutes (the server runs this)
    python main.py questions            the questions left on the site that wait for a person
    python main.py close 7              a question has been dealt with
    python main.py digest               mail the owner the new questions now (the worker does it once a day)
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from desk.agents.prompts import prompt_version
from desk.config.settings import settings
from desk.infra import http
from desk.infra.db import session as db
from desk.intake import questions
from desk.intake import service as intake
from desk.pipeline import run as pipeline
from desk.pipeline.deliver import send_report
from desk.shared.errors import DeskError
from desk.shared.logger import ascii_safe


def say(*parts: object) -> None:
    print(ascii_safe(" ".join(str(p) for p in parts)))


def show(outcome: pipeline.Outcome) -> None:
    say(f"request {outcome.request_id}: {outcome.status}", f"(report {outcome.report_id})" if outcome.report_id else "")
    if outcome.detail:
        say("  ", outcome.detail)
    if outcome.delivered:
        say("   page:", outcome.delivered.html_path)
        say("   pdf: ", outcome.delivered.pdf_path)
        if outcome.delivered.mail_preview_path:
            say("   mail summary (not sent):", outcome.delivered.mail_preview_path)
        say("   link:", outcome.delivered.public_url)
    if outcome.cost:
        for row in outcome.cost["runs"]:
            say(f"   {row['agent']:<14} {row['model']:<30} {row['requests']:>2} requests "
                f"{row['input_tokens']:>8} in {row['output_tokens']:>6} out  ${row['cost_usd']:.4f}")
        for source, usd in outcome.cost["data_usd"].items():
            say(f"   {source:<14} paid data calls{'':<32} ${usd:.4f}")
        say(f"   total ${outcome.cost['total_usd']:.4f}")


async def cmd_ask(args: argparse.Namespace) -> None:
    request = await intake.ask(args.email, args.question, args.lang, owner=args.owner)
    say(f"request {request.id} queued for {request.scheduled_for} ({args.lang})")


async def cmd_work(args: argparse.Namespace) -> None:
    outcomes = await pipeline.work(args.limit)
    if not outcomes:
        say("nothing is due")
    for outcome in outcomes:
        show(outcome)


async def cmd_report(args: argparse.Namespace) -> None:
    request = await intake.ask(args.email, args.question, args.lang, owner=True)
    say(f"request {request.id} queued; writing with {settings.kirke_model}, prompts {prompt_version()}")
    show(await pipeline.run_request(request.id))


async def cmd_worker(args: argparse.Namespace) -> None:
    """The queue runner the server keeps up: look, write what is due, sleep, look again."""
    say(f"worker up: every {settings.worker_every_seconds}s, {settings.reports_per_day} reports a day")
    while True:
        try:
            handled = await questions.handle_received()
            if any(handled.values()):
                say(f"questions: {handled['read']} read by the guard, {handled['acknowledged']} acknowledged")
            listed = await questions.send_digest_if_due()
            if listed:
                say(f"questions: the owner was mailed a list of {listed}")
            for outcome in await pipeline.work():
                show(outcome)
        except Exception as exc:  # noqa: BLE001 - the worker outlives a bad round
            say("worker round failed:", type(exc).__name__, exc)
        await asyncio.sleep(settings.worker_every_seconds)


async def cmd_questions(args: argparse.Namespace) -> None:
    rows = await questions.open_questions()
    if not rows:
        say("no question is waiting")
    for row in rows:
        guard = row["guard"]
        reading = f"{guard.get('in_scope')}/{guard.get('kind')}/{guard.get('answer_size')}" if guard.get("ok") else "not read yet"
        say(f"{row['id']:>4}  {row['received_at']:%Y-%m-%d %H:%M}  {row['lang']}  {row['email']}  [{reading}]"
            f"{'' if row['acknowledged'] else '  (not acknowledged yet)'}")
        say("      ", row["question"])


async def cmd_close(args: argparse.Namespace) -> None:
    request = await questions.close(args.request)
    say(f"request {request.id} closed")


async def cmd_digest(args: argparse.Namespace) -> None:
    handled = await questions.handle_received()
    listed = await questions.send_digest_if_due(force=True)
    say(f"{handled['read']} read, {handled['acknowledged']} acknowledged; " + (f"a list of {listed} was mailed" if listed else "nothing new to mail"))


async def cmd_list(args: argparse.Namespace) -> None:
    for row in await pipeline.list_reports():
        say(f"{row['report']:>4}  {row['status']:<18} {row['lang']}  {row['title'] or row['question']}")


async def cmd_approve(args: argparse.Namespace) -> None:
    report = await intake.approve(args.report)
    say(f"report {report.id} approved; `python main.py send {report.id}` mails it")


async def cmd_render(args: argparse.Namespace) -> None:
    delivered = await pipeline.rerender(args.report)
    say("page:", delivered.html_path)
    say("pdf: ", delivered.pdf_path)


async def cmd_send(args: argparse.Namespace) -> None:
    message_id = await send_report(args.report)
    say(f"report {args.report} sent, Resend id {message_id}")


def parser() -> argparse.ArgumentParser:
    root = argparse.ArgumentParser(description="Kirke's report desk")
    commands = root.add_subparsers(dest="command", required=True)

    def question(command: argparse.ArgumentParser) -> None:
        command.add_argument("question")
        command.add_argument("--email", required=True)
        command.add_argument("--lang", choices=("tr", "en"), default="en")

    ask = commands.add_parser("ask", help="put a question in the queue")
    question(ask)
    ask.add_argument("--owner", action="store_true", help="file it as the owner: no daily cap")
    ask.set_defaults(run=cmd_ask)

    work = commands.add_parser("work", help="run the queue once")
    work.add_argument("--limit", type=int, default=None)
    work.set_defaults(run=cmd_work)

    report = commands.add_parser("report", help="ask as the owner and write the report now")
    question(report)
    report.set_defaults(run=cmd_report)

    commands.add_parser("list", help="reports and their status").set_defaults(run=cmd_list)
    commands.add_parser("worker", help="stay up and run the queue").set_defaults(run=cmd_worker)
    commands.add_parser("questions", help="questions that wait for a person").set_defaults(run=cmd_questions)
    commands.add_parser("digest", help="mail the owner the new questions now").set_defaults(run=cmd_digest)
    close = commands.add_parser("close", help="a question has been dealt with")
    close.add_argument("request", type=int)
    close.set_defaults(run=cmd_close)
    for name, handler, text in (("approve", cmd_approve, "approve a report"), ("render", cmd_render, "print a report again"),
                                ("send", cmd_send, "mail an approved report")):
        command = commands.add_parser(name, help=text)
        command.add_argument("report", type=int)
        command.set_defaults(run=handler)
    return root


async def main(argv: list[str]) -> int:
    args = parser().parse_args(argv)
    try:
        await args.run(args)
        return 0
    except DeskError as exc:
        say("error:", exc)
        return 1
    finally:
        await http.close()
        await db.dispose()


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1:])))
